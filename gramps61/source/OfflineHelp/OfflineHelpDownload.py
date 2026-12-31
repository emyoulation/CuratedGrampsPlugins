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
"""Downloads a manual to the folder manuals, when the person asks for it.

PdfList.json has the addresses, and the size and the SHA-256 checksum of each
PDF. It comes with an addon, not from the web site that has the PDFs, so a
file that was damaged or swapped there does not match and is refused. The work is done in a thread, which only
sets the attributes of a Download; the viewer looks at them now and then.
"""

import glob
import hashlib
import logging
import os
import tempfile
import threading
import time
import urllib.request

from gi.repository import GLib

from gramps.gen.const import GRAMPS_LOCALE as glocale, LIB_PATH

from OfflineHelpEngine import explain

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".OfflineHelp")

RUNNING = {}  # path: Download. The gramplet and the Help window share them.
READER_BYTES = 4000000  # about, of the PDF reader
AFTER = []  # called, in the thread, when a Together has ended


class Download:
    """One download. When running is False, either done is True, or problem
    tells what went wrong, or it was cancelled."""

    def __init__(self, item, path):
        self.item, self.path = item, path
        self.got, self.total = 0, item["bytes"]
        self.running, self.done, self.cancelled = True, False, False
        self.problem = ""
        self.refused = False  # the file is not the one in the list

    def cancel(self):
        self.cancelled = True
        if RUNNING.get(self.path) is self:
            del RUNNING[self.path]

    def work(self):
        part = None
        try:
            folder = os.path.dirname(self.path)
            os.makedirs(folder, exist_ok=True)
            # Left by a Gramps that was closed during a download
            for old in glob.glob(glob.escape(self.path) + ".*.part"):
                try:
                    os.remove(old)
                except OSError:
                    pass
            handle, part = tempfile.mkstemp(
                ".part", os.path.basename(self.path) + ".", folder)
            with os.fdopen(handle, "wb") as out:
                self.fetch(out)
            if not self.cancelled:
                os.chmod(part, 0o644)  # mkstemp makes it private
                os.replace(part, self.path)
                self.done = True
        except Exception as err:  # pylint: disable=broad-except
            if not self.cancelled:
                LOG.warning("Cannot download %s: %s", self.item["url"], err)
                self.problem = explain(err)
        finally:
            if part and os.path.exists(part):
                try:
                    os.remove(part)
                except OSError:
                    pass
            if RUNNING.get(self.path) is self:
                del RUNNING[self.path]
            self.running = False  # last: now the viewer looks at the rest

    def other_file(self, why):
        """The message for a file that is not the one in the list."""
        LOG.warning("%s: %s", self.item["file"], why)
        return _("The file is not the one that Gramps expects, so it was not kept.")

    def fetch(self, out):
        """Write the file to out. Raises OSError or ValueError."""
        request = urllib.request.Request(self.item["url"], headers={"User-Agent": "Gramps"})
        checksum = hashlib.sha256()
        with urllib.request.urlopen(request, timeout=30) as reply:
            size = int(reply.headers.get("Content-Length") or 0)
            while not self.cancelled:
                data = reply.read(65536)
                if not data:
                    break
                if not self.got and not data.startswith(b"%PDF-"):
                    raise ValueError(_(
                        "The website sent a web page, not the PDF. Some networks ask you "
                        "to sign in first. Open any web page in your browser, and then "
                        "try again."))
                if size and size != self.total:
                    self.refused = True  # no need to wait for the rest
                    raise ValueError(self.other_file("%d bytes in place of %d" % (size, self.total)))
                self.got += len(data)
                if self.got > self.total:
                    self.refused = True
                    raise ValueError(self.other_file("more than %d bytes" % self.total))
                out.write(data)
                checksum.update(data)
        if self.cancelled:
            return
        if self.got < self.total:
            raise ValueError(_("The connection was lost. Try again."))
        if checksum.hexdigest() != self.item["sha256"]:
            self.refused = True
            raise ValueError(self.other_file("the checksum is %s" % checksum.hexdigest()))


def start(item, path):
    """The Download of a file, started now unless it is running already."""
    if path not in RUNNING:
        RUNNING[path] = Download(item, path)
        threading.Thread(target=RUNNING[path].work, daemon=True).start()
    return RUNNING[path]


