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
import time
from collections import deque

from gi.repository import Gdk, GLib, Gtk, Pango

from gramps.gen.config import config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.errors import HandleError
from gramps.gen.display.name import displayer as name_displayer
from gramps.gen.lib import Person
from gramps.gen.plug import Gramplet
from gramps.gen.plug.menu import ColorOption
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
# addons of this workshop. A file of another plugin, or of a newer version,
# is not read and never saved over.
MY_PLUGIN_ID = "FamilyNetwork"
META_START = "[meta]"
CONFIG_SCHEMA_VERSION = 1
CONFIG = config.register_manager(MY_PLUGIN_ID, __file__, use_plugins_path=False)
CONFIG.register("graph.degrees", 2)
CONFIG.register("graph.limit", 500)
CONFIG.register("details.lines", 10.5)  # height of the details, in lines of text
# Dot colors; an empty one uses the border color of Preferences > Colors.
# Women are a clear red: the Gramps default (#861f69) reads as mauve, too
# near the men's dark blue.
CONFIG.register("colors.male", "")
CONFIG.register("colors.female", "#D7263D")
CONFIG.register("colors.unknown", "")
CONFIG.register("colors.family", "#39FF14")  # neon green  # of the height, for the details  # most people and families drawn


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
    """Load the .ini when it is this plugin's, of this settings version or
    older (a file with no meta block is an older one of ours). Returns
    False when the file must be left alone: the defaults are used, and
    nothing is saved over it."""
    meta = read_meta_block(CONFIG.filename)
    if meta:
        if meta.get("plugin_id") != MY_PLUGIN_ID:
            LOG.warning("%s belongs to %s: not read", CONFIG.filename,
                        meta.get("plugin_id"))
            return False
        try:
            version = int(meta.get("schema_version", 1))
        except ValueError:
            version = CONFIG_SCHEMA_VERSION + 1
        if version > CONFIG_SCHEMA_VERSION:
            LOG.warning("%s is from a newer Family Network (settings version %s): "
                        "not read", CONFIG.filename, meta.get("schema_version"))
            return False
    CONFIG.load()
    return True


def save_config():
    if CONFIG_WRITABLE:
        CONFIG.save(comments=[META_START, "plugin_id=%r" % MY_PLUGIN_ID,
                              "schema_version='%d'" % CONFIG_SCHEMA_VERSION])


CONFIG_WRITABLE = load_config()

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
SPOUSE_TURN = 35  # degrees a partner's other family turns off the couple's line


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
        self.dead = False
        self.degree = 0


