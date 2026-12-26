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

"""
Monkey patch: "Relative to home place" place formats, each with its own
Home Place, kept with the family tree.

Like the relative base path for media, a relative place format leaves out
what the home place already says. The place name is cut at the first
place in its hierarchy that is also in the home place hierarchy (the
lowest common place), and that place is kept:

    home:  2859 State Road (PA 388), Hickory township, Lawrence county, ...
    place: Laurel School District, Hickory township, Lawrence county, ...
    shown: Laurel School District, Hickory township

With "Show ⌂ for the shared places" also checked, the shared places are
replaced by a home symbol, and pointing at a place name that holds it
shows what it stands for:

    shown:   Neshannock Presbyterian Cemetery, Wilmington township ⌂
    tooltip: ⌂ = Lawrence county, Pennsylvania, USA, North America

A place that is itself part of the home place shows its own name.

Places are compared by handle, so two places with the same name stay
apart. A place with nothing in common with the home place is shown in
full. The rest of the format (levels, street, reverse) is applied to the
shortened list.

Pieces:
- PlaceDisplay.display: the relative step (only for formats marked
  relative that have a home place in the open tree, with automatic place
  titles on).
- PlaceFormat gets "relative" and "home_symbol" attributes, saved in
  place_formats.xml as extra attributes (older Gramps ignores them), and a
  "home_handle" that comes from the open tree.
- The place format editor gets "Relative to home place", a Home place
  chooser and "Show ⌂ for the shared places". Each relative format has its
  own home place, so several home places can be kept side by side.
- What travels with the tree (kept in the tree's own metadata, like the
  media base path): its relative formats with their home places, and the
  place format chosen in Preferences. When the tree is opened, missing
  formats are added and the tree's choice of format is restored.
  (Gramps XML export does not carry tree metadata.)
- Labels and list view cells that show ⌂ get a tooltip with the places
  it stands for.
"""

import logging
import os
import traceback
from time import perf_counter
import xml.dom.minidom

from gi.repository import GLib, Gtk, Pango

from gramps.gen.config import config
from gramps.gen.const import GRAMPS_LOCALE as glocale, PLACE_FORMATS
from gramps.gen.display import place as place_module
from gramps.gen.display.place import PlaceDisplay, PlaceFormat, displayer
from gramps.gen.errors import HandleError
from gramps.gen.lib import PlaceType
from gramps.gen.utils import location as location_module

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext
_core = glocale.translation.gettext  # strings Gramps already translates

LOG = logging.getLogger(".HomePlaceFormat")

# ------------------------------------------------------------------------
# Settings ("PR HomePlaceFormat.ini" in this folder)
# ------------------------------------------------------------------------
CONFIG = config.register_manager(
    "PR HomePlaceFormat", __file__, use_plugins_path=False
)
CONFIG.register("meta.plugin_id", "PR HomePlaceFormat")
CONFIG.register("meta.schema_version", 1)
# The symbol that stands for the shared places.
CONFIG.register("display.symbol", "\u2302")
CONFIG.load()

_STATE = {"uistate": None, "dbstate": None}
_HOME_CHAINS = {}  # (tree ID, home handle, date key) -> set of handles
_PLACE_CACHE = {}  # place handle -> Place, until a place changes
_EXPORTING = []  # not empty while an export runs: full place names then
# Shown place name -> the shared places its symbol stands for. Filled as
# names are made; read by the tooltips.
_SYMBOL_MEANINGS = {}


# Debug counters (--debug=.HomePlaceFormat logs them every second they change)
STATS = {"calls": 0, "relative": 0, "seconds": 0.0, "home_chains": 0}
_LAST = {"calls": 0}


def log_stats():
    if STATS["calls"] != _LAST["calls"]:
        LOG.debug(
            "place names: %d made in %.2f s (%d relative), home chains built: %d",
            STATS["calls"], STATS["seconds"], STATS["relative"], STATS["home_chains"],
        )
        _LAST["calls"] = STATS["calls"]
        for key in STATS:
            STATS[key] = 0 if key != "seconds" else 0.0
        _LAST["calls"] = 0
    return True


