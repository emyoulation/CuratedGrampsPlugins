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
Metadata Inspector: what the exporters write *about* an export.

Package Import Options (.gramps and .gpkg) writes a comment in the file system
and in the gzip header, and an Inventory at the start of a package. PR Gedcom
(.ged) writes the header and submitter records, and a "-not-written.txt" report
beside the file. The header of the Gramps XML is written by Gramps itself.

The files are recognized by their content, not by their names, so a file from
another program, or a media file with a comment, is read as well. Nothing here
needs GTK, the family tree, or the two addons.
"""

from __future__ import annotations

import datetime
import gzip
import io
import logging
import os
import re
import struct
import tarfile
import xml.etree.ElementTree as ET
import zipfile
import zlib
from email.utils import parsedate_to_datetime
from typing import IO, Any, NamedTuple

from gramps.gen.const import GRAMPS_LOCALE as glocale

try:
    _ = glocale.get_addon_translator(__file__).gettext
except ValueError:
    _ = glocale.translation.gettext

LOG = logging.getLogger(__name__)

# What a damaged, truncated or encrypted file raises
ERRORS = (
    OSError,
    EOFError,
    ValueError,
    RuntimeError,
    NotImplementedError,
    ET.ParseError,
    struct.error,
    tarfile.TarError,
    zipfile.BadZipFile,
    zlib.error,
)

MAX_TEXT = 1 << 20  # of an Inventory or a report
MAX_XML_HEADER = 1 << 22  # give up when the XML header has not ended by then
MAX_MESSAGES = 500  # things not written that get a row of their own

_INVENTORY_RE = re.compile(r"^(?:\./)?Inventory_\d{8}\.txt$")
_GEDCOM_RE = re.compile(r"^\s*(\d+)\s+(?:@([^@]+)@\s+)?(\S+)(?: (.*))?$")
_SURROGATE_RE = re.compile("[\udc80-\udcff]")


class Item(NamedTuple):
    """One piece of metadata; the gramplet turns it into a row."""

    section: str
    group: str
    label: str
    value: str
    tag: str = ""


# -------------------------------------------------------------------------
#
# The export report: in the comments and in the Inventory
#
# -------------------------------------------------------------------------
def report_items(section: str, text: str, tag: str) -> list[Item]:
    """
    Split an export report into items, or return [] if *text* is not one.

    The report is translated, so only its layout is used: a title, a date, and
    parts separated by blank lines. A part is a heading and its lines. In the
    Inventory there is a ruler below each heading. A comment has no rulers,
    and "..." at the end when it was cut short.
    """
    lines = text.strip().splitlines()
    if len(lines) < 2:
        return []
    try:
        parsedate_to_datetime(lines[1])
    except (TypeError, ValueError):
        return []
    items = [Item(section, "", lines[0], lines[1], tag)]

    def is_ruler(part: list[str]) -> bool:
        return len(part) > 1 and len(part[1]) > 4 and not part[1].strip("=")

    parts: list[list[str]] = [[]]
    for line in lines[2:]:
        if line.strip():
            parts[-1].append(line.strip())
        elif parts[-1]:
            parts.append([])
    has_rulers = any(map(is_ruler, parts))
    for index, part in enumerate(parts):
        if not part:
            continue
        body = part[2:] if is_ruler(part) else part[1:]
        # the last line of a comment that was cut short may have lost its value
        cut = index == len(parts) - 1 and text.rstrip().endswith("...")
        whole = body[:-1] if cut else body
        listed = bool(body) and all(": " in line for line in whole)
        if index == 0 or (is_ruler(part) if has_rulers else listed):
            if listed:
                for line in body:
                    label, _colon, value = line.partition(": ")
                    items.append(Item(section, part[0], label, value, tag))
            else:
                items.append(Item(section, "", part[0], "\n".join(body), tag))
        else:  # another paragraph of the description
            last = items[-1]
            items[-1] = last._replace(value=last.value + "\n\n" + "\n".join(part))
    return items


# -------------------------------------------------------------------------
#
# File system and gzip header
#
# -------------------------------------------------------------------------
def filesystem_items(path: str) -> list[Item]:
    """
    Return the user's extended attributes of a file (only on Linux).
    """
    if not hasattr(os, "listxattr"):
        return []
    items = []
    try:
        for name in sorted(os.listxattr(path)):
            if not name.startswith("user."):  # security.selinux and the like
                continue
            data = os.getxattr(path, name)
            try:
                text = data.decode("utf-8").rstrip("\0")
            except UnicodeDecodeError:
                text = data.hex(" ")
            label = _("Comment") if name == "user.xdg.comment" else name[5:]
            items.append(Item("filesystem", "", label, text, name))
            items += report_items("filesystem", text, name)
    except OSError as err:  # a file system without extended attributes
        LOG.debug("No extended attributes for %s: %s", path, err)
    return items


def gzip_items(stream: IO[bytes]) -> list[Item]:
    """
    Return the name, time and comment in a gzip header (RFC 1952).
    """
    # The gzip module of Python skips these fields.
    data = stream.read(1 << 18)
    flags, mtime = struct.unpack("<3xBL", data[:8])
    pos = 10
    if flags & 4:
        pos += 2 + struct.unpack_from("<H", data, pos)[0]
    fields = {}
    for flag in (8, 16):
        if flags & flag:
            end = data.find(b"\0", pos)
            if end < 0:
                break
            # Latin-1 by the standard, but UTF-8 is used for other alphabets
            try:
                fields[flag] = data[pos:end].decode("utf-8")
            except UnicodeDecodeError:
                fields[flag] = data[pos:end].decode("latin-1")
            pos = end + 1
    items = []
    if fields.get(8):
        items.append(Item("gzip", "", _("Original file name"), fields[8], "FNAME"))
    if mtime:
        moment = datetime.datetime.fromtimestamp(mtime)
        items.append(Item("gzip", "", _("Compressed on"), str(moment), "MTIME"))
    if fields.get(16):
        items.append(Item("gzip", "", _("Comment"), fields[16], "FCOMMENT"))
        items += report_items("gzip", fields[16], "FCOMMENT")
    return items


# -------------------------------------------------------------------------
#
# Gramps XML and packages
#
# -------------------------------------------------------------------------
_XML_LABELS = {
    "resname": _("Name"),
    "resaddr": _("Address"),
    "reslocality": _("Locality"),
    "rescity": _("City"),
    "resstate": _("State/County"),
    "rescountry": _("Country"),
    "respostal": _("ZIP/Postal Code"),
    "resphone": _("Phone"),
    "resemail": _("Email"),
}


def xml_items(stream: IO[bytes]) -> list[Item]:
    """
    Return the header of a Gramps XML file; the records are not read.
    """
    items = []
    parser = ET.XMLPullParser(["start", "end"])
    total = 0
    while total < MAX_XML_HEADER:
        data = stream.read(1 << 14)
        if not data:
            break
        total += len(data)
        parser.feed(data)
        for event, element in parser.read_events():
            space, _brace, name = element.tag.rpartition("}")
            if event == "start":
                if name == "database" and space:
                    version = space.rstrip("/").rpartition("/")[2]
                    items.append(
                        Item("gramps_xml", "", _("Gramps XML version"), version, "xmlns")
                    )
                continue
            if name == "header":
                return items
            text = (element.text or "").strip()
            if name == "created":
                for key, label in (
                    ("date", _("Created")),
                    ("version", _("Gramps version")),
                ):
                    if element.get(key):
                        items.append(
                            Item(
                                "gramps_xml",
                                "",
                                label,
                                element.get(key, ""),
                                "header/created/@" + key,
                            )
                        )
            elif name in _XML_LABELS and text:
                items.append(
                    Item(
                        "gramps_xml",
                        _("Researcher"),
                        _XML_LABELS[name],
                        text,
                        "header/researcher/" + name,
                    )
                )
            elif name == "mediapath" and text:
                items.append(
                    Item(
                        "gramps_xml",
                        "",
                        _("Base media path"),
                        text,
                        "header/mediapath",
                    )
                )
    return items


def package_items(stream: IO[bytes], items: list[Item]) -> None:
    """
    Add the Inventory and the XML header of a Gramps package to *items*.
    """
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            if not member.isfile():
                continue
            if _INVENTORY_RE.match(member.name):
                data = _member(archive, member).read(MAX_TEXT)
                text = data.decode("utf-8", "replace")
                items.append(Item("inventory", "", _("Text"), text, member.name))
                items += report_items("inventory", text, member.name)
            elif member.name in ("data.gramps", "./data.gramps"):
                xml = _member(archive, member)
                if xml.peek(2)[:2] == b"\x1f\x8b":
                    xml = gzip.GzipFile(fileobj=xml)
                items += xml_items(xml)
                return


def _member(archive: tarfile.TarFile, member: tarfile.TarInfo) -> Any:
    """Return the content of a regular file in an archive, as a stream."""
    return archive.extractfile(member)


# -------------------------------------------------------------------------
#
# GEDCOM
#
# -------------------------------------------------------------------------
_GEDCOM_LABELS = {
    "HEAD.SOUR": _("Program ID"),
    "HEAD.SOUR.NAME": _("Program"),
    "HEAD.SOUR.VERS": _("Program version"),
    "HEAD.SOUR.CORP": _("Program publisher"),
    "HEAD.DEST": _("Receiving program"),
    "HEAD.DATE": _("Date"),
    "HEAD.DATE.TIME": _("Time"),
    "HEAD.SUBM": _("Submitter"),
    "HEAD.FILE": _("Original file name"),
    "HEAD.COPR": _("Copyright"),
    "HEAD.GEDC.VERS": _("GEDCOM version"),
    "HEAD.GEDC.FORM": _("GEDCOM form"),
    "HEAD.CHAR": _("Character set"),
    "HEAD.LANG": _("Language"),
    "HEAD.PLAC.FORM": _("Place types"),
    "HEAD.SCHMA.TAG": _("Extension tag"),
    "HEAD.NOTE": _("Description"),
    "SUBM.NAME": _("Name"),
    "SUBM.ADDR": _("Address"),
    "SUBM.ADDR.ADR1": _("Address"),
    "SUBM.ADDR.CITY": _("City"),
    "SUBM.ADDR.STAE": _("State/County"),
    "SUBM.ADDR.POST": _("ZIP/Postal Code"),
    "SUBM.ADDR.CTRY": _("Country"),
    "SUBM.PHON": _("Phone"),
    "SUBM.EMAIL": _("Email"),
    "SUBM.WWW": _("Web address"),
}


def gedcom_items(stream: IO[bytes], encoding: str = "utf-8-sig") -> list[Item]:
    """
    Return the header of a GEDCOM file and the submitter it points to.
    """
    items: list[Item] = []
    path: list[str] = []  # the tags of the line being read, by level
    wanted: set[str] = set()  # the submitters that were not found yet
    group = ""
    reading = False
    text = io.TextIOWrapper(stream, encoding, errors="surrogateescape")
    for line in text:
        # Past the header, only the lines that start a record matter.
        if not reading and not line.lstrip().startswith("0"):
            continue
        if _SURROGATE_RE.search(line):  # not UTF-8 after all
            data = line.encode("utf-8", "surrogateescape")
            line = data.decode("cp1252", "replace")
        match = _GEDCOM_RE.match(line.rstrip("\r\n"))
        if not match:
            continue
        level, xref, tag, value = int(match[1]), match[2], match[3], match[4] or ""
        if level == 0:
            if group and not wanted:
                break  # everything was found; the rest are the records
            reading = tag == "HEAD" or (tag == "SUBM" and xref in wanted)
            wanted.discard(xref or "")
            group = _("Submitter") if tag == "SUBM" else _("Header")
        if not reading:
            continue
        if tag in ("CONT", "CONC") and level and items:
            joint = "\n" if tag == "CONT" else ""
            items[-1] = items[-1]._replace(value=items[-1].value + joint + value)
            continue
        path[level:] = [tag]
        name = ".".join(path)
        pointer = re.match(r"^@([^@]+)@$", value)
        if name == "HEAD.SUBM" and pointer:
            wanted.add(pointer[1])
        # An address may be only in the CONT lines, or only in the parts.
        if value or name == "SUBM.ADDR":
            value = value.replace("@@", "@")
            label = _GEDCOM_LABELS.get(name) or name.partition(".")[2] or name
            items.append(Item("gedcom", group, label, value, name))
    text.detach()
    return [item for item in items if item.value]


def not_written_items(path: str) -> list[Item]:
    """
    Return the report of PR Gedcom on what an export left out, if there is one.
    """
    name = not_written_name(path)
    if not name or not os.path.isfile(name):
        return []
    with open(name, encoding="utf-8", errors="replace") as handle:
        text = handle.read(MAX_TEXT)
    head, _blank, body = text.partition("\n\n")
    title, *more = head.splitlines() or [""]
    tag = os.path.basename(name)
    items = [Item("not_written", "", _("Report"), title, tag)]
    if len(more) > 1:
        items.append(Item("not_written", "", _("GEDCOM file"), more[0], tag))
    if more:
        items.append(Item("not_written", "", _("Date"), more[-1], tag))
    # PR Gedcom writes the report after the GEDCOM file, and leaves an old
    # report when a later export has nothing to report.
    if os.path.getmtime(name) < os.path.getmtime(path) - 2:
        items.append(
            Item(
                "not_written",
                "",
                _("Caution"),
                _("The report is older than the GEDCOM file."),
                tag,
            )
        )
    messages = [line for line in body.splitlines() if line.strip()]
    for number, message in enumerate(messages[:MAX_MESSAGES], 1):
        items.append(
            Item("not_written", _("Not written"), str(number), message, tag)
        )
    if len(messages) > MAX_MESSAGES:
        items.append(
            Item(
                "not_written",
                _("Not written"),
                "\u2026",
                _("%d more in the report file") % (len(messages) - MAX_MESSAGES),
                tag,
            )
        )
    return items


def not_written_name(path: str) -> str:
    """
    Return the name PR Gedcom gives the report on a .ged file, or "".
    """
    root, extension = os.path.splitext(path)
    return root + "-not-written.txt" if extension.lower() == ".ged" else ""


# -------------------------------------------------------------------------
#
# Any file
#
# -------------------------------------------------------------------------
def _content_items(stream: IO[bytes], items: list[Item]) -> None:
    """
    Add what a Gramps package, Gramps XML or GEDCOM file says to *items*.
    """
    head = stream.read(1024)
    stream.seek(0)
    if head[257:262] == b"ustar":
        package_items(stream, items)
    elif b"<database" in head and b"/xml/" in head and b"ramps" in head:
        items += xml_items(stream)
    else:
        encoding = "utf-16" if head[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        start = head[:64].decode(encoding, "replace")
        if re.match(r"\s*0\s+HEAD\b", start):
            items += gedcom_items(stream, encoding)


def read_exports(path: str) -> tuple[list[Item], bool]:
    """
    Return the metadata of exports in a file, and whether the file was sound.
    """
    items = filesystem_items(path)
    try:
        with open(path, "rb") as file:
            magic = file.read(4)
            file.seek(0)
            if magic[:3] == b"\x1f\x8b\x08":
                items += gzip_items(file)
                file.seek(0)
                with gzip.GzipFile(fileobj=file) as unzipped:
                    _content_items(unzipped, items)
            elif magic == b"PK\x03\x04":
                with zipfile.ZipFile(file) as archive:
                    if "gedcom.ged" in archive.namelist():  # GEDZIP
                        with archive.open("gedcom.ged") as gedcom:
                            items += gedcom_items(gedcom)
            else:
                _content_items(file, items)
        items += not_written_items(path)
    except ERRORS as err:
        LOG.debug("Could not read all of %s: %s", path, err)
        return items, False
    return items, True
