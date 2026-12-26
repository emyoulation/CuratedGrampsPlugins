#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#

"""
Clipboard Ref Menu

A monkey patch addon for the right-click menu of every clipboard built on the
core clipboard tree view (the Clipboard window and the Collections Clipboard
gramplet).

* Rows that are only a reference to a primary object (a child, a person
  reference, an event reference, a place reference, a media reference or a
  repository reference) had no context menu at all.  They now offer
  "Clip <object type>", which puts the referenced primary object on the
  clipboard.
* Place rows get "Clip Enclosing Places", which puts every place above them
  in the place hierarchy on the clipboard.

The permanent fix is the core change in core_patch/clipboard_<branch>.py.patched:
full copies of gramps/gui/clipboard.py from the gramps52, gramps60, gramps61
and master branches with the change applied.  They are named .patched so that
addon tools do not extract their strings for translation.  This addon adds
the very same methods to the core classes at startup (load_on_reg), so the
code here and the core change read the same.  When Gramps already has the
core change (ClipWrapper.get_ref_target exists), the addon does nothing.

The core files are not modified.  A full restart of Gramps is needed after
installing the addon.
"""

# -------------------------------------------------------------------------
#
# Python modules
#
# -------------------------------------------------------------------------
from __future__ import annotations

import logging
import pickle

# -------------------------------------------------------------------------
#
# Gramps modules
#
# -------------------------------------------------------------------------
from gramps.gen.const import GRAMPS_LOCALE as glocale

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger("ClipboardRefMenu")

try:
    # Not importable in command line (no GTK) mode: then there is nothing to patch.
    from gi.repository import Gtk
    from gramps.gui import clipboard as cbmod
    from gramps.gui.utils import is_right_click

    GUI_AVAILABLE = True
except Exception:  # pylint: disable=broad-except
    GUI_AVAILABLE = False

MARKER = "_clipboard_ref_menu_original"


# -------------------------------------------------------------------------
#
# ClipWrapper.get_ref_target, as in the core change
#
# -------------------------------------------------------------------------
def get_ref_target(self) -> tuple[str, str] | None:
    """
    Return the primary object referenced by this clipboard entry.

    Overridden by wrapper classes for secondary ("ref") objects, such
    as ClipPersonRef or ClipEventRef, that wrap a reference to a primary
    object rather than being a primary object themselves.

    :returns: A tuple of the referenced object's Gramps class name
        and handle, or ``None`` if this entry does not reference a
        primary object.
    """
    return None


setattr(get_ref_target, MARKER, True)


def make_ref_target(objclass, uses_ref):
    """
    Return the get_ref_target method of one reference wrapper class.  In the
    core change each class has it written out; uses_ref tells whether the
    secondary object stores its handle in .ref or behind
    get_reference_handle().
    """

    def ref_target(self) -> tuple[str, str] | None:
        if self._obj:
            if uses_ref:
                return (objclass, self._obj.ref)
            return (objclass, self._obj.get_reference_handle())
        return None

    return ref_target


# Wrapper class name -> (primary object class, handle stored in .ref)
REF_CLASSES = {
    "ClipRepoRef": ("Repository", True),
    "ClipEventRef": ("Event", True),
    "ClipPlaceRef": ("Place", True),
    "ClipMediaRef": ("Media", False),
    "ClipPersonRef": ("Person", False),
    "ClipChildRef": ("Person", False),
}


# -------------------------------------------------------------------------
#
# enclosing_place_handles, as in the core change
#
# -------------------------------------------------------------------------
def enclosing_place_handles(db, handle: str) -> list[str]:
    """
    Return the handles of every place that encloses the given place,
    transitively, nearest first.

    Walks the place hierarchy using Place.get_placeref_list, following
    every enclosing-place reference -- a place may have more than one, for
    example when its jurisdiction changed over time.

    :param db: The database to read the places from.
    :param handle: Handle of the place whose enclosing places are wanted.
    :returns: The handles of the enclosing places, each listed once.
    """
    seen = {handle}
    found = []
    queue = [handle]
    while queue:
        place = db.get_place_from_handle(queue.pop(0))
        if place is None:
            continue
        for placeref in place.get_placeref_list():
            if placeref.ref not in seen:
                seen.add(placeref.ref)
                found.append(placeref.ref)
                queue.append(placeref.ref)
    return found


