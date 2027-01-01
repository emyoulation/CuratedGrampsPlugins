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
Family Network 3D: the Family Network graph, with time as the third
dimension. The floor is the layout of Family Network; each person stands on
it as an upright line from birth up to death, the distant past at the
bottom.
Each family is a square at the marriage, joined to its partners at that
year and to each child at the child's birth.

It starts seen from above, where it looks and works as the flat graph.
Ctrl and dragging turns it around the dot pointed at; from the side it is a
timeline.

Draft. Built on the Family Network gramplet (its layout, colors, Details,
lock and menus), which must be installed. Drawn with Cairo, without
perspective, so the decades stay level and evenly spaced.
"""

import datetime
import logging
import math
import os
import shutil
import sys

import gi

gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, PangoCairo

from gramps.gen.config import config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.utils.alive import probably_alive
from gramps.gen.utils.db import (
    get_birth_or_fallback, get_death_or_fallback, get_marriage_or_fallback)

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".FamilyNetwork3D")


def load_family_network():
    """The module of the Family Network addon. Gramps loads a gramplet only
    when it is shown, so ask for it here."""
    module = sys.modules.get("FamilyNetwork")
    if module is None or not hasattr(module, "FamilyNetwork"):
        from gramps.gen.plug import BasePluginManager

        manager = BasePluginManager.get_instance()
        pdata = manager.get_plugin("FamilyNetwork")
        module = manager.load_plugin(pdata) if pdata else None
    if module is None or not hasattr(module, "spread_people"):
        raise ImportError("Family Network 3D needs the Family Network addon, "
                          "version 0.0.5 or later")
    return module


flat = load_family_network()

# -- settings: FamilyNetwork3D.ini next to this module ----------------------
# The colors and the height of Details are those of Family Network.
PLUGIN_ID = "FamilyNetwork3D"
SCHEMA_VERSION = "1"
CONFIG = config.register_manager(PLUGIN_ID, __file__, use_plugins_path=False)
CONFIG.register("graph.degrees", 1)


def load_config():
    """Load the .ini when it is this plugin's and of this version; else keep
    the defaults and set the file aside as .bak."""
    path = CONFIG.filename
    if not os.path.exists(path):
        return
    meta = flat.read_meta_block(path)
    if (meta.get("plugin_id"), meta.get("schema_version")) == (PLUGIN_ID, SCHEMA_VERSION):
        CONFIG.load()
        return
    LOG.warning("%s is not compatible: defaults used, old file kept as .bak", path)
    try:
        shutil.copy2(path, path + ".bak")
    except OSError as err:
        LOG.warning("no .bak made: %s", err)


def save_config():
    try:
        CONFIG.save(comments=["[meta]", "plugin_id='%s'" % PLUGIN_ID,
                              "schema_version='%s'" % SCHEMA_VERSION])
    except OSError as err:
        LOG.warning("settings not saved: %s", err)


load_config()

YEAR = 1.5  # height of a year, in the units of the floor
GENERATION = 28  # years from parent to child, to estimate a missing birth
LIFE = 60  # years, to estimate a missing birth or death
WIDTH = 3.0  # of a life line, in pixels
THIN = 1.2  # of its estimated years; dashes are for the lines to the children
MARGIN = 48  # pixels around the graph, with room for the decade labels
DIM = 0.15  # opacity of what is unrelated to the dot pointed at
# Degrees around the upright axis (the years), above the horizon, and around
# the line of sight. Tilted looks from behind the parents, so that they stand
# in front and below, not hidden behind their descendants.
VIEWS = {"top": (0.0, 90.0, 0.0), "tilted": (150.0, 25.0, 0.0), "side": (0.0, 0.0, 0.0)}
PER_PIXEL = 0.4  # degrees turned for each pixel dragged
PER_NOTCH = 5  # degrees rolled for each notch of the wheel


def year_of(event):
    """The year of an event with its fraction, in the Gregorian calendar
    whatever the calendar of the date; None without a usable date."""
    day = event.get_date_object().get_sort_value() if event else 0
    return 1 + (day - 1721426) / 365.2425 if day > 0 else None


def this_year():
    today = datetime.date.today()
    return today.year + (today.timetuple().tm_yday - 1) / 365.25


def mean(values):
    return sum(values) / len(values)


class Life:
    """The years of a person."""

    def __init__(self):
        self.birth = self.death = None
        self.birth_known = self.death_known = False
        self.dead = False  # a death is recorded, with or without a date
        self.living = False
        self.sure = None  # known to have lived until this year


class FamilyNetwork3D(flat.FamilyNetwork):
    """Family Network, with the years as the third dimension."""

    def init(self):
        self.lives = {}  # person handle -> Life
        self.weddings = {}  # family handle -> (year, known)
        self.undated = False  # no date at all: the years mean nothing
        self.middle = (0.0, 0.0, 1900.0)  # x, y, year the graph turns around
        self.half = (1.0, 1.0, 1.0)  # half the size of the box around it
        self.turn, self.tilt, self.roll = VIEWS["top"]
        self.pivot = None  # (x, y, turn, tilt, node) while turning with Ctrl
        self.turned = False  # the pointer moved enough to turn
        self.wait_ctrl = False  # turned with a button: no more until Ctrl is up
        self.last = None  # the node pointed at last, to turn around
        super().init()
        # Steps has its own setting here, 1 at first
        self.spin.handler_block_by_func(self.cb_degrees)
        self.spin.set_value(max(1, min(3, CONFIG.get("graph.degrees"))))
        self.spin.handler_unblock_by_func(self.cb_degrees)
        row = Gtk.Box(spacing=6)
        row.set_border_width(2)
        label = Gtk.Label(label=_("View from:"))
        controls = _("Ctrl and drag: turn around the dot pointed at.\n"
                     "Ctrl and wheel: roll.\nDrag: move.\nWheel: zoom.")
        label.set_tooltip_text(controls)
        # The same over an empty spot of the graph, once the pointer rests
        self.controls = controls
        self.area.set_has_tooltip(True)
        self.area.connect("query-tooltip", self.cb_controls_tip)
        row.pack_start(label, False, False, 0)
        for key, label, tip in (
                ("top", _("Top"), _("From above: the flat Family Network graph")),
                ("tilted", _("Tilted"), _("Partly from above")),
                ("side", _("Side"), _("From the side: a timeline"))):
            button = Gtk.Button(label=label)
            button.set_tooltip_text(tip)
            button.connect("clicked", self.cb_view, key)
            row.pack_start(button, False, False, 0)
        row.show_all()
        bar = self.spin.get_parent()
        box = bar.get_parent()
        box.pack_start(row, False, False, 0)
        box.reorder_child(row, 1)
        self.area.add_events(Gdk.EventMask.KEY_PRESS_MASK)
        self.area.connect("key-press-event", self.cb_key)
        # Ctrl and dragging on a row of Details turns around its dot. The
        # headings of the first two are buttons already (see cb_toggle_lock
        # and cb_person_row).
        for key, value in self.details.items():
            value.connect("button-press-event", self.cb_row_press, key)
            value.connect("motion-notify-event", self.cb_row_motion)
            value.connect("button-release-event", self.cb_row_release)
        for heading in (self.lock_toggle, self.person_mark.get_parent().get_parent()):
            heading.add_events(Gdk.EventMask.BUTTON_RELEASE_MASK
                               | Gdk.EventMask.BUTTON1_MOTION_MASK)
            heading.connect("motion-notify-event", self.cb_row_motion)
            heading.connect("button-release-event", self.cb_row_release)

    def cb_degrees(self, spin):
        CONFIG.set("graph.degrees", int(spin.get_value()))
        save_config()
        self.update()

    # -- the years ---------------------------------------------------------
    @staticmethod
    def blank():
        """The years too belong to one graph: see main in Family Network."""
        return dict(flat.FamilyNetwork.blank(), lives={}, weddings={}, undated=False,
                    middle=(0.0, 0.0, 1900.0), half=(1.0, 1.0, 1.0), last=None)

    def main(self):
        self.pivot = None
        return super().main()

    def layout_steps(self):
        yield from super().layout_steps()
        yield from self.place_in_time()

    def place_in_time(self):
        """The years of each person and family in the graph. Missing ones are
        estimated from the nearest relatives in the graph. A generator:
        yields the share of the whole graph done so far."""
        db = self.dbstate.db
        now = this_year()
        partners, children, own, born_in = {}, {}, {}, {}
        for person, family, kind in self.edges:
            if kind == "parent":
                partners.setdefault(family, []).append(person)
                own.setdefault(person, []).append(family)
            else:
                children.setdefault(family, []).append(person)
                born_in.setdefault(person, []).append(family)
        lives, weddings = {}, {}
        for handle, node in self.nodes.items():
            yield 0.9
            if node.kind == "Family":
                family = db.get_family_from_handle(handle)
                year = year_of(get_marriage_or_fallback(db, family))
                weddings[handle] = (year, year is not None)
                continue
            life = lives[handle] = Life()
            person = db.get_person_from_handle(handle)
            life.birth = year_of(get_birth_or_fallback(db, person))
            life.birth_known = life.birth is not None
            death = get_death_or_fallback(db, person)
            life.dead = death is not None or person.get_death_ref() is not None
            life.death = year_of(death)
            life.death_known = life.death is not None

        def births(handles):
            return [lives[h].birth for h in handles if lives[h].birth is not None]

        def guess(handle):
            """A birth year from the closest relatives with one so far."""
            found = births([s for f in born_in.get(handle, ())
                            for s in children.get(f, ()) if s != handle])
            if found:
                return mean(found)
            found = births([s for f in own.get(handle, ())
                            for s in partners.get(f, ()) if s != handle])
            if found:
                return mean(found)
            found = births([c for f in own.get(handle, ()) for c in children.get(f, ())])
            if found:
                return min(found) - GENERATION
            found = [weddings[f][0] for f in own.get(handle, ()) if weddings[f][1]]
            if found:
                return min(found) - 25
            found = births([p for f in born_in.get(handle, ()) for p in partners.get(f, ())])
            if found:
                return mean(found) + GENERATION
            found = [weddings[f][0] for f in born_in.get(handle, ()) if weddings[f][1]]
            if found:
                return min(found) + 2
            return lives[handle].death - LIFE if lives[handle].death_known else None

        self.undated = False
        missing = [h for h in lives if lives[h].birth is None]
        while missing:
            # A round uses only the rounds before, so the nearest known
            # dates count, whatever the order of the people
            found = {h: guess(h) for h in missing}
            found = {h: year for h, year in found.items() if year is not None}
            if not found:
                # No date anywhere in the graph: any year will do as a start
                self.undated = True
                found = {missing[0]: 1900.0}
            for handle, year in found.items():
                life = lives[handle]
                life.birth = min(year, life.death if life.death_known else now)
            missing = [h for h in missing if h not in found]

        for handle, (year, known) in list(weddings.items()):
            if known:
                continue
            born = births(children.get(handle, ()))
            adults = births(partners.get(handle, ()))
            year = (min(born) - 1 if born else max(adults) + 25 if adults else 1900.0)
            ends = [lives[p].death for p in partners.get(handle, ()) if lives[p].death_known]
            weddings[handle] = (min([year, now] + ends), False)

        oldest = config.get("behavior.max-age-prob-alive")
        for handle, life in lives.items():
            yield 0.95
            if life.death_known:
                life.sure = life.death
                continue
            facts = [life.birth] + births(
                [c for f in own.get(handle, ()) for c in children.get(f, ())
                 if lives[c].birth_known])
            facts += [weddings[f][0] for f in own.get(handle, ()) if weddings[f][1]]
            life.sure = min(now, max(facts))
            if (not life.dead and not self.undated and life.birth > now - oldest
                    and probably_alive(db.get_person_from_handle(handle), db)):
                life.living = True
                life.death = life.sure = now
            else:
                life.death = min(now, max(life.birth + LIFE, life.sure))
        self.lives, self.weddings = lives, weddings
        self.measure()

    def measure(self):
        """The box around the graph, its years in whole decades."""
        if not self.nodes:
            return
        xs = [n.x for n in self.nodes.values()]
        ys = [n.y for n in self.nodes.values()]
        years = [y for life in self.lives.values() for y in (life.birth, life.death)]
        years += [year for year, _known in self.weddings.values()]
        first = math.floor(min(years) / 10) * 10
        last = max(first + 10, math.ceil(max(years) / 10) * 10)
        self.middle = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (first + last) / 2)
        self.half = ((max(xs) - min(xs)) / 2 + 15, (max(ys) - min(ys)) / 2 + 15,
                     (last - first) / 2)

    # -- from years and floor to the screen --------------------------------
    def from_above(self):
        """Seen from straight above, not turned: as Family Network."""
        return (self.turn, self.tilt, self.roll) == VIEWS["top"]

    def project(self, x, y, year):
        """(right, down, near) before zoom, of a place on the floor in a
        year, as seen now."""
        turn, tilt, roll = (math.radians(a) for a in (self.turn, self.tilt, self.roll))
        x, y = x - self.middle[0], y - self.middle[1]
        up = (year - self.middle[2]) * YEAR  # the distant past at the bottom
        right = x * math.cos(turn) - y * math.sin(turn)
        front = x * math.sin(turn) + y * math.cos(turn)
        down = front * math.sin(tilt) - up * math.cos(tilt)
        return (right * math.cos(roll) - down * math.sin(roll),
                right * math.sin(roll) + down * math.cos(roll),
                front * math.cos(tilt) + up * math.sin(tilt))

    def place(self, x, y, year):
        """(x, y, near) in pixels."""
        right, down, near = self.project(x, y, year)
        return right * self.scale + self.tx, down * self.scale + self.ty, near

    def year_shown(self, node):
        """The year of the mark of a node: the marriage, or the birth."""
        if node.kind == "Family":
            return self.weddings[node.handle][0]
        return self.lives[node.handle].birth

    def screen(self, node):
        return self.place(node.x, node.y, self.year_shown(node))[:2]

    def fit(self):
        """Show the whole box around the graph."""
        if not self.nodes:
            self.area.queue_draw()
            return
        if self.lives.keys() | self.weddings.keys() != self.nodes.keys():
            for _share in self.place_in_time():
                pass  # a person alone, who has no layout
        self.measure()  # dots can have been moved by hand
        if self.from_above():
            super().fit()
            return
        self.on_resize = "fit"
        alloc = self.area.get_allocation()
        self.need_fit = alloc.width < 50 or alloc.height < 50
        if self.need_fit:
            return  # not laid out yet: cb_draw fits it
        mx, my, middle = self.middle
        hx, hy, years = self.half
        corners = [self.project(mx + i * hx, my + j * hy, middle + k * years)
                   for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        wide = max(c[0] for c in corners)
        high = max(c[1] for c in corners)
        self.scale = max(0.05, min(
            (alloc.width - 2 * min(MARGIN, alloc.width / 5)) / (2 * wide),
            (alloc.height - 24) / (2 * high), 3.0))
        self.center_graph()

    def center_graph(self):
        """The box turns around its middle, so that goes in the middle."""
        alloc = self.area.get_allocation()
        self.tx, self.ty = alloc.width / 2, alloc.height / 2
        self.area.queue_draw()

    # -- turning -------------------------------------------------------------
    def rotate(self, turn, tilt, roll, node):
        """Turn to these angles; node stays where it is on the screen."""
        before = self.screen(node) if node is not None else (0, 0)
        self.turn, self.tilt, self.roll = (
            180 - (180 - angle) % 360 for angle in (turn, tilt, roll))
        if node is not None:
            after = self.screen(node)
            self.tx += before[0] - after[0]
            self.ty += before[1] - after[1]
        self.on_resize = None  # the zoom and the place are the user's now
        self.area.queue_draw()

    def turning_node(self, node=None):
        """What to turn around: node, or the one pointed at last, or the
        family in the middle."""
        for one in (node, self.last, self.nodes.get(self.center)):
            if one is not None and self.nodes.get(one.handle) is one:
                return one
        return next(iter(self.nodes.values()), None)

    def start_turning(self, x, y, node):
        self.pivot = (x, y, self.turn, self.tilt, self.turning_node(node))
        self.turned = False

    def turn_to(self, x, y, slack):
        """The pointer moved to (x, y) while turning: left and right turn
        around the years, up and down tilt."""
        x0, y0, turn, tilt, node = self.pivot
        dx, dy = x - x0, y - y0
        if not self.turned:
            if abs(dx) + abs(dy) <= slack:
                return
            self.turned = True
            self.pivot = (x, y, turn, tilt, node)  # no jump by the slack
            self.hover = self.last = node  # ringed, and in Details
            self.show_details()
            return
        self.rotate(turn - dx * PER_PIXEL, tilt + dy * PER_PIXEL, self.roll, node)

    def cb_view(self, _button, key):
        self.turn, self.tilt, self.roll = VIEWS[key]
        self.pivot = None
        self.fit()

    def cb_key(self, _area, event):
        """The arrow keys turn and tilt the graph."""
        steps = {Gdk.KEY_Left: (-5, 0), Gdk.KEY_Right: (5, 0),
                 Gdk.KEY_Up: (0, -5), Gdk.KEY_Down: (0, 5)}
        if event.keyval not in steps or not self.nodes:
            return False
        turn, tilt = steps[event.keyval]
        self.rotate(self.turn + turn, self.tilt + tilt, self.roll, self.turning_node())
        return True

    def cb_scroll(self, area, event):
        """The wheel zooms; with Ctrl it rolls the graph around the line of
        sight, the third axis."""
        if not event.state & Gdk.ModifierType.CONTROL_MASK or not self.nodes:
            return super().cb_scroll(area, event)
        if self.busy_id:
            return True
        if event.direction == Gdk.ScrollDirection.SMOOTH:
            _ok, _dx, dy = event.get_scroll_deltas()
        else:
            dy = {Gdk.ScrollDirection.UP: -1, Gdk.ScrollDirection.DOWN: 1}.get(
                event.direction, 0)
        if dy:
            node = self.turning_node(self.pivot[4] if self.pivot else
                                     self.node_at(event.x, event.y))
            self.rotate(self.turn, self.tilt, self.roll + dy * PER_NOTCH, node)
            self.pivot = None  # the pointer can shake a little meanwhile
        return True

    # -- turning from a row of Details ---------------------------------------
    def cb_row_press(self, _widget, event, key):
        if (event.button != 1 or not event.state & Gdk.ModifierType.CONTROL_MASK
                or self.busy_id or not self.nodes):
            return False
        handle = {"family": self.center, "person": self.get_active("Person")}.get(key)
        node = self.nodes.get(handle) if handle else self.hover
        self.start_turning(event.x_root, event.y_root, node)
        return True

    def cb_row_motion(self, _widget, event):
        if self.pivot is None:
            return False
        self.turn_to(event.x_root, event.y_root, 4)
        return True

    def cb_row_release(self, _widget, _event):
        turning, self.pivot = self.pivot, None
        return turning is not None

    def cb_toggle_lock(self, widget, event):
        return (self.cb_row_press(widget, event, "family")
                or super().cb_toggle_lock(widget, event))

    def cb_person_row(self, widget, event):
        return (self.cb_row_press(widget, event, "person")
                or super().cb_person_row(widget, event))

    # -- the pointer ---------------------------------------------------------
    def node_at(self, x, y):
        """The family square or life line under the pointer; of several, a
        square first, then the closest, then the one in front."""
        best, best_key = None, None
        for node in self.nodes.values():
            if node.kind == "Family":
                sx, sy, near = self.place(node.x, node.y, self.weddings[node.handle][0])
                distance, reach = math.hypot(sx - x, sy - y), flat.FAMILY + 3
            else:
                life = self.lives[node.handle]
                x1, y1, near = self.place(node.x, node.y, life.birth)
                x2, y2, _near = self.place(node.x, node.y, life.death)
                length = (x2 - x1) ** 2 + (y2 - y1) ** 2
                along = ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / length if length else 0
                along = max(0.0, min(1.0, along))
                distance = math.hypot(x1 + along * (x2 - x1) - x, y1 + along * (y2 - y1) - y)
                reach = flat.DOT + 4
            if distance > reach:
                continue
            key = (node.kind != "Family", round(distance / 2), -near)
            if best is None or key < best_key:
                best, best_key = node, key
        return best

    def cb_press(self, area, event):
        if self.busy_id:
            return True  # still busy: see busy() in Family Network
        if (event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS
                and event.state & Gdk.ModifierType.CONTROL_MASK):
            area.grab_focus()
            if self.nodes:
                self.start_turning(event.x, event.y, self.node_at(event.x, event.y))
            return True
        self.pivot = None
        if event.button == 3 and not self.from_above():
            node = self.node_at(event.x, event.y)
            if node is not None and event.type == Gdk.EventType.BUTTON_PRESS:
                self.node_menu(node, event)
            return True
        result = super().cb_press(area, event)
        if not self.from_above():
            self.grabbed = None  # dots are moved by hand only from above
        return result

    def cb_motion(self, area, event):
        held = event.state & Gdk.ModifierType.CONTROL_MASK
        if self.press is None and held and self.nodes and not self.busy_id:
            # Ctrl turns the graph, with or without the mouse button
            button = event.state & Gdk.ModifierType.BUTTON1_MASK
            if self.pivot is None:
                if not self.wait_ctrl:
                    self.start_turning(event.x, event.y, self.node_at(event.x, event.y))
            else:
                self.turn_to(event.x, event.y, 4 if button else 8)
            return True
        if self.press is None:
            self.pivot, self.wait_ctrl = None, False
        result = super().cb_motion(area, event)
        if self.hover is not None:
            self.last = self.hover
        return result

    def cb_release(self, area, event):
        if self.pivot is not None:
            # Turned with the button: keep still until Ctrl is let go too
            self.pivot, self.wait_ctrl = None, True
            return True
        return super().cb_release(area, event)

    def cb_controls_tip(self, _area, x, y, keyboard, tooltip):
        """How to turn the graph, while the pointer rests on no dot."""
        if (keyboard or not self.nodes or self.press is not None
                or self.pivot is not None or self.node_at(x, y) is not None):
            return False
        text = self.controls
        if self.from_above():
            text += "\n" + _("From above, drag a dot or a square: move it by hand.")
        tooltip.set_text(text)
        return True

    # -- drawing ---------------------------------------------------------------
    def related(self, node):
        """The handles to keep bright while pointing at node: for a family
        its members; for a person their families and the members of those."""
        if node is None:
            return None
        families = ({node.handle} if node.kind == "Family" else
                    {f for p, f, _k in self.edges if p == node.handle})
        return families | {node.handle} | {p for p, f, _k in self.edges if f in families}

    def cb_draw(self, area, cr):
        style = area.get_style_context()
        fg = style.get_color(Gtk.StateFlags.NORMAL)
        if getattr(self, "broken", None):
            self.draw_refusal(area, cr, fg)
            return False
        if not self.nodes or not (self.lives or self.weddings):
            return False
        if self.need_fit:
            self.fit()
        if self.from_above():
            return super().cb_draw(area, cr)
        self.drawn_in = area.get_toplevel()
        found, paper = style.lookup_color("theme_base_color")
        if not found:
            paper = Gdk.RGBA(1, 1, 1, 1)
        self.draw_graph(cr, fg, paper, area.get_allocated_width())
        return False

    def draw_graph(self, cr, fg, paper, width):
        self.draw_decades(cr, fg)
        # While turning, all of it stays bright
        bright = self.related(None if self.pivot else self.hover)
        active = {self.get_active("Person"),
                  self.get_active("Family") if self.locked else self.center}
        styled = self.line_styles()
        # Bold, as in the flat graph: the in-laws of the Active Family, and
        # a partner's other spouses
        children = {p for p, f, k in self.edges if f == self.center and k == "child"}
        homes = {f for p, f, k in self.edges
                 if p in children and k == "parent" and f != self.center}
        others = {to for (_from, to), style in styled.items() if style == "spouses"}
        bold = set(self.ancestry) | {
            (p, f) for p, f, k in self.edges if k == "parent"
            and (f in homes and p not in children or f in others)}
        # (shown, order, number, near, how to draw it, its arguments): first
        # what is dimmed, then from the back to the front
        things = []
        for person, family, kind in self.edges:
            node, home = self.nodes[person], self.nodes[family]
            year = self.weddings[family][0]
            start = self.place(home.x, home.y, year)
            end = self.place(node.x, node.y,
                             year if kind == "parent" else self.lives[person].birth)
            shown = bright is None or (person in bright and family in bright)
            style = self.link_style(person, family, kind, styled, bold)
            near = (start[2] + end[2]) / 2 - 0.1
            # Always before the square of its family, so the square is on top
            things.append((shown, min(near, start[2] - 0.1), len(things), near,
                           self.draw_link, (start, end, style)))
        for node in self.nodes.values():
            shown = bright is None or node.handle in bright
            ringed = node.handle in active or node is self.hover
            if node.kind == "Family":
                near = self.place(node.x, node.y, self.year_shown(node))[2]
                draw = self.draw_family
            else:
                life = self.lives[node.handle]
                near = self.place(node.x, node.y, (life.birth + life.death) / 2)[2]
                draw = self.draw_life
            things.append((shown, near, len(things), near, draw, (node, ringed)))
        things.sort(key=lambda thing: thing[:3])
        first = min(thing[3] for thing in things)
        last = max(thing[3] for thing in things)
        self.paper = paper
        for shown, _order, _number, near, draw, arguments in things:
            # What is further away is fainter, less so from above
            depth = (near - first) / (last - first) if last - first > 1 else 1.0
            fade = 0.5 * abs(math.cos(math.radians(self.tilt)))
            alpha = 1 - fade * (1 - depth) if shown else DIM
            draw(cr, fg, alpha, *arguments)
        if self.hover is not None:
            self.draw_name(cr, fg, paper, width, self.hover)

    def draw_decades(self, cr, fg):
        """A level line for each decade on the two walls behind the graph,
        with the year at the left end, and the outline of the floor."""
        mx, my, middle = self.middle
        hx, hy, years = self.half
        turn = math.radians(self.turn)
        level = math.cos(math.radians(self.tilt))
        # The walls behind: those on the far side for this turn
        bx = -hx if math.sin(turn) * level > 0 else hx
        by = -hy if math.cos(turn) * level > 0 else hy
        cr.set_dash([])
        cr.set_line_width(1)
        if abs(math.sin(math.radians(self.tilt))) > 0.05:
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.25)
            for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                cr.line_to(*self.place(mx + i * hx, my + j * hy, middle - years)[:2])
            cr.close_path()
            cr.stroke()
        high = YEAR * self.scale * abs(level)  # of a year
        if self.undated or high * 100 < 16:
            return  # no dates, or seen from above
        step = next(s for s in (10, 20, 50, 100) if high * s >= 16)
        year = math.ceil((middle - years) / step) * step
        while year <= middle + years:
            corners = [self.place(mx + x, my + y, year)[:2]
                       for x, y in ((bx, -by), (bx, by), (-bx, by))]
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.35 if year % 100 == 0 else 0.18)
            for corner in corners:
                cr.line_to(*corner)
            cr.stroke()
            layout = PangoCairo.create_layout(cr)
            layout.set_text(str(int(year)), -1)
            wide, tall = layout.get_pixel_size()
            x, y = min(corners)
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.9)
            cr.move_to(max(2, x - wide - 5), y - tall / 2)
            PangoCairo.show_layout(cr, layout)
            cr.new_path()  # else the next line starts at this label
            year += step

    def link_style(self, person, family, kind, styled, bold):
        """How the flat graph draws this line: a key of its LINE_STYLES, or
        "bold" or "thin"."""
        if family == self.center and kind == "child":
            return "children"
        if (person, family) in self.axis_edges:
            return "parents"
        return styled.get((person, family)) or ("bold" if (person, family) in bold else "thin")

    @staticmethod
    def draw_link(cr, fg, alpha, start, end, style):
        (x1, y1), (x2, y2) = start[:2], end[:2]
        offsets = (0,)
        if style in flat.LINE_STYLES:
            color, dash, _text = flat.LINE_STYLES[style]
            cr.set_source_rgba(*color, alpha)
            cr.set_dash(dash)
            cr.set_line_width(2.2)
            if style == "parents":  # a double line
                offsets = (-2, 2)
                cr.set_line_width(1.2)
        else:
            cr.set_source_rgba(fg.red, fg.green, fg.blue,
                               (0.6 if style == "bold" else 0.4) * alpha)
            cr.set_dash([])
            cr.set_line_width(2.2 if style == "bold" else 0.8)
        length = math.hypot(x2 - x1, y2 - y1) or 1
        ox, oy = -(y2 - y1) / length, (x2 - x1) / length
        for offset in offsets:
            cr.move_to(x1 + ox * offset, y1 + oy * offset)
            cr.line_to(x2 + ox * offset, y2 + oy * offset)
        cr.stroke()
        cr.set_dash([])

    def draw_life(self, cr, fg, alpha, node, ringed):
        """A line from birth to death: thick while known, thin where a
        year is estimated. A dot at the birth; at the end a short bar for a
        death, or an open ring for someone probably living."""
        life = self.lives[node.handle]
        color = self.color(node) or fg
        x1, y1 = self.place(node.x, node.y, life.birth)[:2]
        x2, y2 = self.place(node.x, node.y, life.death)[:2]
        x3, y3 = self.place(node.x, node.y, life.sure)[:2]
        if not life.birth_known:
            x3, y3 = x1, y1  # thin from the start
        cr.set_source_rgba(color.red, color.green, color.blue, alpha)
        cr.set_line_width(WIDTH * (1.8 if ringed else 1.0))
        cr.set_dash([])
        cr.move_to(x1, y1)
        cr.line_to(x3, y3)
        cr.stroke()
        cr.set_line_width(THIN * (1.8 if ringed else 1.0))
        cr.move_to(x3, y3)
        cr.line_to(x2, y2)
        cr.stroke()
        cr.set_dash([])
        length = math.hypot(x2 - x1, y2 - y1)
        if length > 10:  # not from above, where the ends coincide
            along, across = (x2 - x1) / length, (y2 - y1) / length
            cr.set_line_width(2)
            if life.living:
                cr.arc(x2 + along * flat.DOT, y2 + across * flat.DOT, flat.DOT,
                       0, 2 * math.pi)
                cr.stroke()
            elif life.death_known:
                cr.move_to(x2 - across * 5, y2 + along * 5)
                cr.line_to(x2 + across * 5, y2 - along * 5)
                cr.stroke()
        size = flat.DOT * (1.8 if ringed else 1.0)
        cr.arc(x1, y1, size, 0, 2 * math.pi)
        cr.fill()
        if ringed:
            self.draw_ring(cr, fg, alpha, x1, y1, size + 2.5)

    def draw_family(self, cr, fg, alpha, node, ringed):
        x, y = self.screen(node)
        size = flat.FAMILY * (1.4 if ringed or node.handle == self.center else 1.0)
        # By family type, from the Family Network version that has it on
        color = (self.family_color(node) if hasattr(flat, "FAMILY_TYPES")
                 else self.family_color())
        if self.locked and node.handle == self.center:
            self.draw_padlock(cr, x, y, size, color)
        else:
            cr.set_dash([])
            cr.rectangle(x - size, y - size, size * 2, size * 2)
            # On the plain ground, or its lines show through a faint square
            cr.set_source_rgb(self.paper.red, self.paper.green, self.paper.blue)
            cr.fill_preserve()
            cr.set_source_rgba(color.red, color.green, color.blue, alpha)
            cr.fill_preserve()
            cr.set_source_rgba(0, 0, 0, 0.6 * alpha)
            cr.set_line_width(1)
            cr.stroke()
        if ringed:
            self.draw_ring(cr, fg, alpha, x, y, size * 1.42 + 2.5)

    @staticmethod
    def draw_ring(cr, fg, alpha, x, y, size):
        cr.set_source_rgba(fg.red, fg.green, fg.blue, alpha)
        cr.set_line_width(1.5)
        cr.arc(x, y, size, 0, 2 * math.pi)
        cr.stroke()

    def draw_name(self, cr, fg, paper, width, node):
        """The name and years beside the dot pointed at, on a plain ground."""
        layout = PangoCairo.create_layout(cr)
        layout.set_text(node.label, -1)
        wide, tall = layout.get_pixel_size()
        x, y = self.screen(node)
        x = max(4, min(width - wide - 8, x + 14))
        y = max(4, y - tall - 10)
        cr.rectangle(x - 4, y - 2, wide + 8, tall + 4)
        cr.set_source_rgba(paper.red, paper.green, paper.blue, 0.92)
        cr.fill_preserve()
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.5)
        cr.set_line_width(1)
        cr.stroke()
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, layout)

    # -- the legend ------------------------------------------------------------
    def legend_rows(self):
        return super().legend_rows() + (
            ("life", _("Life line"), _("From birth (dot) to death (bar)")),
            ("living", _("Open ring"), _("Probably still living")),
            ("guess", _("Thin life line"), _("Estimated years: no birth or death date")))

    def cb_draw_sample(self, area, cr, kind):
        if kind not in ("life", "living", "guess"):
            return super().cb_draw_sample(area, cr, kind)
        fg = area.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        middle, end = area.get_allocated_height() / 2, area.get_allocated_width() - 8
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
        cr.set_line_width(THIN if kind == "guess" else WIDTH)
        cr.set_dash([])
        cr.move_to(6, middle)
        cr.line_to(end - (2 * flat.DOT if kind == "living" else 0), middle)
        cr.stroke()
        cr.set_dash([])
        cr.set_line_width(2)
        if kind == "life":
            cr.arc(6, middle, flat.DOT, 0, 2 * math.pi)
            cr.fill()
            cr.move_to(end, middle - 5)
            cr.line_to(end, middle + 5)
            cr.stroke()
        elif kind == "living":
            cr.arc(end - flat.DOT, middle, flat.DOT, 0, 2 * math.pi)
            cr.stroke()
        return False
