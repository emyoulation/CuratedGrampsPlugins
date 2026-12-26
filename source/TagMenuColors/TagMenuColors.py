#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2026  Brian McCullough
# Copyright (C) 2026  Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
"""
Tag Menu Colors -- monkey-patch addon.

Gramps builds the Tag menus from a GMenu model, and GTK3 menu models only
take plain-text labels. So this addon:

1. keeps a Gtk.CssProvider with one rule per colored tag
   (a colored bar at the left edge, plus colored text when readable),
2. finds the real Gtk.MenuItem widgets after GTK builds them and adds a
   style class "tmc-<tag handle>" to each "Add tag 'X'" / "Remove tag 'X'"
   item, matched by its label text.

Patched:
  Tags.update_tag_menu  -> rebuild the CSS whenever tags change
  Tags.cb_tag_button    -> style the toolbar popup before it is shown
  uistate.uimanager.update_menu (instance only) -> restyle the menubar
  EditTagList._create_dialog -> "Tag selection" dialog gets a color
                                swatch and colored tag names
"""

import logging
import re

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gui.editors.edittaglist import EditTagList
from gramps.gui.views.tags import Tags

# Same translation domain as core tags.py, so our label strings match its own.
_ = glocale.translation.sgettext

LOG = logging.getLogger(".TagMenuColors")

CLASS_PREFIX = "tmc-"
BAR_WIDTH = 6  # pixels
MIN_CONTRAST = 3.0  # WCAG contrast ratio needed before the text is colored

_STATE = {
    "uistate": None,
    "dbstate": None,
    "provider": None,
    "label_map": {},  # menu label text -> css class
}


# ------------------------------------------------------------------
# Color helpers
# ------------------------------------------------------------------
def _parse_color(text):
    """Gramps stores '#RRRRGGGGBBBB'; Gdk.RGBA reads that and '#RRGGBB'."""
    rgba = Gdk.RGBA()
    if text and rgba.parse(text):
        return rgba
    return None


def _luminance(rgba):
    def chan(value):
        if value <= 0.03928:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * chan(rgba.red)
        + 0.7152 * chan(rgba.green)
        + 0.0722 * chan(rgba.blue)
    )


def _contrast(lum_a, lum_b):
    return (max(lum_a, lum_b) + 0.05) / (min(lum_a, lum_b) + 0.05)


def _menu_background_luminance():
    """
    Guess the menu background from the theme text color: dark text means a
    light background, light text means a dark background.
    """
    uistate = _STATE["uistate"]
    try:
        ctx = uistate.window.get_style_context()
        fg_lum = _luminance(ctx.get_color(Gtk.StateFlags.NORMAL))
    except Exception:  # no window yet; assume a light theme
        fg_lum = 0.0
    return 1.0 if fg_lum < 0.5 else 0.03


def _is_default_black(rgba):
    # Gramps gives every tag black (#000000000000) until a color is chosen;
    # treat that as "no color" so plain tags stay plain.
    return rgba.red == 0 and rgba.green == 0 and rgba.blue == 0


def _css_class(handle):
    return CLASS_PREFIX + re.sub(r"[^A-Za-z0-9_-]", "_", handle)


# ------------------------------------------------------------------
# CSS rules
# ------------------------------------------------------------------
def _rebuild_css(tags_obj):
    """Rebuild the label map and CSS rules from the current tag list."""
    label_map = {}
    rules = []
    if tags_obj.dbstate.is_open():
        bg_lum = _menu_background_luminance()
        # Tags keeps a private sorted list of (name, handle) pairs.
        for name, handle in list(getattr(tags_obj, "_Tags__tag_list", [])):
            tag = tags_obj.db.get_tag_from_handle(handle)
            rgba = _parse_color(tag.get_color()) if tag else None
            if rgba is None or _is_default_black(rgba):
                continue
            css_class = _css_class(handle)
            # Newer Gramps doubles "_" in these labels so it is not read
            # as a mnemonic; match both forms.
            for label_name in {name, name.replace("_", "__")}:
                label_map[_("Add tag '%s'") % label_name] = css_class
                label_map[_("Remove tag '%s'") % label_name] = css_class
            color = rgba.to_string()
            bar = "box-shadow: inset %dpx 0 0 %s;" % (BAR_WIDTH, color)
            if _contrast(_luminance(rgba), bg_lum) >= MIN_CONTRAST:
                # Colored text is the main cue. The hovered item keeps the
                # theme highlight text, so the bar stands in for the color.
                rules.append(
                    "menuitem.%s:not(:hover) label { color: %s; }"
                    % (css_class, color)
                )
                rules.append("menuitem.%s:hover { %s }" % (css_class, bar))
            else:
                # Text in this color would be hard to read: bar only.
                rules.append("menuitem.%s { %s }" % (css_class, bar))
    _STATE["label_map"] = label_map
    try:
        _STATE["provider"].load_from_data("\n".join(rules).encode("utf-8"))
    except GLib.Error as err:
        LOG.warning("TagMenuColors: CSS not loaded: %s", err)


