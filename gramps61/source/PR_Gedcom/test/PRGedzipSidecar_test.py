#
# Copyright (C) 2026      Claude AI (wish coding by Brian McCullough)
#
"""
Sidecar files stay with their media files in a GEDZIP import. Run from the
plugins folder:

    python3 -sP PR_Gedcom/test/PRGedzipSidecar_test.py
"""

import os
import sys
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tempfile

from PRGedcom_test import IMPORT, QuietUser, SQLite

import PRGedcomMedia as mic
from gramps.gen.db import DbTxn
from gramps.gen.lib import Media
from gramps.gen.utils.file import create_checksum, media_path_full

GEDCOM = """0 HEAD
1 GEDC
2 VERS 7.0
0 @I1@ INDI
1 NAME A /B/
1 OBJE @O1@
0 @O1@ OBJE
1 FILE pics/a.jpg
2 FORM image/jpeg
0 TRLR
"""
FILES = {
    "pics/a.jpg": "photo a",
    "pics/a.jpg.xmp": "about a",
    "pics/loose.jpg": "loose",
    "pics/loose.xmp": "about loose",
    "alone.xmp": "alone",
}


class GedzipSidecarTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        self.archive = os.path.join(self.dir, "t.gdz")
        with zipfile.ZipFile(self.archive, "w") as archive:
            archive.writestr("gedcom.ged", GEDCOM)
            for name, text in FILES.items():
                archive.writestr(name, text)
        patch = mock.patch.object(mic, "add_file_chooser_bookmark", lambda _x: False)
        patch.start()
        self.addCleanup(patch.stop)

    def run_import(self, name, mode, here=(), in_tree=None, action="keep"):
        """Return (database, {file under the base media path: content})."""
        base = os.path.join(self.dir, name)
        os.makedirs(os.path.join(base, "pics"))
        for path, text in dict(here).items():
            with open(os.path.join(base, path), "w", encoding="utf-8") as file:
                file.write(text)
        tree = os.path.join(self.dir, "tree_" + name)
        os.makedirs(tree)
        db = SQLite()
        db.load(tree, None)
        self.addCleanup(db.close)
        db.set_mediapath(base)
        if in_tree:
            media = Media()
            media.set_path(in_tree)
            media.set_checksum(create_checksum(media_path_full(db, in_tree)))
            with DbTxn("test", db) as trans:
                db.add_media(media, trans)
        settings = {"import.gedzip-media": mode, "import.conflict-action": action}
        with mock.patch.object(IMPORT, "CONFIG") as config:
            config.get.side_effect = settings.get
            user = QuietUser()
            info = IMPORT.importGedzip(db, self.archive, user)
        self.assertIsNotNone(info, user.errors)
        self.assertEqual(db.get_number_of_media(), 1)
        files = {}
        for folder, _dirs, names in os.walk(base):
            for file_name in names:
                path = os.path.join(folder, file_name)
                with open(path, encoding="utf-8") as file:
                    files[os.path.relpath(path, base)] = file.read()
        return db, files

    def test_as_packed(self):
        _db, files = self.run_import("packed", mic.MODE_AS_PACKED)
        self.assertEqual(
            files,
            {
                "t.gdz.media/pics/a.jpg": "photo a",
                "t.gdz.media/pics/a.jpg.xmp": "about a",
                "t.gdz.media/unlinked/pics/loose.jpg": "loose",
                "t.gdz.media/unlinked/pics/loose.xmp": "about loose",
                "t.gdz.media/unlinked/alone.xmp": "alone",
            },
        )

    def test_matching(self):
        _db, files = self.run_import("match", mic.MODE_MATCHING)
        self.assertEqual(files["pics/a.jpg.xmp"], "about a")

    def test_renamed(self):
        here = {"pics/a.jpg": "other"}
        db, files = self.run_import("ren", mic.MODE_MATCHING, here, action="rename")
        self.assertEqual(files["pics/a (2).jpg"], "photo a")
        self.assertEqual(files["pics/a (2).jpg.xmp"], "about a")
        self.assertNotIn("pics/a.jpg.xmp", files)
        self.assertEqual(next(db.iter_media()).get_path(), "pics/a (2).jpg")

    def test_already_in_tree(self):
        for mode in (mic.MODE_AS_PACKED, mic.MODE_MATCHING):
            with self.subTest(mode):
                here = {"IMG_1.jpg": "photo a"}
                _db, files = self.run_import("re_" + mode, mode, here, "IMG_1.jpg")
                self.assertEqual(files["IMG_1.jpg.xmp"], "about a")
                self.assertEqual(list(files.values()).count("about a"), 1)

    def test_kept(self):
        here = {"pics/a.jpg": "other"}
        _db, files = self.run_import("kept", mic.MODE_MATCHING, here)
        self.assertNotIn("about a", files.values())

    def test_data_only(self):
        here = {"IMG_1.jpg": "photo a"}
        _db, files = self.run_import("data", mic.MODE_DATA_ONLY, here, "IMG_1.jpg")
        self.assertEqual(files, here)


if __name__ == "__main__":
    unittest.main()