def caller_chain():
    frames = traceback.extract_stack()[:-2]
    names = [f.name for f in frames[-6:]]
    return " < ".join(reversed(names))


def symbol():
    return CONFIG.get("display.symbol") or "\u2302"

_get_name = getattr(location_module, "__get_name")
_get_latest_date = getattr(location_module, "__get_latest_date")


# ------------------------------------------------------------------------
# What travels with the tree (tree metadata)
# ------------------------------------------------------------------------
TREE_KEY = "pr-homeplaceformat"
_APPLYING = []  # set while tree settings are applied (no write back)


def db_open(db):
    return db is not None and db.is_open()


def write_tree_settings(db):
    """Keep the relative formats and the chosen format in the tree."""
    if not db_open(db) or getattr(db, "readonly", False) or _APPLYING:
        return
    formats = displayer.get_formats()
    active = config.get("preferences.place-format")
    stored = {
        "schema": 1,
        "active": formats[active].name if 0 <= active < len(formats) else "",
        "formats": [
            {
                "name": fmt.name,
                "levels": fmt.levels,
                "language": fmt.language,
                "street": fmt.street,
                "reverse": fmt.reverse,
                "homesymbol": getattr(fmt, "home_symbol", False),
                "home": getattr(fmt, "home_handle", None) or "",
            }
            for fmt in formats
            if getattr(fmt, "relative", False)
        ],
    }
    try:
        db._set_metadata(TREE_KEY, stored)
    except Exception:
        LOG.warning("could not save place format settings in the tree", exc_info=True)


def apply_tree_settings(db):
    """Load the tree's relative formats, home places and chosen format."""
    formats = displayer.get_formats()
    for fmt in formats:
        fmt.home_handle = None
    _HOME_CHAINS.clear()
    _SYMBOL_MEANINGS.clear()
    if not db_open(db):
        return
    try:
        stored = db._get_metadata(TREE_KEY, None)
    except Exception:
        LOG.warning("could not read place format settings from the tree", exc_info=True)
        stored = None
    if not isinstance(stored, dict):
        LOG.debug("tree %s: no place format settings saved in it", db.get_dbid())
        return
    _APPLYING.append(True)
    try:
        changed = False
        for item in stored.get("formats", []):
            name = item.get("name")
            if not name:
                continue
            fmt = next((f for f in formats if f.name == name), None)
            if fmt is None:
                fmt = PlaceFormat(name, ":", "", 0, False)
                formats.append(fmt)
                changed = True
            for attr, key in (("levels", "levels"), ("language", "language"),
                              ("street", "street"), ("reverse", "reverse")):
                if key in item and getattr(fmt, attr) != item[key]:
                    setattr(fmt, attr, item[key])
                    changed = True
            if not getattr(fmt, "relative", False):
                fmt.relative = True
                changed = True
            if getattr(fmt, "home_symbol", False) != bool(item.get("homesymbol")):
                fmt.home_symbol = bool(item.get("homesymbol"))
                changed = True
            fmt.home_handle = item.get("home") or None
        if changed:
            LOG.debug("tree settings changed the place formats; saving them")
            displayer.save_formats()
        names = [f.name for f in formats]
        active = stored.get("active")
        if active in names and config.get("preferences.place-format") != names.index(active):
            config.set("preferences.place-format", names.index(active))
        for fmt in formats:
            if getattr(fmt, "relative", False):
                home = get_place(db, fmt.home_handle)
                LOG.debug(
                    "tree %s: relative format '%s', home place %s%s",
                    db.get_dbid(), fmt.name,
                    "%s [%s]" % (home.get_name().get_value(), home.gramps_id)
                    if home else "(none)",
                    ", with the home symbol" if fmt.home_symbol else "",
                )
        LOG.debug("tree %s: place format chosen: '%s'", db.get_dbid(), active)
    finally:
        _APPLYING.clear()


def cb_place_format_chosen(*_args):
    """Preferences changed the place format: remember it in the tree."""
    dbstate = _STATE["dbstate"]
    if dbstate is not None:
        write_tree_settings(dbstate.db)