# ------------------------------------------------------------------
# Applying style classes to the real menu widgets
# ------------------------------------------------------------------
def _find_label(widget):
    if isinstance(widget, Gtk.Label):
        return widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            found = _find_label(child)
            if found is not None:
                return found
    return None


def _item_text(item):
    text = item.get_label()
    if text:
        return text
    label = _find_label(item)  # item with an icon: label sits in a box
    return label.get_label() if label is not None else ""


def _hook_menu(menu):
    """Restyle a submenu each time it opens, in case GTK rebuilt items."""
    if getattr(menu, "_tmc_hooked", False):
        return
    menu._tmc_hooked = True
    menu.connect("show", _style_menu_shell)


def _style_menu_shell(shell):
    label_map = _STATE["label_map"]
    for item in shell.get_children():
        if not isinstance(item, Gtk.MenuItem):
            continue
        ctx = item.get_style_context()
        for cls in ctx.list_classes():
            if cls.startswith(CLASS_PREFIX):
                ctx.remove_class(cls)
        css_class = label_map.get(_item_text(item))
        if css_class:
            ctx.add_class(css_class)
        submenu = item.get_submenu()
        if submenu is not None:
            _hook_menu(submenu)
            _style_menu_shell(submenu)


def _find_menubar():
    """The menubar is an internal child of the Gtk.ApplicationWindow."""
    window = _STATE["uistate"].window
    children = []
    window.forall(children.append)
    for child in children:
        if isinstance(child, Gtk.MenuBar):
            return child
    return None  # e.g. a desktop that shows the menubar outside the window


def _style_main_menubar():
    menubar = _find_menubar()
    if menubar is not None:
        _style_menu_shell(menubar)
    return False  # run once from GLib.idle_add


# ------------------------------------------------------------------
# "Tag selection" dialog (EditTagList, opened from the Tags field of
# object editors)
# ------------------------------------------------------------------
SWATCH_SIZE = 14  # pixels


def _blank_swatch():
    """Transparent square: keeps the text from shifting when no swatch shows."""
    pixbuf = GdkPixbuf.Pixbuf.new(
        GdkPixbuf.Colorspace.RGB, True, 8, SWATCH_SIZE, SWATCH_SIZE
    )
    pixbuf.fill(0x00000000)
    return pixbuf


def _swatch(rgba):
    pixbuf = GdkPixbuf.Pixbuf.new(
        GdkPixbuf.Colorspace.RGB, False, 8, SWATCH_SIZE, SWATCH_SIZE
    )
    pixel = (
        (int(rgba.red * 255) << 24)
        | (int(rgba.green * 255) << 16)
        | (int(rgba.blue * 255) << 8)
        | 0xFF
    )
    pixbuf.fill(pixel)
    return pixbuf


def _tag_colors():
    """
    Return (by_handle, by_name): each maps to (swatch pixbuf, text rgba or
    None) for every colored tag. By name too, because some tag lists (for
    example the Recent Tags addon) keep the tag name instead of the handle.
    """
    by_handle, by_name = {}, {}
    dbstate = _STATE["dbstate"]
    if dbstate is None or not dbstate.is_open():
        return by_handle, by_name
    bg_lum = _menu_background_luminance()
    for handle in dbstate.db.get_tag_handles():
        tag = dbstate.db.get_tag_from_handle(handle)
        rgba = _parse_color(tag.get_color()) if tag else None
        if rgba is None or _is_default_black(rgba):
            continue
        readable = _contrast(_luminance(rgba), bg_lum) >= MIN_CONTRAST
        entry = (_swatch(rgba), rgba if readable else None)
        by_handle[handle] = entry
        by_name[tag.get_name()] = entry
    return by_handle, by_name


def _find_tree_views(widget, found):
    if isinstance(widget, Gtk.TreeView):
        found.append(widget)
    elif isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            _find_tree_views(child, found)
    return found


