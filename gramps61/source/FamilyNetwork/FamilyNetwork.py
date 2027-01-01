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
Family Network: a node and edge graph of the families and people around
the Active Family, up to three steps away. A family is one step from
another when they share a person (a partner, or a child who is a partner
in the other). Clicking a person makes them the Active Person; clicking a
family makes it the Active Family, and the graph centers on it.

Each person is a dot in the color of their sex, each family a small gray
square; lines join partners and children to their family. Names show only
for the Active Family and Person and the dot under the pointer, so many
generations fit. The layout is force directed (springs on the lines,
the dots pushing apart), as in network tools such as Gephi.

The look comes from the network graph Renee Schmidt (RenTheRoot) shared on
the Gramps forum: https://gramps.discourse.group/t/5410/23 (no code of hers
is used).

Draft. Drawn with Cairo; no Graphviz needed. Uses numpy when present.
"""

import logging
import math
import os
import shutil
import time
from collections import deque

import gi

gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from gramps.gen.config import config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.errors import HandleError
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.lib import (
    ChildRef, EventRoleType, EventType, Family, FamilyRelType, Person)
from gramps.gen.plug import Gramplet
from gramps.gen.plug.menu import ColorOption, NumberOption
from gramps.gen.utils.db import get_birth_or_fallback, get_death_or_fallback

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

# Timing lines, shown when Gramps starts with: gramps -d .FamilyNetwork
LOG = logging.getLogger(".FamilyNetwork")

# Settings: FamilyNetwork.ini next to this module, with a ";; [meta]" block
# at the top naming the plugin and the settings version, as in the other
# addons of this workshop. Any other file is set aside as .bak, not read.
MY_PLUGIN_ID = "FamilyNetwork"
META_START = "[meta]"
CONFIG_SCHEMA_VERSION = 2  # 2: the colors of the family types, and new defaults
CONFIG = config.register_manager(MY_PLUGIN_ID, __file__, use_plugins_path=False)
CONFIG.register("graph.degrees", 2)
CONFIG.register("graph.limit", 500)  # most people and families drawn
CONFIG.register("details.lines", 10.5)  # height of the details, in lines of text
# Colors as #RRGGBB, or PREFERENCES to follow Preferences > Colors. An empty
# family type has the color of Families.
PREFERENCES = "preferences"
CONFIG.register("colors.male", "#62A0EA")
CONFIG.register("colors.female", "#FFA4A7")
CONFIG.register("colors.other", "#F6D32D")
CONFIG.register("colors.unknown", "#C8C8C8")
CONFIG.register("colors.family", "#BDF8B6")
# The family types: (ini key, name in Gramps, default color)
FAMILY_TYPES = {
    FamilyRelType.MARRIED: ("family-married", "Married", "#66FD5D"),
    FamilyRelType.UNMARRIED: ("family-unmarried", "Unmarried", "#D9EBD8"),
    FamilyRelType.CIVIL_UNION: ("family-civil-union", "Civil Union", "#4ECE47"),
    FamilyRelType.UNKNOWN: ("family-unknown", "Unknown", "#EBFFEA"),
    FamilyRelType.CUSTOM: ("family-custom", "Custom", "#1DAA15"),
    # Not a type: a family of any type with a Divorce event
    "divorced": ("family-divorced", "Divorced", "#FFDEDE"),
}
for _key, _name, _color in FAMILY_TYPES.values():
    CONFIG.register("colors.%s" % _key, _color)


def read_meta_block(path):
    """The ";; [meta]" comment block at the top of a settings file."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return {}
    meta, inside = {}, False
    for line in lines:
        if not line.startswith(";;"):
            if inside:
                break
            continue
        text = line[2:].strip()
        if text == META_START:
            inside = True
        elif inside and "=" in text:
            key, value = text.split("=", 1)
            meta[key.strip()] = value.strip().strip("'\"")
    return meta if inside else {}


def load_config():
    """Load the .ini when it is this plugin's and of this settings version;
    else keep the defaults and set the file aside as .bak. The next save
    writes a new one."""
    path = CONFIG.filename
    if not os.path.exists(path):
        return
    meta = read_meta_block(path)
    if (meta.get("plugin_id"), meta.get("schema_version")) == (
            MY_PLUGIN_ID, str(CONFIG_SCHEMA_VERSION)):
        CONFIG.load()
        return
    LOG.warning("%s is not compatible: defaults used, old file kept as .bak", path)
    try:
        shutil.copy2(path, path + ".bak")
    except OSError as err:
        LOG.warning("no .bak made: %s", err)


def save_config():
    CONFIG.save(comments=[META_START, "plugin_id=%r" % MY_PLUGIN_ID,
                          "schema_version='%d'" % CONFIG_SCHEMA_VERSION])


load_config()

# Drawing a large graph takes seconds, so it is done in slices, and Gramps
# handles clicks and redraws in between (see main)
SLICE = 0.04  # seconds of work at a time
SHOW_BAR = 0.5  # seconds before the progress bar takes the place of the counts

# The least and the most the limit can be set to in View > Configure. Four
# times the time for twice the dots: about 5 seconds for 1000, 20 for 2000.
LIMIT_RANGE = (100, 2000)
EDGE = 30.0  # the length a line settles at, before zoom
DOT = 4.0  # radius of a person dot, in pixels whatever the zoom
FAMILY = 6.0  # half the side of a family square: 1.5 times a person dot
# Lines from the Active Family to its related families, through the person
# they share: (color, dash pattern, a name for the style). Okabe-Ito
# colors, which stay apart for most kinds of color blindness.
LINE_STYLES = {
    "parents": ((0.90, 0.62, 0.0), [], _("parents' families")),
    "children": ((0.0, 0.45, 0.70), [7, 4], _("children's families")),
    "spouses": ((0.84, 0.37, 0.0), [2, 3], _("other spouses' families")),
}
NAME_CHARS = 40  # longer names are cut, with an ellipsis
# The Active Family as a clock face: partner 1 (the father) and their
# parents' family at 11 o'clock, partner 2 (the mother) and theirs at
# 1 o'clock, each partner halfway along. The children's families take the
# rest of the face, from 1 o'clock around to 11, never the arc between.
AXIS = 4 * EDGE  # from the Active Family to a parents' family
PARENT_HOURS = (11, 1)
CHILD_SPOUSE_ARC = 1  # hours from a child to their spouse (11:30 to 12:30)
PERSON_GAP = 10  # least degrees between the lines from a family to its people
SPOUSE_TURN = 35  # degrees a partner's other family turns off the couple's line


class _GuardedGLib:
    """GLib for gramps.gui.editors.displaytabs.embeddedlist, with one
    change: a tree view scroll it puts off with idle_add is skipped when
    the tree view is no longer realized by then.

    Gramps core bug (6.0): EmbeddedList.rebuild() checks that its tree is
    realized, then scrolls it later with GLib.idle_add(tree.scroll_to_point).
    When the editor closes in between, as when a new family is saved and
    the views refresh for it, GTK reports "gtk_tree_view_scroll_to_point:
    assertion 'gtk_widget_get_realized (GTK_WIDGET (tree_view))' failed",
    which stops Gramps under G_DEBUG=fatal-criticals. The fix belongs in
    embeddedlist.py: check get_realized() when the scroll runs."""

    def __init__(self, glib):
        self._glib = glib

    def __getattr__(self, name):
        return getattr(self._glib, name)

    def idle_add(self, function, *args, **kwargs):
        view = getattr(function, "__self__", None)
        if isinstance(view, Gtk.TreeView):
            def guarded(*call_args):
                if view.get_realized():
                    function(*call_args)
                return False
            return self._glib.idle_add(guarded, *args, **kwargs)
        return self._glib.idle_add(function, *args, **kwargs)


def guard_embedded_list_scroll():
    """Install _GuardedGLib in embeddedlist, once."""
    try:
        from gramps.gui.editors.displaytabs import embeddedlist
    except ImportError:
        return
    if not isinstance(embeddedlist.GLib, _GuardedGLib):
        embeddedlist.GLib = _GuardedGLib(embeddedlist.GLib)


guard_embedded_list_scroll()


def find_object(getter, handle):
    """getter(handle), or None when handle is empty or not in the tree.
    Gramps 6 raises HandleError for both, as after loading another tree
    the Active Person and Family can be handles of the tree before."""
    if not handle:
        return None
    try:
        return getter(handle)
    except HandleError:
        return None


def clock_point(hour, distance):
    """(x, y) at an hour of the clock face, distance from the middle.
    Screen y grows downward."""
    angle = math.radians(hour * 30)
    return math.sin(angle) * distance, -math.cos(angle) * distance


def year_of(event):
    if event is None:
        return ""
    year = event.get_date_object().get_year()
    return str(year) if year else ""


class Node:
    """A person or a family in the graph."""

    def __init__(self, kind, handle):
        self.kind = kind  # "Person" or "Family"
        self.handle = handle
        self.row = None
        self.order = 0.0
        self.x = self.y = 0.0
        self.width = self.height = 0.0
        self.label = ""  # shown for the active nodes and the one pointed at
        self.tip = ""
        self.sex = Person.UNKNOWN
        self.color_key = "family"  # of a family: its type, in FAMILY_TYPES
        self.dead = False
        self.degree = 0


