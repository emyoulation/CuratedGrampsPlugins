#
# Copyright (C) 2026      Claude AI (wish coding by Brian McCullough)
#
"""
Tests of what Metadata Inspector reads from exports. Run from the plugins folder:
    python3 MetadataInspector/test/metadatainspector_exports_test.py
"""

import gzip
import io
import os
import struct
import sys
import tarfile
import tempfile
import unittest
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import metadatainspector_exports as mx

COMMENT = """Gramps Genealogical Database Export Report
Sat, 26 Dec 2026 18:00:00 GMT
Description
Places of Þingvellir, for Kari

Second paragraph: with a colon

Summary
Number of places: 12
Number of notes: 3

Researcher
Name: Ann Smith
Email: ann@example.org"""

INVENTORY = """Gramps Genealogical Database Export Report
Sat, 26 Dec 2026 18:00:00 GMT
Description
=============================
First

Second

Summary
=============================
    Number of places: 12
"""

XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE database PUBLIC "-//Gramps//DTD Gramps XML 1.7.2//EN"
"http://gramps-project.org/xml/1.7.2/grampsxml.dtd">
<database xmlns="http://gramps-project.org/xml/1.7.2/">
  <header>
    <created date="2026-12-26" version="6.0.8"/>
    <researcher>
      <resname>Ann &amp; Bob</resname>
    </researcher>
    <mediapath>/media</mediapath>
  </header>
  <people><person"""  # the records are not read, so this is no problem

GEDCOM = """0 HEAD
1 SOUR Gramps
2 VERS 6.0.8
1 SUBM @SUBM@
1 GEDC
2 VERS 5.5.1
1 PLAC
2 FORM City, County
1 NOTE One
2 CONC  line
2 CONT Two
0 @I1@ INDI
1 NAME Not /Shown/
0 @SUBM@ SUBM
1 NAME Zoë Smith
1 ADDR
2 CITY Austin
0 TRLR
"""


def gz(data, comment=b"", name=b"a.gramps"):
    """Compress as PackageExportOptions.GzipCommentFile does."""
    flags = (8 if name else 0) | (16 if comment else 0)
    head = struct.pack("<4BL2B", 0x1F, 0x8B, 8, flags, 1000000000, 2, 255)
    head += b"".join(field + b"\0" for field in (name, comment) if field)
    deflate = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
    body = deflate.compress(data) + deflate.flush()
    return head + body + struct.pack("<2L", zlib.crc32(data), len(data))


def tar(*members):
    """Return a tar archive of (name, data) members."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return out.getvalue()