def get_place(db, handle):
    if not handle:
        return None
    try:
        return db.get_place_from_handle(handle)
    except HandleError:
        return None


# ------------------------------------------------------------------------
# Place hierarchy with handles (as gramps.gen.utils.location does it)
# ------------------------------------------------------------------------
def location_chain(db, place, date, lang=""):
    """[(name, type, handle), ...] from the place up, for this date."""
    visited = [place.handle]
    lines = [(_get_name(place, date, lang), place.get_type(), place.handle)]
    while True:
        handle = None
        for placeref in place.get_placeref_list():
            ref_date = placeref.get_date_object()
            if ref_date.is_empty() or date.match_exact(ref_date):
                handle = placeref.ref
                break
        if handle is None or handle in visited:
            break
        place = get_place(db, handle)
        if place is None:
            break
        visited.append(handle)
        lines.append((_get_name(place, date, lang), place.get_type(), handle))
    return lines


def home_places(db, home):
    """The home place and every place above it (all links, any date),
    read once, so the home chain for any date needs no database reads."""
    key = (db.get_dbid(), home.handle, "places")
    places = _HOME_CHAINS.get(key)
    if places is None:
        places, stack = {}, [home]
        while stack:
            place = stack.pop()
            if place.handle in places:
                continue
            places[place.handle] = place
            for placeref in place.get_placeref_list():
                parent = get_place(db, placeref.ref)
                if parent is not None:
                    stack.append(parent)
        _HOME_CHAINS[key] = places
    return places


def home_chain(db, home, date):
    """The handles of the home place chain for this date (in memory)."""
    places = home_places(db, home)
    key = (db.get_dbid(), home.handle, date.modifier, date.quality, date.dateval)
    chain = _HOME_CHAINS.get(key)
    if chain is not None:
        return chain
    if len(_HOME_CHAINS) > 5000:
        _HOME_CHAINS.clear()
        _HOME_CHAINS[(db.get_dbid(), home.handle, "places")] = places
    STATS["home_chains"] += 1
    chain, place = set(), home
    while place is not None and place.handle not in chain:
        chain.add(place.handle)
        handle = None
        for placeref in place.get_placeref_list():
            ref_date = placeref.get_date_object()
            if ref_date.is_empty() or date.match_exact(ref_date):
                handle = placeref.ref
                break
        place = places.get(handle)
    _HOME_CHAINS[key] = chain
    return chain


def cached_place(db, handle):
    """A place read once and kept until a place changes (enclosing
    places such as counties and states are read over and over)."""
    place = _PLACE_CACHE.get(handle)
    if place is None:
        place = get_place(db, handle)
        if place is not None:
            if len(_PLACE_CACHE) > 20000:
                _PLACE_CACHE.clear()
            _PLACE_CACHE[handle] = place
    return place


def parent_handle(place, date):
    for placeref in place.get_placeref_list():
        ref_date = placeref.get_date_object()
        if ref_date.is_empty() or date.match_exact(ref_date):
            return placeref.ref
    return None


def relative_list(db, place, date, lang, home_handle, use_symbol=False):
    """
    The place list for display, cut at the lowest place it shares with
    the home place (that place kept), and the names of the shared places.
    With use_symbol, the shared places become one symbol entry, unless
    the place is itself one of them. None when there is no home place.

    The walk up the hierarchy stops at the shared place, so the places
    above it are not read at all (they come from the home places kept in
    memory when the tooltip text needs them).
    """
    home = cached_place(db, home_handle)
    if home is None:
        return None
    if date is None:
        date = _get_latest_date(place)
    shared = home_chain(db, home, date)
    chain, visited = [], set()
    current = place
    while current is not None and current.handle not in visited:
        visited.add(current.handle)
        chain.append((_get_name(current, date, lang), current.get_type(), current.handle))
        if current.handle in shared:
            break
        current = cached_place(db, parent_handle(current, date))
    else:
        # nothing in common with the home place: the full name
        return [(name, ptype) for name, ptype, _h in chain], ""

    meaning = ""
    if use_symbol:
        places = home_places(db, home)
        names, above = [], places.get(chain[-1][2])
        seen = set()
        while above is not None and above.handle not in seen:
            seen.add(above.handle)
            names.append(_get_name(above, date, lang))
            above = places.get(parent_handle(above, date))
        meaning = ", ".join(names)
        if len(chain) > 1:
            chain = chain[:-1] + [(symbol(), chain[-1][1], None)]
    return [(name, ptype) for name, ptype, _h in chain], meaning