class FamilyNetwork(Gramplet):
    """A graph of the families and people near the Active Family."""

    def init(self):
        self.nodes = {}  # handle -> Node
        self.edges = []  # (person handle, family handle)
        self.center = None  # the family the graph is built around
        self.cut_short = False
        self.scale = 1.0
        self.tx = self.ty = 0.0
        self.press = None  # (x, y, tx, ty) of a button press
        self.dragged = False
        self.hover = None  # the node under the pointer
        self.ancestry = set()  # bold lines of the direct ancestors
        self.axis_edges = set()  # lines under the double lines to the parents' families
        self.need_fit = False  # fit once the area has its size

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
        bar.pack_start(self.status, True, True, 0)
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
        self.area.set_size_request(-1, 150)
        # Below the graph, in a part that can be resized: the details of the
        # Active Family, the Active Person and the dot pointed at, in the
        # theme's own colors and font
        split = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        split.set_wide_handle(True)  # easier to grab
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
                ("pointed", _("Pointing at")))):
            heading = Gtk.Label(xalign=0, yalign=0)
            heading.set_markup("<b>%s</b>" % title)
            value = Gtk.Label(xalign=0, yalign=0, wrap=True, selectable=True)
            value.set_hexpand(True)
            grid.attach(heading, 0, row, 1, 1)
            grid.attach(value, 1, row, 1, 1)
            self.details[key] = value
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(24)
        scroll.add(grid)
        split.pack2(scroll, True, False)
        box.pack_start(split, True, True, 0)
        container.add(box)
        box.show_all()

    # -- the divider between the graph and the details --------------------
    def line_height(self):
        """Pixels of one line of text in the details."""
        height = self.details["family"].create_pango_layout("Xg").get_pixel_size()[1]
        return max(8, height)

    def cb_split_size(self, split, allocation):
        """Keep the details at their height in lines of text (10.5 at first)
        when the gramplet changes size; the graph takes the rest."""
        if allocation.height == self.split_height or allocation.height < 40:
            return
        self.split_height = allocation.height
        lines = min(40.0, max(1.0, float(CONFIG.get("details.lines"))))
        details = lines * self.line_height() + 12  # and the border
        self.placing = True  # not a drag: keep the setting as it is
        split.set_position(max(60, round(allocation.height - details)))
        self.placing = False

    def cb_split_moved(self, split, _param):
        """Dragging the divider sets a new height, saved a moment later."""
        if not self.split_height or getattr(self, "placing", False):
            return
        lines = (self.split_height - split.get_position() - 12) / self.line_height()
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
        self.connect_signal("Family", self.update)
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
        if self.center is None or any(h in self.nodes for h in handles):
            self.update()

    def cb_families_changed(self, handles):
        if self.center is None or any(h in self.nodes for h in handles):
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

    def main(self):
        self.nodes, self.edges = {}, []
        self.center = None
        self.hover = None
        if not self.dbstate.is_open():
            self.status.set_text(_("No family tree is open."))
            self.area.queue_draw()
            self.show_details()
            return
        center = self.active_family()
        if center is None:
            self.status.set_text(_("No Active Family."))
            self.area.queue_draw()
            self.show_details()
            return
        self.center = center
        started = time.perf_counter()
        self.build(center, int(self.spin.get_value()), CONFIG.get("graph.limit"))
        built = time.perf_counter()
        self.layout()
        self.ancestry = self.ancestor_edges()  # once, not at every redraw
        LOG.debug("family %s: %d nodes, %d lines; build %.2fs, layout %.2fs",
                  self.dbstate.db.get_family_from_handle(center).get_gramps_id(),
                  len(self.nodes), len(self.edges), built - started,
                  time.perf_counter() - built)
        people = sum(1 for n in self.nodes.values() if n.kind == "Person")
        text = _("%(people)d people, %(families)d families") % {
            "people": people, "families": len(self.nodes) - people}
        if self.cut_short:
            text += " " + _("(stopped at the limit)")
        self.status.set_text(text)
        self.show_details()
        self.fit()

    # -- the graph -------------------------------------------------------
    def build(self, center, degrees, limit):
        """Families within degrees steps of center, with their partners and
        children. Stops adding families once limit nodes are reached."""
        db = self.dbstate.db
        self.cut_short = False
        seen = {center: 0}
        queue = deque([center])
        while queue:
            handle = queue.popleft()
            family = db.get_family_from_handle(handle)
            if family is None:
                continue
            degree = seen[handle]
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
                break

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
        node.tip = node.label

    def layout(self):
        """Force directed: each line a spring of length EDGE, every pair
        of dots pushing apart, a slight pull to the middle. Starts from
        rings around the Active Family, by steps, so it settles the same
        way each time."""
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
            points = spring_numpy(numpy, points, pairs, fixed)
        else:
            points = spring_python(points, pairs, fixed)
        cx, cy = points[start]
        for node, (x, y) in zip(nodes, points):
            node.x, node.y = x - cx, y - cy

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
        return fixed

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
                ("unknown", _("Unknown or other sex")), ("family", _("Families")))

    def preference_color(self, sex):
        """The living border color of Preferences > Colors for a sex."""
        try:
            return config.get("colors.border-%s-alive" % sex)[config.get("colors.scheme")]
        except Exception:  # pylint: disable=broad-except
            return "#808080"

    @staticmethod
    def hex_of(rgba):
        return "#%02X%02X%02X" % tuple(round(v * 255) for v in
                                       (rgba.red, rgba.green, rgba.blue))

    def shown_color(self, key):
        """The color in use for key, as #RRGGBB."""
        rgba = Gdk.RGBA()
        own = CONFIG.get("colors.%s" % key)
        if own and rgba.parse(own):
            return self.hex_of(rgba)
        return "#39FF14" if key == "family" else self.preference_color(key)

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
        # The rest of the legend: a drawn sample of each line and mark, with
        # what it means. Gramps lays out the page from option_dict, so these
        # rows go there too, with no option behind them.
        for kind, label, text in (
                ("parents", _("Double line"),
                 _("From the Active Family to a partner's parents' family; "
                   "the partner sits halfway (father at 11 o'clock, mother at 1)")),
                ("children", _("Dashed line"),
                 _("From the Active Family to each child, eldest near 11 "
                   "o'clock, counterclockwise")),
                ("spouses", _("Dotted line"),
                 _("From a partner to their family with another spouse")),
                ("bold", _("Bold line"),
                 _("To a child's spouse (an in-law), to a partner's other "
                   "spouse, and up through the direct ancestors")),
                ("thin", _("Thin line"), _("Every other partner and child")),
                ("ring", _("Ring"),
                 _("Highlights the Active Family, the Active Person and the "
                   "node under the pointer"))):
            row = Gtk.Box(spacing=8)
            # Room from the labels on the left, and above the first row,
            # to set the legend apart from the colors
            row.set_margin_start(6)
            row.set_margin_top(10 if kind == "parents" else 0)
            sample = Gtk.DrawingArea()
            sample.set_size_request(48, 18)
            sample.connect("draw", self.cb_draw_sample, kind)
            row.pack_start(sample, False, False, 0)
            row.pack_start(Gtk.Label(label=text, xalign=0, wrap=True,
                                     max_width_chars=50), False, False, 0)
            self.option_dict[label] = [row, None]
            self.option_order.append(label)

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

    def save_options(self):
        """Keep the chosen colors. A person color equal to the Preferences
        color is kept empty, so it follows Preferences later."""
        changed = False
        for key, label in self.color_options():
            if label not in self.option_dict or self.option_dict[label][1] is None:
                continue
            value = self.get_option(label).get_value()
            if key != "family" and value.upper() == self.preference_color(key).upper():
                value = ""
            if value != CONFIG.get("colors.%s" % key):
                CONFIG.set("colors.%s" % key, value)
                changed = True
        if changed:
            save_config()

    def save_update_options(self, widget=None):
        self.save_options()
        self.area.queue_draw()  # the same graph, in the new colors

    def family_color(self):
        rgba = Gdk.RGBA()
        if not rgba.parse(CONFIG.get("colors.family") or ""):
            rgba.parse("#39FF14")
        return rgba

    def color(self, node):
        """The dot color: the color of the person's sex in FamilyNetwork.ini,
        else the border color in Preferences > Colors (the living one: many
        schemes make every dead person black); None for a family."""
        if node.kind == "Family":
            return None
        scheme = config.get("colors.scheme")
        sex = {Person.MALE: "male", Person.FEMALE: "female"}.get(node.sex, "unknown")
        rgba = Gdk.RGBA()
        own = CONFIG.get("colors.%s" % sex)
        if own and rgba.parse(own):
            return rgba
        try:
            rgba.parse(config.get("colors.border-%s-alive" % sex)[scheme])
        except Exception:  # pylint: disable=broad-except
            return None
        return rgba

    def screen(self, node):
        return node.x * self.scale + self.tx, node.y * self.scale + self.ty

    def cb_draw(self, area, cr):
        fg = area.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        if not self.nodes:
            return False
        if self.need_fit:
            self.fit()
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
        for node in self.nodes.values():
            x, y = self.screen(node)
            active = node.handle in (self.center, active_person)
            if node.kind == "Family":  # a neon green square, outlined
                size = FAMILY * (1.4 if active else 1.0)
                cr.rectangle(x - size, y - size, size * 2, size * 2)
                square = self.family_color()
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
        styled = {}
        for person, family, kind in self.edges:
            if family == center or person not in partners:
                continue
            if kind == "child":
                styled.setdefault((center, family), "parents")
            else:
                styled[(person, family)] = "spouses"
        for child in children:
            styled[(center, child)] = "children"
        return styled

    def fit(self):
        """Show the whole graph, no more than twice full size."""
        if not self.nodes:
            self.area.queue_draw()
            return
        alloc = self.area.get_allocation()
        self.need_fit = alloc.width < 50 or alloc.height < 50
        if self.need_fit:
            return  # not laid out yet: cb_draw fits it
        xs = [n.x for n in self.nodes.values()]
        ys = [n.y for n in self.nodes.values()]
        margin = 20
        self.scale = min((alloc.width - 2 * margin) / max(1, max(xs) - min(xs)),
                         (alloc.height - 2 * margin) / max(1, max(ys) - min(ys)), 2.0)
        self.tx = alloc.width / 2 - (max(xs) + min(xs)) / 2 * self.scale
        self.ty = alloc.height / 2 - (max(ys) + min(ys)) / 2 * self.scale
        self.area.queue_draw()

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
        area.grab_focus()
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            self.press = (event.x, event.y, self.tx, self.ty)
            self.dragged = False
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
            self.tx, self.ty = tx + event.x - x, ty + event.y - y
            self.area.queue_draw()
        return True

    def cb_release(self, _area, event):
        if event.button != 1 or self.press is None:
            return False
        self.press = None
        if self.dragged:
            return True
        node = self.node_at(event.x, event.y)
        if node is not None:
            # A family re-centers the graph; a person is marked
            self.uistate.set_active(node.handle, node.kind)
            if node.kind == "Person":
                self.area.queue_draw()
        return True

    def cb_scroll(self, _area, event):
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
        self.area.queue_draw()
        return True

    # -- the details below the graph ---------------------------------------
    def show_details(self):
        db = self.dbstate.db if self.dbstate.is_open() else None
        family = person = None
        if db is not None:
            family = find_object(db.get_family_from_handle, self.center)
            person = find_object(db.get_person_from_handle, self.get_active("Person"))
        self.details["family"].set_text(self.family_text(family) if family else "")
        self.details["person"].set_text(self.person_text(person) if person else "")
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

def spring_numpy(numpy, points, pairs, fixed=None, rounds=300):
    """The force directed layout, all pairs at once with numpy. fixed:
    {index: (x, y)} that stay where they are. Stops early once nothing
    moves more than half a unit."""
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
    for _round in range(rounds):
        dx = numpy.subtract.outer(x, x)
        dy = numpy.subtract.outer(y, y)
        dist2 = dx * dx + dy * dy + 0.01
        # Dots push apart only when near, so families keep together
        factor = numpy.where(dist2 < reach2, EDGE * EDGE / dist2, 0.0)
        push_x = (dx * factor).sum(1) - x * 0.01  # and a slight pull
        push_y = (dy * factor).sum(1) - y * 0.01  # to the middle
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
    for _round in range(rounds):
        push = [[-x * 0.01, -y * 0.01] for x, y in pos]
        for i in range(count):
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
