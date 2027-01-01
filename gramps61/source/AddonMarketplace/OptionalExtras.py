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
"""The Recommended Addons tab of the Addon Marketplace.

It lists what can be added to Gramps to do more: what a person gains, how
large it is, and a button to get it. Nothing here is needed, and nothing is
downloaded until the person presses a button. It never asks by itself.

list_extras() makes the list, without GTK. ExtrasPage is the tab.
"""

import importlib
import importlib.util
import logging
import os
import sys

from gi.repository import GdkPixbuf, GLib, Gtk, Pango

from gramps.gen.const import GRAMPS_LOCALE as glocale, LIB_PATH
from gramps.gen.plug import PluginRegister

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = logging.getLogger(".AddonMarketplace")

READY, GET, NEEDS_ADDON = "ready", "get", "addon"


class Extra:
    """One line of the list."""

    def __init__(self, key, title, gain, size="", state=GET, addon="", start=None, after=""):
        self.key, self.title, self.gain, self.size = key, title, gain, size
        self.state = state
        self.addon = addon  # the name of the addon to get first
        self.start = start  # returns a Together of Offline Help, which downloads
        self.after = after  # what to do once it is installed
        self.job = None  # its download, when that is running
        self.wait = False  # another download is running
        self.warning = ""  # to know before the download
        self.first = False  # the extra above this one has to be there first
        self.path = ""  # of its file, once it is here
        self.open = None  # shows it; returns "" or why that did not work
        self.contents = ""  # what the button installs
        self.missing = ""  # the Python module that it needs and that is not here
        self.source = ""  # where a Python module comes from, and where it goes


def plugin_folder(plugin_id):
    """The folder of a plugin, built-in or addon, or None."""
    plugin = PluginRegister.get_instance().get_plugin(plugin_id)
    return plugin.fpath if plugin else None


def load_from(folder, name):
    """Import a module of another addon."""
    if folder not in sys.path:
        sys.path.append(folder)  # last, so it cannot hide another module
    return importlib.import_module(name)


def has_module(name):
    """Whether a Python module can be imported, without importing it."""
    if LIB_PATH not in sys.path:
        sys.path.append(LIB_PATH)
    importlib.invalidate_caches()
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def megabytes(count):
    return _("%d MB") % max(1, round(count / 1e6))


def manual_extras():
    """The PDF reader and the manual of Gramps, as one extra. Then the manual
    of the addons, and the manual in other languages."""
    title = _("Use the offline PDF manual for Help buttons")
    gain = _("Help opens at the section about what you are doing in Gramps, with "
             "no wait for a website. It stays in one window, not a new browser tab "
             "each time, and you can search the whole manual. Once downloaded, it "
             "works without the internet.")
    folder = plugin_folder("OfflineHelpViewer")
    if not folder:
        return [Extra("manuals", title, gain, state=NEEDS_ADDON, addon="Offline Help")]
    folders = load_from(folder, "OfflineHelpFolders")
    download = load_from(folder, "OfflineHelpDownload")
    here = {os.path.basename(path): path for path in folders.pdfs()}
    listed = folders.listed()
    main = download.first_manual(listed)
    addons = download.first_manual(listed, "addons")

    def get_reader():
        load_from(folder, "OfflineHelpEngine").download_engine()

    reader = None if has_module("pypdfium2") else get_reader

    def start(missing, told):
        """Download. Then Offline Help opens the manual, to show the result.
        told(problem) is called when that does not work."""
        together = download.start_together(missing, folders.for_downloads(), reader)
        try:
            load_from(folder, "OfflineHelpButtons").welcome_after(together, told)
        except Exception:  # pylint: disable=broad-except
            LOG.warning("The manual will not open by itself", exc_info=True)
        return together

    def extra(key, title, gain, item, warn=False):
        missing = [item] if item and item["file"] not in here else []
        result = Extra(
            key, title, gain, megabytes(download.size_together(missing, reader)),
            GET if missing or reader else READY,
            start=lambda told: start(missing, told),
            after=_("Offline Help is on now: User Manual and the Help buttons open "
                    "the manual. To go back, choose Restore Wiki Help in the Help menu."))
        parts = []
        if missing:
            name = (_("Gramps Addon Reference Manual") if item["kind"] == "addons"
                    else _("Gramps Reference Manual"))
            parts.append("%s (%s)" % (name, megabytes(item["bytes"])))
        if reader:
            parts.append(_("PDF library %s") % "pypdfium2 (%s)" % megabytes(download.READER_BYTES))
        result.contents = ", ".join(parts)
        if item and result.state == READY:
            result.path = os.path.normpath(here[item["file"]])
            result.open = lambda: load_from(
                folder, "OfflineHelpButtons").open_file(item["file"])
        if reader:
            # No question first: for 4 MB that is more annoying than useful.
            # The line below the text names the module, and this is the rest.
            result.missing = "pypdfium2"
            result.source = _("The PDF library comes from pypi.org, and goes in "
                              "this folder:\n%s") % LIB_PATH
        if warn:
            result.warning = download.no_translation(item)
        # Only one runs at a time. The viewer can have started it.
        running = download.Together.now
        if running:
            # Without a manual, it is only the reader: that is the first extra
            files = [part["file"] for part in running.items] or [main and main["file"]]
            if item and files == [item["file"]]:
                result.job = running
            else:
                result.wait = True
        return result

    if reader and main and main["file"] in here:
        # Say what is missing, not what the addon is good for
        title = _("Install the library for the PDF viewer")
        gain = _("The manual is on this computer, but the PDF viewer in Gramps needs "
                 "a library to show it. Without that library, the Help buttons "
                 "open the wiki.")
    result = [extra("manuals", title, gain, main, warn=True)]
    ready = not reader and any(
        item["kind"] == "manual" and item["file"] in here for item in listed)
    if addons:
        second = extra(
            "addons", _("Use an offline PDF manual for addons too"),
            _("The Help buttons of addons then open the Gramps Addon Reference "
              "Manual, when it has a chapter about that addon."), addons, warn=True)
        if not ready:  # without the first one, offline Help does not work
            second.missing = second.source = ""
            if addons["file"] in here:
                second.state = READY
                second.contents = ""  # the first one gets the library
            else:
                second.size = megabytes(addons["bytes"])
                second.contents = "%s (%s)" % (_("Gramps Addon Reference Manual"), second.size)
                second.wait, second.first = True, True
        result.append(second)
    if ready:
        for item in listed:
            if item["kind"] == "manual" and item is not main:
                result.append(extra(
                    item["id"],
                    "%s %s - %s" % (_("Gramps Reference Manual"), item["version"],
                                    language_name(item["language"])),
                    _("This manual in another language."), item))
    return result


