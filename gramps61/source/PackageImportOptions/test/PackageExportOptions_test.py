#
# Copyright (C) 2026      Claude AI (wish coding by Brian McCullough)
#
"""
Run from the plugins folder, with GRAMPSHOME set to an empty folder:
    python3 PackageImportOptions/test/PackageExportOptions_test.py
Needs the Gramps example tree. Without a display, simple stand-ins take the
place of the GTK widgets, so the look of the options page is not tested.
"""

import collections
import gzip
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest import mock

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gtk

ADDON = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ADDON)

from gramps.gen.config import config
from gramps.gen.db import DbTxn
from gramps.gen.db.utils import make_database
from gramps.gen.dbstate import DbState
from gramps.gen.filters import reload_custom_filters
from gramps.gen.lib import Media, Note, StyledText, StyledTextTag, StyledTextTagType
from gramps.gen.user import User
from gramps.gen.utils.file import media_path_full
from gramps.plugins.export.exportxml import XmlWriter
from gramps.plugins.importer.importxml import importData

import PackageExportOptions as xeo
import PackageImportOptions as pio
from PackageExportOptions import CATEGORIES, GzipCommentFile, RecordsOnlyProxyDb

EXAMPLE = "/usr/share/doc/gramps/example/gramps/example.gramps"
TODAY = time.strftime("Inventory_%Y%m%d.txt")
DISPLAY = Gtk.init_check()[0]
reload_custom_filters()


class FakeWidget:
    """Stands in for the GTK widgets that the option boxes use."""

    def __init__(self, *_args, **_kwargs):
        self.active, self.sensitive, self.model, self.text = None, True, None, ""
        self.callbacks = []

    def connect(self, signal, callback):
        if signal in ("toggled", "changed", "clicked"):
            self.callbacks.append(callback)

    def set_active(self, active):
        if active != self.active and not (not active and self.active is None):
            self.active = active
            for callback in list(self.callbacks):
                callback(self)

    def get_active(self):
        if self.model is not None:
            return -1 if self.active is None else self.active
        return bool(self.active)

    def get_active_iter(self):
        if 0 <= self.get_active() < len(self.model):
            return self.model.get_iter(self.get_active())
        return None

    def set_model(self, model):
        self.model = model

    def get_model(self):
        return self.model

    def set_sensitive(self, sensitive):
        self.sensitive = bool(sensitive)

    def get_sensitive(self):
        return self.sensitive

    def get_buffer(self):
        return self

    def get_parent(self):
        return FakeWidget()

    def set_text(self, text):
        self.text = text

    def get_text(self, *_args):
        return self.text

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *args, **kwargs: None


class FakeCombo(FakeWidget):
    """A combo box; row 0 is a real choice, unlike an unticked check box."""

    def set_active(self, active):
        if active != self.active:
            self.active = active
            for callback in list(self.callbacks):
                callback(self)


def fake_gtk():
    """Return a stand-in for the Gtk module."""
    fake = mock.MagicMock()
    for name in (
        "Box Label Button Frame Image Grid HBox VBox ScrolledWindow TextView"
    ).split():
        setattr(fake, name, FakeWidget)
    fake.ComboBox = FakeCombo
    fake.ListStore = Gtk.ListStore

    class Check(FakeWidget):
        new_with_mnemonic = classmethod(lambda cls, text: cls())

    class Radio(FakeWidget):
        new_with_label_from_widget = classmethod(lambda cls, group, text: cls())

    fake.CheckButton, fake.RadioButton = Check, Radio
    return fake


def load(path):
    db = make_database("sqlite")
    db.load(":memory:")
    importData(db, path, User())
    return db


def counts(xml):
    found = re.findall(
        r"^    <(event|person|family|citation|source|placeobj|object|repository"
        r"|note|tag) ",
        xml,
        re.M,
    )
    return dict(collections.Counter(found))


class Unclosed:
    """Keeps a BytesIO readable after the writer closes it."""

    def __init__(self, data):
        self.write, self.close = data.write, lambda: None


