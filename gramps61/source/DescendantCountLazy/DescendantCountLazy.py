#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2009       Douglas S. Blank <doug.blank@gmail.com>
# Copyright (C) 2016       Serge Noiraud <serge.noiraud@free.fr>
# Copyright (C) 2017       Paul Culley <paulr2787@gmail.com>
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#

"""
Descendant Count (Lazy): a fork of the Descendant Count gramplet by
Douglas S. Blank and Paul Culley, for large trees.

The original counts every person in the tree each time it is shown and
after every edit, keeping a set of descendants for everyone. This fork:

- counts only a scope of people: the people on screen in the main view
  (the default), the active person's family, the families of each
  member of that family, or everyone;
- remembers each count until an edit could change it;
- after an edit, forgets only the counts of the changed people and their
  ancestors (the only counts an edit can change), and recounts them only
  when they are shown;
- counts in short slices, and pauses while Gramps is loading a view.
"""

import logging
from time import perf_counter

from gi.repository import Gdk, GLib, Gtk, Pango

from gramps.gen.config import config as gramps_config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.errors import HandleError, WindowActiveError
from gramps.gen.lib import EventType
from gramps.gen.plug import Gramplet
from gramps.gen.simple import SimpleAccess
from gramps.gen.utils.db import get_birth_or_fallback
from gramps.gui.editors import EditPerson

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".DescendantCountLazy")

SCOPE_SCREEN = "screen"
SCOPE_FAMILY = "family"
SCOPE_FAMILIES = "families"
SCOPE_ALL = "all"
SCOPES = [
    (SCOPE_SCREEN, _("On screen")),
    (SCOPE_FAMILY, _("Active family")),
    (SCOPE_FAMILIES, _("Families of active family")),
    (SCOPE_ALL, _("Everyone")),
]
# These scopes are sorted by birth year when they are filled.
BIRTH_SORTED_SCOPES = (SCOPE_FAMILY, SCOPE_FAMILIES)
# Model columns
COL_NAME, COL_COUNT, COL_HANDLE, COL_BIRTH_SORT, COL_BIRTH = range(5)
NO_BIRTH = 2**31 - 1  # people with no birth date sort last
PENDING = -1  # count column value while a count is not known yet
SLICE_SECONDS = 0.03  # work per idle call before giving GTK a turn
SCROLL_DELAY_MS = 400  # wait after scrolling the main view
BUSY_RECHECK_MS = 300  # look again this often while a view is loading

def get_person(db, handle):
    """The person, or None for an empty or missing handle (Gramps 6.0
    raises HandleError for both)."""
    if not handle:
        return None
    try:
        return db.get_person_from_handle(handle)
    except HandleError:
        return None


def get_family(db, handle):
    """The family, or None for an empty or missing handle."""
    if not handle:
        return None
    try:
        return db.get_family_from_handle(handle)
    except HandleError:
        return None


CONFIG = gramps_config.register_manager(
    "DescendantCountLazy", __file__, use_plugins_path=False
)
CONFIG.register("meta.plugin_id", "DescendantCountLazy")
CONFIG.register("meta.schema_version", 1)
CONFIG.register("behavior.scope", SCOPE_SCREEN)
# At most this many on-screen rows are counted (a very tall window).
CONFIG.register("behavior.max_screen_rows", 200)
CONFIG.load()
CONFIG.save()