# ------------------------------------------------------------------------
# PlaceDisplay.display: the relative step, then the usual format steps
# ------------------------------------------------------------------------
def apply_format(pf, all_places):
    """The levels, street and reverse steps of PlaceDisplay.display."""
    index = place_module._find_populated_place(all_places)
    places = []
    for slice_ in pf.levels.split(","):
        parts = slice_.split(":")
        if len(parts) == 1:
            offset = place_module._get_offset(parts[0], index)
            if offset is not None:
                try:
                    places.append(all_places[offset])
                except IndexError:
                    pass
        elif len(parts) == 2:
            start = place_module._get_offset(parts[0], index)
            end = place_module._get_offset(parts[1], index)
            if start is None:
                places.extend(all_places[:end])
            elif end is None:
                places.extend(all_places[start:])
            else:
                places.extend(all_places[start:end])

    if pf.street:
        types = [item[1] for item in places]
        try:
            idx = types.index(PlaceType.NUMBER)
        except ValueError:
            idx = None
        if idx is not None and len(places) > idx + 1:
            if pf.street == 1:
                combined = (places[idx][0] + " " + places[idx + 1][0], places[idx + 1][1])
            else:
                combined = (places[idx + 1][0] + " " + places[idx][0], places[idx + 1][1])
            places = places[:idx] + [combined] + places[idx + 2 :]

    names = [item[0] for item in places]
    if pf.reverse:
        names.reverse()
    return ", ".join(names)


def patch_place_display():
    if getattr(PlaceDisplay, "_hp_patched", False):
        return
    orig = PlaceDisplay.display

    def display(self, db, place, date=None, fmt=-1):
        start = perf_counter()
        try:
            return timed_display(self, db, place, date, fmt)
        finally:
            STATS["calls"] += 1
            STATS["seconds"] += perf_counter() - start

    def timed_display(self, db, place, date, fmt):
        if place and config.get("preferences.place-auto") and not _EXPORTING:
            index = config.get("preferences.place-format") if fmt == -1 else fmt
            try:
                pf = self.place_formats[index]
            except (IndexError, TypeError):
                pf = None
            home_handle = getattr(pf, "home_handle", None) if pf else None
            if pf is not None and getattr(pf, "relative", False) and home_handle:
                use_symbol = getattr(pf, "home_symbol", False)
                try:
                    result = relative_list(db, place, date, pf.language,
                                           home_handle, use_symbol)
                except Exception:  # never lose a place name over this
                    LOG.warning("relative place name failed", exc_info=True)
                    result = None
                if result is not None:
                    STATS["relative"] += 1
                    text = apply_format(pf, result[0])
                    if use_symbol:
                        # "Wilmington township ⌂", not "Wilmington township, ⌂"
                        mark = symbol()
                        text = text.replace(", " + mark, " " + mark)
                        text = text.replace(mark + ", ", mark + " ")
                    if use_symbol and symbol() in text:
                        remember_meaning(text, result[1])
                    return text
        return orig(self, db, place, date, fmt)

    PlaceDisplay.display = display
    PlaceDisplay._hp_patched = True


def remember_meaning(text, meaning):
    meanings = _SYMBOL_MEANINGS.setdefault(text, [])
    if meaning not in meanings:
        meanings.append(meaning)
    if len(_SYMBOL_MEANINGS) > 200000:
        _SYMBOL_MEANINGS.clear()


def tooltip_for(text):
    """The tooltip for a shown text that holds the symbol, or None."""
    if not text or symbol() not in text:
        return None
    meanings = _SYMBOL_MEANINGS.get(text)
    if not meanings:
        # The text may hold more than a place name (a label such as
        # "1855 in X, ⌂"): find a remembered name inside it.
        meanings = []
        for shown, found in _SYMBOL_MEANINGS.items():
            if shown in text:
                meanings.extend(m for m in found if m not in meanings)
    if not meanings:
        return None
    return "\n".join("%s = %s" % (symbol(), m) for m in meanings[:5])


