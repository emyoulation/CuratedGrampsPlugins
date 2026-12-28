#
# Copyright (C) 2026      Claude AI (wish coding by Brian McCullough)
#
"""
Sidecar files stay with their media files in every kind of import. Run from
the plugins folder, with GRAMPSHOME set to an empty folder:
    python3 PackageImportOptions/test/PackageImportSidecar_test.py
"""

import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from gramps.gen.db import DbTxn
from gramps.gen.db.utils import make_database
from gramps.gen.lib import Media
from gramps.gen.user import User
from gramps.gen.utils.file import create_checksum, media_path_full

import PackageExportOptions as xeo
import PackageImportMedia as pim
import PackageImportOptions as pio

ALL_MODES = ("import_as_packed", "import_tidy", "import_matching")
PACKED = {
    "pics/a.jpg": "photo a",
    "pics/A.JPG.XMP": "about a",
    "pics/a.xmp": "more about a",
    "pics/b.jpg": "photo b",
}


class SidecarImportTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = folder.name
        pio.CONFIG.filename = self.path("x.ini")  # never the settings of the user
        pio.CONFIG.reset()
        patch = mock.patch.object(pim, "add_file_chooser_bookmark", lambda _x: False)
        patch.start()
        self.addCleanup(patch.stop)
        self.messages = []
        self.write("old", PACKED)
        source = self.tree("source", "old", ["pics/a.jpg", "pics/b.jpg"])
        self.package = self.path("t.gpkg")
        self.assertTrue(xeo.export_package(source, self.package, User()))

    def path(self, *names):
        return os.path.join(self.dir, *names)

    def write(self, base, files):
        for name, text in files.items():
            os.makedirs(os.path.dirname(self.path(base, name)), exist_ok=True)
            with open(self.path(base, name), "w", encoding="utf-8") as file:
                file.write(text)

    def files(self, base):
        found = {}
        for folder, _dirs, names in os.walk(self.path(base)):
            for name in names:
                path = os.path.join(folder, name)
                with open(path, encoding="utf-8") as file:
                    found[os.path.relpath(path, self.path(base))] = file.read()
        return found

    def tree(self, name, base, media):
        db = make_database("sqlite")
        os.makedirs(self.path("tree_" + name))
        db.load(self.path("tree_" + name))
        self.addCleanup(db.close)
        os.makedirs(self.path(base), exist_ok=True)
        db.set_mediapath(self.path(base))
        with DbTxn("test", db) as trans:
            for path in media:
                obj = Media()
                obj.set_path(path)
                obj.set_checksum(create_checksum(media_path_full(db, path)))
                db.add_media(obj, trans)
        return db

    def run_import(self, mode, base, media=(), action="keep", user=None):
        db = self.tree(mode + base, base, media)
        pio.CONFIG.set("import.conflict_action", action)
        user = user or User()
        user.info = lambda _title, text, *_args, **_kwargs: self.messages.append(text)
        self.assertTrue(getattr(pio, mode)(db, self.package, user))
        return db

    def check_beside(self, db, count=2):
        """Photo a has both its sidecars, under its own name."""
        self.assertEqual(db.get_number_of_media(), count)
        for obj in db.iter_media():
            path = media_path_full(db, obj.get_path())
            with open(path, encoding="utf-8") as file:
                if file.read() != "photo a":
                    continue
            for sidecar, text in (
                (path + ".XMP", "about a"),
                (path[:-4] + ".xmp", "more about a"),
            ):
                if sidecar.endswith(".jpg.XMP"):
                    found = os.listdir(os.path.dirname(path))
                    wanted = os.path.basename(sidecar).lower()
                    name = next(x for x in found if x.lower() == wanted)
                    sidecar = os.path.join(os.path.dirname(path), name)
                with open(sidecar, encoding="utf-8") as file:
                    self.assertEqual(file.read(), text)
            return path
        self.fail("no photo a")

    def test_new(self):
        for mode in ALL_MODES:
            with self.subTest(mode):
                self.check_beside(self.run_import(mode, "new_" + mode))
                self.assertIn("2 sidecar files were extracted", self.messages[-1])

    def test_photo_already_in_tree(self):
        """The sidecars go to the photo in the tree, and take its name."""
        for mode in ALL_MODES:
            with self.subTest(mode):
                base = "reuse_" + mode
                self.write(base, {"album/IMG_1.jpg": "photo a"})
                path = self.check_beside(self.run_import(mode, base, ["album/IMG_1.jpg"]))
                self.assertEqual(path, self.path(base, "album/IMG_1.jpg"))
                files = [x for x in self.files(base) if "xmp" in x.lower()]
                self.assertEqual(len(files), 2, files)

    def test_all_photos_already_in_tree(self):
        self.write("all", {"x.jpg": "photo a", "y.jpg": "photo b"})
        self.check_beside(self.run_import("import_tidy", "all", ["x.jpg", "y.jpg"]))

    def test_renamed(self):
        self.write("ren", {"pics/a.jpg": "other", "pics/a.jpg.xmp": "about other"})
        path = self.check_beside(self.run_import("import_matching", "ren", (), "rename"))
        self.assertTrue(path.endswith("a (2).jpg"), path)
        files = self.files("ren")
        self.assertEqual(files["pics/a.jpg"], "other")
        self.assertEqual(files["pics/a.jpg.xmp"], "about other")

    def test_overwritten(self):
        self.write("over", {"pics/a.jpg": "other", "pics/a.xmp": "about other"})
        self.check_beside(self.run_import("import_matching", "over", (), "overwrite"))

    def test_kept(self):
        """The sidecar of a photo that is not extracted is not put on another."""
        before = {"pics/a.jpg": "other", "pics/b.jpg": "photo b"}
        self.write("kept", before)
        self.run_import("import_matching", "kept")
        self.assertEqual(self.files("kept"), before)
        self.assertIn("2 sidecar files were not extracted", self.messages[-1])

    def test_different_sidecar(self):
        """Same photo, but its sidecar was edited: never replaced unasked."""
        for action, text in (("keep", "mine"), ("rename", "mine"), ("overwrite", "more about a")):
            with self.subTest(action):
                base = "diff_" + action
                self.write(base, {"pics/a.jpg": "photo a", "pics/a.xmp": "mine"})
                self.run_import("import_matching", base, (), action)
                self.assertEqual(self.files(base)["pics/a.xmp"], text)
                self.assertEqual(self.files(base)["pics/A.JPG.XMP"], "about a")

    def test_question(self):
        """In the window: no Rename for a sidecar, and Cancel changes nothing."""
        self.write("ask", {"pics/a.jpg": "photo a", "pics/a.xmp": "mine"})
        before = self.files("ask")
        user = User()
        user.uistate = SimpleNamespace()
        db = self.tree("ask", "ask", ())
        with mock.patch.object(pim, "ask_conflict", return_value=None) as ask:
            self.assertIsNone(pio.import_matching(db, self.package, user))
        self.assertIs(ask.call_args.kwargs["can_rename"], False)
        self.assertEqual(self.files("ask"), before)
        self.assertEqual(db.get_number_of_media(), 0)

    def test_split(self):
        names = ["p/a.jpg", "p/a.png", "p/a.xmp", "p/a.json", "q/a.xmp", "p/c.xmp",
                 "p/c.mie", "p/A.JPG.json"]
        media, sidecars = pim.split_sidecars(dict.fromkeys(names))
        self.assertEqual(
            sidecars,
            {
                "p/a.xmp": {"p/a.jpg": "a", "p/a.png": "a"},
                "p/A.JPG.json": {"p/a.jpg": "a.jpg"},
            },
        )
        self.assertEqual(set(media), set(names) - set(sidecars))

    def test_count_shown(self):
        db = self.tree("count", "count", ())
        self.assertEqual(pio.preview_info(db, self.package)["count"], 2)


if __name__ == "__main__":
    unittest.main()
