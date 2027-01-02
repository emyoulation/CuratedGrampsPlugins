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
The PDF program of the computer: its name, and how to open a manual in it at a
page. And the name of the web browser.

There is no standard way to tell a program the page. Each has its own options,
so OPTIONS has those of the programs that are known to have them. Any other
program opens the manual at its start. It does not get an address with a page:
many programs would look for a file of that name, and open nothing.
"""
import logging
import ntpath
import os
import re
import subprocess
import sys
import types

from gi.repository import Gdk, Gio, GLib

from gramps.gui.utils import open_file_with_default_application

LOG = logging.getLogger(".OfflineHelp")

# The program, without .exe: the options before the file. {page} starts at 1
INDEX = ["--page-index={page}"]
ACROBAT = ["/A", "page={page}"]
OPTIONS = {
    # --unique: always the same window, and not one more for each Help button
    "okular": ["--unique", "--page", "{page}"],
    "evince": INDEX, "papers": INDEX, "atril": INDEX, "xreader": INDEX,
    "zathura": ["-P", "{page}"],
    "sumatrapdf": ["-reuse-instance", "-page", "{page}"],
    "acrobat": ACROBAT, "acrord32": ACROBAT, "foxitpdfreader": ACROBAT,
    "foxitreader": ACROBAT, "pdfxedit": ACROBAT, "pdfxcview": ACROBAT,
}
# Web browsers take the page after the address of the file
BROWSER = re.compile(r"(google-)?chrome|chromium|firefox|librewolf|waterfox|msedge"
                     r"|microsoft-edge|brave|vivaldi|opera")
FIELD = re.compile(r"%[uUfF]")


def find():
    """The program that opens a PDF, as a Gio.AppInfo, or None. Not kept: the
    person can choose another one while Gramps runs."""
    try:
        kind = Gio.content_type_from_mime_type("application/pdf")
        return Gio.AppInfo.get_default_for_type(kind or "application/pdf", False)
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot find the PDF program", exc_info=True)
        return None


def name():
    """Its name, such as Okular, or "" when it is not known."""
    program = find()
    return program.get_display_name() or "" if program is not None else ""


def browser_name():
    """The name of the web browser, such as Firefox, or "" when it is not
    known. Python opens web pages for Gramps, and obeys $BROWSER first."""
    if os.environ.get("BROWSER"):
        return ""
    try:
        program = Gio.AppInfo.get_default_for_uri_scheme("https")
        return program.get_display_name() or "" if program is not None else ""
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot find the web browser", exc_info=True)
        return ""


def key_of(word):
    """A word of a command, as in OPTIONS. Flatpak has --command=okular."""
    word = ntpath.basename(word.partition("--command=")[2] or word).lower()
    return re.sub(r"\.exe$", "", word)


def command(words, path, page):
    """The command that opens a file at a page (the first is 1), as a list of
    words. words: the command of the program, as in its .desktop file. None
    when the program cannot be told the page."""
    address = GLib.filename_to_uri(path, None)
    boxed = key_of(words[0]) == "flatpak"
    for word in words:
        key = key_of(word)
        if key in OPTIONS:
            options = [option.format(page=page) for option in OPTIONS[key]]
            break
        # Flatpak passes on the file itself, without what follows it
        if not boxed and BROWSER.match(key):
            options, path, address = [], address + "#page=%d" % page, address + "#page=%d" % page
            break
    else:
        return None
    place = next((number for number, word in enumerate(words) if FIELD.fullmatch(word)), None)
    if place is None:
        words, place = words + ["%f"], len(words)
    file = address if words[place] in ("%u", "%U") else path
    # The options go before the @@ of Flatpak, which is around the file
    start = place - 1 if words[place - 1].startswith("@@") else place
    words = words[:start] + options + words[start:place] + [file] + words[place + 1:]
    return [word for word in words if not re.fullmatch(r"%[a-zA-Z]", word)]


def words_of(program):
    """The command of a program as a list of words."""
    if sys.platform == "win32":
        return [program.get_executable()]
    line = program.get_commandline()
    return GLib.shell_parse_argv(line)[1] if line else []


def run(words, title):
    if sys.platform == "win32":
        subprocess.Popen(words)  # pylint: disable=consider-using-with
        return
    # Gio tells the desktop who asks, so that the window comes to the front
    line = " ".join(GLib.shell_quote(word) for word in words).replace("%", "%%")
    shown = Gdk.Display.get_default()
    Gio.AppInfo.create_from_commandline(
        line, title, Gio.AppInfoCreateFlags.NONE).launch(
            [], shown.get_app_launch_context() if shown is not None else None)


def open_at(path, page, window=None):
    """Open a PDF at a page, where the first is 1, or else at its start.
    window: the parent of an error message."""
    try:
        program = find()
        # On a Mac there is no command: the system opens the file
        words = words_of(program) if program is not None and sys.platform != "darwin" else []
        words = words and words[0] and command(words, os.path.abspath(path), page)
        if words:
            run(words, program.get_name())
            return
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot open the PDF program at a page", exc_info=True)
    # Gramps uses the second argument only for the parent of an error message
    open_file_with_default_application(path, types.SimpleNamespace(window=window))
