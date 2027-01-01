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
Where a Help address of Gramps leads in the manual PDF.

find_target() takes the address of a wiki page, as the Help buttons of
Gramps open it, and gives the anchor in the manual. It is exact: it never
guesses at a heading of another chapter.

find_addon() does the same for the page of an addon, "Addon:Graph_View", in
the manual of the addons. That has one chapter for each addon.
"""

import re
from urllib.parse import unquote

# The chapters: key in the PDF, wiki page after "Gramps_x.y_Wiki_Manual_-_"
CHAPTERS = {
    "Preface": "L0", "What's_new?": "L1", "Getting_started": "L2",
    "Main_Window": "L3", "Categories": "L4", "Manage_Family_Trees": "L5",
    "Manage_Family_Trees:_CSV_Import_and_Export": "L6", "Probably_Alive": "L7",
    "Entering_and_editing_data:_brief": "L8",
    "Entering_and_editing_data:_detailed": "L9",
    "Entering_and_editing_data:_detailed_-_part_1": "L9-1",
    "Entering_and_editing_data:_detailed_-_part_2": "L9-2",
    "Entering_and_editing_data:_detailed_-_part_3": "L9-3",
    "Navigation": "L10", "Plugin_Manager": "L11", "Gramplets": "L12",
    "Reports": "L13", "Reports_-_part_1": "L13-1", "Reports_-_part_2": "L13-2",
    "Reports_-_part_3": "L13-3", "Reports_-_part_4": "L13-4",
    "Reports_-_part_5": "L13-5", "Reports_-_part_6": "L13-6",
    "Reports_-_part_7": "L13-7", "Reports_-_part_8": "L13-8",
    "Tools": "L14", "Settings": "L15", "Filters": "L16", "FAQ": "App-A",
    "Keybindings": "App-B", "Command_Line": "App-C", "User_Directory": "App-D",
    "Error_and_Warning_Reference": "App-E", "Further_References": "App-F",
    "About": "App-G",
}
PAGE_RE = re.compile(r"Gramps_\d+\.\d+_Wiki_Manual(?:_-_(?P<page>.+?))?(?:/[a-z]{2})?$")
# The page of an addon: as a help_url has it, or as an address of the wiki
ADDON_RE = re.compile(
    r"(?:https?://(?:www\.)?gramps-project\.org/wiki/(?:index\.php)?(?:\?title=|/)?)?"
    r"Addon:(?P<name>[^#&?]+)")
# Addons that have another name in their help_url than on the wiki
ALIASES = {"doublecousinreport": "doublecousinsreport"}
KINDS_RE = re.compile(r"(gramplet|report|tool|view|addon)$")


def plain(text):
    """Letters and digits only, for comparing: Family_Trees_.28manager.29
    and "Family Trees (manager)" are the same."""
    text = re.sub(r"((?:\.[0-9A-F]{2})+)",
                  lambda m: unquote(m.group(1).replace(".", "%"), errors="replace"),
                  unquote(text))
    return re.sub(r"[\W_]+", "", text).casefold()


def split_address(address):
    """(chapter key, section) of a wiki address; the key is None when the
    address is not a page of the user manual."""
    page, _hash, section = address.partition("#")
    page = re.sub(r"^.*index\.php(\?title=|/)", "", page).split("&")[0]
    page = unquote(page).replace(" ", "_")
    if re.fullmatch(r"Gramps_Glossary(/[a-z]{2})?", page):
        return "Glossary", section
    found = PAGE_RE.match(page)
    if not found:
        return None, section
    if not found.group("page"):
        return "top", section
    return CHAPTERS.get(found.group("page")), section


def find_target(address, names):
    """(anchor, how) for a wiki address. names are the anchors of the PDF.
    how is "section"; "chapter" when only the chapter could be found; or
    "none", with None as the anchor."""
    key, section = split_address(address)
    if key is None:
        return None, "none"
    if section:
        wanted = plain(section)
        exact = key + "-" + section
        if exact in names:
            return exact, "section"
        same = sorted((name for name in names if name.startswith(key + "-")
                       and plain(name[len(key) + 1:]) == wanted), key=len)
        if same:
            return same[0], "section"
    if key in names:
        return key, "chapter" if section else "section"
    return None, "none"


def page_of(anchor):
    """(wiki page, section) of an anchor of the user manual: the other way
    round. The page is as in CHAPTERS. None for another anchor."""
    # The longest key first: L13-3-Books is in L13-3, but L4-2-Way_Fan_View in L4
    for page, key in sorted(CHAPTERS.items(), key=lambda item: -len(item[1])):
        if anchor == key or anchor.startswith(key + "-"):
            return page, anchor[len(key) + 1:]
    return None


def split_addon(address):
    """(addon, section) of the address of an addon's page on the wiki, or of
    a help_url such as "Addon:Graph_View#Usage"; the addon is None for any
    other address."""
    page, _hash, section = address.partition("#")
    found = ADDON_RE.match(unquote(page))
    if not found:
        return None, section
    return re.sub(r"/[a-z]{2}(_[A-Z]{2})?$", "", found.group("name")), section


def find_chapter(addon, titles):
    """The number of the chapter of an addon, or None. The name may differ
    in an ending such as Gramplet, if only one chapter is like that."""
    wanted = plain(addon)
    wanted = ALIASES.get(wanted, wanted)
    titles = [plain(title) for title in titles]
    if wanted in titles:
        return titles.index(wanted)
    short = KINDS_RE.sub("", wanted)
    like = [number for number, title in enumerate(titles)
            if KINDS_RE.sub("", title) == short]
    return like[0] if len(like) == 1 else None


def find_addon(address, chapters, rows):
    """The place of an addon's page in the manual of the addons: an anchor,
    or (page, top) for the start of the chapter; None without a chapter.

    chapters are (title, page, top), with pages from 0. rows are (anchor,
    heading, page), with pages from 1. Many chapters have a heading such as
    Usage, but the PDF has an anchor for only one of them. So an anchor
    counts only when it is inside the chapter of the addon.
    """
    addon, section = split_addon(address)
    number = addon and find_chapter(addon, [chapter[0] for chapter in chapters])
    if number is None:
        return None
    _title, first, top = chapters[number]
    end = chapters[number + 1][1] if number + 1 < len(chapters) else float("inf")
    if section:
        for name, _heading, page in rows:
            if plain(name) == plain(section) and first <= page - 1 < max(end, first + 1):
                return name
    return first, top
