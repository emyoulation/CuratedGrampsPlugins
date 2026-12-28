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
Round-trip test of PR Gedcom with the installed gramps-gedcom7.

Run it after updating gramps-gedcom7, with Gramps closed or open:

    python3 -sP PR_Gedcom/test/PRGedcom_test.py

from the plugins folder. Each sample in test/data is imported into a new
tree in a temporary folder, exported as GEDCOM 5.5.1 and 7, and the result
checked. Nothing is written to your trees or to the addon settings.
"""

import importlib.util
import os
import re
import shutil
import sys
import tempfile
import unittest

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.dirname(HERE)
LIB = os.path.join(os.path.dirname(ADDON), "lib")
DATA = os.path.join(HERE, "data")
for path in (LIB, ADDON):
    if path not in sys.path:
        sys.path.insert(0, path)

from gramps.cli.user import User  # noqa: E402
from gramps.gen.config import config  # noqa: E402
from gramps.plugins.db.dbapi.sqlite import SQLite  # noqa: E402

import PRGedcom7Adapter  # noqa: E402


def load(name, filename):
    """Load an addon module whose file name has a space in it."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(ADDON, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


IMPORT = load("prgedcom_import", "PR GedcomImport.py")
EXPORT = load("prgedcom_export", "PR GedcomExport.py")


class QuietUser(User):
    """A command-line user that answers nothing and prints little."""

    def __init__(self):
        super().__init__(quiet=True)
        self.errors = []

    def notify_error(self, title, error=""):
        self.errors.append("%s: %s" % (title, error))