def language_name(code):
    """The name of a language, in that language."""
    return {"en": "English", "de": "Deutsch", "fr": "Français", "he": "עברית",
            "nl": "Nederlands", "ru": "Русский"}.get(code, code)


def list_extras():
    """All the extras. One that cannot be looked at is left out."""
    result = []
    for find in (manual_extras,):
        try:
            result += find()
        except Exception:  # pylint: disable=broad-except
            LOG.warning("Recommended Addons: %s failed", find.__name__, exc_info=True)
    return result


# -------------------------------------------------------------------------
# The tab
# -------------------------------------------------------------------------
# The signs of the Addon Marketplace, for what is missing and what is here
WARNING, INSTALLED = "warning.png", "installed.svg"


def sign(name, size=16):
    """The picture of a sign, or None. The warning is the one of the desktop,
    in color, when there is one."""
    theme = Gtk.IconTheme.get_default() if name == WARNING else None
    found = theme and theme.lookup_icon("dialog-warning", size, (
        Gtk.IconLookupFlags.FORCE_REGULAR | Gtk.IconLookupFlags.FORCE_SIZE))
    try:
        if found:
            return found.load_icon()
        return GdkPixbuf.Pixbuf.new_from_file_at_size(
            os.path.join(HERE, "media", name), size, size)
    except GLib.Error:
        LOG.warning("Cannot show the sign %s", name, exc_info=True)
        return None


def icon_line(name, text):
    """A sign with a text after it."""
    line, image = Gtk.Box(spacing=4), Gtk.Image()
    image.set_from_pixbuf(sign(name))
    line.pack_start(image, False, False, 0)
    line.pack_start(text_label(text), True, True, 0)
    return line


def text_label(text, bold=False, error=False):
    label = Gtk.Label(label=text, xalign=0)
    label.set_line_wrap(True)
    label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if bold:
        label.set_attributes(bold_text())
    if error:  # the color that Gramps gives it in its own editors
        label.get_style_context().add_class("error")
    return label


def bold_text():
    found = Pango.parse_markup("<b>x</b>", -1, "\0")[1]
    attributes = Pango.AttrList()
    for attribute in found.get_attributes():
        attribute.start_index, attribute.end_index = 0, 2 ** 31 - 1
        attributes.insert(attribute)
    return attributes