class Together:
    """The PDF reader and some manuals, as one download. It has the same
    attributes as a Download."""

    now = None  # the one that is running, if any

    def __init__(self, items, folder, get_reader=None):
        """get_reader downloads the reader; None when it is here already."""
        self.items, self.folder, self.get_reader = items, folder, get_reader
        self.got = 0
        self.total = size_together(items, get_reader)
        self.running, self.done, self.cancelled = True, False, False
        self.problem = ""
        self.refused = False
        self.part = None  # the Download that is running

    def cancel(self):
        self.cancelled = True
        if self.part:
            self.part.cancel()

    def work(self):
        try:
            if self.get_reader:
                self.get_reader()
                self.got += READER_BYTES
            for item in self.items:
                if not self.cancelled and not self.problem:
                    self.one(item)
            self.done = not self.cancelled and not self.problem
        except Exception as err:  # pylint: disable=broad-except
            LOG.warning("Cannot download the PDF reader: %s", err)
            self.problem = explain(err)
        finally:
            self.running = False  # first: who sees no download, sees that it ended
            if Together.now is self:
                Together.now = None
            for call in AFTER:
                call()

    def one(self, item):
        before = self.got
        self.part = start(item, os.path.join(self.folder, item["file"]))
        if self.cancelled:  # just now, before there was a part
            self.part.cancel()
        while self.part.running:
            self.got = before + self.part.got
            time.sleep(0.1)
        self.got = before + self.part.got
        self.problem, self.refused = self.part.problem, self.part.refused
        if self.part.cancelled:  # perhaps in the window of the viewer
            self.cancelled = True


def allow_reader(parent=None):
    """Ask before the PDF reader is installed: it is a Python module that is
    not part of Gramps, and other addons can use it. Returns True for yes."""
    from gramps.gui.dialog import QuestionDialog2
    import OfflineHelpEngine

    return QuestionDialog2(
        _("Install a Python module too?"),
        # The dialog reads this as markup
        GLib.markup_escape_text(_(
            "To show the manual, Gramps needs a PDF reader: the free Python module "
            "%(module)s. It is not part of Gramps.\n\n"
            "It comes from pypi.org (about %(size)d MB), and goes in this folder:\n"
            "%(folder)s\n\n"
            "Other addons can use it too. It stays there when Offline Help is "
            "removed.") % {
                "module": "pypdfium2 " + OfflineHelpEngine.ENGINE_VERSION,
                "size": READER_BYTES / 1e6, "folder": LIB_PATH}),
        _("Install"), _("Cancel"), parent=parent).run()


def size_together(items, get_reader):
    return sum(item["bytes"] for item in items) + (READER_BYTES if get_reader else 0)


def start_together(items, folder, get_reader=None):
    """The Together that is running, or a new one."""
    together = Together.now
    if together is None:
        # Its own name: it can have ended before this function has
        together = Together.now = Together(items, folder, get_reader)
        threading.Thread(target=together.work, daemon=True).start()
    return together


def first_manual(listed, kind="manual"):
    """Of a list, the manual to start with, in the language of Gramps or else
    in English. kind "addons": the one of the addons. None if there is none."""
    by_language = {item["language"]: item for item in listed if item["kind"] == kind}
    for lang in [lang for full in glocale.language for lang in (full, full[:2])] + ["en"]:
        if lang in by_language:
            return by_language[lang]
    return None


# The languages of Gramps, each in that language
NATIVE = {
    "ar": "العربية", "ba": "Башҡортса", "bg": "Български", "ca": "Català",
    "cs": "Čeština", "da": "Dansk", "de": "Deutsch", "el": "Ελληνικά",
    "en": "English", "eo": "Esperanto", "es": "Español", "fi": "Suomi",
    "fr": "Français", "ga": "Gaeilge", "he": "עברית", "hr": "Hrvatski",
    "hu": "Magyar", "is": "Íslenska", "it": "Italiano", "ja": "日本語",
    "ko": "한국어", "lt": "Lietuvių", "nb": "Norsk bokmål", "nl": "Nederlands",
    "nn": "Norsk nynorsk", "pl": "Polski", "pt": "Português",
    "ru": "Русский", "sk": "Slovenčina", "sl": "Slovenščina", "sq": "Shqip",
    "sr": "Српски", "sv": "Svenska", "ta": "தமிழ்", "tr": "Türkçe",
    "uk": "Українська", "vi": "Tiếng Việt", "zh": "中文",
}


def language_label(code):
    """A language in that language, and in the one of Gramps when that
    differs: Deutsch (German), but only English."""
    native = NATIVE.get(code[:2], code)
    names = {lang: name for name, lang in glocale.get_language_dict().items()}
    name = names.get(code) or names.get(code[:2]) or native
    if code == "en":
        name = name.split(" (")[0]  # not English (USA)
    name = name.replace(" (", ", ").rstrip(")")  # Portuguese, Brazil
    return native if name.casefold() == native.casefold() else "%s (%s)" % (native, name)


def no_translation(item):
    """What to say before the download of a manual that is not in the
    language of Gramps, or "" when it is."""
    wanted = glocale.language[0] if glocale.language else "en"
    if not item or item["language"] in (wanted, wanted[:2]):
        return ""
    return _("There is no %(wanted)s translation available. "
             "This manual is in %(language)s.") % {
                 "wanted": language_label(wanted),
                 "language": language_label(item["language"])}