# ------------------------------------------------------------------------
#
# Count cache, shared by every copy of the gramplet in this session
#
# ------------------------------------------------------------------------
class DescendantCache:
    """
    Remembers each person's children and descendant count. Counts are
    worked out on demand and forgotten only for the people an edit can
    affect: the changed people and their ancestors.
    """

    def __init__(self):
        self.db = None
        self.children = {}  # person handle -> list of child handles
        self.counts = {}  # person handle -> number of distinct descendants
        self.generation = 0  # raised on every change, so views refresh

    def use_db(self, db):
        if db is not self.db:
            self.db = db
            self.clear()

    def clear(self):
        self.children.clear()
        self.counts.clear()
        self.generation += 1

    def get_children(self, handle):
        kids = self.children.get(handle)
        if kids is None:
            kids = []
            person = get_person(self.db, handle)
            if person is not None:
                for fam_handle in person.get_family_handle_list():
                    family = get_family(self.db, fam_handle)
                    if family is not None:
                        kids.extend(ref.ref for ref in family.get_child_ref_list())
            self.children[handle] = kids
        return kids

    def count_steps(self, handle):
        """
        Generator: count the distinct descendants of one person, yielding
        now and then so the work can be spread over idle calls. The count
        ends up in self.counts.
        """
        if handle in self.counts:
            return
        generation = self.generation
        seen = set()
        stack = list(self.get_children(handle))
        deadline = perf_counter() + SLICE_SECONDS
        while stack:
            child = stack.pop()
            if child in seen:
                continue
            seen.add(child)
            stack.extend(self.get_children(child))
            if perf_counter() > deadline:
                yield
                if generation != self.generation:
                    return  # an edit came in: start again later
                deadline = perf_counter() + SLICE_SECONDS
        seen.discard(handle)  # a loop in the data must not count oneself
        self.counts[handle] = len(seen)

    def forget(self, handles):
        """Forget the counts of these people and of all their ancestors."""
        stack = [h for h in handles if h]
        done = set()
        while stack:
            handle = stack.pop()
            if handle in done:
                continue
            done.add(handle)
            self.counts.pop(handle, None)
            person = get_person(self.db, handle)
            if person is None:
                continue
            for fam_handle in person.get_parent_family_handle_list():
                family = get_family(self.db, fam_handle)
                if family is not None:
                    stack.append(family.get_father_handle())
                    stack.append(family.get_mother_handle())
        self.generation += 1

    def family_changed(self, fam_handles):
        parents = []
        for fam_handle in fam_handles:
            family = get_family(self.db, fam_handle)
            if family is None:
                self.clear()  # cannot tell who it belonged to
                return
            for parent in (family.get_father_handle(), family.get_mother_handle()):
                if parent:
                    self.children.pop(parent, None)
                    parents.append(parent)
        self.forget(parents)

    def person_changed(self, handles):
        for handle in handles:
            self.children.pop(handle, None)
        self.forget(handles)


CACHE = DescendantCache()
_DB_HOOKED = []  # databases whose signals already feed CACHE