# ------------------------------------------------------------------------
# PlaceFormat.relative, saved in place_formats.xml
# ------------------------------------------------------------------------
def patch_place_format():
    if getattr(PlaceFormat, "_hp_patched", False):
        return
    orig_init = PlaceFormat.__init__

    def __init__(self, name, levels, language, street, reverse, relative=False,
                 home_symbol=False):
        orig_init(self, name, levels, language, street, reverse)
        self.relative = relative
        self.home_symbol = home_symbol
        self.home_handle = None  # from the open tree

    PlaceFormat.__init__ = __init__
    PlaceFormat._hp_patched = True

    orig_load = PlaceDisplay.load_formats
    orig_save = PlaceDisplay.save_formats

    def load_formats(self):
        orig_load(self)
        read_relative_flags(self)

    def save_formats(self):
        orig_save(self)
        write_relative_flags(self)

    PlaceDisplay.load_formats = load_formats
    PlaceDisplay.save_formats = save_formats


def read_relative_flags(pdisplay):
    """Set .relative on each format from place_formats.xml."""
    for fmt in pdisplay.place_formats:
        if not hasattr(fmt, "relative"):
            fmt.relative = False
        if not hasattr(fmt, "home_symbol"):
            fmt.home_symbol = False
        if not hasattr(fmt, "home_handle"):
            fmt.home_handle = None
    if not os.path.exists(PLACE_FORMATS):
        return
    try:
        dom = xml.dom.minidom.parse(PLACE_FORMATS)
        nodes = dom.getElementsByTagName("format")
        for fmt, node in zip(pdisplay.place_formats, nodes):
            fmt.relative = node.getAttribute("relative") == "True"
            fmt.home_symbol = node.getAttribute("homesymbol") == "True"
        dom.unlink()
    except Exception:
        LOG.warning("could not read %s", PLACE_FORMATS, exc_info=True)


def write_relative_flags(pdisplay):
    """Add relative="True" to the formats marked relative."""
    try:
        dom = xml.dom.minidom.parse(PLACE_FORMATS)
        nodes = dom.getElementsByTagName("format")
        for fmt, node in zip(pdisplay.place_formats, nodes):
            for attr, value in (("relative", getattr(fmt, "relative", False)),
                                ("homesymbol", getattr(fmt, "home_symbol", False))):
                if value:
                    node.setAttribute(attr, "True")
                elif node.hasAttribute(attr):
                    node.removeAttribute(attr)
        with open(PLACE_FORMATS, "w", encoding="utf-8") as f_d:
            f_d.write('<?xml version="1.0" encoding="utf-8"?>\n')
            dom.documentElement.writexml(f_d)
            f_d.write("\n")
        dom.unlink()
    except Exception:
        LOG.warning("could not write %s", PLACE_FORMATS, exc_info=True)


# ------------------------------------------------------------------------
# The place format editor: a "Relative to home place" checkbox
# ------------------------------------------------------------------------
RELATIVE_TIP = _(
    "Leave out what the home place already says: each place name stops "
    "at the first place it shares with the home place. Each format has "
    "its own home place, kept with the family tree."
)


EDITOR_MIN_WIDTH = 760

SYMBOL_TIP = _(
    "Replace the places shared with the home place by %(symbol)s. Point at "
    "a place name that shows %(symbol)s to see the places it stands for."
)