class ExportTests(unittest.TestCase):
    """Each kind of export, and what can be wrong with it."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def read(self, name, data, sound=True):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as handle:
            handle.write(data)
        items, was_sound = mx.read_exports(path)
        self.assertEqual(was_sound, sound)
        return {(i.section, i.group, i.label): i.value for i in items}

    def test_comment(self):
        found = self.read("a.gramps", gz(XML, COMMENT.encode()))
        self.assertEqual(found["gzip", "", "Comment"], COMMENT)
        self.assertEqual(found["gzip", "", "Original file name"], "a.gramps")
        self.assertEqual(
            found["gzip", "", "Description"],
            "Places of Þingvellir, for Kari\n\nSecond paragraph: with a colon",
        )
        self.assertEqual(found["gzip", "Summary", "Number of places"], "12")
        self.assertEqual(found["gzip", "Researcher", "Name"], "Ann Smith")
        self.assertEqual(found["gramps_xml", "Researcher", "Name"], "Ann & Bob")
        self.assertEqual(found["gramps_xml", "", "Gramps XML version"], "1.7.2")
        self.assertEqual(found["gramps_xml", "", "Base media path"], "/media")

    def test_latin1_and_shortened_comment(self):
        text = COMMENT.replace("Þ", "é")[:-9] + "..."
        found = self.read("a.gramps", gz(XML, text.encode("latin-1")))
        self.assertIn("éingvellir", found["gzip", "", "Description"])
        self.assertEqual(found["gzip", "Researcher", "Email"], "ann@ex...")

    def test_other_comment(self):
        found = self.read("a.svgz", gz(b"<svg/>", b"my drawing"))
        self.assertEqual(found["gzip", "", "Comment"], "my drawing")

    def test_package(self):
        data = tar(
            ("Inventory_20261226.txt", INVENTORY.encode()),
            ("photo.jpg", b"x" * 5000),
            ("data.gramps", XML),
        )
        for name, content in (("a.gpkg", gz(data)), ("b.gpkg", data)):
            found = self.read(name, content)
            self.assertEqual(found["inventory", "", "Description"], "First\n\nSecond")
            self.assertEqual(found["inventory", "Summary", "Number of places"], "12")
            self.assertEqual(found["gramps_xml", "", "Created"], "2026-12-26")
        found = self.read("c.gpkg", tar(("data.gramps", gzip.compress(XML))))
        self.assertEqual(found["gramps_xml", "", "Gramps version"], "6.0.8")

    def test_gedcom(self):
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "cp1252"):
            for newline in ("\n", "\r\n", "\r"):
                with self.subTest(encoding=encoding, newline=newline):
                    text = GEDCOM.replace("\n", newline)
                    found = self.read("a.ged", text.encode(encoding))
                    self.assertEqual(found["gedcom", "Header", "Program ID"], "Gramps")
                    self.assertEqual(
                        found["gedcom", "Header", "Place types"], "City, County"
                    )
                    self.assertEqual(
                        found["gedcom", "Header", "Description"], "One line\nTwo"
                    )
                    self.assertEqual(found["gedcom", "Submitter", "Name"], "Zoë Smith")
                    self.assertEqual(found["gedcom", "Submitter", "City"], "Austin")
                    self.assertNotIn("Not /Shown/", found.values())

    def test_gedzip(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            archive.writestr("gedcom.ged", GEDCOM)
        found = self.read("a.gdz", out.getvalue())
        self.assertEqual(found["gedcom", "Header", "GEDCOM version"], "5.5.1")

    def test_not_written_report(self):
        report = os.path.join(self.folder, "a-not-written.txt")
        with open(report, "w", encoding="utf-8") as handle:
            handle.write("2 things\n/x/a.ged\n2026-12-26 12:00\n\nFirst\nSecond\n")
        found = self.read("a.ged", GEDCOM.encode())
        self.assertEqual(found["not_written", "", "Report"], "2 things")
        self.assertEqual(found["not_written", "Not written", "2"], "Second")
        self.assertNotIn(("not_written", "", "Caution"), found)
        os.utime(report, (1, 1))
        found = self.read("a.ged", GEDCOM.encode())
        self.assertIn(("not_written", "", "Caution"), found)

    @unittest.skipUnless(hasattr(os, "setxattr"), "only on Linux")
    def test_file_system_comment(self):
        path = os.path.join(self.folder, "a.txt")
        with open(path, "w", encoding="utf-8"):
            pass
        try:
            os.setxattr(path, "user.xdg.comment", COMMENT.encode())
        except OSError:
            self.skipTest("no extended attributes here")
        items, _sound = mx.read_exports(path)
        self.assertEqual(items[0].value, COMMENT)
        self.assertIn(
            mx.Item(
                "filesystem", "Summary", "Number of notes", "3", "user.xdg.comment"
            ),
            items,
        )

    def test_damaged_and_unrelated_files(self):
        whole = gz(tar(("a.jpg", os.urandom(9000)), ("data.gramps", XML)), b"note")
        found = self.read("a.gpkg", whole[:5000], sound=False)
        self.assertEqual(found["gzip", "", "Comment"], "note")
        self.read("b.gramps", b"\x1f\x8b\x08", sound=False)
        self.read("c.zip", b"PK\x03\x04 not a zip", sound=False)
        for data in (b"", b"x", os.urandom(3000).replace(b"\x1f", b"")):
            self.assertEqual(self.read("d.jpg", b"\xff" + data), {})


if __name__ == "__main__":
    unittest.main()