class FamilyNetwork(Gramplet):
    """A graph of the families and people near the Active Family."""

    def init(self):
        self.nodes = {}  # handle -> Node
        self.edges = []  # (person handle, family handle, kind)
        self.person_node = None  # the Active Person, for the mark in Details
        self.center = None  # the family the graph is built around
        self.cut_short = False
        self.left_out = (0, 0)  # people and families beyond the limit
        self.broken = None  # the broken link found, if any
        self.working = False  # a new graph is being made (see main)
        self.scale = 1.0
        self.tx = self.ty = 0.0
        self.press = None  # (x, y, tx, ty) of a button press
        self.dragged = False
        self.hover = None  # the node under the pointer
        self.ancestry = set()  # bold lines of the direct ancestors
        self.axis_edges = set()  # lines under the double lines to the parents' families
        self.need_fit = False  # fit once the area has its size
        # What a new size of the graph's space does: "fit" the graph,
        # "center" it at the same zoom (after undocking or docking), or None,
        # nothing (after the user zoomed or dragged)
        self.on_resize = "fit"
        self.drawn_in = None  # the window the graph was last drawn in
        # Dots moved by hand: [(handle, dx, dy)], each moving the dot and
        # what lies beyond it (its descendants and spouses). Kept while the
        # Steps change; cleared when the Active Family changes.
        self.moves = []
        self.moves_center = None
        self.grabbed = None  # (node, [nodes moved with it]) while dragging
        # Clicks wait while Gramps is still busy after a change (see busy)
        self.busy_id = 0
        # Locked: the graph stays on this family while the Active Family
        # changes (click the Active Family row of Details to toggle)
        self.locked = None
        self.drawn_limit = None  # the limit the graph was last built with
        # The Configure pages that exist: each {label: [option, value saved]}.
        # More than one, as Gramps makes new pages when Configure is chosen
        # while its dialog is open, and then drops them (see build_options).
        self.pages = []

        container = self.gui.get_container_widget()
        container.remove(self.gui.textview)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        bar = Gtk.Box(spacing=6)
        bar.set_border_width(2)
        bar.pack_start(Gtk.Label(label=_("Steps:")), False, False, 0)
        self.spin = Gtk.SpinButton.new_with_range(1, 3, 1)
        self.spin.set_value(max(1, min(3, CONFIG.get("graph.degrees"))))
        self.spin.set_tooltip_text(
            _("How many steps from the Active Family to show. A family is one "
              "step away when it shares a person: a partner, or a child who "
              "is a partner there."))
        self.spin.connect("value-changed", self.cb_degrees)
        bar.pack_start(self.spin, False, False, 0)
        fit = Gtk.Button(label=_("Fit"))
        fit.set_tooltip_text(_("Show the whole graph"))
        fit.connect("clicked", lambda _b: self.fit())
        bar.pack_start(fit, False, False, 0)
        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END)
        # While a large graph is made, a progress bar in place of the counts
        self.progress = Gtk.ProgressBar(valign=Gtk.Align.CENTER)
        style = Gtk.CssProvider()  # it may be as narrow as the sidebar
        style.load_from_data(b"progressbar trough, progressbar progress {min-width: 0;}"
                             b"progressbar {-GtkProgressBar-min-horizontal-bar-width: 1;}")
        self.progress.get_style_context().add_provider(
            style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.counts = Gtk.Stack()
        self.counts.add_named(self.status, "counts")
        self.counts.add_named(self.progress, "progress")
        bar.pack_start(self.counts, True, True, 0)
        box.pack_start(bar, False, False, 0)

        self.area = Gtk.DrawingArea()
        self.area.set_can_focus(True)
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK)
        self.area.connect("draw", self.cb_draw)
        self.area.connect("button-press-event", self.cb_press)
        self.area.connect("button-release-event", self.cb_release)
        self.area.connect("motion-notify-event", self.cb_motion)
        self.area.connect("scroll-event", self.cb_scroll)
        # Undocked or docked again: center the graph in its new window
        self.area.connect("hierarchy-changed", self.cb_new_window)
        self.area.connect("size-allocate", self.cb_area_size)
        self.area.set_size_request(-1, 150)
        # Below the graph, in a part that can be resized: the details of the
        # Active Family, the Active Person and the dot pointed at, in the
        # theme's own colors and font
        split = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        split.set_wide_handle(True)  # easier to grab
        # The pointer becomes the up-down resize arrow over the divider
        # (it did not change there, although GTK sets one for the divider)
        split.connect_after("realize", self.cb_split_realized)
        split.connect("enter-notify-event", self.cb_split_crossing, True)
        split.connect("leave-notify-event", self.cb_split_crossing, False)
        self.split = split
        self.split_height = 0  # the height the divider was last placed for
        self.save_id = 0
        split.connect("size-allocate", self.cb_split_size)
        split.connect("notify::position", self.cb_split_moved)
        split.pack1(self.area, True, False)
        grid = Gtk.Grid(column_spacing=8, row_spacing=4)
        grid.set_border_width(6)
        self.details = {}
        for row, (key, title) in enumerate((
                ("family", _("Active Family")), ("person", _("Active Person")),
                ("pointed", _("Indicated")))):
            # The heading at the right of its column, then the mark the
            # graph shows for it: the ringed square, the ringed dot, the
            # ring under the pointer
            heading_box = Gtk.Box(spacing=4)
            heading_box.set_halign(Gtk.Align.END)
            heading_box.set_valign(Gtk.Align.START)
            heading = Gtk.Label(xalign=1)
            heading.set_markup("<b>%s</b>" % title)
            mark = Gtk.DrawingArea()
            # Room for the ring around the larger Active Family square
            # (it was cut off, so only the square showed)
            mark.set_size_request(32, 32)
            mark.connect("draw", self.cb_draw_sample, "mark-" + key)
            if key == "pointed":
                self.pointed_mark = mark  # redrawn as the pointer moves
            elif key == "person":
                self.person_mark = mark  # redrawn in the color of their sex
            heading_box.pack_start(heading, False, False, 0)
            if key == "person":
                # Click: the Active Person's family becomes the Active Family
                heading_box.pack_start(mark, False, False, 0)
                follow = Gtk.EventBox()
                follow.set_visible_window(False)
                follow.add(heading_box)
                follow.set_halign(Gtk.Align.END)
                follow.set_valign(Gtk.Align.START)
                follow.set_tooltip_text(
                    _("Click to make the family of the Active Person the "
                      "Active Family"))
                follow.connect("button-press-event", self.cb_person_row)
                follow.connect("realize", self.cb_hand_pointer)
                grid.attach(follow, 0, row, 1, 1)
                value = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True)
                value.set_hexpand(True)
                grid.attach(value, 1, row, 1, 1)
                self.details[key] = value
                continue
            if key == "family":
                # A padlock in place of the ringed square while locked
                self.family_heading = heading
                self.family_mark = Gtk.Stack()
                self.family_mark.add_named(mark, "active")
                # The padlock as the graph draws it
                lock = Gtk.DrawingArea()
                lock.set_size_request(32, 32)
                lock.connect("draw", self.cb_draw_sample, "mark-locked")
                self.family_mark.add_named(lock, "locked")
                heading_box.pack_start(self.family_mark, False, False, 0)
                # The whole heading is a button that toggles the lock
                toggle = Gtk.EventBox()
                toggle.set_visible_window(False)
                toggle.add(heading_box)
                toggle.set_halign(Gtk.Align.END)
                toggle.set_valign(Gtk.Align.START)
                toggle.connect("button-press-event", self.cb_toggle_lock)
                toggle.connect("realize", self.cb_hand_pointer)
                self.lock_toggle = toggle
                self.show_lock()
                grid.attach(toggle, 0, row, 1, 1)
                value = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True)
                value.set_hexpand(True)
                grid.attach(value, 1, row, 1, 1)
                self.details[key] = value
                continue
            heading_box.pack_start(mark, False, False, 0)  # Indicated
            value = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True)
            value.set_hexpand(True)
            grid.attach(heading_box, 0, row, 1, 1)
            grid.attach(value, 1, row, 1, 1)
            self.details[key] = value
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(24)
        scroll.add(grid)
        legend = Gtk.ScrolledWindow()
        legend.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        legend.add(self.legend_grid())
        self.lower = Gtk.Notebook()
        self.lower.append_page(scroll, Gtk.Label(label=_("Details")))
        self.lower.append_page(legend, Gtk.Label(label=_("Legend")))
        split.pack2(self.lower, True, False)
        box.pack_start(split, True, True, 0)
        container.add(box)
        box.show_all()
        # Again now that the marks are shown: a Gtk.Stack ignores a hidden
        # child as the one to show, and then showed the first child shown
        # by show_all, which could be the padlock (it looked locked after
        # a restart, although it was not)
        self.show_lock()

    # -- the divider between the graph and the details --------------------
    def line_height(self):
        """Pixels of one line of text in the details."""
        height = self.details["family"].create_pango_layout("Xg").get_pixel_size()[1]
        return max(8, height)

    @staticmethod
    def resize_cursor(widget):
        display = widget.get_display()
        for name in ("ns-resize", "row-resize", "sb_v_double_arrow"):
            cursor = Gdk.Cursor.new_from_name(display, name)
            if cursor is not None:
                return cursor
        return None

    def cb_split_realized(self, split):
        handle = split.get_handle_window()
        if handle is not None:
            handle.set_cursor(self.resize_cursor(split))

    def cb_split_crossing(self, split, event, entering):
        """Over the divider, the up-down resize arrow, also set on the
        window under it, in case the theme or the window system ignores
        the one on the divider; put back on leaving."""
        if event.window != split.get_handle_window():
            return False
        window = split.get_window()
        if window is not None:
            window.set_cursor(self.resize_cursor(split) if entering else None)
        return False

    def tabs_height(self):
        """Pixels of the Details and Legend tabs above the text."""
        return self.line_height() + 14

    def cb_split_size(self, split, allocation):
        """Keep the details at their height in lines of text (10.5 at first)
        when the gramplet changes size; the graph takes the rest."""
        if allocation.height == self.split_height or allocation.height < 40:
            return
        self.split_height = allocation.height
        lines = min(40.0, max(1.0, float(CONFIG.get("details.lines"))))
        details = lines * self.line_height() + 12 + self.tabs_height()  # and the border
        self.placing = True  # not a drag: keep the setting as it is
        split.set_position(max(60, round(allocation.height - details)))
        self.placing = False

    def cb_split_moved(self, split, _param):
        """Dragging the divider sets a new height, saved a moment later."""
        if not self.split_height or getattr(self, "placing", False):
            return
        lines = (self.split_height - split.get_position() - 12
                 - self.tabs_height()) / self.line_height()
        lines = round(min(40.0, max(1.0, lines)), 1)
        if abs(lines - CONFIG.get("details.lines")) < 0.1:
            return
        CONFIG.set("details.lines", lines)
        if self.save_id:
            GLib.source_remove(self.save_id)
        self.save_id = GLib.timeout_add(1000, self.save_share)

    def save_share(self):
        self.save_id = 0
        save_config()
        return False

    # -- Gramps signals ---------------------------------------------------
    def db_changed(self):
        self.locked = None  # a family of the tree before
        if hasattr(self, "family_mark"):
            self.show_lock()
            for name, value in self.blank().items():  # so is the graph
                setattr(self, name, value)
        self.connect_signal("Family", self.cb_active_family)
        self.connect_signal("Person", self.cb_person_changed)
        # Rebuild only for a change that touches the graph: a full rebuild
        # (an import, a merge) always; an edit only of a person or family
        # in it, or a family with someone in it
        for signal in ("family-rebuild", "person-rebuild"):
            self.connect(self.dbstate.db, signal, self.update)
        for signal in ("family-add", "family-update", "family-delete"):
            self.connect(self.dbstate.db, signal, self.cb_families_changed)
        for signal in ("person-update", "person-delete"):
            self.connect(self.dbstate.db, signal, self.cb_people_changed)

    def update(self, *args):
        LOG.debug("update asked (active: %s)", self.active)
        Gramplet.update(self, *args)

    def cb_people_changed(self, handles):
        if self.working or self.center is None or any(h in self.nodes for h in handles):
            self.update()

    def cb_families_changed(self, handles):
        if self.working or self.center is None or any(h in self.nodes for h in handles):
            self.update()
            return
        db = self.dbstate.db
        for handle in handles:
            family = find_object(db.get_family_from_handle, handle)  # deleted: None
            if family is None:
                continue
            members = [family.get_father_handle(), family.get_mother_handle()]
            members += [ref.ref for ref in family.get_child_ref_list()]
            if any(h in self.nodes for h in members if h):
                self.update()
                return

    def cb_person_changed(self, *_args):
        if self.center is None:
            self.update()  # no family yet: try the person's
        else:
            self.area.queue_draw()  # the Active Person is marked
        self.show_details()

    def cb_degrees(self, spin):
        CONFIG.set("graph.degrees", int(spin.get_value()))
        save_config()
        self.update()

    def active_family(self):
        db = self.dbstate.db
        handle = self.get_active("Family")
        if find_object(db.get_family_from_handle, handle):
            return handle
        person = find_object(db.get_person_from_handle, self.get_active("Person"))
        if person is None:
            return None
        families = person.get_family_handle_list() or person.get_parent_family_handle_list()
        return families[0] if families else None

    # -- input waits for unfinished work ----------------------------------
    def busy(self):
        """Hold clicks, drags and the wheel until Gramps has finished the
        work a change set off: this gramplet's own rebuild, and what other
        views and editors queued (a closing editor's lists, the PDF Form
        filling the form). A right click while a new family was still
        being finished stopped Gramps (Gtk-CRITICAL in
        gtk_tree_view_scroll_to_point, from a closed editor's list). The
        hold ends at low priority, so only after that queued work has run,
        and after the last slice of main.
        The pointer shows that it is busy meanwhile."""
        if self.busy_id:
            GLib.source_remove(self.busy_id)
        self.busy_id = GLib.idle_add(self.cb_not_busy, priority=GLib.PRIORITY_LOW)
        window = self.area.get_window()
        if window is not None:
            window.set_cursor(Gdk.Cursor.new_from_name(self.area.get_display(), "progress"))

    def cb_not_busy(self):
        self.busy_id = 0
        window = self.area.get_window()
        if window is not None:
            window.set_cursor(None)
        return False

    # -- locked on a family -------------------------------------------------
    def cb_toggle_lock(self, _widget, event):
        """Click the Active Family heading: lock the graph on the family
        shown, or follow the Active Family again."""
        if event.button != 1 or self.busy_id:
            return True
        if self.locked:
            self.locked = None
            self.show_lock()
            family = self.person_family()
            if family and family != self.get_active("Family"):
                # The Active Person moved on while locked: their family
                # becomes the Active Family, and the graph is redrawn
                # around it (through the active-changed signal)
                self.uistate.set_active(family, "Family")
            else:
                self.update()  # back to the Active Family
        elif self.center:
            self.locked = self.center
            self.show_lock()
            self.area.queue_draw()
        return True

    def cb_person_row(self, _widget, event):
        """Click the Active Person heading: their family becomes the Active
        Family, by the same rules as when there is no Active Family (a
        family of their own first, else the family they are a child in)."""
        if event.button != 1 or self.busy_id or not self.dbstate.is_open():
            return True
        db = self.dbstate.db
        person = find_object(db.get_person_from_handle, self.get_active("Person"))
        if person is None:
            return True
        families = person.get_family_handle_list() or person.get_parent_family_handle_list()
        if families and families[0] != self.get_active("Family"):
            self.uistate.set_active(families[0], "Family")
        return True

    def person_family(self):
        """The family to follow on unlocking: the Active Family when the
        Active Person is in it (a partner or a child), else the Active
        Person's own family, or the family they are a child in."""
        db = self.dbstate.db
        person = find_object(db.get_person_from_handle, self.get_active("Person"))
        active = find_object(db.get_family_from_handle, self.get_active("Family"))
        if person is None:
            return active.get_handle() if active else None
        handle = person.get_handle()
        if active is not None and handle in (
                [active.get_father_handle(), active.get_mother_handle()]
                + [ref.ref for ref in active.get_child_ref_list()]):
            return active.get_handle()
        families = person.get_family_handle_list() or person.get_parent_family_handle_list()
        return families[0] if families else (active.get_handle() if active else None)

    def show_lock(self):
        locked = bool(self.locked)
        self.family_mark.set_visible_child_name("locked" if locked else "active")
        self.family_heading.set_markup("<b>%s</b>" % (
            _("Locked Family") if locked else _("Active Family")))
        self.lock_toggle.set_tooltip_text(
            _("Click to follow the Active Family again") if locked else
            _("Click to lock the graph on this family. Clicking a family "
              "still makes it the Active Family."))

    @staticmethod
    def cb_hand_pointer(widget):
        window = widget.get_window()
        if window is not None:
            window.set_cursor(Gdk.Cursor.new_from_name(widget.get_display(), "pointer"))

    def cb_active_family(self, *_args):
        """The Active Family changed: rebuild around it, or, while locked,
        only ring it where it is."""
        if self.locked:
            self.area.queue_draw()
            self.family_mark.queue_draw()  # the padlock's ring
            self.show_details()
        else:
            self.update()

    @staticmethod
    def blank():
        """What belongs to one graph, as it is before the graph is made."""
        return {"nodes": {}, "edges": [], "center": None, "cut_short": False,
                "left_out": (0, 0), "axis_edges": set(), "ancestry": set(),
                "hover": None, "press": None, "grabbed": None, "broken": None}

    def main(self):
        """Make the graph anew. Gramps runs the work in the background, and
        drops it when update is asked again before it is done, so only the
        last of several changes is drawn."""
        self.busy()
        self.working = True
        return self.work()

    def work(self):
        """The steps of build_graph, a slice at a time. The graph shown stays
        as it is, and in use, until the new one is ready: self has the new
        one only during a slice."""
        db = self.dbstate.db
        steps = self.build_graph()
        new = self.blank()
        started = time.perf_counter()
        worked = longest = 0.0
        while True:
            shown = {name: getattr(self, name) for name in new}
            for name, value in new.items():
                setattr(self, name, value)
            begun = time.perf_counter()
            done, share = False, 0.0
            try:
                while not done and time.perf_counter() - begun < SLICE:
                    share = next(steps, None)
                    done = share is None
            except HandleError as err:
                self.refuse(err)
                done = True
            except Exception:
                for name, value in shown.items():
                    setattr(self, name, value)
                self.end_work()
                raise
            took = time.perf_counter() - begun
            worked, longest = worked + took, max(longest, took)
            if done:
                LOG.debug("graph of %d nodes, %d lines: %.2fs of work in %.2fs, "
                          "longest slice %.2fs", len(self.nodes), len(self.edges),
                          worked, time.perf_counter() - started, longest)
                break
            new = {name: getattr(self, name) for name in new}
            for name, value in shown.items():
                setattr(self, name, value)
            self.progress.set_fraction(min(1.0, share))
            if time.perf_counter() - started > SHOW_BAR:
                self.counts.set_visible_child_name("progress")
            yield True
            if self.dbstate.db is not db or not self.dbstate.is_open():
                break  # the tree was closed meanwhile
        self.end_work()

    def end_work(self):
        self.working = False
        self.counts.set_visible_child_name("counts")

    def set_status(self, text, *more):
        """The line above the graph; more: lines for its tooltip, after the
        text itself, as a narrow sidebar cuts it off."""
        self.status.set_text(text)
        self.status.set_tooltip_text("\n".join((text,) + more) if more else None)

    def refuse(self, err):
        """A person, family or event refers to one that is not in the tree
        (a broken link, as left by a crash while an object was being
        saved). Draw nothing, and say that the tree needs repair."""
        LOG.warning("broken link in the tree: %s", err)
        self.nodes, self.edges = {}, []
        self.center = None
        self.hover = None
        self.broken = str(err)
        self.set_status(_("The family tree needs repair."))
        self.area.queue_draw()
        try:
            self.show_details()
        except HandleError:
            pass

    def build_graph(self):
        """Make the graph and show it. A generator: yields the share done so
        far (0 to 1) after each small step."""
        if not self.dbstate.is_open():
            self.set_status(_("No family tree is open."))
            self.area.queue_draw()
            self.show_details()
            return
        center = self.active_family()
        if self.locked:
            if find_object(self.dbstate.db.get_family_from_handle, self.locked):
                center = self.locked
            else:  # deleted
                self.locked = None
                self.show_lock()
        if center is None:
            # No family to center on. An Active Person with no family is
            # still shown, alone, so a family can be added for them with
            # the right-click menu.
            db = self.dbstate.db
            person = find_object(db.get_person_from_handle, self.get_active("Person"))
            if person is not None:
                node = self.nodes[person.get_handle()] = Node("Person", person.get_handle())
                self.describe_person(node, person)
                self.set_status(_("The Active Person has no family."))
            else:
                self.set_status(_("No Active Family."))
            self.show_details()
            self.fit()
            return
        self.center = center
        self.drawn_limit = CONFIG.get("graph.limit")
        yield from self.build(center, int(self.spin.get_value()), self.drawn_limit)
        yield from self.layout_steps()
        # From here on without a pause: the new graph takes the place of the
        # one shown, with the dots that were moved by hand until now
        if center != self.moves_center:
            self.moves, self.moves_center = [], center
        self.apply_moves()
        self.ancestry = self.ancestor_edges()  # once, not at every redraw
        people = sum(1 for n in self.nodes.values() if n.kind == "Person")
        text = _("%(people)d people, %(families)d families") % {
            "people": people, "families": len(self.nodes) - people}
        if self.cut_short:
            self.set_status(
                text + " " + _("(stopped at the limit)"),
                _("Not shown: %(people)d people, %(families)d families") % {
                    "people": self.left_out[0], "families": self.left_out[1]},
                _("Use View > Configure to change the limit"))
        else:
            self.set_status(text)
        self.show_details()
        self.fit()

    # -- the graph -------------------------------------------------------
    def build(self, center, degrees, limit):
        """Families within degrees steps of center, with their partners and
        children. Stops adding families once limit nodes are reached, and
        from there only counts what is left out. Yields as build_graph."""
        db = self.dbstate.db
        self.cut_short = False
        uncounted, families_out = set(), 0
        seen = {center: 0}
        queue = deque([center])
        while queue:
            yield 0.2 * min(1.0, len(self.nodes) / limit)
            handle = queue.popleft()
            degree = seen[handle]
            if self.cut_short:
                # A broken link out here is no reason to refuse the graph
                family = find_object(db.get_family_from_handle, handle)
                if family is None:
                    continue
                families_out += 1
                for person_handle in [family.get_father_handle(), family.get_mother_handle()] + [
                        ref.ref for ref in family.get_child_ref_list()]:
                    if person_handle in uncounted or (
                            person_handle in self.nodes and degree >= degrees):
                        continue
                    person = find_object(db.get_person_from_handle, person_handle)
                    if person is None:
                        continue
                    if person_handle not in self.nodes:
                        uncounted.add(person_handle)
                    if degree < degrees:
                        for other in (person.get_family_handle_list()
                                      + person.get_parent_family_handle_list()):
                            if other not in seen:
                                seen[other] = degree + 1
                                queue.append(other)
                continue
            family = db.get_family_from_handle(handle)
            if family is None:
                continue
            node = self.nodes[handle] = Node("Family", handle)
            node.degree = degree
            self.describe_family(node, family)
            parents = [h for h in (family.get_father_handle(),
                                   family.get_mother_handle()) if h]
            children = [ref.ref for ref in family.get_child_ref_list()]
            for person_handle in parents + children:
                if person_handle not in self.nodes:
                    person = db.get_person_from_handle(person_handle)
                    if person is None:
                        continue
                    pnode = self.nodes[person_handle] = Node("Person", person_handle)
                    self.describe_person(pnode, person)
                self.edges.append((person_handle, handle,
                                   "parent" if person_handle in parents else "child"))
                if degree >= degrees:
                    continue
                person = db.get_person_from_handle(person_handle)
                for other in (person.get_family_handle_list()
                              + person.get_parent_family_handle_list()):
                    if other not in seen:
                        seen[other] = degree + 1
                        queue.append(other)
            if len(self.nodes) >= limit and queue:
                self.cut_short = True
        self.left_out = (len(uncounted), families_out)

    def describe_person(self, node, person):
        db = self.dbstate.db
        name = name_displayer.display(person) or _("(no name)")
        birth = get_birth_or_fallback(db, person)
        death = get_death_or_fallback(db, person)
        years = year_of(birth)
        if death is not None:
            years = "%s\u2013%s" % (years, year_of(death))
        short = name if len(name) <= NAME_CHARS else name[:NAME_CHARS - 1] + "\u2026"
        node.label = "%s (%s)" % (short, years) if years else short
        node.sex = person.get_gender()
        node.dead = death is not None
        node.tip = "%s [%s]%s" % (name, person.get_gramps_id(),
                                  "\n" + years if years else "")

    def describe_family(self, node, family):
        from gramps.gen.utils.db import family_name

        name = family_name(family, self.dbstate.db)
        node.label = "%s [%s]" % (name, family.get_gramps_id())
        kind = "divorced" if self.divorced(family) else int(family.get_relationship())
        node.color_key = FAMILY_TYPES.get(kind, ("family",))[0]
        node.tip = node.label

    def divorced(self, family):
        """Whether the family has a Divorce event, as Gramps' own charts
        decide it (color_graph_family)."""
        for ref in family.get_event_ref_list():
            event = self.dbstate.db.get_event_from_handle(ref.ref)
            if (event is not None and event.get_type() == EventType.DIVORCE
                    and ref.get_role() in (EventRoleType.FAMILY, EventRoleType.PRIMARY)):
                return True
        return False

    def layout_steps(self):
        """Force directed: each line a spring of length EDGE, every pair
        of dots pushing apart, a slight pull to the middle. Starts from
        rings around the Active Family, by steps, so it settles the same
        way each time. Yields as build_graph."""
        nodes = list(self.nodes.values())
        index = {n.handle: i for i, n in enumerate(nodes)}
        pairs = [(index[p], index[f]) for p, f, _k in self.edges]
        # Start: rings by distance (in lines) from the center
        links = {i: [] for i in range(len(nodes))}
        for one, two in pairs:
            links[one].append(two)
            links[two].append(one)
        start = index[self.center]
        ring = {start: 0}
        queue = deque([start])
        while queue:
            here = queue.popleft()
            for other in links[here]:
                if other not in ring:
                    ring[other] = ring[here] + 1
                    queue.append(other)
        by_ring = {}
        for i in range(len(nodes)):
            by_ring.setdefault(ring.get(i, 0), []).append(i)
        points = [(0.0, 0.0)] * len(nodes)
        for number, members in by_ring.items():
            for k, i in enumerate(members):
                angle = 2 * math.pi * k / len(members) + number * 0.7
                points[i] = (number * EDGE * math.cos(angle),
                             number * EDGE * math.sin(angle))
        fixed = self.parent_axes(index)
        for i, point in fixed.items():
            points[i] = point
        try:
            import numpy
        except ImportError:
            numpy = None
        if numpy is not None:
            springs = spring_numpy(numpy, points, pairs, fixed)
        else:
            springs = spring_python(points, pairs, fixed)
        while True:
            try:
                yield 0.2 + 0.7 * next(springs)
            except StopIteration as end:
                points = end.value
                break
        points = spread_people(points, pairs, start, fixed)
        cx, cy = points[start]
        for node, (x, y) in zip(nodes, points):
            node.x, node.y = x - cx, y - cy

    # -- dots moved by hand ----------------------------------------------
    def beyond(self, handle):
        """The node of handle and every node beyond it, seen from the Active
        Family: reached along lines that lead further away (its spouses,
        children and their families, ...), never back toward the middle."""
        links = {}
        for person, family, _kind in self.edges:
            links.setdefault(person, []).append(family)
            links.setdefault(family, []).append(person)
        ring = {self.center: 0}
        queue = deque([self.center])
        while queue:
            here = queue.popleft()
            for other in links.get(here, []):
                if other not in ring:
                    ring[other] = ring[here] + 1
                    queue.append(other)
        found = {handle}
        queue = deque([handle])
        while queue:
            here = queue.popleft()
            for other in links.get(here, []):
                if other not in found and ring.get(other, 0) > ring.get(here, 0):
                    found.add(other)
                    queue.append(other)
        return [self.nodes[h] for h in found if h in self.nodes]

    def axis_partners(self):
        """{partner handle: their parents' family handle} for the partners
        of the Active Family on a double line, which they must halve."""
        found = {}
        for (source, target), style in self.line_styles().items():
            if style != "parents" or source != self.center:
                continue
            for person, family, kind in self.edges:
                if family == target and kind == "child" and (
                        (person, self.center, "parent") in self.edges):
                    found.setdefault(person, target)
        return found

    def moved_with(self, handle):
        """[(node, share)] moved when the dot of handle is dragged: share of
        the drag each one moves. A partner on a double line drags their
        parents' family (and what lies beyond it) twice as far, so the
        partner, under the pointer, still halves the line."""
        nodes = self.beyond(handle)
        parents = self.axis_partners().get(handle)
        if parents is None or parents not in self.nodes:
            return [(node, 1.0) for node in nodes]
        far = {node.handle for node in self.beyond(parents)}
        return [(node, 2.0 if node.handle in far else 1.0) for node in nodes]

    def halve_double_lines(self):
        """Put each partner of the Active Family back halfway along the
        double line to their parents' family, wherever either end is."""
        center = self.nodes.get(self.center)
        if center is None:
            return
        for partner, parents in self.axis_partners().items():
            if partner in self.nodes and parents in self.nodes:
                far = self.nodes[parents]
                self.nodes[partner].x = (center.x + far.x) / 2
                self.nodes[partner].y = (center.y + far.y) / 2

    def apply_moves(self):
        """Move the dots moved by hand again, after a new layout (the Steps
        changed, or an edit): the same dot, by the same amount, with what
        lies beyond it now."""
        for handle, dx, dy in self.moves:
            if handle not in self.nodes:
                continue
            for node, share in self.moved_with(handle):
                node.x += dx * share
                node.y += dy * share
        self.halve_double_lines()

    def reset_moves(self):
        self.moves = []
        self.update()

    def parent_axes(self, index):
        """{node index: (x, y)} held in place: the Active Family in the
        middle, partner 1 and their parents' family toward 11 o'clock,
        partner 2 and theirs toward 1 o'clock, each partner exactly halfway;
        the children and their families on the rest of the clock.
        Also notes the lines that lie on those axes (self.axis_edges)."""
        db = self.dbstate.db
        family = db.get_family_from_handle(self.center)
        fixed = {index[self.center]: (0.0, 0.0)}
        self.axis_edges = set()
        if family is None:
            return fixed
        for hour, partner in zip(PARENT_HOURS, (family.get_father_handle(),
                                                family.get_mother_handle())):
            if not partner or partner not in index:
                continue
            dx, dy = clock_point(hour, 1)
            fixed[index[partner]] = (dx * AXIS / 2, dy * AXIS / 2)
            person = db.get_person_from_handle(partner)
            parents = person.get_main_parents_family_handle() if person else None
            if parents and parents in index:
                fixed[index[parents]] = (dx * AXIS, dy * AXIS)
                self.axis_edges |= {(partner, self.center), (partner, parents)}
        # A partner's families with other spouses: one line length from the
        # partner, pointing back toward the spouse in the Active Family,
        # turned a little away from the middle so the line does not lie on
        # the couple; more than one fan out further
        hours = dict(zip((family.get_father_handle(), family.get_mother_handle()),
                         PARENT_HOURS))
        for partner, hour in hours.items():
            if not partner or partner not in index:
                continue
            px, py = clock_point(hour, AXIS / 2)
            sx, sy = clock_point(PARENT_HOURS[1] if hour == PARENT_HOURS[0]
                                 else PARENT_HOURS[0], AXIS / 2)
            gap = math.hypot(sx - px, sy - py)
            ux, uy = (sx - px) / gap, (sy - py) / gap
            person = db.get_person_from_handle(partner)
            others = [h for h in (person.get_family_handle_list() if person else [])
                      if h != self.center and h in index and index[h] not in fixed]
            for number, other in enumerate(others):
                turn = math.radians(SPOUSE_TURN + 25 * number)
                # of the two ways to turn, the one away from the middle
                options = [(ux * math.cos(a) - uy * math.sin(a),
                            ux * math.sin(a) + uy * math.cos(a)) for a in (turn, -turn)]
                vx, vy = max(options, key=lambda v: math.hypot(px + v[0] * EDGE,
                                                               py + v[1] * EDGE))
                fixed[index[other]] = (px + vx * EDGE, py + vy * EDGE)
        # The children, eldest first, counterclockwise along the rest of
        # the clock: from near 11 o'clock down through 6 to near 1 o'clock,
        # evenly spaced; each child halfway out, their family at the end.
        # A child with more than one family has them fanned out to either
        # side of the child's line, so none is left free to drift between
        # 11 and 1.
        start, end = PARENT_HOURS[0], PARENT_HOURS[1] + 12  # 11, then 13
        children = self.birth_order(family)
        count = len(children)
        for number, child in enumerate(children):
            if child not in index:
                continue
            hour = start - (number + 1) * (start - (end - 12)) / (count + 1)
            fixed[index[child]] = clock_point(hour, AXIS / 2)
            self.axis_edges.add((child, self.center))
            person = db.get_person_from_handle(child)
            own = [h for h in (person.get_family_handle_list() if person else [])
                   if h in index]
            own = [h for h in own if index[h] not in fixed]  # not a parents' family
            slot = (start - (end - 12)) / (count + 1)  # hours between children
            width = slot * 0.6 if len(own) > 1 else 0
            for later, own_family in enumerate(own):
                # One family on the child's line; more fan out to either
                # side of it, in the order of the child's marriages
                offset = (later / (len(own) - 1) - 0.5) * width if len(own) > 1 else 0
                fixed[index[own_family]] = clock_point(hour - offset, AXIS)
                self.place_spouse(index, fixed, child, own_family)
        return fixed

    def place_spouse(self, index, fixed, child, family_handle):
        """The clock of the Active Family, narrowed and turned for a
        child's own family: the child (the partner descended from the
        Active Family) is at 11:30 when the father, 12:30 when the mother,
        turned to point back along the child's line. The spouse is then at
        the other half hour, halfway to their own parents' family, on lines
        half as long as the Active Family's (less crowding)."""
        family = self.dbstate.db.get_family_from_handle(family_handle)
        if family is None:
            return
        father, mother = family.get_father_handle(), family.get_mother_handle()
        spouse = mother if child == father else father if child == mother else None
        if not spouse or spouse not in index or index[spouse] in fixed:
            return
        fx, fy = fixed[index[family_handle]]
        cx, cy = fixed[index[child]]
        # the clock hour of the child, seen from the family
        child_hour = math.degrees(math.atan2(cx - fx, -(cy - fy))) / 30
        # father to mother is 11:30 to 12:30: one hour clockwise
        spouse_hour = child_hour + (CHILD_SPOUSE_ARC if child == father
                                    else -CHILD_SPOUSE_ARC)
        sx, sy = clock_point(spouse_hour, AXIS / 4)
        fixed[index[spouse]] = (fx + sx, fy + sy)
        person = self.dbstate.db.get_person_from_handle(spouse)
        parents = person.get_main_parents_family_handle() if person else None
        if parents and parents in index and index[parents] not in fixed:
            px, py = clock_point(spouse_hour, AXIS / 2)
            fixed[index[parents]] = (fx + px, fy + py)

    def birth_order(self, family):
        """The children's handles by birth (or baptism, christening) date.
        A child with no date keeps their place after the sibling before
        them in the family's own order."""
        db = self.dbstate.db
        keyed = []
        last = 0
        for ref in family.get_child_ref_list():
            person = db.get_person_from_handle(ref.ref)
            birth = get_birth_or_fallback(db, person) if person else None
            value = birth.get_date_object().get_sort_value() if birth else 0
            last = value or last
            keyed.append((last, ref.ref))
        return [handle for _value, handle in sorted(keyed, key=lambda k: k[0])]

    # -- colors: View > Configure, the Family Network page ------------------
    def color_options(self):
        """(ini key, label) of the colors that can be chosen."""
        return (("male", _("Male")), ("female", _("Female")),
                ("other", _("Other")), ("unknown", _("Unknown")),
                ("family", _("Families"))) + self.family_type_options()

    @staticmethod
    def family_type_names():
        """(ini key, name) of the family types, named as Gramps does."""
        core = glocale.translation.gettext
        # Gramps has no translation of Divorced
        return tuple((key, _("Divorced") if key == "family-divorced" else core(name))
                     for key, name, _color in FAMILY_TYPES.values())

    def family_type_options(self):
        """(ini key, label) of the family types on the Configure page. The
        labels start with Families: options are kept by label, and Unknown
        is a sex too."""
        return tuple((key, "%s: %s" % (_("Families"), name))
                     for key, name in self.family_type_names())

    @staticmethod
    def limit_label():
        return _("Limit of people and families")

    def changed_options(self):
        """{label: value} of the options changed on the Configure page. The
        unchanged ones must not undo what was saved since, as in Family
        Network 3D, which has the same settings."""
        changed = {}
        for page in self.pages:
            for label, entry in page.items():
                value = entry[0].get_value()
                if value != entry[1]:
                    changed[label] = entry[1] = value
        return changed

    def preference_color(self, key):
        """The background color of Preferences > Colors for key: of a living
        person (many schemes give the dead one color), or of a family type."""
        name = key if key.startswith("family") else "%s-alive" % key
        if key == "family-custom":
            name = "family"  # Preferences has none for custom types
        rgba = Gdk.RGBA()
        try:
            if rgba.parse(config.get("colors.%s" % name)[config.get("colors.scheme")]):
                return self.hex_of(rgba)
        except Exception:  # pylint: disable=broad-except
            pass
        return "#808080"

    @staticmethod
    def hex_of(rgba):
        return "#%02X%02X%02X" % tuple(round(v * 255) for v in
                                       (rgba.red, rgba.green, rgba.blue))

    def shown_color(self, key):
        """The color in use for key, as #RRGGBB."""
        rgba = Gdk.RGBA()
        own = CONFIG.get("colors.%s" % key)
        if own == PREFERENCES:
            return self.preference_color(key)
        if own and rgba.parse(own):
            return self.hex_of(rgba)
        if key.startswith("family-"):
            return self.shown_color("family")
        return CONFIG.get_default("colors.%s" % key)  # not a color

    def build_options(self):
        for number, (key, label) in enumerate(self.color_options()):
            self.add_option(ColorOption(label, self.shown_color(key)))
            # A swatch about as wide as it is tall, not the whole column
            button = self.option_dict[label][0]
            button.set_halign(Gtk.Align.START)
            button.set_hexpand(False)
            button.set_size_request(44, -1)
            if number == 0:
                # Gramps puts the page in a grid with no border: give it
                # room at the left and top once the button is placed in it
                button.connect("parent-set", self.cb_pad_page)
        limit = NumberOption(self.limit_label(), CONFIG.get("graph.limit"),
                             *LIMIT_RANGE, 100)
        limit.set_help(_("The graph stops adding families at this many people "
                         "and families together. A larger graph takes longer "
                         "to draw."))
        self.add_option(limit)
        self.option_dict[self.limit_label()][0].set_halign(Gtk.Align.START)
        # No legend here: it made the dialog taller than the screen, and the
        # Legend tab has it
        buttons = Gtk.Box(spacing=6)
        buttons.set_margin_top(6)
        for label, tip, clicked in (
                (_("Reset"), _("Set the colors and the limit back to the defaults "
                               "now, in both Family Network gramplets"),
                 self.cb_reset),
                (_("Use Preferences Colors"),
                 _("Use the colors of Edit > Preferences > Colors now, and "
                   "follow them when they change"), self.cb_use_preferences)):
            button = Gtk.Button(label=label)
            button.set_tooltip_text(tip)
            button.connect("clicked", clicked)
            buttons.pack_start(button, False, False, 0)
        buttons.connect("map", self.cb_hide_heading)
        # Configure chosen while its dialog is open: Gramps makes this page
        # and destroys it at once, but option_dict is left with its widgets,
        # and setting a color of a destroyed button stops Gramps. So only
        # pages that still exist are used, whichever is the one on screen.
        page = {label: [option, option.get_value()] for label, option in
                ((name, self.get_option(name)) for name in
                 [name for _key, name in self.color_options()] + [self.limit_label()])}
        self.pages.append(page)
        buttons.connect("destroy", self.cb_page_gone, page)
        self.option_dict[_("Reset")] = [buttons, None]
        self.option_order.append(_("Reset"))

    def cb_page_gone(self, _widget, page):
        self.pages = [one for one in self.pages if one is not page]

    @staticmethod
    def cb_hide_heading(widget):
        """Gramps puts a heading before every row: none for the buttons."""
        grid = widget.get_parent()
        if isinstance(grid, Gtk.Grid):
            heading = grid.get_child_at(0, grid.child_get_property(widget, "top-attach"))
            if heading is not None:
                heading.hide()

    def cb_reset(self, _button):
        for key, _label in self.color_options():
            CONFIG.set("colors.%s" % key, CONFIG.get_default("colors.%s" % key))
        CONFIG.set("graph.limit", CONFIG.get_default("graph.limit"))
        self.options_set()

    def cb_use_preferences(self, _button):
        for key, _label in self.color_options():
            CONFIG.set("colors.%s" % key, PREFERENCES)
        self.options_set()

    def options_set(self):
        """A button set the options: save them, and show them on the page and
        in the graph."""
        save_config()
        shown = {label: self.shown_color(key) for key, label in self.color_options()}
        shown[self.limit_label()] = CONFIG.get("graph.limit")
        for page in list(self.pages):
            for label, entry in page.items():
                entry[0].set_value(shown[label])
                entry[1] = shown[label]
        self.show_options()

    def legend_colors(self, items):
        """A dot or square in each color, then its name, in a row. It goes
        on in a second row where there is no room, as in a sidebar."""
        row = Gtk.FlowBox(column_spacing=6, row_spacing=2)
        row.set_selection_mode(Gtk.SelectionMode.NONE)
        row.set_max_children_per_line(len(items))
        row.set_hexpand(True)
        row.set_margin_start(12)
        for key, label in items:
            sample = Gtk.DrawingArea()
            sample.set_size_request(16, 18)
            sample.connect("draw", self.cb_draw_sample, "color-" + key)
            item = Gtk.Box(spacing=4)
            item.pack_start(sample, False, False, 0)
            item.pack_start(Gtk.Label(label=label), False, False, 0)
            child = Gtk.FlowBoxChild()
            child.set_can_focus(False)
            child.add(item)
            row.add(child)
        return row

    def legend_grid(self):
        """The legend of the Legend tab: the colors of the dots and squares,
        then each line and mark, with what it means."""
        grid = Gtk.Grid(column_spacing=8, row_spacing=2)
        grid.set_border_width(6)
        people = [(key, label) for key, label in self.color_options()
                  if not key.startswith("family")]
        number = 0
        for title, items in ((_("Person Nodes:"), people),
                             (_("Family Nodes:"), self.family_type_names())):
            heading = Gtk.Label(xalign=0)
            heading.set_markup("<b>%s</b>" % GLib.markup_escape_text(title))
            grid.attach(heading, 0, number, 3, 1)
            colors = self.legend_colors(items)
            colors.set_margin_bottom(6)  # a gap before what follows
            grid.attach(colors, 0, number + 1, 3, 1)
            number += 2
        rows = self.legend_rows()
        for number, (kind, label, text) in enumerate(rows, number):
            sample = Gtk.DrawingArea()
            sample.set_size_request(48, 18)
            sample.connect("draw", self.cb_draw_sample, kind)
            name = Gtk.Label(xalign=1)
            name.set_markup("<b>%s</b>" % GLib.markup_escape_text(label))
            name.set_valign(Gtk.Align.START)
            grid.attach(name, 0, number, 1, 1)
            grid.attach(sample, 1, number, 1, 1)
            if text:
                words = Gtk.Label(label=text, xalign=0, wrap=True)
                words.set_hexpand(True)
                grid.attach(words, 2, number, 1, 1)
        return grid

    def legend_rows(self):
        """(sample kind, name, meaning) of the lines and marks."""
        return (
                ("parents", _("Double line"), _("Parents of the Active Family")),
                ("children", _("Dashed line"), _("Children of the Active Family")),
                ("spouses", _("Dotted line"), _("Other spouses of the partners")),
                ("bold", _("Bold line"), _("In-laws and direct ancestors")),
                ("thin", _("Thin line"), _("Other partners and children")),
                ("ring", _("Ring"), _("Active Family, Active Person, indicated")))

    @staticmethod
    def cb_pad_page(widget, _old_parent):
        grid = widget.get_parent()
        if grid is not None:
            grid.set_margin_start(12)
            grid.set_margin_top(12)
            grid.set_row_spacing(4)

    def cb_draw_sample(self, area, cr, kind):
        """A sample of a line or mark of the graph, for the legend."""
        fg = area.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        width, height = area.get_allocated_width(), area.get_allocated_height()
        middle = height / 2
        if kind.startswith(("mark-", "color-")):
            self.draw_mark(cr, kind, fg, width / 2, middle)
            return False
        if kind == "ring":
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
            cr.arc(width / 2, middle, DOT, 0, 2 * math.pi)
            cr.fill()
            cr.set_line_width(1.5)
            cr.arc(width / 2, middle, DOT + 2.5, 0, 2 * math.pi)
            cr.stroke()
            return False
        if kind in LINE_STYLES:
            color, dash, _text = LINE_STYLES[kind]
            cr.set_source_rgb(*color)
        else:
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.6 if kind == "bold" else 0.3)
        if kind == "parents":
            cr.set_line_width(1.2)
            for offset in (-2, 2):
                cr.move_to(2, middle + offset)
                cr.line_to(width - 2, middle + offset)
            cr.stroke()
            return False
        cr.set_line_width({"bold": 2.2, "thin": 0.8}.get(kind, 2.2))
        cr.set_dash(LINE_STYLES[kind][1] if kind in LINE_STYLES else [])
        cr.move_to(2, middle)
        cr.line_to(width - 2, middle)
        cr.stroke()
        return False

    def draw_mark(self, cr, kind, fg, x, y):
        """A square or dot as the graph draws it: mark-family, the ringed
        Active Family square; mark-person, the ringed Active Person dot
        in the color of their sex;
        mark-pointed, a dot ringed under the pointer; color-<key>, a plain
        dot or square in the color for key."""
        if kind == "mark-locked":
            # The graph's padlock, ringed as there when the locked family is
            # also the Active Family
            size = FAMILY * 1.4
            self.draw_padlock(cr, x, y, size,
                              self.family_color(self.nodes.get(self.center)))
            if self.locked and self.locked == self.get_active("Family"):
                cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
                cr.set_line_width(1.5)
                cr.arc(x, y, size * 1.42 + 2.5, 0, 2 * math.pi)
                cr.stroke()
            return
        if kind == "mark-pointed":
            # The ring under the pointer, around what is pointed at; nothing
            # when the pointer is on no dot
            node = self.hover
            if node is None:
                return
            if node.kind == "Family":
                kind = "pointed-family"
            else:
                color = self.color(node) or fg
                cr.set_source_rgba(color.red, color.green, color.blue, 1)
                cr.arc(x, y, DOT, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
                cr.set_line_width(1.5)
                cr.arc(x, y, DOT + 2.5, 0, 2 * math.pi)
                cr.stroke()
                return
        if kind.startswith(("mark-family", "color-family", "pointed-family")):
            size = FAMILY * (1.4 if kind == "mark-family" else 1.0)
            if kind.startswith("color-"):
                square = Gdk.RGBA()
                square.parse(self.shown_color(kind[len("color-"):]))
            else:
                square = self.family_color(
                    self.hover if kind == "pointed-family"
                    else self.nodes.get(self.center))
            cr.rectangle(x - size, y - size, size * 2, size * 2)
            cr.set_source_rgb(square.red, square.green, square.blue)
            cr.fill_preserve()
            cr.set_source_rgba(0, 0, 0, 0.6)
            cr.set_line_width(1)
            cr.stroke()
            ring = size * 1.42 + 2.5
        else:
            size = DOT * (1.8 if kind == "mark-person" else 1.0)
            color = Gdk.RGBA()
            if not kind.startswith("color-") or not color.parse(
                    self.shown_color(kind[len("color-"):])):
                color = fg
            if kind == "mark-person" and self.person_node is not None:
                color = self.color(self.person_node) or fg
            cr.set_source_rgba(color.red, color.green, color.blue, 1)
            cr.arc(x, y, size, 0, 2 * math.pi)
            cr.fill()
            ring = size + 2.5
        if kind.startswith(("mark-", "pointed-")):
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
            cr.set_line_width(1.5)
            cr.arc(x, y, ring, 0, 2 * math.pi)
            cr.stroke()

    def save_options(self):
        """Keep the chosen colors and limit. A color equal to that of
        Preferences follows Preferences from then on; else, a family type in
        the color of Families follows that."""
        changed = False
        options = self.changed_options()
        for key, label in self.color_options():
            if label not in options:
                continue
            value = options[label]
            if value.upper() == self.preference_color(key).upper():
                value = PREFERENCES
            elif (key.startswith("family-")
                  and value.upper() == self.shown_color("family").upper()):
                value = ""
            if value != CONFIG.get("colors.%s" % key):
                CONFIG.set("colors.%s" % key, value)
                changed = True
        if self.limit_label() in options:
            CONFIG.set("graph.limit", int(options[self.limit_label()]))
            changed = True
        if changed:
            save_config()

    def save_update_options(self, widget=None):
        self.save_options()
        self.show_options()

    def show_options(self):
        """Draw with the options as they are now."""
        if self.drawn_limit not in (None, CONFIG.get("graph.limit")):
            self.update()  # more or fewer families
        self.area.queue_draw()  # the same graph, in the new colors
        self.lower.queue_draw()  # the marks and the legend too

    def family_color(self, node=None):
        """The color of a family's square, by its type."""
        rgba = Gdk.RGBA()
        rgba.parse(self.shown_color(node.color_key if node else "family"))
        return rgba

    def color(self, node):
        """The dot color, by the person's sex; None for a family."""
        if node.kind == "Family":
            return None
        rgba = Gdk.RGBA()
        rgba.parse(self.shown_color(
            {Person.MALE: "male", Person.FEMALE: "female",
             getattr(Person, "OTHER", -1): "other"}.get(node.sex, "unknown")))
        return rgba

    def screen(self, node):
        return node.x * self.scale + self.tx, node.y * self.scale + self.ty

    def cb_draw(self, area, cr):
        fg = area.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        if getattr(self, "broken", None):
            self.draw_refusal(area, cr, fg)
            return False
        if not self.nodes:
            return False
        if self.need_fit:
            self.fit()
        self.drawn_in = area.get_toplevel()
        active_person = self.get_active("Person")
        # Lines, thin and light, drawn in screen space so they stay thin.
        # Then the styled lines (see line_styles), in their own colors and
        # dashes.
        styled = self.line_styles()
        cr.set_line_width(0.8)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.3)
        axis = getattr(self, "axis_edges", set())
        # Bold, after the thin ones: the line from each child's own family
        # to the child's spouse (the in-law), from a partner's family with
        # another spouse to that other spouse, and the direct ancestors' lines
        children = {p for p, f, k in self.edges if f == self.center and k == "child"}
        child_families = {f for p, f, k in self.edges
                          if p in children and k == "parent" and f != self.center}
        other_families = {to for (_from, to), style in styled.items() if style == "spouses"}
        ancestry = self.ancestry
        partners = []
        for person, family, kind in self.edges:
            if (person, family) in axis or (person, family) in styled:
                continue  # under a styled line
            if (person, family) in ancestry or kind == "parent" and (
                    (family in child_families and person not in children)
                    or family in other_families):
                partners.append((person, family))
                continue
            x1, y1 = self.screen(self.nodes[person])
            x2, y2 = self.screen(self.nodes[family])
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
        cr.stroke()
        cr.set_line_width(2.2)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.6)
        for person, family in partners:
            x1, y1 = self.screen(self.nodes[person])
            x2, y2 = self.screen(self.nodes[family])
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
        cr.stroke()
        cr.set_line_width(2.2)
        for (source, target), style in styled.items():
            color, dash, _text = LINE_STYLES[style]
            cr.set_source_rgb(*color)
            cr.set_dash(dash)
            x1, y1 = self.screen(self.nodes[source])
            x2, y2 = self.screen(self.nodes[target])
            if style == "parents":
                # A double line: two thin lines, 2 pixels to each side
                length = math.hypot(x2 - x1, y2 - y1) or 1
                ox, oy = -(y2 - y1) / length * 2, (x2 - x1) / length * 2
                cr.set_line_width(1.2)
                for side in (1, -1):
                    cr.move_to(x1 + ox * side, y1 + oy * side)
                    cr.line_to(x2 + ox * side, y2 + oy * side)
                cr.stroke()
                cr.set_line_width(2.2)
                continue
            cr.move_to(x1, y1)
            cr.line_to(x2, y2)
            cr.stroke()
        cr.set_dash([])
        # Ringed: the Active Family (while locked, wherever it is in the
        # graph; else the family in the middle) and the Active Person
        ringed = self.get_active("Family") if self.locked else self.center
        for node in self.nodes.values():
            x, y = self.screen(node)
            active = node.handle in (ringed, active_person)
            if node.kind == "Family":  # a square, outlined
                # the family in the middle stays large, ringed or not
                size = FAMILY * (1.4 if active or node.handle == self.center else 1.0)
                square = self.family_color(node)
                if self.locked and node.handle == self.center:
                    # The locked family: a padlock in the family color
                    self.draw_padlock(cr, x, y, size, square)
                else:
                    cr.rectangle(x - size, y - size, size * 2, size * 2)
                    cr.set_source_rgb(square.red, square.green, square.blue)
                    cr.fill_preserve()
                    cr.set_source_rgba(0, 0, 0, 0.6)
                    cr.set_line_width(1)
                    cr.stroke()
                ring = size * 1.42 + 2.5  # around the corners
            else:
                size = DOT * (1.8 if active else 1.0)
                color = self.color(node) or fg
                cr.set_source_rgba(color.red, color.green, color.blue, 1)
                cr.arc(x, y, size, 0, 2 * math.pi)
                cr.fill()
                ring = size + 2.5
            if active or node is self.hover:
                cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
                cr.set_line_width(1.5)
                cr.arc(x, y, ring, 0, 2 * math.pi)
                cr.stroke()
        return False

    @staticmethod
    def draw_padlock(cr, x, y, size, color):
        """A padlock about as big as a family square of half side size,
        centered on (x, y): a filled body with an outline, and a shackle."""
        top = y - size * 0.15  # the body: the lower part
        cr.set_line_width(max(1.5, size * 0.3))
        cr.set_source_rgba(0, 0, 0, 0.75)
        cr.arc(x, top, size * 0.55, math.pi, 2 * math.pi)  # the shackle
        cr.stroke()
        cr.rectangle(x - size, top, size * 2, y + size - top)
        cr.set_source_rgb(color.red, color.green, color.blue)
        cr.fill_preserve()
        cr.set_source_rgba(0, 0, 0, 0.6)
        cr.set_line_width(1)
        cr.stroke()
        cr.arc(x, top + (y + size - top) * 0.45, size * 0.18, 0, 2 * math.pi)  # keyhole
        cr.fill()

    def draw_refusal(self, area, cr, fg):
        """The graph is not drawn: say why, and what to do."""
        layout = area.create_pango_layout(
            _("This family tree has a broken link: something refers to a "
              "person, family or event that is not in the tree. The graph "
              "is not drawn until the tree is repaired.\n\n"
              "Use Tools > Family Tree Repair > Check and Repair Database."))
        width = max(60, area.get_allocated_width() - 24)
        layout.set_width(width * Pango.SCALE)
        layout.set_wrap(Pango.WrapMode.WORD_CHAR)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
        cr.move_to(12, 12)
        PangoCairo.show_layout(cr, layout)

    def ancestor_edges(self):
        """The lines of the direct ancestors of the Active Family's partners,
        beyond the double lines: from each parents' family up to its
        partners, and from each of them to their own parents' family."""
        db = self.dbstate.db
        family = find_object(db.get_family_from_handle, self.center)
        if family is None:
            return set()
        queue = []
        for partner in (family.get_father_handle(), family.get_mother_handle()):
            person = db.get_person_from_handle(partner) if partner else None
            parents = person.get_main_parents_family_handle() if person else None
            if parents in self.nodes:
                queue.append(parents)
        edges, seen = set(), set(queue)
        while queue:
            handle = queue.pop()
            ancestors = db.get_family_from_handle(handle)
            for parent in (ancestors.get_father_handle(), ancestors.get_mother_handle()):
                if not parent or parent not in self.nodes:
                    continue
                edges.add((parent, handle))
                person = db.get_person_from_handle(parent)
                above = person.get_main_parents_family_handle()
                if above in self.nodes:
                    edges.add((parent, above))
                    if above not in seen:
                        seen.add(above)
                        queue.append(above)
        return edges

    def line_styles(self):
        """{(from, to): style} of the styled lines: from the Active Family
        to a partner's parents' family (the partner halfway along) and to
        each child; from a partner to their family with another spouse.
        The line from a child on to their own family is a plain one."""
        center = self.center
        partners = {p for p, f, k in self.edges if f == center and k == "parent"}
        children = {p for p, f, k in self.edges if f == center and k == "child"}
        # Only a partner's main parents' family gets the double line, the
        # one the partner halves (see parent_axes). A partner can also be a
        # child of a stepparent's or adoptive family: a plain line there.
        main_parents = {}
        db = self.dbstate.db
        for partner in partners:
            person = find_object(db.get_person_from_handle, partner)
            if person is not None:
                main_parents[partner] = person.get_main_parents_family_handle()
        styled = {}
        for person, family, kind in self.edges:
            if family == center or person not in partners:
                continue
            if kind == "child":
                if family == main_parents.get(person):
                    styled.setdefault((center, family), "parents")
            else:
                styled[(person, family)] = "spouses"
        for child in children:
            styled[(center, child)] = "children"
        return styled

    def cb_new_window(self, area, _old_toplevel):
        """The gramplet moved to another window (undocked, or docked
        again): center the graph there, at the same zoom. A graph not drawn
        yet, as while Gramps starts, is still fitted."""
        window = area.get_toplevel()
        if not window.is_toplevel() or self.drawn_in in (None, window):
            return
        self.on_resize = "center"
        self.center_graph()

    def cb_area_size(self, _area, _allocation):
        """The space for the graph changed. A window takes several sizes
        before the last one, so the graph is placed again at each."""
        if self.on_resize == "fit":
            self.fit()
        elif self.on_resize == "center":
            self.center_graph()

    def center_graph(self):
        """Put the middle of the graph in the middle of its space, at the
        same zoom."""
        if self.nodes:
            alloc = self.area.get_allocation()
            xs = [n.x for n in self.nodes.values()]
            ys = [n.y for n in self.nodes.values()]
            self.tx = alloc.width / 2 - (max(xs) + min(xs)) / 2 * self.scale
            self.ty = alloc.height / 2 - (max(ys) + min(ys)) / 2 * self.scale
        self.area.queue_draw()

    def fit(self):
        """Show the whole graph, no more than twice full size."""
        if not self.nodes:
            self.area.queue_draw()
            return
        self.on_resize = "fit"
        alloc = self.area.get_allocation()
        self.need_fit = alloc.width < 50 or alloc.height < 50
        if self.need_fit:
            return  # not laid out yet: cb_draw fits it
        xs = [n.x for n in self.nodes.values()]
        ys = [n.y for n in self.nodes.values()]
        margin = 20
        self.scale = min((alloc.width - 2 * margin) / max(1, max(xs) - min(xs)),
                         (alloc.height - 2 * margin) / max(1, max(ys) - min(ys)), 2.0)
        self.center_graph()

    # -- the pointer -----------------------------------------------------
    def node_at(self, x, y):
        best, best_distance = None, math.inf
        for node in self.nodes.values():
            sx, sy = self.screen(node)
            distance = (sx - x) ** 2 + (sy - y) ** 2
            reach = (FAMILY + 3 if node.kind == "Family" else DOT + 4) ** 2
            if distance <= reach and distance < best_distance:
                best, best_distance = node, distance
        return best

    def cb_press(self, area, event):
        if self.busy_id:
            return True  # still busy: see busy()
        area.grab_focus()
        if event.button == 3 and event.type == Gdk.EventType.BUTTON_PRESS:
            node = self.node_at(event.x, event.y)
            if node is None:
                self.space_menu(event)
            else:
                self.node_menu(node, event)
            return True
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.press = (event.x, event.y, self.tx, self.ty)
            self.dragged = False
            # On a dot: dragging moves it, with what lies beyond it.
            # Elsewhere: dragging moves the whole graph.
            node = self.node_at(event.x, event.y)
            self.grabbed = None
            if node is not None and node.handle != self.center:
                self.grabbed = (node, [(n, n.x, n.y, share) for n, share
                                       in self.moved_with(node.handle)])
        return True

    def cb_motion(self, _area, event):
        if self.press is None:
            hover = self.node_at(event.x, event.y)
            if hover is not self.hover:
                self.hover = hover
                self.area.queue_draw()
                self.show_details()
            return False
        x, y, tx, ty = self.press
        if abs(event.x - x) + abs(event.y - y) > 4:
            self.dragged = True
        if self.dragged:
            self.on_resize = None
            if self.grabbed is not None:
                dx, dy = (event.x - x) / self.scale, (event.y - y) / self.scale
                for node, nx, ny, share in self.grabbed[1]:
                    node.x, node.y = nx + dx * share, ny + dy * share
                self.halve_double_lines()
            else:
                self.tx, self.ty = tx + event.x - x, ty + event.y - y
            self.area.queue_draw()
        return True

    def cb_release(self, _area, event):
        if self.busy_id and self.press is None:
            return True
        if event.button != 1 or self.press is None:
            return False
        x, y, _tx, _ty = self.press
        self.press = None
        grabbed, self.grabbed = self.grabbed, None
        if self.dragged:
            if grabbed is not None:
                self.moves.append((grabbed[0].handle, (event.x - x) / self.scale,
                                   (event.y - y) / self.scale))
            return True
        node = self.node_at(event.x, event.y)
        if node is not None:
            # A family re-centers the graph; a person is marked
            self.uistate.set_active(node.handle, node.kind)
            if node.kind == "Person":
                self.area.queue_draw()
        return True

    # -- right click on a person: add a family -----------------------------
    def space_menu(self, event):
        """Right click beside the dots: put the dots moved by hand back."""
        menu = Gtk.Menu()
        item = Gtk.MenuItem(label=_("Put moved dots back"))
        item.set_sensitive(bool(self.moves))
        item.connect("activate", lambda _i: self.reset_moves())
        menu.append(item)
        menu.connect("deactivate", lambda m: GLib.idle_add(m.destroy))
        menu.show_all()
        menu.popup_at_pointer(event)

    def node_menu(self, node, event):
        """Right click on a dot: Edit... opens Edit Person or Edit Family
        for it. For a person, also add a family: their parents and
        siblings, or a spouse and children. The family editor opens; once
        the family is saved it becomes the Active Family."""
        menu = Gtk.Menu()
        title = Gtk.MenuItem(label=node.tip.split("\n")[0])
        title.set_sensitive(False)
        menu.append(title)
        menu.append(Gtk.SeparatorMenuItem())
        item = Gtk.MenuItem(label=_("Edit..."))
        item.connect("activate", lambda _i: self.edit_node(node))
        menu.append(item)
        for label, as_child in (() if node.kind != "Person" else (
                (_("Add a family with parents and siblings..."), True),
                (_("Add a family with a spouse and children..."), False))):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _i, c=as_child: self.add_family(node.handle, c))
            menu.append(item)
        menu.connect("deactivate", lambda m: GLib.idle_add(m.destroy))
        menu.show_all()
        menu.popup_at_pointer(event)

    def edit_node(self, node):
        """Open Edit Person or Edit Family for the dot."""
        from gramps.gen.errors import WindowActiveError
        from gramps.gui.editors import EditFamily, EditPerson

        db = self.dbstate.db
        if node.kind == "Person":
            obj, editor = find_object(db.get_person_from_handle, node.handle), EditPerson
        else:
            obj, editor = find_object(db.get_family_from_handle, node.handle), EditFamily
        if obj is None:
            return
        try:
            editor(self.dbstate, self.uistate, [], obj)
        except WindowActiveError:
            pass

    def add_family(self, person_handle, as_child):
        """Open the family editor on a new family with the person in it, as
        a child (parents and siblings) or as a partner (spouse and
        children), as the Relationships view does."""
        from gramps.gen.errors import WindowActiveError
        from gramps.gui.editors import EditFamily

        person = find_object(self.dbstate.db.get_person_from_handle, person_handle)
        if person is None:
            return
        family = Family()
        if as_child:
            ref = ChildRef()
            ref.ref = person_handle
            family.add_child_ref(ref)
        elif person.get_gender() == Person.MALE:
            family.set_father_handle(person_handle)
        else:
            family.set_mother_handle(person_handle)
        try:
            EditFamily(self.dbstate, self.uistate, [], family,
                       callback=self.cb_family_added)
        except WindowActiveError:
            pass

    def cb_family_added(self, family):
        """The new family is saved: make it the Active Family."""
        self.busy()  # the editor is still closing
        if family is not None and family.get_handle():
            self.uistate.set_active(family.get_handle(), "Family")

    def cb_scroll(self, _area, event):
        if self.busy_id:
            return True
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            _ok, _dx, dy = event.get_scroll_deltas()
        else:
            dy = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(
                event.direction, 0)
        if not dy:
            return False
        factor = 0.9 ** dy
        scale = max(0.15, min(3.0, self.scale * factor))
        factor = scale / self.scale
        # Zoom around the pointer
        self.tx = event.x - (event.x - self.tx) * factor
        self.ty = event.y - (event.y - self.ty) * factor
        self.scale = scale
        self.on_resize = None
        self.area.queue_draw()
        return True

    # -- the details below the graph ---------------------------------------
    def show_details(self):
        try:
            self.fill_details()
        except HandleError as err:
            if not getattr(self, "broken", None):
                self.refuse(err)

    def set_detail(self, key, text):
        """The text of a row of Details, or an italic "none"."""
        if text:
            self.details[key].set_text(text)
        else:
            self.details[key].set_markup("<i>%s</i>" % GLib.markup_escape_text(_("none")))

    def fill_details(self):
        db = self.dbstate.db if self.dbstate.is_open() else None
        family = person = None
        if db is not None:
            family = find_object(db.get_family_from_handle, self.center)
            person = find_object(db.get_person_from_handle, self.get_active("Person"))
        self.set_detail("family", self.family_text(family) if family else "")
        self.set_detail("person", self.person_text(person) if person else "")
        # The Active Person may be outside the graph, so a node of their own
        self.person_node = None
        if person is not None:
            self.person_node = Node("Person", person.get_handle())
            self.person_node.sex = person.get_gender()
        self.person_mark.queue_draw()
        self.family_mark.queue_draw()  # in the color of its type
        node = self.hover
        text = ""
        if node is not None and db is not None:
            if node.kind == "Family":
                obj = find_object(db.get_family_from_handle, node.handle)
                text = self.family_text(obj) + "\n" + _(
                    "Click to make this the Active Family") if obj else ""
            else:
                obj = find_object(db.get_person_from_handle, node.handle)
                text = self.person_text(obj) + "\n" + _(
                    "Click to make this the Active Person") if obj else ""
        self.details["pointed"].set_text(text)
        mark = getattr(self, "pointed_mark", None)
        if mark is not None:
            mark.queue_draw()

    def event_text(self, label, event):
        if event is None:
            return ""
        from gramps.gen.datehandler import get_date
        from gramps.gen.display.place import displayer as place_displayer

        place = db_place = None
        if event.get_place_handle():
            db_place = self.dbstate.db.get_place_from_handle(event.get_place_handle())
        if db_place is not None:
            place = place_displayer.display_event(self.dbstate.db, event)
        parts = [p for p in (get_date(event), place) if p]
        return "%s %s" % (label, ", ".join(parts)) if parts else ""

    def person_text(self, person):
        db = self.dbstate.db
        lines = ["%s [%s]" % (name_displayer.display(person), person.get_gramps_id())]
        for label, event in ((_("b."), get_birth_or_fallback(db, person)),
                             (_("d."), get_death_or_fallback(db, person))):
            line = self.event_text(label, event)
            if line:
                lines.append(line)
        return "\n".join(lines)

    def family_text(self, family):
        from gramps.gen.lib import EventRoleType, EventType
        from gramps.gen.utils.db import family_name

        db = self.dbstate.db
        lines = ["%s [%s]" % (family_name(family, db), family.get_gramps_id())]
        for ref in family.get_event_ref_list():
            event = db.get_event_from_handle(ref.ref)
            if (event is not None and ref.get_role() == EventRoleType.FAMILY
                    and event.get_type() == EventType.MARRIAGE):
                line = self.event_text(_("m."), event)
                if line:
                    lines.append(line)
                break
        children = len(family.get_child_ref_list())
        if children:
            lines.append(_("%d children") % children if children > 1 else _("1 child"))
        return "\n".join(lines)