def patch_format_editor():
    from gramps.gui.editors.editplaceformat import EditPlaceFormat

    if getattr(EditPlaceFormat, "_hp_patched", False):
        return
    orig_init = EditPlaceFormat.__init__
    orig_load = EditPlaceFormat._EditPlaceFormat__load_format
    orig_save = EditPlaceFormat._EditPlaceFormat__save_format
    orig_changed = EditPlaceFormat._EditPlaceFormat__format_changed
    orig_close = EditPlaceFormat._EditPlaceFormat__close

    def __init__(self, uistate, dbstate, *args, **kwargs):
        self._hp_dbstate = dbstate
        orig_init(self, uistate, dbstate, *args, **kwargs)
        try:
            add_checkbox(self)
            width, height = self.window.get_size()
            if width < EDITOR_MIN_WIDTH:  # room for the home place row
                self.window.resize(EDITOR_MIN_WIDTH, height)
        except Exception:
            LOG.warning("could not add the relative checkbox", exc_info=True)

    def load_format(self, fmt):
        orig_load(self, fmt)
        load_checks(self, fmt)

    def save_format(self, fmt):
        orig_save(self, fmt)
        check = getattr(self, "_hp_check", None)
        if check is not None:
            fmt.relative = check.get_active()
            fmt.home_symbol = self._hp_symbol_check.get_active()

    def format_changed(self, selection):
        orig_changed(self, selection)
        update_check_sensitivity(self)

    def close(self, *obj):
        orig_close(self, *obj)
        write_tree_settings(self._hp_dbstate.db)
        refresh_views()

    EditPlaceFormat.__init__ = __init__
    EditPlaceFormat._EditPlaceFormat__load_format = load_format
    EditPlaceFormat._EditPlaceFormat__save_format = save_format
    EditPlaceFormat._EditPlaceFormat__format_changed = format_changed
    EditPlaceFormat._EditPlaceFormat__close = close
    EditPlaceFormat._hp_patched = True


def add_checkbox(editor):
    reverse = editor.top.get_object("reverse")
    grid = reverse.get_parent()
    if not isinstance(grid, Gtk.Grid):
        LOG.warning("place format editor layout not recognized")
        return
    left = grid.child_get_property(reverse, "left-attach")
    top = grid.child_get_property(reverse, "top-attach")
    width = grid.child_get_property(reverse, "width")
    for row in (1, 2, 3):
        grid.insert_row(top + row)
    check = Gtk.CheckButton(label=_("Relative to home place"))
    check.set_tooltip_text(RELATIVE_TIP)
    grid.attach(check, left, top + 1, width, 1)

    # Home place: the place name, then one button that selects a place or
    # removes it, as in the place field of the Gramps editors.
    home_box = Gtk.Box(spacing=6)
    home_box.set_margin_start(24)
    home_label = Gtk.Label(label=_("Home place:"))
    home_text = Gtk.Label(xalign=0.0)
    home_text.set_ellipsize(Pango.EllipsizeMode.END)
    home_text.set_width_chars(12)
    home_text.set_hexpand(True)
    home_button = Gtk.Button()
    home_button.set_relief(Gtk.ReliefStyle.NONE)
    home_button.add(Gtk.Image())
    home_box.pack_start(home_label, False, False, 0)
    home_box.pack_start(home_text, True, True, 0)
    home_box.pack_start(home_button, False, False, 0)
    grid.attach(home_box, left, top + 2, width, 1)
    home_button.connect("clicked", lambda *_a: cb_home_button(editor))
    home_box.show_all()
    editor._hp_home_box = home_box
    editor._hp_home_text = home_text
    editor._hp_home_button = home_button
    symbol_check = Gtk.CheckButton(
        label=_("Show %s for the shared places") % symbol()
    )
    symbol_check.set_tooltip_text(SYMBOL_TIP % {"symbol": symbol()})
    symbol_check.set_margin_start(24)
    grid.attach(symbol_check, left, top + 3, width, 1)
    check.connect("toggled", lambda *_a: update_check_sensitivity(editor))
    check.show()
    symbol_check.show()
    editor._hp_check = check
    editor._hp_symbol_check = symbol_check
    row = editor.model.get_selected_row()
    if row != -1:
        load_checks(editor, editor.formats[row])
    update_check_sensitivity(editor)


def load_checks(editor, fmt):
    check = getattr(editor, "_hp_check", None)
    if check is not None:
        check.set_active(getattr(fmt, "relative", False))
        editor._hp_symbol_check.set_active(getattr(fmt, "home_symbol", False))
        show_editor_home(editor, fmt)
        update_check_sensitivity(editor)