class RoundTrip(unittest.TestCase):
    """Import each sample, export it again, and compare."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="prgedcom-test-")
        # keep the Gramps preferences out of the results
        cls.saved = {
            key: config.get(key)
            for key in ("preferences.tag-on-import", "preferences.default-source")
        }
        config.set("preferences.tag-on-import", False)
        config.set("preferences.default-source", False)
        cls.trees = {}

    @classmethod
    def tearDownClass(cls):
        for db in cls.trees.values():
            db.close()
        for key, value in cls.saved.items():
            config.set(key, value)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # helpers -------------------------------------------------------------

    def tree(self, sample, again=False):
        """A new tree with the sample imported (twice if again)."""
        key = (sample, again)
        if key not in self.trees:
            folder = os.path.join(self.tmp, "%s-%d" % (sample, again))
            os.makedirs(folder)
            db = SQLite()
            db.load(folder)
            user = QuietUser()
            for _ in range(2 if again else 1):
                IMPORT.importData(db, os.path.join(DATA, sample), user)
            self.assertEqual(user.errors, [], "import of %s" % sample)
            self.trees[key] = db
        return self.trees[key]

    def export(self, sample, version):
        """The text of the sample, imported then exported as version."""
        db = self.tree(sample)
        out = os.path.join(self.tmp, "%s-%s.ged" % (sample, version))
        writer = EXPORT.GedcomWriter(db, QuietUser())
        writer.user = QuietUser()
        writer.version = version
        writer.write_form = True
        self.assertTrue(writer.write_gedcom_file(out), "export %s as %s" % (sample, version))
        self.assertEqual(writer.user.errors, [])
        with open(out, encoding="utf-8-sig") as handle:
            return handle.read()

    def assertLines(self, text, *patterns):
        """Each pattern (a regular expression) matches some line of text."""
        for pattern in patterns:
            self.assertRegex(text, re.compile("^" + pattern + "$", re.M))

    def assertNoLines(self, text, *patterns):
        for pattern in patterns:
            self.assertNotRegex(text, re.compile("^" + pattern + "$", re.M))

    @staticmethod
    def person(db, gramps_id):
        return db.get_person_from_gramps_id(gramps_id)

    @staticmethod
    def attributes(obj):
        return {str(a.get_type()): a.get_value() for a in obj.get_attribute_list()}

    # the library ------------------------------------------------------------

    def test_library_features(self):
        """Every internal part PR Gedcom uses is still there."""
        self.assertIsNotNone(PRGedcom7Adapter.library_version(), "gramps-gedcom7 not found")
        self.assertEqual(PRGedcom7Adapter.check(), {})

    def test_library_version_tested(self):
        version = PRGedcom7Adapter.library_version()
        if version not in PRGedcom7Adapter.TESTED_VERSIONS:
            self.skipTest(
                "gramps-gedcom7 %s is new: if every other test passes, add it to "
                "TESTED_VERSIONS in PRGedcom7Adapter.py" % version
            )

    def test_library_report_wording(self):
        """The report lines PR Gedcom rewrites still read as they did."""
        import gramps_gedcom7

        folder = os.path.dirname(gramps_gedcom7.__file__)
        texts = ""
        for root, _dirs, files in os.walk(folder):
            for name in files:
                if name.endswith(".py"):
                    with open(os.path.join(root, name), encoding="utf-8") as handle:
                        texts += handle.read()
        self.assertIn("not imported", texts)
        self.assertIn("GEDCOM having", texts)

    # GEDCOM 7 import ---------------------------------------------------------

    def test_7_import_unread_kept(self):
        db = self.tree("roundtrip7.ged")
        ann = self.person(db, "I1")
        attrs = self.attributes(ann)
        self.assertIn("2 STAT DISPROVEN", attrs.get("GEDCOM STAT", ""))
        self.assertEqual(attrs.get("_FSFTID"), "ABCD-123")
        source = db.get_source_from_gramps_id("S1")
        self.assertIn("GEDCOM DATA", self.attributes(source))
        media = db.get_media_from_gramps_id("O1")
        self.assertIn("images/p2.jpg", self.attributes(media).get("GEDCOM FILE", ""))

    def test_7_import_birth_death(self):
        db = self.tree("roundtrip7.ged")
        self.assertIsNotNone(self.person(db, "I1").get_birth_ref())
        self.assertIsNotNone(self.person(db, "I2").get_death_ref())

    def test_7_import_change_dates(self):
        db = self.tree("roundtrip7.ged")
        self.assertGreater(self.person(db, "I1").change, 0, "CHAN kept")
        self.assertEqual(self.person(db, "I2").change, 0, "no CHAN, no date")

    def test_7_import_place_types(self):
        db = self.tree("roundtrip7.ged")
        types = {str(p.get_type()) for p in db.iter_places()}
        self.assertTrue({"City", "County", "State", "Country"} <= types, types)

    def test_7_import_twice_unique_ids(self):
        db = self.tree("roundtrip7.ged", again=True)
        ids = [p.gramps_id for p in db.iter_people()]
        self.assertEqual(len(ids), 4)
        self.assertEqual(len(set(ids)), 4, ids)

    # GEDCOM 7 export ---------------------------------------------------------

    def test_7_to_7(self):
        text = self.export("roundtrip7.ged", "7.0")
        self.assertLines(
            text,
            "1 SOUR Gramps",
            "0 @I1@ INDI",
            "2 STAT DISPROVEN",
            "3 PHRASE DNA test",
            "2 _AGNC County clerk",
            "1 EXID ABCD-123",
            "2 TYPE https://gedcom.io/exid-type/FamilySearch-PersonId",
            "1 FILE images/p2.jpg",
            "1 DATA",
            "2 AGNC Example parish",
            "1 _WEIRD value",
            "2 FORM City, County, State, Country",
        )
        self.assertNoLines(text, "1 SEX U", r"\d QUAY 2", "1 SOUR GRAMPS_GEDCOM7")
        # one FORM in the header, none under the places
        self.assertEqual(text.count("FORM City, County, State, Country"), 1)

    def test_7_to_551(self):
        text = self.export("roundtrip7.ged", "5.5.1")
        self.assertLines(text, "1 _FSFTID ABCD-123", "2 _AGNC County clerk")
        self.assertNoLines(text, "1 SEX U")

    def test_7_void_links(self):
        """An empty link, and one to a record left out, do not stop the export."""
        import PRGedcomUnread

        text = self.export("voidlinks7.ged", "7.0")
        self.assertEqual(text.count("1 SLGC"), 2)
        self.assertLines(text, "2 FAMC @VOID@", "2 FAMC @F1@")
        lines = [(1, "SLGC", ""), (2, "FAMC", "@F9@"), (2, "_ODD", "@F9@")]
        famc, odd = PRGedcomUnread.gedcom7_tree(lines, {"@F1@"}).children
        self.assertEqual((famc.pointer, famc.text or ""), ("@VOID@", ""))
        self.assertEqual((odd.pointer or "", odd.text), ("", "@F9@"))

    # GEDCOM 5.5.1 ------------------------------------------------------------

    def test_551_place_commas(self):
        """A place line with no FORM keeps its commas, beside one with a FORM."""
        text = self.export("places551.ged", "5.5.1")
        self.assertLines(
            text, "2 PLAC Thornton, Yorkshire, England", "2 PLAC Austin, Travis, Texas"
        )
        # as many FORM words as names, so the header FORM is not used for it
        self.assertRegex(
            text, "2 PLAC Thornton, Yorkshire, England\n3 FORM Unknown, Unknown, Unknown\n"
        )

    def test_typed_place_comma(self):
        from PRGedcomPlaces import split_levels

        self.assertEqual(split_levels("Washington, D.C.", "City"), [("Washington D.C.", "City")])

    def test_551_to_7(self):
        text = self.export("ancestry551.ged", "7.0")
        self.assertLines(
            text,
            "1 EXID KWCB-QZ5",
            "2 TYPE https://gedcom.io/exid-type/FamilySearch-PersonId",
            "3 MEDI FILM",
            "2 _APID 1,7602::12345",
        )
        self.assertNoLines(text, "1 _FSFTID.*", r"\d QUAY 2")

    def test_551_to_551(self):
        text = self.export("ancestry551.ged", "5.5.1")
        self.assertLines(
            text,
            "1 _FSFTID KWCB-QZ5",
            "1 _MEDI Film",
            "2 _APID 1,7602::12345",
            "2 DATE 3 MAR 2015",
        )

    def test_551_unread_to_7(self):
        text = self.export("unread551.ged", "7.0")
        self.assertLines(text, "2 _AGNC County clerk", "2 _XYZ deep")
        # a Gramps repository has no attributes: the 5.5.1 import keeps its
        # unread lines in a note, as Gramps' own import does
        self.assertLines(text, r"2 CONT Line ignored as not understood .*: 1 _WEIRD value")


if __name__ == "__main__":
    unittest.main(verbosity=2)