def spread_angles(angles, held, gap):
    """The angles (degrees) moved as little as possible so that all are at
    least gap apart around the circle. held: the numbers of those that must
    stay. Returns None when the others do not fit between them."""
    held = sorted(held, key=lambda i: angles[i] % 360)
    arcs = []  # [where it starts, its width, room for, [(angle in it, number)]]
    for k, i in enumerate(held):
        begin = angles[i] % 360
        width = (angles[held[(k + 1) % len(held)]] - begin) % 360 or 360.0
        if len(held) > 1 and width < gap - 1e-6:
            return None
        if len(held) > 1 and width > 360 - 1e-6:
            return None  # two held at the same angle
        arcs.append([begin, width, int(width / gap + 1e-6) - 1, []])
    for i, angle in enumerate(angles):
        if i in held:
            continue
        arc = min(arcs, key=lambda a: (angle - a[0]) % 360)
        arc[3].append(((angle - arc[0]) % 360, i))
    if sum(max(0, arc[2]) for arc in arcs) < len(angles) - len(held):
        return None
    # Too many between two held ones: the one nearest an arc with room goes
    for arc in arcs:
        while len(arc[3]) > max(0, arc[2]):
            best = None
            for item in arc[3]:
                angle = arc[0] + item[0]
                for other in arcs:
                    if other is arc or len(other[3]) >= other[2]:
                        continue
                    after = (other[0] - angle) % 360  # to its near edge
                    before = (angle - other[0] - other[1]) % 360
                    way = min((after, 0.0), (before, other[1]))
                    if best is None or way[0] < best[0]:
                        best = (way[0], item, other, way[1])
            _way, item, other, place = best
            arc[3].remove(item)
            other[3].append((place, item[1]))
    result = list(angles)
    for begin, width, _room, members in arcs:
        members.sort()
        # Least squares with a least distance: neighbors that are too close
        # form a block, placed around the mean of where they were
        blocks = []  # [sum, count]
        for k, (angle, _i) in enumerate(members):
            blocks.append([angle - k * gap, 1])
            while len(blocks) > 1 and (blocks[-2][0] / blocks[-2][1]
                                       > blocks[-1][0] / blocks[-1][1]):
                total, count = blocks.pop()
                blocks[-1][0] += total
                blocks[-1][1] += count
        bases = [total / count for total, count in blocks for _n in range(count)]
        last = width - len(members) * gap
        for k, (base, (_angle, i)) in enumerate(zip(bases, members)):
            result[i] = begin + max(gap, min(last, base)) + k * gap
    return result