def gzip_comment(path):
    """Read the comment from the header, without decompressing."""
    with open(path, "rb") as file:
        head = file.read(2000)
    if not head[3] & 16:
        return None
    return head[10:].split(b"\0")[1 if head[3] & 8 else 0]


def set_owner(db, name):
    owner = db.get_researcher()
    owner.set_name(name)
    db.set_researcher(owner)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = load(EXAMPLE)
        note = Note()
        person = next(cls.db.iter_person_handles())
        place = next(cls.db.iter_places())
        note.set_styledtext(
            StyledText(
                "Linked",
                [
                    StyledTextTag(
                        StyledTextTagType.LINK,
                        "gramps://Person/handle/" + person,
                        [(0, 6)],
                    )
                ],
            )
        )
        with DbTxn("test", cls.db) as trans:
            cls.db.add_note(note, trans)
            place.add_note(note.handle)
            cls.db.commit_place(place, trans)
        cls.db.bookmarks.load([person])
        cls.db.place_bookmarks.load([place.handle])
        cls.note, cls.place = note.handle, place.handle

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        # Never touch the settings of the user.
        xeo.CONFIG.filename = os.path.join(self.dir.name, "x.ini")
        xeo.CONFIG.reset()
        config.reset("export.proxy-order")  # the filters are remembered
        set_owner(self.db, "")
        for key in ("name", "email"):
            config.set("researcher.researcher-" + key, "")

    def path(self, name):
        return os.path.join(self.dir.name, name)

    def package(self, module, function, box=None):
        path = self.path("t.gpkg")
        self.assertTrue(getattr(module, function)(self.db, path, User(), box))
        with tarfile.open(path) as archive:
            names = archive.getnames()
            text = archive.extractfile(TODAY).read().decode()
            xml = gzip.decompress(archive.extractfile("data.gramps").read()).decode()
        self.assertEqual(names[0], TODAY)
        return text, xml


class ProxyTest(Base):
    def test_no_dangling_references(self):
        for categories in ((), *((c,) for c in CATEGORIES), CATEGORIES):
            proxy = RecordsOnlyProxyDb(self.db, categories)
            self.assertEqual(
                (
                    proxy.get_number_of_people(),
                    proxy.get_number_of_families(),
                    proxy.get_number_of_events(),
                ),
                (0, 0, 0),
            )
            for name in ("place", "source", "citation", "repository", "media", "note"):
                iterate = getattr(
                    proxy,
                    {"repository": "iter_repositories", "media": "iter_media"}.get(
                        name, "iter_%ss" % name
                    ),
                )
                for obj in iterate():
                    for cls, handle in obj.get_referenced_handles_recursively():
                        getter = getattr(proxy, "get_%s_from_handle" % cls.lower())
                        self.assertIsNotNone(getter(handle), (categories, cls))

    def test_places_complete(self):
        proxy = RecordsOnlyProxyDb(self.db, ("Place",))
        self.assertEqual(proxy.get_number_of_places(), self.db.get_number_of_places())
        self.assertEqual(proxy.place_bookmarks.get(), [self.place])
        self.assertEqual(proxy.bookmarks.get(), [])

    def test_original_note_keeps_link(self):
        proxy = RecordsOnlyProxyDb(self.db, ("Place",))
        self.assertFalse(proxy.get_note_from_handle(self.note).get_links())
        self.assertTrue(self.db.get_note_from_handle(self.note).get_links())