def editor_format(editor):
    row = editor.model.get_selected_row()
    return editor.formats[row] if 0 <= row < len(editor.formats) else None


def show_editor_home(editor, fmt):
    db = editor._hp_dbstate.db
    place = get_place(db, getattr(fmt, "home_handle", None)) if db_open(db) else None
    button = editor._hp_home_button
    image = button.get_child()
    if place is None:
        editor._hp_home_text.set_text("")
        editor._hp_home_text.set_tooltip_text(None)
        image.set_from_icon_name("gtk-index", Gtk.IconSize.BUTTON)
        button.set_tooltip_text(_core("Select an existing place"))
        return
    full = ", ".join(item[0] for item in location_chain(db, place, _get_latest_date(place)))
    editor._hp_home_text.set_text("%s [%s]" % (place.get_name().get_value(), place.gramps_id))
    editor._hp_home_text.set_tooltip_text(full)
    image.set_from_icon_name("list-remove", Gtk.IconSize.BUTTON)
    button.set_tooltip_text(_core("Remove place"))


def cb_home_button(editor):
    fmt = editor_format(editor)
    if fmt is not None and getattr(fmt, "home_handle", None):
        set_editor_home(editor, None)
    else:
        cb_choose_home(editor)


def cb_choose_home(editor):
    from gramps.gui.selectors import SelectorFactory

    dbstate = editor._hp_dbstate
    if not db_open(dbstate.db):
        return
    select_place = SelectorFactory("Place")
    # The editor is a leaf in the window list, so the selector opens
    # beside it, under the same parent (Preferences).
    place = select_place(dbstate, editor.uistate, editor.track[:-1],
                         _("Select Home Place")).run()
    if place is not None:
        set_editor_home(editor, place.handle)


def set_editor_home(editor, handle):
    fmt = editor_format(editor)
    if fmt is None:
        return
    fmt.home_handle = handle
    _HOME_CHAINS.clear()
    show_editor_home(editor, fmt)


def update_check_sensitivity(editor):
    check = getattr(editor, "_hp_check", None)
    if check is None:
        return
    editable = editor.model.get_selected_row() != 0
    relative = editable and check.get_active()
    check.set_sensitive(editable)
    editor._hp_symbol_check.set_sensitive(relative)
    editor._hp_home_box.set_sensitive(relative and db_open(editor._hp_dbstate.db))


_REFRESH = {"idle": 0}


def refresh_views():
    """Views rebuild their place names on this signal. Requests made close
    together are sent once."""
    _HOME_CHAINS.clear()
    _SYMBOL_MEANINGS.clear()
    if not _REFRESH["idle"]:
        LOG.debug("refresh: placeformat-changed asked for, from %s", caller_chain())
        _REFRESH["idle"] = GLib.idle_add(send_refresh)


def send_refresh():
    _REFRESH["idle"] = 0
    uistate = _STATE["uistate"]
    if uistate is not None:
        uistate.emit("placeformat-changed")
    return False


# ------------------------------------------------------------------------
# Tooltips for the symbol: labels and list view cells
# ------------------------------------------------------------------------
def cb_label_tooltip(label, _x, _y, _keyboard, tooltip):
    tip = tooltip_for(label.get_text())
    if tip is None:
        return False
    other = label.get_tooltip_text()
    tooltip.set_text("%s\n%s" % (other, tip) if other else tip)
    return True


def watch_label(label, text):
    if text and symbol() in text and not getattr(label, "_hp_tip", False):
        label._hp_tip = True
        label.set_has_tooltip(True)
        label.connect("query-tooltip", cb_label_tooltip)