# ------------------------------------------------------------------------
#
# Gramplet class
#
# ------------------------------------------------------------------------
class DescendantCountLazyGramplet(Gramplet):
    """
    People and their descendant counts, for a scope of people only.
    """

    def init(self):
        self._scroll_timer = 0
        self._busy_timer = 0
        self._click_timer = 0
        self._paused_generator = None
        self._hooked_list = None
        self._hook_ids = []
        self._shown_generation = None
        self.gui.WIDGET = self.build_gui()
        container = self.gui.get_container_widget()
        container.remove(self.gui.textview)
        container.add(self.gui.WIDGET)
        # The list scrolls in its own window below the header, and the
        # header must not set a minimum width for the sidebar.
        container.set_policy(Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.NEVER)
        self.gui.WIDGET.show_all()

    # ---- GUI -----------------------------------------------------------
    def build_gui(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.scope_combo = Gtk.ComboBoxText()
        for scope_id, label in SCOPES:
            self.scope_combo.append(scope_id, label)
        if not self.scope_combo.set_active_id(CONFIG.get("behavior.scope")):
            self.scope_combo.set_active_id(SCOPE_SCREEN)
        self.scope_combo.set_tooltip_text(
            _(
                "Which people to count: the people on screen in the main "
                "view; the active person with parents, siblings, spouses "
                "and children; those people with their own parents, "
                "siblings, spouses and children; or everyone in the tree."
            )
        )
        self.scope_combo.connect("changed", self.cb_scope_changed)
        header.pack_start(self.scope_combo, False, False, 0)
        self.status = Gtk.Label(xalign=0.0)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.set_width_chars(1)
        header.pack_start(self.status, True, True, 0)
        box.pack_start(header, False, False, 0)

        self.view = Gtk.TreeView()
        self.view.set_tooltip_text(
            _("Click name to change active\nDouble-click name to edit")
        )
        self.view.connect("button-press-event", self._button_press)
        renderer = Gtk.CellRendererText()
        renderer.set_property("ellipsize", Pango.EllipsizeMode.END)
        column = Gtk.TreeViewColumn(_("Person"), renderer, text=0)
        column.set_expand(True)
        column.set_resizable(True)
        column.set_sort_column_id(COL_NAME)
        self.view.append_column(column)
        renderer = Gtk.CellRendererText()
        renderer.set_property("xalign", 1.0)
        column = Gtk.TreeViewColumn(_("Descendants"), renderer)
        column.set_cell_data_func(renderer, self._count_cell)
        column.set_sort_column_id(COL_COUNT)
        self.view.append_column(column)
        renderer = Gtk.CellRendererText()
        renderer.set_property("xalign", 1.0)
        column = Gtk.TreeViewColumn(_("Birth"), renderer, markup=COL_BIRTH)
        column.set_sort_column_id(COL_BIRTH_SORT)
        self.view.append_column(column)
        self.model = Gtk.ListStore(str, int, str, int, str)
        self.view.set_model(self.model)
        self._restore_highlight()

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.add(self.view)
        box.pack_start(scrolled, True, True, 0)
        return box

    @staticmethod
    def _count_cell(_column, cell, model, iter_, _data):
        count = model.get_value(iter_, COL_COUNT)
        cell.set_property("text", "…" if count == PENDING else str(count))

    def cb_scope_changed(self, combo):
        scope = combo.get_active_id() or SCOPE_SCREEN
        CONFIG.set("behavior.scope", scope)
        CONFIG.save()
        self._shown_generation = None
        self.update()

    def _button_press(self, view, event):
        """
        Single click: highlight the row and make that person active.
        Double-click: open the person editor, without changing the active
        person. The single-click action waits for the double-click time,
        so a double-click can cancel it.
        """
        if event.button != 1:
            return False
        hit = view.get_path_at_pos(int(event.x), int(event.y))
        if hit is None:
            return False
        handle = self.model[hit[0]][COL_HANDLE]
        self._cancel_click()
        if event.type == Gdk.EventType._2BUTTON_PRESS:
            try:
                person = get_person(self.dbstate.db, handle)
                if person is not None:
                    EditPerson(self.dbstate, self.uistate, [], person)
            except WindowActiveError:
                pass
            return True
        if event.type == Gdk.EventType.BUTTON_PRESS:
            settings = Gtk.Settings.get_default()
            wait = settings.get_property("gtk-double-click-time") if settings else 400
            self._click_timer = GLib.timeout_add(wait, self._single_click, handle)
        return False  # let the tree view highlight the row

    def _cancel_click(self):
        if self._click_timer:
            GLib.source_remove(self._click_timer)
            self._click_timer = 0

    def _single_click(self, handle):
        self._click_timer = 0
        if handle != self.get_active("Person"):
            self.uistate.set_active(handle, "Person")
        return False

    def _restore_highlight(self):
        """After the list is filled again, highlight the active person."""
        active = self.get_active("Person")
        selection = self.view.get_selection()
        selection.unselect_all()
        if not active:
            return
        for row in self.model:
            if row[COL_HANDLE] == active:
                selection.select_path(row.path)
                self.view.scroll_to_cell(row.path, None, False, 0, 0)
                break

    # ---- signals -------------------------------------------------------
    def db_changed(self):
        db = self.dbstate.db
        CACHE.use_db(db)
        if not any(hooked is db for hooked in _DB_HOOKED):
            # One set of connections feeds the shared cache; each gramplet
            # copy still refreshes itself through its own connections.
            _DB_HOOKED.append(db)
            db.connect("family-add", CACHE.family_changed)
            db.connect("family-update", CACHE.family_changed)
            db.connect("person-update", CACHE.person_changed)
            for signal in ("family-delete", "person-delete", "person-rebuild",
                           "family-rebuild"):
                db.connect(signal, lambda *_args: CACHE.clear())
        for signal in ("person-update", "family-add", "family-delete",
                       "family-update"):
            self.connect(db, signal, self.update)
        for signal in ("person-add", "person-delete", "person-rebuild",
                       "family-rebuild"):
            self.connect(db, signal, self.cb_people_changed)
        # In the Families views the family scopes follow the active family.
        self.connect_signal("Family", self.cb_family_active_changed)

    def cb_family_active_changed(self, _handle):
        if self.scope() != SCOPE_ALL and self.host_is_family_view():
            self.update()

    def host_is_family_view(self):
        view = self.host_view()
        return getattr(view, "navigation_type", lambda: None)() == "Family"

    def cb_people_changed(self, *_args):
        """People added or removed: the Everyone list is built again."""
        self._shown_generation = None
        self.update()

    def active_changed(self, handle):
        if self.scope() != SCOPE_ALL:
            self.update()
        else:
            self._restore_highlight()  # the list stays; move the highlight

    def scope(self):
        return self.scope_combo.get_active_id() or SCOPE_SCREEN

    # ---- which people --------------------------------------------------
    def host_view(self):
        """The main view this gramplet's sidebar or bottombar belongs to."""
        view = getattr(getattr(self.gui, "pane", None), "pageview", None)
        if view is None:
            view = getattr(self.uistate.viewmanager, "active_page", None)
        return view

    def screen_handles(self):
        """
        Handles of the people on screen in the host view's list, in list
        order, or None when the host view has no person list.
        """
        view = self.host_view()
        tree = getattr(view, "list", None)
        if not isinstance(tree, Gtk.TreeView):
            return None
        nav_type = getattr(view, "navigation_type", lambda: None)()
        if nav_type not in ("Person", "Family"):
            return None
        model = tree.get_model()
        if model is None or not hasattr(model, "get_handle_from_iter"):
            self._hook_list(tree)
            return []  # the list is loading or its load was stopped
        self._hook_list(tree)
        visible = tree.get_visible_range()
        if not visible:
            return []
        start, end = visible
        handles = []
        seen = set()
        limit = CONFIG.get("behavior.max_screen_rows")
        iter_ = model.get_iter(start)
        while iter_ is not None and len(handles) < limit:
            handle = model.get_handle_from_iter(iter_)
            if handle:
                # A Families list shows families: list their members.
                people = (self.family_members(handle) if nav_type == "Family"
                          else [handle])
                for person in people:
                    if person not in seen:
                        seen.add(person)
                        handles.append(person)
            path = model.get_path(iter_)
            if path.compare(end) >= 0:
                break
            iter_ = self._next_shown(tree, model, iter_)
        return handles

    @staticmethod
    def _next_shown(tree, model, iter_):
        """The next row shown in a tree view: into open groups, then on."""
        path = model.get_path(iter_)
        if model.iter_has_child(iter_) and tree.row_expanded(path):
            return model.iter_children(iter_)
        while iter_ is not None:
            following = model.iter_next(iter_)
            if following is not None:
                return following
            iter_ = model.iter_parent(iter_)
        return None

    def family_handles(self):
        """
        The active person, parents, siblings, spouses and children. In the
        Families views: the father, mother and children of the active
        family.
        """
        if self.host_is_family_view():
            family = self.get_active("Family")
            if family:
                return self.family_members(family)
        active = self.get_active("Person")
        return self.immediate_family(active) if active else []

    def family_members(self, family_handle):
        """The father, mother and children of a family."""
        family = get_family(self.dbstate.db, family_handle)
        if family is None:
            return []
        handles = [family.get_father_handle(), family.get_mother_handle()]
        handles += [ref.ref for ref in family.get_child_ref_list()]
        return [handle for handle in handles if handle]

    def families_handles(self):
        """The active family, plus the immediate family of each member."""
        seen, ordered = set(), []
        for member in self.family_handles():
            for handle in self.immediate_family(member):
                if handle not in seen:
                    seen.add(handle)
                    ordered.append(handle)
        return ordered

    def immediate_family(self, handle):
        """A person, with parents, siblings, spouses and children."""
        db = self.dbstate.db
        person = get_person(db, handle)
        if person is None:
            return []
        handles = [person.handle]
        for fam_handle in person.get_parent_family_handle_list():
            family = get_family(db, fam_handle)
            if family is None:
                continue
            handles += [family.get_father_handle(), family.get_mother_handle()]
            handles += [ref.ref for ref in family.get_child_ref_list()]
        for fam_handle in person.get_family_handle_list():
            family = get_family(db, fam_handle)
            if family is None:
                continue
            handles += [family.get_father_handle(), family.get_mother_handle()]
            handles += [ref.ref for ref in family.get_child_ref_list()]
        seen, ordered = set(), []
        for handle in handles:
            if handle and handle not in seen:
                seen.add(handle)
                ordered.append(handle)
        return ordered

    def _hook_list(self, tree):
        """Refresh after the main view's list scrolls or gets a new model."""
        if tree is self._hooked_list:
            return
        for obj, hook_id in self._hook_ids:
            try:
                obj.disconnect(hook_id)
            except TypeError:
                pass
        self._hook_ids = []
        self._hooked_list = tree
        adjustment = tree.get_vadjustment()
        if adjustment is not None:
            self._hook_ids.append(
                (adjustment, adjustment.connect("value-changed", self.cb_scrolled))
            )
        self._hook_ids.append((tree, tree.connect("notify::model", self.cb_scrolled)))
        for signal in ("row-expanded", "row-collapsed"):
            self._hook_ids.append((tree, tree.connect(signal, self.cb_scrolled)))

    def cb_scrolled(self, *_args):
        if self.scope() != SCOPE_SCREEN:
            return
        if self._scroll_timer:
            GLib.source_remove(self._scroll_timer)
        self._scroll_timer = GLib.timeout_add(SCROLL_DELAY_MS, self._scroll_settled)

    def _scroll_settled(self):
        self._scroll_timer = 0
        self.update()
        return False

    # ---- waiting for view loads ----------------------------------------
    def gramps_busy(self):
        vm = getattr(self.uistate, "viewmanager", None)
        return bool(getattr(vm, "view_changing", False))

    def _pause_while_busy(self):
        """
        Stop being called in idle time until the view load is over. An
        idle callback that keeps asking to run would keep GTK events
        pending, and Gramps' progress bar runs until none are pending.
        """
        self._pause = True
        # The base class leaves _idle_id set when it pauses; the source
        # is removed when this call returns False, so forget its id.
        self._idle_id = 0
        self._paused_generator = self._generator
        if not self._busy_timer:
            self._busy_timer = GLib.timeout_add(BUSY_RECHECK_MS, self._busy_check)

    def _busy_check(self):
        if self.gramps_busy():
            return True
        self._busy_timer = 0
        # Resume only the run that paused, and only if nothing restarted it.
        if self._generator is self._paused_generator and self._idle_id == 0:
            self.resume()
        self._paused_generator = None
        return False

    # ---- the work --------------------------------------------------------
    def main(self):
        db = self.dbstate.db
        if not db.is_open():
            self.model.clear()
            return
        CACHE.use_db(db)
        while self.gramps_busy():
            self._pause_while_busy()
            yield True

        scope = self.scope()
        birth_sorted = scope in BIRTH_SORTED_SCOPES
        if scope == SCOPE_SCREEN:
            handles = self.screen_handles()
            if handles is None:  # no person or family list in this view
                handles = self.family_handles()
                birth_sorted = True
                self.status.set_text(_("No person list here: active family"))
            else:
                self.status.set_text("")
        elif scope == SCOPE_FAMILY:
            handles = self.family_handles()
            self.status.set_text("")
        elif scope == SCOPE_FAMILIES:
            handles = self.families_handles()
            self.status.set_text("")
        else:
            handles = None
            self.status.set_text("")

        if handles is not None:
            self._fill(handles, birth_sorted)
        else:
            yield from self._fill_everyone()
        self.set_has_data(len(self.model) > 0)
        yield from self._count_pending()

    def _row(self, simple, person):
        """The model row for a person."""
        sort_value, birth = NO_BIRTH, ""
        event = get_birth_or_fallback(self.dbstate.db, person)
        if event:
            date = event.get_date_object()
            if date.get_year():
                sort_value = date.get_sort_value()
                birth = str(date.get_year())
                if event.get_type() != EventType.BIRTH:  # a fallback, as in Gramps
                    birth = "<i>%s</i>" % birth
        return (
            simple.describe(person),
            CACHE.counts.get(person.handle, PENDING),
            person.handle,
            sort_value,
            birth,
        )

    def _fill(self, handles, birth_sorted=False):
        """
        Show these people, with any counts already known. The family
        scopes are sorted by birth year; the on-screen scope keeps the
        order of the main view.
        """
        simple = SimpleAccess(self.dbstate.db)
        db = self.dbstate.db
        self.view.set_model(None)
        self.model.set_sort_column_id(
            Gtk.TREE_SORTABLE_UNSORTED_SORT_COLUMN_ID, Gtk.SortType.ASCENDING
        )
        self.model.clear()
        for handle in handles:
            person = get_person(db, handle)
            if person is None:
                continue
            self.model.append(self._row(simple, person))
        if birth_sorted:
            self.model.set_sort_column_id(COL_BIRTH_SORT, Gtk.SortType.ASCENDING)
        self.view.set_model(self.model)
        self._restore_highlight()

    def _fill_everyone(self):
        """
        Show everyone, a slice at a time. The list is kept between
        updates in this scope; only the counts are refreshed.
        """
        if self._shown_generation is not None and len(self.model):
            for row in self.model:
                row[COL_COUNT] = CACHE.counts.get(row[COL_HANDLE], PENDING)
            return
        db = self.dbstate.db
        simple = SimpleAccess(db)
        self.view.set_model(None)
        # Unsorted while filling: a sorted store is very slow to fill.
        self.model.set_sort_column_id(
            Gtk.TREE_SORTABLE_UNSORTED_SORT_COLUMN_ID, Gtk.SortType.ASCENDING
        )
        self.model.clear()
        deadline = perf_counter() + SLICE_SECONDS
        for person in db.iter_people():
            self.model.append(self._row(simple, person))
            if perf_counter() > deadline:
                self.status.set_text(_("Listing people…"))
                yield True
                deadline = perf_counter() + SLICE_SECONDS
        self.view.set_model(self.model)
        self._restore_highlight()
        self._shown_generation = CACHE.generation

    def _count_pending(self):
        """Count the rows that still show …, a slice at a time."""
        # Iters, not paths: a row moves when the list is sorted by count.
        pending = [row.iter for row in self.model if row[COL_COUNT] == PENDING]
        total = len(pending)
        deadline = perf_counter() + SLICE_SECONDS
        for done, iter_ in enumerate(pending, 1):
            handle = self.model.get_value(iter_, COL_HANDLE)
            for _step in CACHE.count_steps(handle):
                if self.gramps_busy():
                    self._pause_while_busy()
                yield True
                deadline = perf_counter() + SLICE_SECONDS
            if perf_counter() > deadline:  # many quick counts in a row
                if self.gramps_busy():
                    self._pause_while_busy()
                yield True
                deadline = perf_counter() + SLICE_SECONDS
            count = CACHE.counts.get(handle)
            if count is None:
                return  # an edit came in; its update starts again
            self.model.set_value(iter_, COL_COUNT, count)
            if total > 20:
                self.status.set_text(_("Counted %(done)d of %(total)d") % {
                    "done": done, "total": total})
        if total > 20:
            self.status.set_text("")