# -------------------------------------------------------------------------
#
# ClipboardMultiTreeView methods, as in the core change
#
# -------------------------------------------------------------------------
def clip_primary(self, objclass: str, handle: str) -> bool:
    """
    Put a primary object on this clipboard as a new top-level entry,
    the same way a drop would.

    :param objclass: Gramps primary object class name (for example
        ``"Person"``).
    :param handle: Handle of the primary object.
    :returns: ``True`` if a row was added, ``False`` if the object is
        missing or already on the clipboard.
    """
    wrapper_class = cbmod.obj2class(objclass)
    model = self.get_model()
    if wrapper_class is None or model is None:
        return False
    if not self.dbstate.db.method("has_%s_handle", objclass)(handle):
        return False
    drag_type = wrapper_class.DRAG_TARGET.drag_type
    _ob = wrapper_class(pickle.dumps((drag_type, id(self), handle, 0)))
    data = [
        drag_type,
        _ob,
        None,
        _ob._type,
        _ob._value,
        _ob._dbid,
        _ob._dbname,
    ]
    if cbmod.model_contains(model, data):
        return False
    model.append(data)
    return True


def cb_clip_ref_targets(self, widget, targets: list[tuple[str, str]]) -> None:
    """
    Clip the primary objects that the selected secondary ("ref")
    clipboard entries point to (for example the Person referenced by
    a PersonRef).

    :param widget: The menu item that was activated.
    :param targets: (class name, handle) of each referenced object.
    """
    for objclass, handle in targets:
        self.clip_primary(objclass, handle)


def cb_clip_enclosing_places(self, widget, handle: str) -> None:
    """
    Clip every place that encloses the given place, transitively.

    :param widget: The menu item that was activated.
    :param handle: Handle of the place whose enclosing places should
        be clipped.
    """
    for place_handle in enclosing_place_handles(self.dbstate.db, handle):
        self.clip_primary("Place", place_handle)


# -------------------------------------------------------------------------
#
# The right-click menu
#
# -------------------------------------------------------------------------
def add_menu_item(popup, label, callback, *args):
    """
    Append a menu item to the popup and show it.
    """
    menu_item = Gtk.MenuItem(label=label)
    menu_item.connect("activate", callback, *args)
    popup.append(menu_item)
    menu_item.show()