def patch_labels():
    """Labels whose text holds the symbol get the tooltip."""
    if getattr(Gtk.Label, "_hp_patched", False):
        return
    for name in ("set_text", "set_label", "set_markup"):
        orig = getattr(Gtk.Label, name)

        def wrapper(self, text, _orig=orig):
            _orig(self, text)
            try:
                watch_label(self, text)
            except Exception:
                pass

        setattr(Gtk.Label, name, wrapper)
    orig_init = Gtk.Label.__init__

    def __init__(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        try:
            watch_label(self, self.get_text())
        except Exception:
            pass

    Gtk.Label.__init__ = __init__
    Gtk.Label._hp_patched = True


def cb_tree_tooltip(tree, x, y, keyboard, tooltip):
    if keyboard:
        return False
    bx, by = tree.convert_widget_to_bin_window_coords(x, y)
    hit = tree.get_path_at_pos(bx, by)
    model = tree.get_model()
    if hit is None or model is None:
        return False
    path, column = hit[0], hit[1]
    iter_ = model.get_iter(path)
    column.cell_set_cell_data(model, iter_, False, False)
    for renderer in column.get_cells():
        if not isinstance(renderer, Gtk.CellRendererText):
            continue
        tip = tooltip_for(renderer.get_property("text"))
        if tip is not None:
            tooltip.set_text(tip)
            tree.set_tooltip_cell(tooltip, path, column, None)
            return True
    return False


def patch_list_views():
    from gramps.gui.views.listview import ListView

    if getattr(ListView, "_hp_patched", False):
        return
    orig = ListView.build_widget

    def build_widget(self):
        widget = orig(self)
        try:
            self.list.set_has_tooltip(True)
            self.list.connect("query-tooltip", cb_tree_tooltip)
        except Exception:
            LOG.warning("could not add list tooltips", exc_info=True)
        return widget

    ListView.build_widget = build_widget
    ListView._hp_patched = True


# ------------------------------------------------------------------------
# Exports write full place names
# ------------------------------------------------------------------------
def patch_exports():
    """
    GEDCOM, CSV, GeneWeb and vCalendar exports write place names in the
    place format chosen in Preferences. The program reading the file does
    not know the home place, so while any export runs, relative formats
    give full place names (their other settings still apply).
    """
    from gramps.gen.plug._export import ExportPlugin

    if getattr(ExportPlugin, "_hp_patched", False):
        return
    orig = ExportPlugin.get_export_function

    def get_export_function(self):
        export = orig(self)
        if export is None:
            return None

        def export_with_full_places(*args, **kwargs):
            _EXPORTING.append(True)
            LOG.debug("export: full place names while %s runs", self.get_name())
            try:
                return export(*args, **kwargs)
            finally:
                _EXPORTING.pop()

        return export_with_full_places

    ExportPlugin.get_export_function = get_export_function
    ExportPlugin._hp_patched = True


# ------------------------------------------------------------------------
# Keep the home chain cache fresh
# ------------------------------------------------------------------------
def clear_place_caches():
    _HOME_CHAINS.clear()
    _PLACE_CACHE.clear()


def cb_database_changed(db):
    LOG.debug("tree opened or closed: applying its place format settings")
    _PLACE_CACHE.clear()
    _SYMBOL_MEANINGS.clear()
    # No refresh signal here: the views rebuild for the new tree anyway.
    apply_tree_settings(db)
    if db is not None and db.is_open():
        for signal in ("place-update", "place-delete", "place-rebuild"):
            db.connect(signal, lambda *_a: clear_place_caches())


def load_on_reg(dbstate, uistate, plugin):
    _STATE["dbstate"] = dbstate
    _STATE["uistate"] = uistate
    LOG.debug("loaded; debug lines: tree settings when a tree opens, "
              "'place names:' each second names are made, 'refresh:' when "
              "views are asked to update, 'export:' when an export starts")
    CONFIG.save()  # so the symbol setting can be found and changed
    patch_place_format()
    read_relative_flags(displayer)
    patch_place_display()
    try:
        patch_exports()  # command line exports too
    except Exception:
        LOG.warning("patch_exports failed", exc_info=True)
    if uistate is None:  # command line: no editor or views to patch
        return
    for patch in (patch_format_editor, patch_labels, patch_list_views):
        try:
            patch()
        except Exception:
            LOG.warning("%s failed", patch.__name__, exc_info=True)
    config.connect("preferences.place-format", cb_place_format_chosen)
    if LOG.isEnabledFor(logging.DEBUG):
        GLib.timeout_add_seconds(1, log_stats)
    if dbstate is not None:
        dbstate.connect("database-changed", cb_database_changed)
        cb_database_changed(dbstate.db)