def spread_people(points, pairs, start, fixed, passes=60):
    """Turn people around their families until no two lines from a family to
    its people are within PERSON_GAP degrees (evenly around, for a family of
    more than 36). A person turns with everything beyond them, so the shape
    of the rest is kept. The families go from the middle outward; where
    relatives married, families share people by more than one way, and it
    takes more than one pass."""
    points = list(points)
    people, links = {}, {}
    for person, family in dict.fromkeys(pairs):
        people.setdefault(family, []).append(person)
        links.setdefault(person, []).append(family)
        links.setdefault(family, []).append(person)
    # Each dot hangs from the one it was first reached from
    source, order = {start: None}, [start]
    hanging = {}
    for here in order:
        for other in links.get(here, []):
            if other not in source:
                source[other] = here
                hanging.setdefault(here, []).append(other)
                order.append(other)
    for _pass in range(passes):
        moved = False
        for family in order:
            members = people.get(family, [])
            if len(members) < 2:
                continue
            fx, fy = points[family]
            angles = [math.degrees(math.atan2(points[p][1] - fy, points[p][0] - fx))
                      for p in members]
            gap = min(PERSON_GAP + 0.01, 360 / len(members))
            around = sorted(a % 360 for a in angles)
            if all((b - a) >= gap - 0.005 for a, b in
                   zip(around, around[1:] + [around[0] + 360])):
                continue
            # Held: the person toward the middle, and those with a place on
            # the clock, unless the others do not fit then
            first = [k for k, p in enumerate(members) if p == source[family]] or [0]
            held = sorted(set(first) | {k for k, p in enumerate(members) if p in fixed})
            turned = spread_angles(angles, held, gap) or spread_angles(angles, first, gap)
            for person, old, new in zip(members, angles, turned):
                if abs(new - old) % 360 < 1e-9:
                    continue
                moved = True
                turn = math.radians(new - old)
                cos, sin = math.cos(turn), math.sin(turn)
                queue = [person]
                for here in queue:
                    x, y = points[here][0] - fx, points[here][1] - fy
                    points[here] = (fx + x * cos - y * sin, fy + x * sin + y * cos)
                    queue.extend(h for h in hanging.get(here, []) if h != family)
        if not moved:
            break
    return points


