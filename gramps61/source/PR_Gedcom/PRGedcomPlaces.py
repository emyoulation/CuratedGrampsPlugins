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
Place jurisdictions and place types for the GEDCOM PLAC.FORM structure.

Shared by the PR Gedcom importer and exporter:

- the exporter lists a place's jurisdictions with their place types, in the
  place format chosen in Preferences, so that PLAC and FORM line up;
- the importer turns FORM words back into Gramps place types and builds the
  enclosing places, at any depth.
"""

from collections import Counter

from gramps.gen.config import config
from gramps.gen.display.place import displayer, _find_populated_place, _get_offset
from gramps.gen.lib import Place, PlaceName, PlaceRef, PlaceType
from gramps.gen.utils.location import get_location_list

# FORM words other programs use, mapped to Gramps place types. The Gramps
# English type names (City, County, Township as a custom type, ...) are
# matched as well, without regard to case.
FORM_ALIASES = {
    "addr": PlaceType.STREET,
    "addr1": PlaceType.STREET,
    "adr1": PlaceType.STREET,
    "subdivision": PlaceType.STREET,
    "street": PlaceType.STREET,
    "addr2": PlaceType.LOCALITY,
    "adr2": PlaceType.LOCALITY,
    "locality": PlaceType.LOCALITY,
    "neighborhood": PlaceType.NEIGHBORHOOD,
    "neighbourhood": PlaceType.NEIGHBORHOOD,
    "city": PlaceType.CITY,
    "town": PlaceType.TOWN,
    "village": PlaceType.VILLAGE,
    "hamlet": PlaceType.HAMLET,
    "parish": PlaceType.PARISH,
    "county": PlaceType.COUNTY,
    "state": PlaceType.STATE,
    "state/province": PlaceType.STATE,
    "province": PlaceType.PROVINCE,
    "region": PlaceType.REGION,
    "country": PlaceType.COUNTRY,
    "nation": PlaceType.COUNTRY,
}

# FORM words for a postal code, which is a property of a place, not a level
POSTAL_WORDS = {"post code", "postal code", "zip code", "zip", "area code", "postcode"}

_XML_TYPES = {}


def _xml_types():
    if not _XML_TYPES:
        for value, _name, xml in PlaceType._DATAMAP:
            if value not in (PlaceType.CUSTOM, PlaceType.UNKNOWN):
                _XML_TYPES[xml.lower()] = value
    return _XML_TYPES


def place_type_from_form(word):
    """Return the Gramps PlaceType for one FORM entry."""
    word = (word or "").strip()
    place_type = PlaceType()
    if not word:
        place_type.set(PlaceType.UNKNOWN)
        return place_type
    key = word.lower()
    value = FORM_ALIASES.get(key, _xml_types().get(key))
    if value is not None:
        place_type.set(value)
    else:
        # Keep words Gramps does not know, such as Township, as custom types,
        # so that they survive a round trip.
        place_type.set((PlaceType.CUSTOM, word))
    return place_type


def form_word(place_type):
    """Return the FORM entry for a Gramps PlaceType: its English name."""
    if place_type is None or int(place_type) == PlaceType.UNKNOWN:
        return ""
    # A comma would split the entry in two
    return place_type.xml_str().replace(",", " ").strip()


def clean_name(name):
    """A comma inside a jurisdiction name would shift every level after it."""
    return " ".join(name.replace(",", " ").split())


def split_levels(name, word):
    """
    Return the (name, type word) levels in one place name. A place with no
    known type and commas in its name, such as "Thornton, Yorkshire,
    England", is a whole place line that was never split up: each part is a
    level of its own. In the name of a place with a type, such as the city
    "Washington, D.C.", a comma is only punctuation, and is left out.
    """
    if word:
        return [(clean_name(name), word)]
    return [(" ".join(part.split()), "") for part in name.split(",")]


def jurisdictions(db, place, date=None, fmt=-1):
    """
    List (name, type word) pairs of a place and the places enclosing it, from
    the smallest outwards, in the place format chosen in Preferences.

    This follows PlaceDisplay.display of Gramps 6.0, keeping the place type
    beside each name. Return None when place titles are typed by hand
    (place-auto off): those have no known levels.
    """
    if not place:
        return []
    if not config.get("preferences.place-auto"):
        return None
    if fmt == -1:
        fmt = config.get("preferences.place-format")
    try:
        pf = displayer.place_formats[fmt]
    except (IndexError, TypeError):
        pf = displayer.place_formats[0]
    all_places = get_location_list(db, place, date, pf.language)

    index = _find_populated_place(all_places)
    places = []
    for part in pf.levels.split(","):
        parts = part.split(":")
        if len(parts) == 1:
            offset = _get_offset(parts[0], index)
            if offset is not None:
                try:
                    places.append(all_places[offset])
                except IndexError:
                    pass
        elif len(parts) == 2:
            start = _get_offset(parts[0], index)
            end = _get_offset(parts[1], index)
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
                name = places[idx][0] + " " + places[idx + 1][0]
            else:
                name = places[idx + 1][0] + " " + places[idx][0]
            places = places[:idx] + [(name, places[idx + 1][1])] + places[idx + 2 :]

    if pf.reverse:
        places = places[::-1]
    return [
        level for name, ptype in places for level in split_levels(name, form_word(ptype))
    ]


def common_form(db):
    """
    Return the FORM most event places use, as a list of words, for the file
    header; None when no place has a known type. Places are counted once for
    each event that uses them, since that is how often a PLAC is written.
    """
    uses = Counter(
        event.get_place_handle()
        for event in db.iter_events()
        if event.get_place_handle()
    )
    counts = Counter()
    for handle, count in uses.items():
        place = db.get_place_from_handle(handle)
        levels = jurisdictions(db, place)
        if not levels:
            continue
        words = tuple(word for _name, word in levels)
        if any(words):
            counts[words] += count
    if not counts:
        return None
    return list(counts.most_common(1)[0][0])


def align_form(names, form):
    """
    Line up FORM words with jurisdiction names. They should be the same in
    number; when they are not, they are lined up from the highest level
    (the end), where files agree most, and lower levels get no type.
    """
    if not form:
        return [""] * len(names)
    if len(form) >= len(names):
        return list(form[len(form) - len(names) :])
    return [""] * (len(names) - len(form)) + list(form)


class FormPlaceImport:
    """
    Build the places that enclose imported places, at any depth, from the
    jurisdictions each PLAC listed. Replaces the seven fixed levels of
    gramps.plugins.lib.libplaceimport.PlaceImport.
    """

    def __init__(self, db):
        self.db = db
        self.handle2levels = {}

    def store_location(self, levels, handle):
        """levels: ((name, type word), ...) of the enclosing places, smallest first."""
        self.handle2levels[handle] = tuple(levels)

    def remove_location(self, handle):
        self.handle2levels.pop(handle, None)

    def generate_hierarchy(self, trans):
        # Places the file named itself are reused as enclosing places, so
        # "Logan, Cache, Utah" is one place whether it was an event place or
        # only part of "Mercy Hospital, Logan, Cache, Utah".
        made = {}
        for handle, levels in self.handle2levels.items():
            place = self.db.get_place_from_handle(handle)
            own = (place.get_name().get_value(), form_word(place.get_type()))
            made.setdefault((own,) + tuple(levels), handle)
        for handle, levels in self.handle2levels.items():
            if not levels:
                continue
            parent = None
            for start in range(len(levels) - 1, -1, -1):
                key = levels[start:]
                if key in made:
                    parent = made[key]
                    continue
                name, word = levels[start]
                place = Place()
                place.set_name(PlaceName(value=name))
                place.set_title(", ".join(item[0] for item in key))
                place.set_type(place_type_from_form(word))
                if parent is not None:
                    ref = PlaceRef()
                    ref.ref = parent
                    place.set_placeref_list([ref])
                parent = self.db.add_place(place, trans)
                made[key] = parent
            place = self.db.get_place_from_handle(handle)
            ref = PlaceRef()
            ref.ref = parent
            place.set_placeref_list([ref])
            self.db.commit_place(place, trans, place.get_change_time())
