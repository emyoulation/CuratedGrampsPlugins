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
# along with this program; if not, see <https://www.gnu.org/licenses/>.
#
"""Where the manual PDFs, their list and their indexes are.

PdfList.json, in this folder, has the PDFs that can be downloaded, and the
folder indexes has an index for each of them. tools/update_list.py makes them.

Downloads go in USER_PLUGINS/GrampsReferenceUpdates/manuals. That is a folder
for reference files, not an addon: other kinds of files can get a subfolder
next to manuals. They never go next to this module: as a built-in plugin of
Gramps it is in PLUGINS_DIR, where a person may not write. The download makes
the folders that do not exist yet.

An index fits one build of a PDF only. It is found by the SHA-256 of the PDF.
"""

import glob
import hashlib
import json
import logging
import os

from gramps.gen.const import GRAMPS_LOCALE as glocale, USER_PLUGINS

LOG = logging.getLogger(".OfflineHelp")
HERE = os.path.dirname(os.path.abspath(__file__))
REFERENCE_FOLDER = "GrampsReferenceUpdates"  # not an addon: only files


def is_built_in():
    """Whether this is a plugin of Gramps itself, not an installed addon."""
    ours = os.path.normcase(os.path.join(os.path.abspath(USER_PLUGINS), ""))
    return not os.path.normcase(HERE).startswith(ours)


def listed():
    """The manuals that can be downloaded, from PdfList.json."""
    path = os.path.join(HERE, "PdfList.json")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        if data["format"] != 1:
            raise ValueError("it is for a newer version of Offline Help")
        return [item for item in data["items"] if usable(item)]
    except (OSError, ValueError, KeyError, TypeError) as err:
        LOG.warning("Cannot use %s: %s", path, err)
        return []


def usable(item):
    """Whether an entry of the list is a manual that can be downloaded."""
    return bool(item["kind"] in ("manual", "addons") and not item["sign_in"]
                and item["url"].startswith("https://") and item["bytes"] and item["sha256"]
                and item["file"] == os.path.basename(item["file"]))


_CHECKSUMS = {}  # (path, size, date): SHA-256


def checksum(path):
    """The SHA-256 of a file; remembered, because it is asked for often."""
    about = os.stat(path)
    key = path, about.st_size, about.st_mtime
    if key not in _CHECKSUMS:
        total = hashlib.sha256()
        with open(path, "rb") as handle:
            for data in iter(lambda: handle.read(1 << 20), b""):
                total.update(data)
        _CHECKSUMS[key] = total.hexdigest()
    return _CHECKSUMS[key]


def index_path(language, name):
    """Where an index is: in indexes for English, which F1 always needs, and
    in locale with the other translated files for another language."""
    folder = ("indexes",) if language == "en" else ("locale", language)
    return os.path.join(HERE, *folder, os.path.basename(name))


def index_of(path):
    """The path of the index for this very PDF, or None."""
    wanted = checksum(path)
    for item in listed():
        for build in item, item.get("previous") or {}:
            if build.get("sha256") == wanted and build.get("index"):
                index = index_path(item["language"], build["index"])
                if os.path.exists(index):
                    return index
    return None


_ENGLISH = set()


def english_anchors():
    """The anchors of the English manual. They are in the index that comes
    with the viewer, so no PDF is needed."""
    if not _ENGLISH:
        for item in listed():
            if item["kind"] == "manual" and item["language"] == "en" and item.get("index"):
                with open(index_path("en", item["index"]), encoding="utf-8") as handle:
                    _ENGLISH.update(json.load(handle)["anchors"])
                break
    return _ENGLISH


def pdfs():
    """The PDFs that are on this computer."""
    return glob.glob(os.path.join(glob.escape(for_downloads()), "*.pdf"))


def guides():
    """The paths of the guide to this addon, a PDF in each language: English in
    media, and the others in locale."""
    here = glob.escape(HERE)
    return (glob.glob(os.path.join(here, "media", "README.pdf"))
            + sorted(glob.glob(os.path.join(here, "locale", "*", "README_*.pdf"))))


def guide():
    """The path of the guide to this addon, a PDF, in the language of Gramps or
    else in English. None when it is not in the package."""
    for lang in [lang for full in glocale.language for lang in (full, full[:2])] + ["en"]:
        path = (os.path.join(HERE, "media", "README.pdf") if lang.startswith("en")
                else os.path.join(HERE, "locale", lang, "README_%s.pdf" % lang))
        if os.path.exists(path):
            return path
    return None


def for_downloads():
    """The folder that a new PDF goes in. It may not exist yet."""
    return os.path.join(USER_PLUGINS, REFERENCE_FOLDER, "manuals")
