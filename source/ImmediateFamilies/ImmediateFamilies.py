#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2026      Claude AI (wish coding by Brian McCullough)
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
Immediate Families gramplets.

A sortable list of the families around the active person (People category)
or around the active family (Families category), counted in degrees the same
way as the "Families in the immediate families of <anchor>" rule of the
Immediate Family Rules addon: two families are one step apart when one
person belongs to both, as a parent or as a child.

Only the families near the anchor are read, so the cost does not grow with
the size of the tree.  Records are read once per refresh (memoized).
"""

import logging

from gi.repository import GLib, Gtk, Pango

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.datehandler import get_date
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.errors import WindowActiveError
from gramps.gen.plug import Gramplet
from gramps.gen.utils.db import get_marriage_or_fallback

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".ImmediateFamilies")

# Connections in the order of the Immediate Family Rules "Families" rule:
# (key, degree, label).  A family is listed once, at its closest degree;
# all connections found at that degree are shown together.
CONNECTIONS = [
    ("as_child", 1, _("As child")),
    ("as_parent", 1, _("As parent")),
    ("of_parents", 2, _("Parents")),
    ("of_siblings", 2, _("Siblings")),
    ("of_spouses", 2, _("Spouses")),
    ("of_parents_in_law", 2, _("Parents-in-law")),
    ("of_children", 2, _("Children")),
    ("of_siblings_in_law", 3, _("Siblings-in-law")),
    ("of_children_in_law", 3, _("Children-in-law")),
]

# Store columns
(
    COL_DEGREE,
    COL_CONNECTION,
    COL_ID,
    COL_FATHER,
    COL_MOTHER,
    COL_TYPE,
    COL_MARRIAGE,
    COL_CHILDREN,
    COL_HANDLE,
    COL_FATHER_KEY,
    COL_MOTHER_KEY,
    COL_MARRIAGE_KEY,
    COL_WEIGHT,
) = range(13)
COLUMN_TYPES = (int, str, str, str, str, str, str, int, str, str, str, int, int)


# -------------------------------------------------------------------------
#
# Reading the families near an anchor
#
# -------------------------------------------------------------------------
class Reader:
    """Memoized person and family lookups for one refresh."""

    def __init__(self, db):
        self.db = db
        self._people = {}
        self._families = {}

    def person(self, handle):
        if handle not in self._people:
            self._people[handle] = (
                self.db.get_person_from_handle(handle)
                if handle and self.db.has_person_handle(handle)
                else None
            )
        return self._people[handle]

    def family(self, handle):
        if handle not in self._families:
            self._families[handle] = (
                self.db.get_family_from_handle(handle)
                if handle and self.db.has_family_handle(handle)
                else None
            )
        return self._families[handle]

    def families(self, handles):
        return [f for f in (self.family(h) for h in handles) if f is not None]

    @staticmethod
    def partners(family):
        return [h for h in (family.get_father_handle(), family.get_mother_handle()) if h]

    @staticmethod
    def children(family):
        return [ref.ref for ref in family.get_child_ref_list()]

    def origin_handles(self, person_handle):
        person = self.person(person_handle)
        return set(person.get_parent_family_handle_list()) if person else set()

    def all_family_handles(self, person_handle):
        person = self.person(person_handle)
        if person is None:
            return set()
        return set(person.get_parent_family_handle_list()) | set(
            person.get_family_handle_list()
        )

    def spouses_of(self, person_handle):
        person = self.person(person_handle)
        if person is None:
            return set()
        return {
            h
            for f in self.families(person.get_family_handle_list())
            for h in self.partners(f)
            if h != person_handle
        }

    def family_steps(self, anchor_handle):
        """
        Map each connection key to a set of family handles, for one anchor
        person (same traversal as Immediate Family Rules _family_steps).
        """
        anchor = self.person(anchor_handle)
        if anchor is None:
            return {}
        me = anchor_handle
        origin = self.families(anchor.get_parent_family_handle_list())
        own = self.families(anchor.get_family_handle_list())
        parents = {h for f in origin for h in self.partners(f)}
        siblings = {h for f in origin for h in self.children(f) if h != me}
        spouses = {h for f in own for h in self.partners(f) if h != me}
        children = {h for f in own for h in self.children(f)}

        def families_of(people):
            result = set()
            for handle in people:
                result |= self.all_family_handles(handle)
            return result

        spouse_origins = {h for s in spouses for h in self.origin_handles(s)}
        spouse_own = {
            h for s in spouses for h in self.all_family_handles(s) - spouse_origins
        }
        spouse_siblings = {
            h
            for f in self.families(spouse_origins)
            for h in self.children(f)
            if h not in spouses and h != me
        }
        sibling_spouses = {s for sib in siblings for s in self.spouses_of(sib)}
        child_spouses = {s for kid in children for s in self.spouses_of(kid) if s != me}

        return {
            "as_child": {f.get_handle() for f in origin},
            "as_parent": {f.get_handle() for f in own},
            "of_parents": families_of(parents),
            "of_siblings": families_of(siblings),
            "of_spouses": spouse_own,
            "of_parents_in_law": spouse_origins,
            "of_children": families_of(children),
            "of_siblings_in_law": families_of(spouse_siblings | sibling_spouses),
            "of_children_in_law": families_of(child_spouses),
        }

    def immediate(self, anchors, exclude=()):
        """
        Return {family handle: (degree, [labels])} for the anchors, a list
        of (person handle, prefix) pairs.  With several anchor people (the
        partners of a family) a connection found through only one of them
        is shown as "Father: Parents"; one found through all of them is
        shown plainly.  Each family is kept at its closest degree.
        """
        found = {}
        for person_handle, prefix in anchors:
            steps = self.family_steps(person_handle)
            for key, degree, label in CONNECTIONS:
                for fh in steps.get(key, ()):
                    if fh in exclude or self.family(fh) is None:
                        continue
                    old = found.get(fh)
                    if old is None or degree < old[0]:
                        found[fh] = (degree, {label: [prefix]})
                    elif degree == old[0]:
                        prefixes = old[1].setdefault(label, [])
                        if prefix not in prefixes:
                            prefixes.append(prefix)
        result = {}
        for fh, (degree, labels) in found.items():
            texts = []
            for label, prefixes in labels.items():
                if len(prefixes) == len(anchors) or not prefixes[0]:
                    texts.append(label)
                else:
                    texts.extend(f"{prefix}: {label}" for prefix in prefixes)
            result[fh] = (degree, texts)
        return result

    def row(self, handle, degree, labels):
        """One store row for a family."""
        family = self.family(handle)
        names = []
        for person_handle in (family.get_father_handle(), family.get_mother_handle()):
            person = self.person(person_handle)
            if person is None:
                names.append(("", ""))
            else:
                name = name_displayer.display(person)
                names.append((name, glocale.sort_key(name)))
        event = get_marriage_or_fallback(self.db, family)
        if event is not None:
            date = event.get_date_object()
            marriage, marriage_key = get_date(event), date.get_sort_value()
        else:
            marriage, marriage_key = "", 0
        return [
            degree,
            ", ".join(labels),
            family.get_gramps_id(),
            names[0][0],
            names[1][0],
            str(family.get_relationship()),
            marriage,
            len(family.get_child_ref_list()),
            handle,
            names[0][1],
            names[1][1],
            marriage_key,
            Pango.Weight.BOLD if degree == 1 else Pango.Weight.NORMAL,
        ]


# -------------------------------------------------------------------------
#
# The sortable table
#
# -------------------------------------------------------------------------
class FamilyTable(Gtk.Box):
    """A heading and a sortable list of families; double-click edits."""

    def __init__(self, gramplet):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.gramplet = gramplet
        self.heading = Gtk.Label(xalign=0)
        self.heading.set_ellipsize(Pango.EllipsizeMode.END)
        self.pack_start(self.heading, False, False, 0)

        self.store = Gtk.ListStore(*COLUMN_TYPES)
        self.view = Gtk.TreeView(model=self.store)
        self.view.set_enable_search(False)
        self.view.connect("row-activated", self.cb_row_activated)
        self._focus_id = None
        self.selection = self.view.get_selection()
        self._selection_id = self.selection.connect("changed", self.cb_selection_changed)
        for title, col, sort_col in (
            (_("Degree"), COL_DEGREE, COL_DEGREE),
            (_("Connection"), COL_CONNECTION, COL_CONNECTION),
            (_("ID"), COL_ID, COL_ID),
            (_("Father"), COL_FATHER, COL_FATHER_KEY),
            (_("Mother"), COL_MOTHER, COL_MOTHER_KEY),
            (_("Relationship"), COL_TYPE, COL_TYPE),
            (_("Marriage"), COL_MARRIAGE, COL_MARRIAGE_KEY),
            (_("Children"), COL_CHILDREN, COL_CHILDREN),
        ):
            renderer = Gtk.CellRendererText()
            if col in (COL_DEGREE, COL_CHILDREN):
                renderer.set_property("xalign", 1.0)
            column = Gtk.TreeViewColumn(title, renderer, text=col, weight=COL_WEIGHT)
            column.set_sort_column_id(sort_col)
            column.set_resizable(True)
            self.view.append_column(column)
        self.store.set_sort_column_id(COL_DEGREE, Gtk.SortType.ASCENDING)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_vexpand(True)
        scrolled.add(self.view)
        self.pack_start(scrolled, True, True, 0)

    def fill(self, heading, rows):
        """Replace the rows; keep the sort the user chose."""
        self.heading.set_markup(heading)
        # Refilling fires "changed" by itself; that must not change the
        # active family (see FuzzyDev.md, Repopulating a Gtk.ListStore).
        self.selection.handler_block(self._selection_id)
        try:
            self._fill(rows)
        finally:
            self.selection.handler_unblock(self._selection_id)

    def _fill(self, rows):
        sort = self.store.get_sort_column_id()
        # Unsorted while filling: one sort at the end, not one per row.
        self.store.set_sort_column_id(
            Gtk.TREE_SORTABLE_UNSORTED_SORT_COLUMN_ID, Gtk.SortType.ASCENDING
        )
        self.view.set_model(None)
        self.store.clear()
        for row in rows:
            self.store.append(row)
        if sort[0] is not None and sort[0] >= 0:
            self.store.set_sort_column_id(*sort)
        else:
            self.store.set_sort_column_id(COL_DEGREE, Gtk.SortType.ASCENDING)
        self.view.set_model(self.store)

    def cb_selection_changed(self, selection):
        """
        Make the selected family active once the double-click time has
        passed: the change refills the lists, which would take the row from
        under a double-click.  Arrow keys only focus the row they stop on.
        """
        self._cancel_focus()
        model, tree_iter = selection.get_selected()
        if tree_iter is not None:
            handle = model[tree_iter][COL_HANDLE]
            delay = Gtk.Settings.get_default().get_property("gtk-double-click-time")
            self._focus_id = GLib.timeout_add(delay, self._focus, handle)

    def _focus(self, handle):
        self._focus_id = None
        self.gramplet.focus_family(handle)
        return False

    def _cancel_focus(self):
        if self._focus_id is not None:
            GLib.source_remove(self._focus_id)
            self._focus_id = None

    def cb_row_activated(self, view, path, _column):
        self._cancel_focus()
        handle = view.get_model()[path][COL_HANDLE]
        self.gramplet.edit_family(handle)


def bold(text):
    return "<b>%s</b>" % GLib.markup_escape_text(text)


# -------------------------------------------------------------------------
#
# The gramplets
#
# -------------------------------------------------------------------------
class ImmediateFamiliesBase(Gramplet):
    """Shared set-up: replace the text view with our own widgets."""

    def init(self):
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.build_tables()
        container = self.gui.get_container_widget()
        container.remove(self.gui.textview)
        container.add_with_viewport(self.box)
        self.box.show_all()

    def build_tables(self):
        raise NotImplementedError

    def db_changed(self):
        db = self.dbstate.db
        for signal in (
            "person-update",
            "person-delete",
            "person-rebuild",
            "family-add",
            "family-update",
            "family-delete",
            "family-rebuild",
            "event-update",
        ):
            self.connect(db, signal, self.cb_records_changed)
        # Gramplet._db_changed disconnects every signal of the gramplet
        # before calling db_changed, so the active-object signals must be
        # connected again here (as the core Children gramplet does).
        self.connect_active_signals()

    def connect_active_signals(self):
        """
        The base class already follows the active person for gramplets
        with "Person" in navtypes (the People gramplet).
        """

    def cb_records_changed(self, *_args):
        self.update()

    def active_changed(self, _handle):
        self.update()

    def focus_family(self, handle):
        """Make the selected family the active family."""
        if handle and handle != self.uistate.get_active("Family"):
            if self.dbstate.db.has_family_handle(handle):
                self.uistate.set_active(handle, "Family")
        return False

    def edit_family(self, handle):
        from gramps.gui.editors import EditFamily

        family = self.dbstate.db.get_family_from_handle(handle)
        if family is None:
            return
        try:
            EditFamily(self.dbstate, self.uistate, [], family)
        except WindowActiveError:
            pass

    def person_rows(self, reader, person):
        """Heading and rows for the families of one person."""
        if person is None:
            return _("No active person"), []
        found = reader.immediate([(person.get_handle(), "")])
        rows = [reader.row(fh, degree, labels) for fh, (degree, labels) in found.items()]
        heading = bold(
            _("Families of %(name)s [%(id)s]")
            % {"name": name_displayer.display(person), "id": person.get_gramps_id()}
        )
        return heading, rows


class ImmediateFamiliesPerson(ImmediateFamiliesBase):
    """Families around the active person (People category)."""

    def build_tables(self):
        self.person_table = FamilyTable(self)
        self.box.pack_start(self.person_table, True, True, 0)

    def main(self):
        db = self.dbstate.db
        if not db.is_open():
            self.person_table.fill("", [])
            return
        reader = Reader(db)
        person = reader.person(self.get_active("Person"))
        self.person_table.fill(*self.person_rows(reader, person))


class ImmediateFamiliesFamily(ImmediateFamiliesBase):
    """Families around the active family, and of the active person."""

    def build_tables(self):
        self.family_table = FamilyTable(self)
        self.person_table = FamilyTable(self)
        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        paned.pack1(self.family_table, True, True)
        paned.pack2(self.person_table, True, True)
        self.box.pack_start(paned, True, True, 0)

    def connect_active_signals(self):
        # Gramplet._db_changed follows the active person only for gramplets
        # registered with "Person" in navtypes; this one is "Family".
        self.connect_signal("Family", self.active_changed)
        self.connect_signal("Person", self.active_changed)

    def main(self):
        db = self.dbstate.db
        if not db.is_open():
            self.family_table.fill("", [])
            self.person_table.fill("", [])
            return
        reader = Reader(db)
        family_handle = self.get_active("Family")
        family = reader.family(family_handle)
        if family is None:
            self.family_table.fill(_("No active family"), [])
        else:
            anchors = []
            for person_handle, role in (
                (family.get_father_handle(), _("Father")),
                (family.get_mother_handle(), _("Mother")),
            ):
                if reader.person(person_handle) is not None:
                    anchors.append((person_handle, role))
            found = reader.immediate(anchors, exclude={family_handle})
            rows = [
                reader.row(fh, degree, labels) for fh, (degree, labels) in found.items()
            ]
            father, mother = (
                reader.person(family.get_father_handle()),
                reader.person(family.get_mother_handle()),
            )
            names = " & ".join(
                name_displayer.display(p) for p in (father, mother) if p is not None
            )
            heading = bold(
                _("Immediate families of %(names)s [%(id)s]")
                % {"names": names, "id": family.get_gramps_id()}
            )
            self.family_table.fill(heading, rows)
        person = reader.person(self.get_active("Person"))
        self.person_table.fill(*self.person_rows(reader, person))