def spring_numpy(numpy, points, pairs, fixed=None, rounds=300):
    """The force directed layout, all pairs at once with numpy. fixed:
    {index: (x, y)} that stay where they are. Stops early once nothing
    moves more than half a unit. A generator: yields the share done after
    each round, and returns the points."""
    count = len(points)
    if count < 2:
        return list(points)
    x = numpy.array([p[0] for p in points], dtype=float)
    y = numpy.array([p[1] for p in points], dtype=float)
    held = numpy.array(sorted(fixed or {}), dtype=int)
    held_x = numpy.array([fixed[i][0] for i in held], dtype=float)
    held_y = numpy.array([fixed[i][1] for i in held], dtype=float)
    one = numpy.array([a for a, _b in pairs], dtype=int)
    two = numpy.array([b for _a, b in pairs], dtype=int)
    reach2 = (6 * EDGE) ** 2
    step = EDGE * 2
    # The same arrays each round: making new ones took most of the time
    dx, dy, dist2, part, factor = (numpy.empty((count, count)) for _n in range(5))
    for number in range(rounds):
        yield number / rounds
        numpy.subtract.outer(x, x, out=dx)
        numpy.subtract.outer(y, y, out=dy)
        numpy.multiply(dx, dx, out=dist2)
        dist2 += numpy.multiply(dy, dy, out=part)
        dist2 += 0.01
        # Dots push apart only when near, so families keep together
        numpy.divide(EDGE * EDGE, dist2, out=factor)
        factor *= numpy.less(dist2, reach2, out=part)
        push_x = numpy.multiply(dx, factor, out=part).sum(1) - x * 0.01  # and a slight
        push_y = numpy.multiply(dy, factor, out=part).sum(1) - y * 0.01  # pull to the middle
        lx, ly = x[one] - x[two], y[one] - y[two]
        pull = numpy.sqrt(lx * lx + ly * ly) / EDGE
        push_x += numpy.bincount(two, lx * pull, count) - numpy.bincount(one, lx * pull, count)
        push_y += numpy.bincount(two, ly * pull, count) - numpy.bincount(one, ly * pull, count)
        size = numpy.sqrt(push_x * push_x + push_y * push_y) + 0.01
        move = numpy.minimum(size, step) / size
        move[held] = 0
        x += push_x * move
        y += push_y * move
        if held.size:
            x[held], y[held] = held_x, held_y
        if (size * move).max() < 0.5:
            break
        step = max(step * 0.985, 0.5)
    return list(zip(x.tolist(), y.tolist()))