class GzipTest(unittest.TestCase):
    def test_header_and_content(self):
        data = os.urandom(300000) + b"x" * 300000
        with tempfile.TemporaryDirectory() as folder:
            for name, comment, expected in (
                ("a.gramps", "", None),
                ("a.gramps", "Sm\u00f8rrebr\u00f8d\nline 2", None),
                ("\u0416.gramps", "\u0416" * 400, None),
                ("a.gramps", "x" * 5000, b"x" * 497 + b"..."),
            ):
                path = os.path.join(folder, name)
                with GzipCommentFile(path, comment) as file:
                    for start in range(0, len(data), 70000):
                        file.write(data[start : start + 70000])
                with gzip.open(path) as file:
                    self.assertEqual(file.read(), data)
                subprocess.run(["gzip", "-t", "-S", ".gramps", path], check=True)
                found = gzip_comment(path)
                self.assertLessEqual(len(found or b""), 500)
                (found or b"").decode("utf-8" if "\u0416" in comment else "latin-1")
                if expected:
                    self.assertEqual(found, expected)
                elif not comment:
                    self.assertIsNone(found)


class PatchTest(Base):
    def test_built_in_entries_are_replaced(self):
        """The Export assistant shows one entry for each format: ours."""
        from gramps.gen.const import PLUGINS_DIR
        from gramps.gen.plug import BasePluginManager

        pmgr = BasePluginManager.get_instance()
        pmgr.reg_plugins(PLUGINS_DIR, None, None)
        pio.load_on_reg(None, None, None)
        pio.load_on_reg(None, None, None)  # Gramps can reload its plugins
        for extension, function, box in (
            ("gramps", xeo.export_xml, xeo.XmlOptionBox),
            ("gpkg", xeo.export_package, xeo.PackageOptionBox),
        ):
            found = [
                plugin
                for plugin in pmgr.get_export_plugins()
                if plugin.get_extension() == extension
            ]
            self.assertEqual(len(found), 1)
            self.assertIs(found[0].get_export_function(), function)
            self.assertIs(found[0].get_config()[1], box)

    def test_inventory_is_not_media(self):
        path = self.path("t.gpkg")
        self.assertTrue(xeo.export_package(self.db, path, User()))
        with tarfile.open(path) as archive:
            self.assertIn(TODAY, archive.getnames())
            self.assertNotIn(TODAY, pio.media_members(archive))


class ExportTest(Base):
    def test_command_line(self):
        for module, function in ((xeo, "export_package"),):
            text, xml = self.package(module, function)
            self.assertIn("Number of individuals: 2157", text)
            self.assertEqual(counts(xml)["person"], 2157)


class SidecarTest(Base):
    NAMES = ("a.jpg", "a.png", "a.xmp", "b.jpg", "B.JPG.XMP", "b.json", "c.jpg")
    PACKED = ["pics/B.JPG.XMP", "pics/a.jpg", "pics/a.png", "pics/a.xmp"]

    def tree(self, name):
        db = make_database("sqlite")
        os.makedirs(self.path(name))
        db.load(self.path(name))
        self.addCleanup(db.close)
        return db

    def test_sidecars_are_packed_and_imported(self):
        """Each once, beside its photo, and not as new media objects."""
        os.makedirs(self.path("old/pics"))
        for name in self.NAMES:
            with open(self.path("old/pics/" + name), "w") as file:
                file.write(name)
        db = self.tree("one")
        db.set_mediapath(self.path("old"))
        catalog = ["pics/a.jpg", "pics/a.png", "pics/a.xmp", "pics/b.jpg", "gone.jpg"]
        with DbTxn("test", db) as trans:
            for path in catalog:
                media = Media()
                media.set_path(path)
                db.add_media(media, trans)
        path = self.path("t.gpkg")
        self.assertTrue(xeo.export_package(db, path, User()))
        with tarfile.open(path) as archive:
            names = [x for x in archive.getnames() if x.startswith("pics/")]
        self.assertEqual(sorted(names), sorted(self.PACKED + ["pics/b.jpg"]))

        for mode in ("import_as_packed", "import_tidy"):
            other = self.tree(mode)
            other.set_mediapath(self.path(mode + "_media"))
            os.makedirs(self.path(mode + "_media"))
            with mock.patch("PackageImportMedia.add_file_chooser_bookmark"):
                getattr(pio, mode)(other, path, User())
            self.assertEqual(other.get_number_of_media(), len(catalog))
            photo = next(m for m in other.iter_media() if m.get_path().endswith("b.jpg"))
            folder = os.path.dirname(media_path_full(other, photo.get_path()))
            self.assertIn("B.JPG.XMP", os.listdir(folder))