def _color_tag_view(view, by_handle, by_name):
    """
    Add a swatch and colored text to the tag name column of one tag list.
    Rows follow the core layout [handle or name, selected, name]; the name
    column is the visible column with a text renderer.
    """
    if getattr(view, "_tmc_colored", False):
        return
    view._tmc_colored = True

    def lookup(model, itr):
        entry = by_handle.get(model.get_value(itr, 0))
        if entry is None and model.get_n_columns() > 2:
            entry = by_name.get(model.get_value(itr, 2))
        return entry

    blank = _blank_swatch()
    selection = view.get_selection()

    # Colored text is the main cue. A selected row uses the theme selection
    # text (white on most light themes), and some colors are too hard to
    # read as text; only then does the color square show instead.
    def pix_func(_col, cell, model, itr, _data):
        entry = lookup(model, itr)
        show = entry is not None and (
            entry[1] is None or selection.iter_is_selected(itr)
        )
        cell.set_property("pixbuf", entry[0] if show else blank)

    def text_func(_col, cell, model, itr, _data):
        entry = lookup(model, itr)
        if (
            entry
            and entry[1] is not None
            and not selection.iter_is_selected(itr)
        ):
            cell.set_property("foreground-rgba", entry[1])
        else:
            cell.set_property("foreground-set", False)

    for column in view.get_columns():
        if not column.get_visible():
            continue
        text_cells = [
            c for c in column.get_cells() if isinstance(c, Gtk.CellRendererText)
        ]
        if not text_cells:
            continue
        pix_cell = Gtk.CellRendererPixbuf()
        column.pack_start(pix_cell, False)
        column.reorder(pix_cell, 0)
        column.set_cell_data_func(pix_cell, pix_func)
        column.set_cell_data_func(text_cells[0], text_func)
        break


def _cb_tag_dialog_show(top):
    """
    Color every tag list in the dialog once it is shown. Waiting for "show"
    means lists that other addons add in their own _create_dialog patch
    (for example the Recent Tags frame) are there too, whatever order the
    addons were loaded in.
    """
    try:
        by_handle, by_name = _tag_colors()
        for view in _find_tree_views(top, []):
            _color_tag_view(view, by_handle, by_name)
    except Exception:  # never block the dialog over colors
        LOG.exception("TagMenuColors: could not color the Tag selection dialog")


_ORIG_CREATE_DIALOG = EditTagList._create_dialog


def _create_dialog(self):
    top = _ORIG_CREATE_DIALOG(self)
    top.connect("show", _cb_tag_dialog_show)
    return top


# ------------------------------------------------------------------
# Patches
# ------------------------------------------------------------------
_ORIG_UPDATE_TAG_MENU = Tags.update_tag_menu


def _update_tag_menu(self):
    _rebuild_css(self)
    _ORIG_UPDATE_TAG_MENU(self)


def _cb_tag_button(self, *args):
    """Same as core Tags.cb_tag_button, plus styling before show."""
    menu = self.uistate.uimanager.get_widget("TagPopup")
    button = self.uistate.uimanager.get_widget("TagButton")
    popup_menu = Gtk.Menu.new_from_model(menu)
    popup_menu.attach_to_widget(button, None)
    _style_menu_shell(popup_menu)
    popup_menu.show_all()
    popup_menu.popup_at_widget(
        button, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None
    )


def _wrap_update_menu(uimanager):
    if getattr(uimanager, "_tmc_wrapped", False):
        return
    original = uimanager.update_menu

    def update_menu(*args, **kwargs):
        result = original(*args, **kwargs)
        GLib.idle_add(_style_main_menubar)
        return result

    uimanager.update_menu = update_menu
    uimanager._tmc_wrapped = True


def load_on_reg(dbstate, uistate, plugin):
    """Called by Gramps when the addon is registered at startup."""
    if uistate is None:  # command line, no GUI
        return
    if getattr(Tags, "_tmc_patched", False):  # addon rescan; already active
        return

    _STATE["uistate"] = uistate
    _STATE["dbstate"] = dbstate
    provider = Gtk.CssProvider()
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )
    _STATE["provider"] = provider

    Tags.update_tag_menu = _update_tag_menu
    Tags.cb_tag_button = _cb_tag_button
    Tags._tmc_patched = True
    EditTagList._create_dialog = _create_dialog
    _wrap_update_menu(uistate.uimanager)

    # The Tags object already exists and its toolbar action is bound to the
    # old cb_tag_button, so rebuild once to pick up the patched methods.
    tags_obj = getattr(uistate.viewmanager, "tags", None)
    if tags_obj is not None:
        tags_obj.update_tag_menu()
    GLib.idle_add(_style_main_menubar)