class ExtrasPage(Gtk.Box):
    """The Recommended Addons tab.

    find_addon(name) shows an addon in the Addons tab.
    """

    def __init__(self, find_addon):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=6)
        self.find_addon = find_addon
        self.notes = {}  # key of an extra: what happened to it
        self.failed = set()  # the keys whose note is an error
        self.closed = False
        self.timer = 0
        self.watched = {}  # key: (download, progress bar, extra)
        self.connect("destroy", self.cb_destroy)
        self.pack_start(text_label(_(
            "Gramps works without these. Each one adds something, and nothing "
            "is downloaded until you press its button.")), False, False, 0)
        window = Gtk.ScrolledWindow()
        window.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        window.add(self.list)
        self.pack_start(window, True, True, 0)

    def cb_destroy(self, _widget):
        self.closed = True
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def fill(self):
        """Look again at what is installed, and show it."""
        for child in self.list.get_children():
            child.destroy()
        self.watched = {}
        for number, extra in enumerate(list_extras()):
            if number:
                self.list.pack_start(Gtk.Separator(), False, False, 0)
            self.list.pack_start(self.row(extra), False, False, 0)
        self.list.show_all()
        if self.watched and not self.timer:
            self.timer = GLib.timeout_add(250, self.cb_look)

    def row(self, extra):
        row = Gtk.Box(spacing=12, margin=6)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        texts.pack_start(text_label(extra.title, bold=True), False, False, 0)
        texts.pack_start(text_label(extra.gain), False, False, 0)
        if extra.contents and not extra.job:
            texts.pack_start(text_label(_("Installs: %s") % extra.contents), False, False, 0)
        if extra.missing and not extra.job:
            line = icon_line(WARNING, _("Missing: %s") % extra.missing)
            line.set_tooltip_text(extra.source)
            texts.pack_start(line, False, False, 0)
        if extra.warning:
            texts.pack_start(text_label(extra.warning, bold=True), False, False, 0)
        if extra.first and not extra.job:
            texts.pack_start(text_label(_("Install the one above first.")), False, False, 0)
        row.pack_start(texts, True, True, 0)
        job = extra.job
        if job:
            bar = Gtk.ProgressBar(valign=Gtk.Align.CENTER, show_text=True)
            bar.set_text(_("Downloading..."))
            row.pack_end(bar, False, False, 0)
            self.watched[extra.key] = job, bar, extra
            cancel = Gtk.Button(label=_("Cancel"), valign=Gtk.Align.CENTER)
            cancel.connect("clicked", self.cb_cancel, job)
            row.pack_end(cancel, False, False, 0)
        elif extra.state == READY:
            # Below the text: at the right end it stood far away from it
            texts.pack_start(icon_line(INSTALLED, _("Installed")), False, False, 0)
            if extra.open:
                button = Gtk.Button(label=_("Open the manual"), valign=Gtk.Align.CENTER)
                button.set_tooltip_text(extra.path)
                button.connect("clicked", self.cb_open, extra)
                row.pack_end(button, False, False, 0)
        else:
            if extra.state == NEEDS_ADDON:
                texts.pack_start(text_label(
                    _("It needs the addon %s.") % extra.addon), False, False, 0)
                button = Gtk.Button(label=_("Find the addon"))
                button.connect("clicked", lambda _b: self.find_addon(extra.addon))
            else:
                button = Gtk.Button(label=_("Install (%s)") % extra.size)
                if extra.source:
                    button.set_tooltip_text(extra.source)
                button.connect("clicked", self.cb_install, extra)
            button.set_sensitive(not extra.wait)
            button.set_valign(Gtk.Align.CENTER)
            row.pack_end(button, False, False, 0)
        if self.notes.get(extra.key):
            note = text_label(self.notes[extra.key], error=extra.key in self.failed)
            note.set_selectable(True)
            texts.pack_start(note, False, False, 0)
        return row

    def cb_install(self, _button, extra):
        self.forget_note(extra)
        job = None
        try:
            job = extra.start(lambda problem: self.not_opened(extra, problem))
        except Exception as err:  # pylint: disable=broad-except
            LOG.warning("Recommended Addons: %s", extra.key, exc_info=True)
            self.finish(extra, str(err) or err.__class__.__name__)
        self.fill()
        if job and extra.key not in self.watched:
            # It has ended already, as without internet: say why
            self.end(extra, job)
            self.fill()

    def forget_note(self, extra):
        self.notes.pop(extra.key, None)
        self.failed.discard(extra.key)

    def cb_open(self, _button, extra):
        self.forget_note(extra)
        problem = extra.open()
        self.fill()
        if problem:
            self.not_opened(extra, problem)

    def not_opened(self, extra, problem):
        """The manual is here, but it could not be shown."""
        self.notes[extra.key] = _("It is installed, but the manual did not open (%s).") % problem
        self.failed.add(extra.key)
        if not self.closed:
            self.fill()

    def end(self, extra, job):
        self.finish(extra, job.problem or ("" if job.cancelled else None))

    def finish(self, extra, problem):
        """problem: None when it is installed, "" when it was cancelled."""
        if problem is None:
            # Not in the place of the note that the manual did not open
            self.notes.setdefault(extra.key, extra.after)
        elif problem:
            self.notes[extra.key] = _("It was not installed. %s") % problem
            self.failed.add(extra.key)

    @staticmethod
    def cb_cancel(button, job):
        button.set_sensitive(False)
        job.cancel()  # it ends in a moment: see cb_look

    def cb_look(self):
        """Show how far the downloads are."""
        ended = False
        for job, bar, extra in self.watched.values():
            if job.running:
                bar.set_fraction(min(1.0, job.got / job.total))
                bar.set_text(_("%(got)s of %(total)s") % {
                    "got": _("%d MB") % (job.got / 1e6), "total": megabytes(job.total)})
            else:
                ended = True
                self.end(extra, job)
        if ended:
            self.timer = 0
            self.fill()  # starts a timer again when more is running
            return False
        return True