def spring_python(points, pairs, fixed=None):
    """The same without numpy: fewer rounds, so a large graph stays quick."""
    pos = [list(p) for p in points]
    fixed = fixed or {}
    count = len(pos)
    rounds = max(20, min(150, 2000000 // max(1, count * count)))
    step = EDGE * 2
    for turn in range(rounds):
        push = [[-x * 0.01, -y * 0.01] for x, y in pos]
        for i in range(count):
            if i % 50 == 0:
                yield (turn + i / count) / rounds
            xi, yi = pos[i]
            for j in range(i + 1, count):
                dx, dy = xi - pos[j][0], yi - pos[j][1]
                dist2 = dx * dx + dy * dy + 0.01
                if dist2 > 36 * EDGE * EDGE:
                    continue  # far apart: no push, as in spring_numpy
                force = EDGE * EDGE / dist2
                push[i][0] += dx * force
                push[i][1] += dy * force
                push[j][0] -= dx * force
                push[j][1] -= dy * force
        for a, b in pairs:
            dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
            factor = math.sqrt(dx * dx + dy * dy) / EDGE
            push[a][0] -= dx * factor
            push[a][1] -= dy * factor
            push[b][0] += dx * factor
            push[b][1] += dy * factor
        for number, (p, (fx, fy)) in enumerate(zip(pos, push)):
            if number in fixed:
                continue
            size = math.sqrt(fx * fx + fy * fy) + 0.01
            move = min(size, step) / size
            p[0] += fx * move
            p[1] += fy * move
        step = max(step * 0.97, 0.5)
    return [tuple(p) for p in pos]
