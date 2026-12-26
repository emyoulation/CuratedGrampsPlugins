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
Unit tests for Reorganize Tags: the helper functions and the merge and removal
of tags in a temporary SQLite tree. The window itself needs a display and
is not tested here.

Run from the addon folder:  python3 -m unittest discover -s test -p "*_test.py"
"""

# -------------------------------------------------------------------------
#
# Python modules
#
# -------------------------------------------------------------------------
import os
import shutil
import sys
import tempfile
import unittest

# -------------------------------------------------------------------------
#
# GTK modules
#
# -------------------------------------------------------------------------
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

# -------------------------------------------------------------------------
#
# Gramps modules
#
# -------------------------------------------------------------------------
# pylint: disable=wrong-import-position
from gramps.gen.db import DbTxn
from gramps.gen.lib import Note, Person, Tag
from gramps.plugins.db.dbapi.sqlite import SQLite

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ReorganizeTags


# -------------------------------------------------------------------------
#
# HelperTest
#
# -------------------------------------------------------------------------
class HelperTest(unittest.TestCase):
    """The helper functions that need no tree."""

    def test_similar_key(self) -> None:
        """Capitals, spaces, hyphens and underscores do not count."""
        keys = {
            ReorganizeTags.similar_key(name)
            for name in ("ToDo", "todo", "To Do", "to-do", "TO_DO")
        }
        self.assertEqual(keys, {"todo"})
        self.assertNotEqual(
            ReorganizeTags.similar_key("Todo"), ReorganizeTags.similar_key("To-dos")
        )

    def test_rgba_hex(self) -> None:
        """Colors are written as Gramps stores them, #rrggbb."""
        rgba = ReorganizeTags.parse_color("#3584e4")
        self.assertEqual(ReorganizeTags.rgba_hex(rgba), "#3584e4")
        rgba = ReorganizeTags.parse_color("#ffff00000000")
        self.assertEqual(ReorganizeTags.rgba_hex(rgba), "#ff0000")

    def test_parse_color_falls_back_to_black(self) -> None:
        """A color that cannot be read is shown as black."""
        self.assertEqual(
            ReorganizeTags.rgba_hex(ReorganizeTags.parse_color("not a color")),
            "#000000",
        )
        self.assertEqual(
            ReorganizeTags.rgba_hex(ReorganizeTags.parse_color("")), "#000000"
        )

    def test_color_order(self) -> None:
        """Grays first, black to white, then red, green, blue."""
        order = [
            ReorganizeTags.color_order(color)
            for color in ("#000000", "#ffffff", "#ff0000", "#00ff00", "#0000ff")
        ]
        self.assertEqual(order, sorted(order))
        self.assertEqual(ReorganizeTags.color_order("#000000000000"), -2.0)

    def test_default_tag_color_without_tree(self) -> None:
        """Without a tree, the first palette color."""
        self.assertEqual(
            ReorganizeTags.default_tag_color(), ReorganizeTags.DEFAULT_TAG_COLORS[0]
        )

    def test_swatch_size(self) -> None:
        """A swatch has the size asked for."""
        pixbuf = ReorganizeTags.swatch("#3584e4", 30, 12)
        self.assertEqual((pixbuf.get_width(), pixbuf.get_height()), (30, 12))


# -------------------------------------------------------------------------
#
# TreeTest
#
# -------------------------------------------------------------------------
class TreeTest(unittest.TestCase):
    """Merging and removing tags in a temporary tree."""

    def setUp(self) -> None:
        self.folder = tempfile.mkdtemp(prefix="reorganizetags-")
        self.db = SQLite()
        self.db.load(self.folder)
        self.tags = {}
        with DbTxn("setup", self.db) as trans:
            for name in ("ToDo", "todo", "Unused"):
                tag = Tag()
                tag.set_name(name)
                self.db.add_tag(tag, trans)
                self.tags[name] = tag.handle
            self.dated = Person()
            self.dated.add_tag(self.tags["todo"])
            self.db.add_person(self.dated, trans)
            self.both = Person()
            self.both.add_tag(self.tags["ToDo"])
            self.both.add_tag(self.tags["todo"])
            self.db.add_person(self.both, trans)
            self.note = Note("text")
            self.note.add_tag(self.tags["todo"])
            self.db.add_note(self.note, trans)
        with DbTxn("dates", self.db) as trans:
            self.db.commit_person(
                self.db.get_person_from_handle(self.dated.handle), trans, 1500000000
            )
            self.db.commit_person(
                self.db.get_person_from_handle(self.both.handle), trans, 0.5
            )
            self.db.commit_note(
                self.db.get_note_from_handle(self.note.handle), trans, 1400000000
            )

    def tearDown(self) -> None:
        self.db.close()
        shutil.rmtree(self.folder, ignore_errors=True)

    def tag_names(self, obj) -> list:
        """The names of the tags of an object."""
        return sorted(
            self.db.get_tag_from_handle(handle).get_name()
            for handle in obj.get_tag_list()
        )

    def test_merge_keeps_change_dates(self) -> None:
        """A merge swaps the tag, once per object, and keeps the change dates."""
        with DbTxn("merge", self.db) as trans:
            changed = ReorganizeTags.retag(
                self.db, trans, self.tags["todo"], self.tags["ToDo"]
            )
            self.db.remove_tag(self.tags["todo"], trans)
        self.assertEqual(changed, 3)
        dated = self.db.get_person_from_handle(self.dated.handle)
        both = self.db.get_person_from_handle(self.both.handle)
        note = self.db.get_note_from_handle(self.note.handle)
        self.assertEqual(self.tag_names(dated), ["ToDo"])
        self.assertEqual(self.tag_names(both), ["ToDo"])
        self.assertEqual(self.tag_names(note), ["ToDo"])
        self.assertEqual(dated.change, 1500000000)
        self.assertEqual(both.change, 0)
        self.assertEqual(note.change, 1400000000)
        self.assertEqual(
            sorted(t.get_name() for t in self.db.iter_tags()), ["ToDo", "Unused"]
        )

    def test_remove_keeps_change_dates(self) -> None:
        """A removal takes the tag off and keeps the change dates."""
        with DbTxn("remove", self.db) as trans:
            ReorganizeTags.retag(self.db, trans, self.tags["todo"], None)
            self.db.remove_tag(self.tags["todo"], trans)
        dated = self.db.get_person_from_handle(self.dated.handle)
        self.assertEqual(self.tag_names(dated), [])
        self.assertEqual(dated.change, 1500000000)

    def test_default_tag_color_skips_used_colors(self) -> None:
        """A new tag gets a palette color that no tag has."""
        palette = ReorganizeTags.DEFAULT_TAG_COLORS
        with DbTxn("color", self.db) as trans:
            tag = self.db.get_tag_from_handle(self.tags["ToDo"])
            tag.set_color(palette[len(self.tags) % len(palette)])
            self.db.commit_tag(tag, trans)
        color = ReorganizeTags.default_tag_color(self.db)
        self.assertIn(color, palette)
        used = {t.get_color() for t in self.db.iter_tags()}
        self.assertNotIn(color, used)


if __name__ == "__main__":
    unittest.main()