def build_menu(self, store, paths):
    """
    Build the right-click menu, as the core change does.  The items for
    primary objects are the ones the core builds (with the core translations);
    the Clip items are the additions.
    """
    core_gettext = cbmod._
    popup = Gtk.Menu()
    node = store.get_iter(paths[0])
    _ob = store.get_value(node, 1) if node else None
    if _ob:
        objclass, handle = _ob._objclass, _ob._handle
    else:
        objclass, handle = None, None
    db = self.dbstate.db

    if cbmod.obj2class(objclass):
        trans_class = glocale.trans_objclass(objclass)
        if db.method("has_%s_handle", objclass)(handle):
            add_menu_item(
                popup,
                core_gettext("See %s details", "the object") % trans_class,
                lambda widget: self.edit_obj(objclass, handle),
            )
            add_menu_item(
                popup,
                core_gettext("Make %s active", "the object") % trans_class,
                lambda widget: self.uistate.set_active(handle, objclass),
            )
            if objclass == "Place":
                place = db.get_place_from_handle(handle)
                if place is not None and place.get_placeref_list():
                    add_menu_item(
                        popup,
                        _("Clip Enclosing Places"),
                        self.cb_clip_enclosing_places,
                        handle,
                    )
        gids = set()
        for path in paths:
            node = store.get_iter(path)
            if node:
                clip = store.get_value(node, 1)
                if clip._objclass == objclass:
                    if db.method("has_%s_handle", objclass)(clip._handle):
                        obj = db.method("get_%s_from_handle", objclass)(clip._handle)
                        gids.add(obj.gramps_id)
        if gids:
            add_menu_item(
                popup,
                core_gettext("Create Filter from %s selected...", "the object")
                % trans_class,
                lambda widget: cbmod.make_filter(
                    self.dbstate, self.uistate, objclass, gids, title=self.title
                ),
            )
    elif _ob is not None:
        # Secondary ("ref") clipboard objects: offer to clip the
        # primary objects they point to onto the clipboard.
        targets = []
        for path in paths:
            node = store.get_iter(path)
            if node:
                target = store.get_value(node, 1).get_ref_target()
                if target and db.method("has_%s_handle", target[0])(target[1]):
                    targets.append(target)
        if targets:
            classes = []
            for target in targets:
                if target[0] not in classes:
                    classes.append(target[0])
            add_menu_item(
                popup,
                _("Clip %s")
                % ", ".join(glocale.trans_objclass(cls) for cls in classes),
                self.cb_clip_ref_targets,
                targets,
            )
    return popup


# -------------------------------------------------------------------------
#
# Install at startup (load_on_reg)
#
# -------------------------------------------------------------------------
def get_view_class():
    """
    Return the clipboard tree view class.  Gramps 6.0 and later call it
    ClipboardMultiTreeView.  In 5.2 the clipboard's own MultiTreeView is the
    class (in later versions that name is the generic widget, which must be
    left alone).
    """
    view_class = getattr(cbmod, "ClipboardMultiTreeView", None)
    if view_class is None:
        view_class = getattr(cbmod, "MultiTreeView", None)
    return view_class


def patch_wrappers():
    """
    Give the clip wrapper classes get_ref_target.
    """
    cbmod.ClipWrapper.get_ref_target = get_ref_target
    for class_name, (objclass, uses_ref) in REF_CLASSES.items():
        wrapper_class = getattr(cbmod, class_name, None)
        if wrapper_class is not None:
            wrapper_class.get_ref_target = make_ref_target(objclass, uses_ref)


def patch_clipboard_view(view_class):
    """
    Add the methods of the core change to the clipboard tree view and wrap
    its on_button_press.
    """
    view_class.clip_primary = clip_primary
    view_class.cb_clip_ref_targets = cb_clip_ref_targets
    view_class.cb_clip_enclosing_places = cb_clip_enclosing_places
    original = view_class.on_button_press

    def on_button_press(self, widget, event):
        if not is_right_click(event):
            return original(self, widget, event)
        store, paths = widget.get_selection().get_selected_rows()
        if not paths:
            return None
        self.newmenu = build_menu(self, store, paths)
        if self.newmenu.get_children():  # Show the popup menu:
            self.newmenu.popup_at_pointer(event)
        return True

    setattr(on_button_press, MARKER, original)
    view_class.on_button_press = on_button_press


def install():
    """
    Apply the patch, unless Gramps already has the core change.
    """
    if not GUI_AVAILABLE:
        return
    try:
        core_method = getattr(cbmod.ClipWrapper, "get_ref_target", None)
        if core_method is not None and not getattr(core_method, MARKER, None):
            LOG.info("Clipboard Ref Menu: Gramps already has this change")
            return
        view_class = get_view_class()
        if view_class is None or getattr(view_class.on_button_press, MARKER, None):
            return
        patch_wrappers()
        patch_clipboard_view(view_class)
    except Exception:  # pylint: disable=broad-except
        LOG.exception("Clipboard Ref Menu: could not patch the clipboard")


install()