class OptionBoxTest(Base):
    def setUp(self):
        super().setUp()
        if not DISPLAY:
            import gramps.gui.widgets

            fake = fake_gtk()
            for target, name, value in (
                (gi.repository, "Gtk", fake),
                (gramps.gui.widgets, "SimpleButton", FakeWidget),
            ):
                patch = mock.patch.object(target, name, value)
                patch.start()
                self.addCleanup(patch.stop)

    def box(self, cls):
        state = DbState()
        state.db = self.db
        box = cls(None, state, None)
        self.widget = box.get_option_box()
        return box

    def test_none_filter(self):
        saved = [list(x) for x in config.get("export.proxy-order")]
        for cls in (xeo.XmlOptionBox, xeo.PackageOptionBox):
            box = self.box(cls)
            self.assertFalse(box.no_people)
            box.category_checks["Place"].set_active(True)
            self.assertTrue(box.no_people)
            self.assertFalse(box.restrict_option.get_sensitive())
            box.category_checks["Source"].set_active(True)
            box.category_checks["Place"].set_active(False)
            self.assertEqual(box.categories, ("Source",))
            box.category_checks["Source"].set_active(False)
            self.assertFalse(box.no_people)
            self.assertEqual(box.filter_obj.get_active(), 0)
            box.category_checks["Place"].set_active(True)
            box.filter_obj.set_active(0)  # the user picks another filter
            self.assertFalse(box.category_checks["Place"].get_active())
            self.assertEqual(box.categories, ())
            self.assertTrue(box.reference_filter.get_sensitive())
            # The setting shared with the other exporters is unchanged.
            box.category_checks["Place"].set_active(True)
            self.assertEqual(
                [list(x) for x in config.get("export.proxy-order")], saved
            )

    def test_person_filter_order(self):
        """ "None" is second, and other exporters keep the right filter."""
        from gramps.gen.filters import CustomFilters, GenericFilterFactory

        customs = []
        for name in ("First", "Second"):
            customs.append(GenericFilterFactory("Person")())
            customs[-1].set_name(name)
        patch = mock.patch.object(CustomFilters, "get_filters", lambda _space: customs)
        patch.start()
        self.addCleanup(patch.stop)

        def core_box():
            state = DbState()
            state.db = self.db
            box = xeo.WriterOptionBox(None, state, None)
            box.get_option_box()
            return box

        def chosen(box):
            return box.filter_obj.get_model()[box.filter_obj.get_active()][0]

        def reset():
            box = core_box()
            box.filter_obj.set_active(0)

        self.addCleanup(reset)
        box = self.box(xeo.XmlOptionBox)
        names = [row[0] for row in box.filter_obj.get_model()]
        self.assertEqual(names[2:], ["First", "Second"])
        self.assertIn("None", names[1])
        for row, name in ((0, names[0]), (2, "First"), (3, "Second")):
            box.filter_obj.set_active(row)
            self.assertEqual(chosen(core_box()), name)
            box = self.box(xeo.XmlOptionBox)
            self.assertEqual(chosen(box), name)
            # "None" and back again
            box.category_checks["Place"].set_active(True)
            self.assertEqual(box.filter_obj.get_active(), 1)
            self.assertEqual(chosen(core_box()), name)
            box.category_checks["Place"].set_active(False)
            self.assertEqual(chosen(box), name)

    def test_dimmed_contacts(self):
        box = self.box(xeo.PackageOptionBox)
        self.assertFalse(box.owner_check.get_sensitive())
        self.assertFalse(box.researcher_check.get_sensitive())
        set_owner(self.db, "Olga Owner")
        box = self.box(xeo.PackageOptionBox)
        self.assertTrue(box.owner_check.get_sensitive())
        self.assertFalse(box.owner_check.get_active())
        config.set("researcher.researcher-name", "Rae Researcher")
        box = self.box(xeo.PackageOptionBox)
        self.assertTrue(box.researcher_check.get_active())

    def test_reset(self):
        set_owner(self.db, "Olga Owner")
        config.set("researcher.researcher-name", "Rae Researcher")
        default = config.get_default("export.proxy-order")
        for cls in (xeo.XmlOptionBox, xeo.PackageOptionBox):
            box = self.box(cls)
            for row in (0, 2, 3, 1):  # change the order of the filters
                box.swap(mock.Mock(row=row))
            self.assertNotEqual(box.get_proxy_names(), [x[0] for x in default])
            box.private_check.set_active(True)
            box.restrict_option.set_active(2)
            box.reference_filter.set_active(1)
            box.category_checks["Source"].set_active(True)
            box.owner_check.set_active(True)
            box.researcher_check.set_active(False)
            box.description.get_buffer().set_text("Old")
            for callback in getattr(box.reset_button, "callbacks", []):
                callback(box.reset_button)
            if DISPLAY:
                box.reset_button.clicked()
            self.assertEqual([list(x) for x in config.get("export.proxy-order")], default)
            self.assertFalse(box.no_people)
            self.assertEqual(box.categories, ())
            self.assertEqual(box.filter_obj.get_active(), 0)
            self.assertEqual((box.private, box.restrict_num, box.reference_num), (0, 0, 0))
            self.assertFalse(box.owner_check.get_active())
            self.assertTrue(box.researcher_check.get_active())
            self.assertEqual(box.get_description(), "")

    def test_places_only(self):
        set_owner(self.db, "Olga <Owner>")
        config.set("researcher.researcher-name", "Rae & Co")
        total = self.db.get_number_of_places()
        for module, function, cls in (
            (xeo, "export_package", xeo.PackageOptionBox),
        ):
            box = self.box(cls)
            box.category_checks["Place"].set_active(True)
            box.researcher_check.set_active(True)
            box.owner_check.set_active(True)
            box.description.get_buffer().set_text("Line 1 <&>\nLine 2")
            text, xml = self.package(module, function, box)
            self.assertRegex(
                text,
                r"\AGramps Genealogical Database Export Report\n"
                r"\w{3}, \d\d \w{3} \d{4} [\d:]{8} GMT\n"
                r"Description\n={29}\nLine 1 <&>\nLine 2\n\n"
                r"Summary\n={29}\n    Number of individuals: 0\n",
            )
            print("\n" + text + "-----")
            self.assertLess(text.index("Rae & Co"), text.index("Olga <Owner>"))
            self.assertIn("Rae & Co", text)
            self.assertIn("Number of individuals: 0", text)
            self.assertIn("<resname>Olga &lt;Owner&gt;</resname>", xml)
            comment = os.getxattr(self.path("t.gpkg"), "user.xdg.comment").decode()
            for part in ("Line 1 <&>\nLine 2", "Olga <Owner>", "Rae & Co"):
                self.assertIn(part, comment)
            self.assertEqual(
                gzip_comment(self.path("t.gpkg")).decode("latin-1"), comment
            )
            self.assertIn("Number of places: %d\n" % total, comment)
            self.assertNotIn(": 0", comment)
            print(comment + "\n-----", len(comment))
            self.assertEqual(counts(xml)["placeobj"], total)
            self.assertNotIn("person", counts(xml))
            self.assertNotIn("event", counts(xml))
            self.assertNotIn('target="person"', xml)

            # Into a new tree: only what was exported, nothing "Unknown".
            path = self.path("back.gramps")
            with open(path, "w", encoding="utf-8") as out:
                out.write(xml)
            back = load(path)
            self.assertEqual(back.get_number_of_people(), 0)
            self.assertEqual(back.get_number_of_events(), 0)
            self.assertEqual(back.get_number_of_places(), total)
            self.assertEqual(
                back.get_number_of_notes(), counts(xml).get("note", 0)
            )

    def test_unticked_contacts(self):
        set_owner(self.db, "Olga Owner")
        config.set("researcher.researcher-name", "Rae Researcher")
        for module, function, cls in (
            (xeo, "export_package", xeo.PackageOptionBox),
        ):
            box = self.box(cls)
            box.owner_check.set_active(False)
            box.researcher_check.set_active(False)
            text, xml = self.package(module, function, box)
            for name in ("Olga", "Rae"):
                self.assertNotIn(name, text)
            self.assertNotIn("Description", text)
            for comment in (
                os.getxattr(self.path("t.gpkg"), "user.xdg.comment"),
                gzip_comment(self.path("t.gpkg")),
            ):
                self.assertIn(b"Number of individuals: 2157", comment)
                self.assertNotIn(b"Olga", comment)
                self.assertNotIn(b"Rae", comment)
            # The options do not change the XML.
            self.assertIn("<resname>Olga Owner</resname>", xml)
            self.assertNotIn("Rae Researcher", xml)

    def test_failure_is_reported(self):
        user = mock.Mock(wraps=User())
        user.notify_error = mock.Mock()
        path = os.path.join(self.dir.name, "missing", "t.gramps")
        self.assertFalse(xeo.export_xml(self.db, path, user))
        self.assertFalse(xeo.export_package(self.db, path, user))
        self.assertEqual(user.notify_error.call_count, 2)

    def test_same_xml_as_core(self):
        """Whatever the options, the XML is what Gramps itself writes."""
        set_owner(self.db, "Olga Owner")
        config.set("researcher.researcher-name", "Rae Researcher")
        for strip, function, cls, member in (
            (0, "export_xml", xeo.XmlOptionBox, None),
            (2, "export_package", xeo.PackageOptionBox, "data.gramps"),
        ):
            core = io.BytesIO()
            XmlWriter(self.db, User(), strip, 0).write_handle(Unclosed(core))
            box = self.box(cls)
            box.owner_check.set_active(False)
            box.researcher_check.set_active(True)
            box.description.get_buffer().set_text("My text")
            path = self.path("same")
            self.assertTrue(getattr(xeo, function)(self.db, path, User(), box))
            if member:
                with tarfile.open(path) as archive:
                    data = archive.extractfile(member).read()
            else:
                with open(path, "rb") as file:
                    data = file.read()
            self.assertEqual(gzip.decompress(data), core.getvalue())
            comment = os.getxattr(path, "user.xdg.comment").decode()
            self.assertIn("My text", comment)
            self.assertIn("Rae Researcher", comment)
            self.assertNotIn("Olga", comment)

    def test_preview_then_export(self):
        box = self.box(xeo.PackageOptionBox)
        box.category_checks["Repository"].set_active(True)
        box.parse_options()
        db = box.get_filtered_database(self.db, preview=True)
        box.preview_dbase = db
        self.assertIs(box.get_filtered_database(self.db), db)
        self.assertEqual(db.get_number_of_people(), 0)
        self.assertEqual(db.get_number_of_places(), 0)
        self.assertEqual(db.get_number_of_repositories(), 3)

    def test_xml_and_settings(self):
        box = self.box(xeo.XmlOptionBox)
        box.category_checks["Source"].set_active(True)
        box.private_check.set_active(True)
        set_owner(self.db, "")
        config.set("researcher.researcher-name", "Rae Researcher")
        box.description.get_buffer().set_text("Two\nlines")
        path = self.path("t.gramps")
        self.assertTrue(xeo.export_xml(self.db, path, User(), box))
        with gzip.open(path, "rt", encoding="utf-8") as data:
            xml = data.read()
        self.assertEqual(counts(xml)["source"], 4)
        self.assertNotIn("placeobj", counts(xml))
        self.assertNotIn("Rae Researcher", xml)  # not in place of the owner
        xeo.CONFIG.reset()
        xeo.CONFIG.load()
        self.assertEqual(xeo.CONFIG.get("export.description"), "Two\nlines")


if __name__ == "__main__":
    unittest.main()
