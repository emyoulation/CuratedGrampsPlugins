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
Offline Help gramplet: the Gramps user manual inside Gramps.

It lists the PDFs on this computer (OfflineHelpFolders.py), shows one with
the PDF engine (OfflineHelpEngine.py), which is the same on Linux, Windows and
macOS, and searches its text. The Contents list and the Help buttons go to a
heading with the index of the PDF, which tools/update_list.py makes.

ManualView is the viewer itself. The gramplet shows one, and so does the
window that the Help buttons open (OfflineHelpButtons.py).

The list of manuals also has those of PdfList.json that are not on this
computer. Choosing one shows a button that downloads it (OfflineHelpDownload.py).
"""

import collections
import json
import logging
import os
import re
import shutil
import sys
from urllib.parse import quote, unquote

from gi.repository import Gdk, GLib, Gtk, Pango
from gi.repository.GLib import markup_escape_text

from gramps.gen.config import config as configman
from gramps.gen.const import GRAMPS_LOCALE as glocale, URL_MANUAL_PAGE, URL_WIKISTRING
from gramps.gen.plug import Gramplet
from gramps.gui import display

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)
import OfflineHelpDownload  # noqa: E402
import OfflineHelpEngine  # noqa: E402
import OfflineHelpFolders  # noqa: E402
import OfflineHelpMatch  # noqa: E402
import OfflineHelpPages  # noqa: E402
import OfflineHelpPlaces  # noqa: E402
import OfflineHelpProgram  # noqa: E402
import OfflineHelpSigns  # noqa: E402

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".OfflineHelp")

# The languages that have a manual, by the ending of the file name
LANGUAGES = {
    "en": "English",
    "de": "Deutsch",
    "fr": "Français",
    "he": "עברית",
    "nl": "Nederlands",
    "ru": "Русский",
}

# -------------------------------------------------------------------------
# Settings: OfflineHelpViewer.ini next to this module, with a ";; [meta]"
# block at the top. As a built-in plugin, where this folder may not be
# written, the file is with the settings of Gramps. manual.last is the file name of the manual chosen last;
# when empty, or when that file is gone, the manual in the language of Gramps
# is shown, or offered for download.
# -------------------------------------------------------------------------
MY_PLUGIN_ID = "OfflineHelpViewer"
SCHEMA_VERSION = "1"
CONFIG = configman.register_manager(MY_PLUGIN_ID, __file__, use_plugins_path=False,
                                    use_config_path=OfflineHelpFolders.is_built_in())
CONFIG.register("manual.last", "")
CONFIG.register("help.in-pdf", False)  # the Help buttons open the PDF manuals
CONFIG.register("help.in-program", False)  # and then in the PDF program of the computer
CONFIG.register("help.chosen", False)  # that was chosen, by the person or an installation
CONFIG.register("view.mode", "scroll")  # or page, half: see OfflineHelpPages.set_mode()
CONFIG.register("window.width", 0)  # of the manual window; 0: nobody changed its size yet
CONFIG.register("window.height", 0)
CONFIG.register("window.maximized", False)


# True while Ctrl+F1 is handled: the manual window opens anew
use_defaults = False


def read_meta(path):
    """The settings of the ";; [meta]" comment block of a settings file."""
    with open(path, encoding="utf-8") as handle:
        lines = [line[2:].strip() for line in handle if line.startswith(";;")]
    if "[meta]" not in lines:
        return {}
    pairs = (line.split("=", 1) for line in lines if "=" in line)
    return {key.strip(): value.strip().strip("'\"") for key, value in pairs}


def load_config():
    """Load the settings file, or set an incompatible one aside."""
    path = CONFIG.filename
    if not os.path.exists(path):
        return
    try:
        meta = read_meta(path)
        if (meta.get("plugin_id"), meta.get("schema_version")) == (
                MY_PLUGIN_ID, SCHEMA_VERSION):
            CONFIG.load()
            return
        shutil.copy2(path, path + ".bak")
        LOG.warning("%s is not compatible: using the defaults. The old file "
                    "is kept as %s.bak", path, path)
    except (OSError, UnicodeDecodeError) as err:
        LOG.warning("Cannot read %s: %s", path, err)


def save_config():
    CONFIG.save(comments=["[meta]", "plugin_id='%s'" % MY_PLUGIN_ID,
                          "schema_version='%s'" % SCHEMA_VERSION])


load_config()


# -------------------------------------------------------------------------
# Manuals and anchors
# -------------------------------------------------------------------------
class Manual:
    """One manual PDF: its file, language and version."""

    def __init__(self, path, item=None):
        self.path = path
        self.item = item  # of PdfList.json, when it has to be downloaded
        self.file = os.path.basename(path)
        stem = os.path.splitext(self.file)[0]
        found = re.search(r"_([a-z]{2}(?:_[A-Z]{2})?)$", stem)
        self.lang = found.group(1) if found else "en"
        base = stem[:found.start()] if found else stem
        version = re.search(r"\d+\.\d+", base)
        self.version = version.group(0) if version else ""
        self.base = base
        language = LANGUAGES.get(self.lang, self.lang)
        # "user", the manual of Gramps, or "addons", the one of the addons
        self.kind = "addons" if "Addons" in base else "user"
        name = _("Addons") if self.kind == "addons" else "Gramps"
        # A file that is not a user manual keeps its own name
        known = bool(self.version and "UserManual" in base)
        self.title = "%s %s - %s" % (name, self.version, language) if known else stem
        # The title bar has one item for each group: the manual in all its
        # languages. The language is chosen in the menu.
        self.group = self.kind if known else stem
        self.group_name = stem if not known else (
            _("Gramps Addon Reference Manual") if self.kind == "addons"
            else _("Gramps Reference Manual"))
        # In the menu, and the whole name: English (Englisch) in a German Gramps
        in_both = OfflineHelpDownload.language_label(self.lang)
        self.language = "%s %s" % (in_both, self.version) if known else stem
        self.full_name = "%s %s - %s" % (
            self.group_name, self.version, in_both) if known else stem
        if path in OfflineHelpFolders.guides():
            # The guide to this addon. It is not one of the manuals.
            self.kind = self.group = "help"
            self.title = self.group_name = _("Offline Help")
            self.language = in_both

    def read_index(self, n_pages):
        """The Anchors of this PDF; none when there is no index for this
        very build of it."""
        if self.kind == "help":
            return Anchors("", {})  # its bookmarks are enough
        path = OfflineHelpFolders.index_of(self.path)
        if path is None:
            LOG.warning("There is no index for this build of %s", self.file)
        else:
            try:
                with open(path, encoding="utf-8") as handle:
                    data = json.load(handle)
                if data["pages"] == n_pages:
                    return Anchors(data["dest_prefix"], data["anchors"],
                                   data.get("headings", {}))
                LOG.warning("%s is for another build of %s", path, self.file)
            except (OSError, ValueError, KeyError) as err:
                LOG.warning("Cannot read %s: %s", path, err)
        return Anchors("", {})


def get_reader():
    """Download the PDF reader. Raises an exception when it does not work."""
    OfflineHelpEngine.download_engine()
    problem = OfflineHelpEngine.load_engine()
    if problem:
        raise OSError(problem)


def find_manuals():
    """The PDFs that are here, by language."""
    return sorted((Manual(path) for path in OfflineHelpFolders.pdfs()), key=lambda m: m.title)


def missing_manuals(manuals):
    """The manuals that can be downloaded, besides those that are here."""
    here = {manual.file for manual in manuals}
    folder = OfflineHelpFolders.for_downloads()
    return sorted((Manual(os.path.join(folder, item["file"]), item)
                   for item in OfflineHelpFolders.listed() if item["file"] not in here),
                  key=lambda m: m.title)


def default_manual(manuals, kind=None, last=True):
    """The manual chosen last, if it is still on this computer, else the one
    in the language of Gramps, else the English one. With a kind, only among
    the manuals of that kind. last: False leaves out the one chosen last."""
    if kind:
        manuals = [manual for manual in manuals if manual.kind == kind]
    for manual in manuals:
        if last and manual.file == CONFIG.get("manual.last") and manual.item is None:
            return manual
    wanted = [lang for full in glocale.language for lang in (full, full[:2])]
    for lang in wanted + ["en"]:
        for manual in manuals:
            if manual.lang == lang and manual.kind == (kind or "user"):
                return manual
    return manuals[0] if manuals else None


def heading_of(anchor):
    """L15-Preferences -> Preferences; .28 and the like are decoded."""
    text = re.sub(r"^(L\d+(-\d+)?|App-[A-Z]|Glossary)-", "", anchor)
    text = re.sub(r"((?:\.[0-9A-F]{2})+)",
                  lambda m: unquote(m.group(1).replace(".", "%"), errors="replace"),
                  text)
    return text.replace("_", " ").strip()


class Anchors:
    """The named anchors of a PDF, and the search in them."""

    def __init__(self, prefix, table, headings=None):
        """headings holds the text of a heading as printed, and its level
        (1 a chapter, 2 a section ...); see tools/add_headings.py."""
        self.prefix = prefix
        headings = headings or {}
        self.levels = {name: level for name, (_text, level) in headings.items()}
        # (anchor, heading, page), in the order of the manual: top of the
        # page first (PDF measures from the bottom)
        order = sorted(table.items(), key=lambda i: (i[1][0], -i[1][2]))
        self.rows = [(name, headings[name][0] if name in headings else heading_of(name),
                      place[0]) for name, place in order]
        self.names = set(table)

    def find(self, text):
        """The anchor for an anchor name, a heading, part of a heading, or
        the address of a wiki page with a #section. None if there is none."""
        text = text.strip()
        if "Wiki_Manual" in text or "Gramps_Glossary" in text:
            name, how = OfflineHelpPlaces.find_target(text, self.names)
            if how == "section":
                return name
        text = unquote(text).rsplit("#", 1)[-1].strip()
        if not text:
            return None
        if text in self.names:
            return text
        wanted = OfflineHelpPlaces.plain(heading_of(text.replace(" ", "_")))
        if not wanted:
            return None
        for test in (str.__eq__, str.startswith, str.__contains__):
            for name, heading, _page in self.rows:
                if test(OfflineHelpPlaces.plain(heading), wanted):
                    return name
        return None


class Places:
    """Where the links and anchors of a manual lead, with two corrections.

    The marker of a chapter sits exactly on a page break, so in about half
    of the chapters it lands at the foot of the page before. Such a place
    becomes the top of the next page. And the Index links lead to the title
    page, where the build cut off most of the contents list. They go to the
    table of contents of the PDF instead.
    """

    TOP = 28.5  # points above the first line of a page: the page margin
    LINE = 6  # points: less than the height of any line
    FOOT = 30  # a place this near the bottom edge has no text below it

    def __init__(self, document, prefix):
        self.document = document
        self.prefix = prefix
        self.contents = None  # the page of the table of contents
        self.chapters = [(title,) + self.of_spot(page, top)
                         for title, page, top in document.chapters()]
        self.title = document.place(prefix + "top")  # the title page
        if self.title and self.chapters and self.chapters[0][1] < self.title[0]:
            self.contents = self.chapters[0][1]

    def of_name(self, name):
        """(page, top) of an anchor, without the prefix; or None."""
        place = self.document.place(self.prefix + name)
        if place is None:
            return None
        if name == "top" and self.contents is not None:
            return self.contents, self.TOP
        return self.of_spot(*place)

    def of_spot(self, page, top):
        """The corrected place for a page and a height on it."""
        if (top > self.document.sizes[page][1] - self.FOOT
                and page + 1 < len(self.document)):
            return page + 1, self.TOP
        return page, top

    def past_break(self, page, top):
        """The top of the next page for a heading that is the last line of
        its page, else the same place. For a window with one page."""
        # The line of the heading, and then that of the page number
        if (page + 1 < len(self.document) and self.document.is_empty_below(
                page, top + self.LINE, self.document.sizes[page][1] - self.FOOT)):
            return page + 1, self.TOP
        return page, top

    def of_link(self, page, link):
        """Where a link leads that was clicked on a page."""
        # The table of contents itself may lead to the title page
        if link.place == self.title and self.contents is not None and page >= self.title[0]:
            return self.contents, self.TOP
        return self.of_spot(*link.place)


def contents_of(places, anchors):
    """The contents list: [(chapter, page, top, [(heading, anchor, level)])].
    Every heading belongs to the last chapter that starts on or before its
    page. Level 2 is a section of the chapter, 3 a part of a section ..."""
    result = [(title, page, top, []) for title, page, top in places.chapters]
    for name, heading, page in anchors.rows:
        if name == "top" or re.fullmatch(r"L\d+(-\d+)?|App-[A-Z]|Glossary", name):
            continue  # the markers of the chapters themselves
        for chapter in reversed(result):
            if chapter[1] <= page - 1:
                chapter[3].append((heading, name, max(anchors.levels.get(name, 2), 2)))
                break
    return result


# -------------------------------------------------------------------------
# The viewer
# -------------------------------------------------------------------------
# The button that shows the contents: slim, and flat until it is used
HANDLE_CSS = b"""
button { padding: 0; min-width: 0; border-radius: 0; }
button:not(:hover) { border-color: transparent; box-shadow: none; }
button:not(:hover):not(:checked) { background-image: none; background-color: transparent; }
"""


def add_css(widget, css):
    provider = Gtk.CssProvider()
    provider.load_from_data(css)
    widget.get_style_context().add_provider(
        provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


# The guide to this addon has no page on the wiki: its web page is the
# discussion on the Gramps forum
FORUM = "https://gramps.discourse.group/t/3773/26"


class ManualView:
    """The Gramps user manual, with a contents list and a heading search.
    Its widget is box."""

    in_window = False  # True in a window of its own: see __init__
    help_again = None  # a window of its own: does what the Help button did
    guides = ()  # the guide to this addon in each language, once it was opened

    MOST_ROWS = 300  # of the list of results; more would not be read
    # The width of the contents list: the longest heading of the manuals of
    # 2025 needs about 455 pixels with the font of GNOME
    PANEL = 480
    HANDLE = 16  # the least width of the button that shows it: about a scrollbar
    EDGE = 4  # pixels around the rows of controls; the page has none
    MODES = (("scroll", _("Scrolling")), ("page", _("One page")), ("half", _("Half a page")))

    def __init__(self, in_window=False):
        """in_window: a window of its own, with the title in the first row. In
        a sidebar there is less width."""
        self.in_window = in_window
        self.last_of = {}  # the manual chosen last of each group, by its file
        self.document = self.pages = None
        self.anchors = Anchors("", {})
        self.places = None
        self.manual = None
        self.history = []  # positions to go back to, in points
        self.search = None  # a OfflineHelpEngine.Search
        self.reading = False  # True while the text is read for the search
        self.wanted = ""  # the text to find
        self.headings = []  # (heading, chapter, (page, top))
        self.glossary = set()  # those of them that are a term of the Glossary
        self.content_places = []  # (page, top, path) of the rows of the contents
        self.found = []  # headings as above, then OfflineHelpEngine.Hits
        self.current = None  # the number of the found place that is shown
        self.offered = None  # the Manual that can be downloaded, when shown
        self.watched = set()  # the Downloads that this viewer waits for
        self.trouble = ""  # what went wrong with the last download together
        self.closed = False
        self.pending = None  # the anchor to go to once a manual is open
        self.remember_manual = True  # as the manual chosen last
        # The first page of the manual, until a Help button gives another
        self.wiki_link = URL_WIKISTRING + URL_MANUAL_PAGE + display.EXTENSION
        self.browse_wiki = None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.build()
        # The contents button and the scrollbar are at the very edge of the
        # window, and the controls are not
        rows = self.box.get_children()
        for row in rows:
            if row is not self.overlay:
                row.set_margin_start(self.EDGE)
                row.set_margin_end(self.EDGE)
        self.top_row.set_margin_top(self.EDGE)
        self.bottom_row.set_margin_bottom(self.EDGE)
        # Open the manual when the gramplet is first seen, so it does not
        # slow the start of Gramps
        self.map_id = self.box.connect("map", self.cb_first_map)
        self.box.connect("destroy", self.cb_destroy)
        # The keys that no control inside the box has used
        self.box.connect("key-press-event", self.cb_typing)
        self.window = self.window_id = self.page_key_id = None  # a window of its own
        self.box.connect("hierarchy-changed", self.cb_new_window)
        self.box.show_all()

    def build(self):
        """The controls and the page. In a window:
            [menu] [Back] Page [ 380 ] of 500   [manual]   [zoom]
            [page], with the contents list as a drawer over it
            [Open] Wiki PDF [search] 5 of 139 [previous] [next] [list]
        In a sidebar the title, with Back, and the search have rows of their
        own."""
        self.manuals, self.missing = [], []
        # The choice itself. It is not shown: the title has the manual and
        # the menu its language.
        self.chooser = Gtk.ComboBoxText()
        self.chooser_id = self.chooser.connect("changed", self.cb_manual)
        self.kinds = Gtk.ComboBoxText()
        self.name_button(self.kinds, _("Available documents"))
        for cell in self.kinds.get_cells():
            cell.set_property("ellipsize", Pango.EllipsizeMode.END)
        self.kinds_id = self.kinds.connect("changed", self.cb_kind)
        # The mouse wheel would change the manual by accident
        self.kinds.connect("scroll-event", lambda *_args: True)
        self.back = self.icon_button("go-previous-symbolic",
                                     _("Back to the last view"), self.cb_back)
        self.back.set_sensitive(False)
        self.back_box = Gtk.Box()
        self.back_box.add(self.back)
        # The flag for the language of the manual, while it is not the one that
        # belongs to the language of Gramps. The tooltip has its name.
        self.flag = OfflineHelpSigns.new_flag(33, 22)
        self.flag.show()
        self.other_language = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        self.other_language.add(self.flag)
        add_css(self.other_language, b"button { padding: 2px 5px; }")
        self.other_language.set_no_show_all(True)
        self.other_language.connect("clicked", self.cb_usual_language)
        self.title_box = Gtk.Box(spacing=4)
        self.title_box.pack_start(self.other_language, False, False, 0)
        self.title_box.pack_start(self.kinds, True, True, 0)
        if not self.in_window:
            row = Gtk.Box(spacing=4)
            row.pack_start(self.back_box, False, False, 0)
            row.pack_start(self.title_box, True, True, 0)
            self.box.pack_start(row, False, False, 0)
            self.top_row = row

        row = Gtk.Box(spacing=8)
        if self.in_window:
            self.top_row = row
        self.menu = Gtk.Menu()
        self.help_items = {}  # those below "Help opens", by their id
        self.menu.connect("show", self.cb_menu)
        self.menu_button = Gtk.MenuButton(popup=self.menu)
        self.menu_button.set_image(Gtk.Image.new_from_icon_name(
            "open-menu-symbolic", Gtk.IconSize.BUTTON))
        self.name_button(self.menu_button, _("Preferences and special options"))
        row.pack_start(self.menu_button, False, False, 0)
        if self.in_window:
            row.pack_start(self.back_box, False, False, 0)
        self.view_mode = CONFIG.get("view.mode")
        if self.view_mode not in dict(self.MODES):
            self.view_mode = "scroll"
        page_box = self.build_page_box()
        row.pack_start(page_box, False, False, 0)
        zoom_box = Gtk.Box(spacing=4)
        for sign, name, callback in (("out", _("Zoom out"), self.cb_zoom_out),
                                     ("in", _("Zoom in"), self.cb_zoom_in),
                                     ("fit", _("Fit the width"), self.cb_fit)):
            button = Gtk.Button()
            button.add(OfflineHelpSigns.new_sign(sign, 24, 24))
            add_css(button, b"button { padding: 2px 5px; }")
            self.name_button(button, name)
            button.connect("clicked", callback)
            zoom_box.pack_start(button, False, False, 0)
        row.pack_end(zoom_box, False, False, 0)
        if self.in_window:  # in the middle of the space that is left
            self.title_box.set_halign(Gtk.Align.CENTER)
            row.pack_start(self.title_box, True, True, 0)
        self.box.pack_start(row, False, False, 0)

        self.status = Gtk.Label(wrap=True, xalign=0)
        self.status.set_no_show_all(True)
        self.box.pack_start(self.status, False, False, 0)
        # Shown only when the PDF engine is not on this computer yet
        self.get_engine = Gtk.Button(label=_("Download the PDF reader (4 MB)"))
        self.get_engine.connect("clicked", self.cb_get_engine)
        self.get_engine.set_no_show_all(True)
        self.box.pack_start(self.get_engine, False, False, 0)
        self.place_for_pages = Gtk.Box()
        self.place_for_pages.set_size_request(-1, 200)
        self.stack = Gtk.Stack()
        self.stack.add_named(self.place_for_pages, "pages")
        self.stack.add_named(self.build_results(), "results")
        self.stack.add_named(self.build_offer(), "offer")
        self.box.pack_start(self.build_panel(), True, True, 0)
        bottom, search = self.build_bottom(), self.build_search()
        self.box.pack_end(bottom, False, False, 0)
        self.bottom_row = bottom
        if self.in_window:
            bottom.pack_start(search, True, True, 6)
        else:
            self.box.pack_end(search, False, False, 0)
        # Of no use while a download is offered; the menu and the title are
        self.controls = [self.back_box, page_box, zoom_box, search, self.panel]
        self.fill_chooser()

    def build_page_box(self):
        """Page [ 380 ] [up/down] of 500"""
        box = Gtk.Box(spacing=4)
        box.pack_start(Gtk.Label(label=_("Page")), False, False, 0)
        self.page_entry = Gtk.Entry(width_chars=4, max_width_chars=5, xalign=1)
        self.page_entry.set_tooltip_text(_("Type a page number and press Enter"))
        self.page_entry.get_accessible().set_name(_("Page number"))
        self.page_entry.connect("activate", self.cb_page_entry)
        box.pack_start(self.page_entry, False, False, 0)
        # Two buttons of half the height
        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, homogeneous=True)
        for icon, name, step in (("pan-up-symbolic", _("Previous page"), -1),
                                 ("pan-down-symbolic", _("Next page"), 1)):
            button = self.icon_button(icon, name, lambda _b, step=step: self.turn_page(step))
            add_css(button, b"button { min-height: 0; padding: 0 6px; }")
            both.pack_start(button, True, True, 0)
        box.pack_start(both, False, False, 0)
        self.page_total = Gtk.Label()
        box.pack_start(self.page_total, False, False, 0)
        return box

    def build_search(self):
        """[Search the manual] and, while something is searched,
        5 of 139 [previous] [next] [list]"""
        box = Gtk.Box(spacing=4)
        self.entry = Gtk.SearchEntry()
        self.entry.set_width_chars(8)
        self.entry.set_placeholder_text(_("Search the manual"))
        self.entry.set_tooltip_text(
            _("Type to begin searching. The matches are listed as you type.\n"
              "Add a space to do a word search.\n"
              "Put quotes around words to do a phrase search."))
        self.entry.set_icon_tooltip_text(
            Gtk.EntryIconPosition.SECONDARY, _("Clear the search"))
        self.entry.connect("search-changed", self.cb_search)
        self.entry.connect("activate", self.cb_entry)
        self.entry.connect("stop-search", self.cb_stop_search)
        self.entry.connect("key-press-event", self.cb_entry_key)
        self.entry.connect("button-release-event", self.cb_entry_click)
        box.pack_start(self.entry, True, True, 0)
        self.search_row = row = Gtk.Box(spacing=4)
        self.count = Gtk.Label()
        self.count.set_tooltip_text(_("The number of this match, and how many there are"))
        row.pack_start(self.count, False, False, 0)
        self.previous = self.icon_button("go-previous-symbolic", _("Previous match"),
                                         lambda _b: self.step_result(-1))
        self.next = self.icon_button("go-next-symbolic", _("Next match"),
                                     lambda _b: self.step_result(1))
        self.list_button = self.icon_button("view-list-symbolic", _("Show the list"),
                                            lambda _b: self.show_results(True))
        self.previous.set_tooltip_text(_("Press Shift-Tab for previous match"))
        self.next.set_tooltip_text(_("Press Tab for next match"))
        for button in self.previous, self.next, self.list_button:
            row.pack_start(button, False, False, 0)
        row.show_all()
        row.set_no_show_all(True)
        row.hide()
        box.pack_start(row, False, False, 0)
        return box

    help_choices = []  # (wiki, pdf) of every viewer: they show one setting

    def build_bottom(self):
        """[Open] ( ) Wiki (x) PDF. The choice is also where the Help buttons
        go. That changes all of Gramps, so the person decides."""
        row = Gtk.Box(spacing=6)
        self.open_button = Gtk.Button(label=_("Open"))
        self.open_button.connect("clicked", self.cb_open)
        row.pack_start(self.open_button, False, False, 0)
        self.wiki = Gtk.RadioButton.new_with_label(None, _("Wiki"))
        self.wiki.set_tooltip_text(
            _("The Help buttons of Gramps open the wiki in the web browser."))
        self.pdf = Gtk.RadioButton.new_with_label_from_widget(self.wiki, _("PDF"))
        self.pdf.set_tooltip_text(
            _("The Help buttons of Gramps open this manual, or the addons "
              "manual, at the section for that topic."))
        (self.pdf if CONFIG.get("help.in-pdf") else self.wiki).set_active(True)
        # One of the two is enough: it changes with every choice
        self.pdf.connect("toggled", self.cb_help_buttons)
        for button in self.wiki, self.pdf:
            row.pack_start(button, False, False, 0)
        choice = self.wiki, self.pdf
        self.help_choices.append(choice)
        self.pdf.connect("destroy", lambda _pdf: self.help_choices.remove(choice))
        self.show_open()
        return row

    def cb_help_buttons(self, pdf):
        """Takes effect at once: OfflineHelpButtons.py reads the setting."""
        self.show_open()
        # When nothing changes, it follows the choice made elsewhere
        if set_help_in_pdf(pdf.get_active()) and pdf.get_active():
            self.offer_for_help()

    def set_help(self, target):
        """Chosen in the menu: the same as Wiki and PDF, and one more."""
        if set_help_in_pdf(target != "wiki", target == "program") and target != "wiki":
            self.offer_for_help()

    def set_wiki(self, link, browse):
        """The wiki page to open, and the function that opens it."""
        self.wiki_link, self.browse_wiki = link, browse
        self.show_open()

    def web_page(self):
        """What the button Open opens in the browser."""
        if self.manual is not None and self.manual.kind == "help":
            return FORUM
        return self.wiki_link

    def show_open(self):
        """What the button Open does now."""
        if self.pdf.get_active():
            here = self.manual is not None and not self.offered
            self.open_button.set_sensitive(here)
            self.open_button.set_tooltip_text(
                _("Opens this manual in the PDF program of your computer, "
                  "for example to print pages"))
        else:
            self.open_button.set_sensitive(True)
            self.open_button.set_tooltip_text(
                _("Opens in the web browser:\n%s") % self.web_page())

    def cb_open(self, _button):
        if self.pdf.get_active():
            self.open_program()
        else:
            self.open_wiki(self.web_page())

    def open_wiki(self, address):
        # Not display_url() as it is now: that can lead back to the PDF
        browse = self.browse_wiki or getattr(
            display.display_url, "manual_pdf_original", display.display_url)
        browse(address)

    def open_program(self, page=None):
        """Open the manual in the PDF program, at a page (the first is 0), or
        at the one that is shown."""
        if self.manual is not None:
            if page is None:
                page = self.pages.layout.page if self.pages is not None else 0
            OfflineHelpProgram.open_at(self.manual.path, page + 1, self.box.get_toplevel())

    @staticmethod
    def program_label():
        """For a right click: Open with Okular, or what the PDF program is now."""
        name = OfflineHelpProgram.name()
        return _("Open with %s") % name if name else _("Open with my PDF program")

    @staticmethod
    def reader_label():
        """User Manual in Okular, or what the PDF program is now."""
        name = OfflineHelpProgram.name()
        return _("User Manual in %s") % name if name else _("User Manual in my PDF program")

    @staticmethod
    def browser_label():
        """Wiki User Manual in Firefox, or what the web browser is now."""
        name = OfflineHelpProgram.browser_name()
        return (_("Wiki User Manual in %s") % name if name
                else _("Wiki User Manual in my web browser"))

    def page_menu(self, page, down):
        """What a right click on a page can open, besides copying."""
        items = []
        address = self.wiki_section(page, down)
        if address:
            items.append((_("Open this section on the wiki"),
                          lambda: self.open_wiki(address)))
        items.append((self.program_label(), lambda: self.open_program(page)))
        return items

    def wiki_section(self, page, down):
        """The address on the wiki of the section at a place in the manual, or
        None: before the first section, or in the guide to this addon."""
        here = page, down
        if self.manual.kind == "addons":
            title = next((chapter[0] for chapter in reversed(self.places.chapters)
                          if chapter[1:] <= here), None)
            if title is None or title == self.places.chapters[0][0]:  # the contents
                return None
            return URL_WIKISTRING + "Addon:" + quote(title.replace(" ", "_"))
        if self.manual.kind != "user":
            return None
        before = []
        for name, _heading, number in self.anchors.rows:
            # An anchor can count for the next page: see Places
            if page - 1 <= number <= page + 1:
                place = self.places.of_name(name)
                if place and place <= here:
                    before.append((place, name))
            elif number < page - 1:
                before[:] = [((number - 1, 0), name)]
        known = [OfflineHelpPlaces.page_of(name) for _place, name in
                 sorted(before, key=lambda item: item[0])]
        if not known or known[-1] is None:
            return None
        chapter, section = known[-1]
        return "%sGramps_%s_Wiki_Manual_-_%s%s%s" % (
            URL_WIKISTRING, self.manual.version, quote(chapter, safe=":"),
            "" if self.manual.lang == "en" else "/" + self.manual.lang,
            section and "#" + section)

    @staticmethod
    def name_button(button, name):
        button.set_tooltip_text(name)
        button.get_accessible().set_name(name)

    def icon_button(self, icon, name, callback):
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        self.name_button(button, name)
        button.connect("clicked", callback)
        return button

    def build_results(self):
        """The list of what the search found."""
        self.result_store = Gtk.ListStore(str, int)  # markup, number in found
        self.results = Gtk.TreeView(model=self.result_store, headers_visible=False)
        self.results.set_enable_search(False)
        self.results.set_grid_lines(Gtk.TreeViewGridLines.HORIZONTAL)
        self.results.get_accessible().set_name(_("Places found"))
        cell = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END, ypad=4)
        self.results.append_column(Gtk.TreeViewColumn("", cell, markup=0))
        self.results.set_activate_on_single_click(True)
        self.results.connect("row-activated", self.cb_result)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.results)
        return scroll

    def build_offer(self):
        """What is shown for a manual that is not on this computer."""
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=12)
        self.offer_problem = Gtk.Label(wrap=True, xalign=0)
        self.offer_text = Gtk.Label(wrap=True, xalign=0)
        for label in (self.offer_problem, self.offer_text):
            label.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.progress = Gtk.ProgressBar(show_text=True)
        self.download = Gtk.Button(label=_("Download this manual"))
        self.download.connect("clicked", self.cb_download)
        self.cancel = Gtk.Button(label=_("Cancel"))
        self.cancel.connect("clicked", self.cb_cancel)
        self.browse = Gtk.Button(label=_("Get it with the web browser"))
        self.browse.connect("clicked", self.cb_browse)
        self.previous_build = Gtk.Button()
        self.previous_build.connect("clicked", self.cb_previous_build)
        for widget in (self.offer_problem, self.offer_text, self.progress, self.download, self.cancel,
                       self.previous_build, self.browse):
            widget.show()
            widget.set_no_show_all(True)
            box.pack_start(widget, False, False, 0)
        return box

    def build_panel(self):
        """The page, and the contents list: a drawer that slides over the
        page from the left. A slim button at its edge opens and closes it, as
        in the addon Edit Date Calculator."""
        # text, anchor (empty for a chapter), page, top
        self.contents_store = Gtk.TreeStore(str, str, int, float)
        self.tree = Gtk.TreeView(model=self.contents_store, headers_visible=False)
        self.tree.append_column(Gtk.TreeViewColumn("", Gtk.CellRendererText(), text=0))
        self.tree.set_enable_search(False)  # typing goes to the search field
        self.tree.set_activate_on_single_click(True)
        self.tree.connect("row-activated", self.cb_chapter)
        self.tree.get_accessible().set_name(_("Contents"))
        self.panel = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.panel.add(self.tree)
        self.contents = Gtk.ToggleButton()
        self.contents.set_focus_on_click(False)
        self.contents.set_size_request(self.HANDLE, -1)
        self.triangle = OfflineHelpSigns.new_sign("right", 12, 24)
        self.contents.add(self.triangle)
        add_css(self.contents, HANDLE_CSS)
        self.contents.connect("toggled", self.cb_contents)
        rtl = self.contents.get_direction() == Gtk.TextDirection.RTL
        self.revealer = Gtk.Revealer(transition_duration=200)
        self.revealer.set_transition_type(
            Gtk.RevealerTransitionType.SLIDE_LEFT if rtl
            else Gtk.RevealerTransitionType.SLIDE_RIGHT)
        self.revealer.add(self.panel)
        drawer = Gtk.Box(halign=Gtk.Align.START)
        drawer.get_style_context().add_class("background")  # not transparent
        drawer.pack_start(self.revealer, False, False, 0)
        drawer.pack_start(self.contents, False, False, 0)
        # The closed drawer covers nothing: the page and the list of results
        # start after the button, however wide the font and the theme make it
        self.stack.set_margin_start(self.HANDLE)
        self.contents.connect("size-allocate", self.cb_handle_size)
        self.overlay = Gtk.Overlay()
        self.overlay.add(self.stack)
        self.overlay.add_overlay(drawer)
        self.show_triangle()
        return self.overlay

    def cb_handle_size(self, _button, size):
        width = size.width
        if width != self.stack.get_margin_start():
            # Later: not while GTK is dividing the room
            GLib.idle_add(lambda: self.stack.set_margin_start(width) and False)

    def show_triangle(self):
        """It points the way that the drawer will slide, and the tooltip
        says what a click does."""
        self.name_button(self.contents, _("Hide the table of contents")
                         if self.contents.get_active() else _("Show the table of contents"))
        rtl = self.contents.get_direction() == Gtk.TextDirection.RTL
        OfflineHelpSigns.set_sign(
            self.triangle, "left" if self.contents.get_active() != rtl else "right")

    # For the page itself: where it was first shown, then False. A tooltip
    # covers the text, so it goes away for good at the first scroll or click.
    page_tip = None

    def describe_spot(self, x, y):
        """The tooltip of a place that the search has found, or of the page."""
        match = self.pages.layout.match_at(x, y)
        if match:
            return (_("The match shown now. Press Tab for the next one.")
                    if match == "current" else _("Another match"))
        here = self.pages.layout.offset
        if self.page_tip is None:
            ManualView.page_tip = here
        elif self.page_tip is not False and self.page_tip != here:
            self.cb_tip_seen()
        return None if self.page_tip is False else _(
            "Drag over text to select it. The right mouse button has more.")

    @staticmethod
    def cb_tip_seen(_pages=None):
        ManualView.page_tip = False

    def cb_contents(self, button):
        """Slide the drawer in or out. It also closes when a heading is
        chosen, or the page is clicked."""
        opened = button.get_active()
        self.show_triangle()
        if opened:
            room = self.overlay.get_allocated_width() - self.stack.get_margin_start()
            self.panel.set_size_request(max(min(self.PANEL, room), 1), -1)
            # Later: the list has to know its size before it can scroll
            GLib.idle_add(self.show_in_contents)
        elif self.tree.has_focus():
            self.focus_page()
        self.revealer.set_reveal_child(opened)

    def row_shown(self):
        """The path in the contents list of the section that is shown now:
        the last one that starts at the top of the window or before. None
        when nothing is shown, or something before the first chapter."""
        here = self.whereabouts()
        if here is None:
            return None
        page, top = here[2:]
        # A heading may be a little below the top
        before = [row for row in self.content_places if row[:2] <= (page, top + 12)]
        return max(before)[2] if before else None

    def show_in_contents(self):
        """Mark the section that is shown now in the contents list."""
        path = None if self.closed else self.row_shown()
        if path is None:
            self.tree.get_selection().unselect_all()
            return False
        path = Gtk.TreePath(path)
        self.tree.expand_to_path(path)
        self.tree.set_cursor(path)  # the arrow keys start there too
        self.tree.scroll_to_cell(path, None, True, 0.3, 0)
        return False

    def say(self, text, error=False):
        OfflineHelpPages.show_text(self.status, text, error)
        self.status.set_visible(bool(text))

    # -- opening a manual ---------------------------------------------------
    def cb_first_map(self, _widget):
        self.box.disconnect(self.map_id)
        self.views.append(self)
        GLib.idle_add(self.open_first)

    def open_first(self):
        problem = OfflineHelpEngine.load_engine()
        if problem:
            LOG.info("No PDF engine: %s", problem)
            running = OfflineHelpDownload.Together.now
            if running:
                self.watch_together(running)
                return False
            items = self.first_items()
            size = OfflineHelpDownload.size_together(items, True) / 1e6
            if items:
                text = _("Gramps can show its manual here. It needs a small PDF reader "
                         "from pypi.org, and the manual from the Gramps files on "
                         "SourceForge. They have to be downloaded once.")
                note = OfflineHelpDownload.no_translation(items[0])
                self.say(text + "\n\n" + note if note else text)
                self.get_engine.set_label(
                    _("Download the PDF reader and the manual (%d MB)") % round(size))
            else:
                self.say(_("To show the manual, Gramps needs a small PDF reader "
                           "from pypi.org. It has to be downloaded once."))
                self.get_engine.set_label(_("Download the PDF reader (%d MB)") % round(size))
            self.get_engine.show()
            return False
        self.get_engine.hide()
        if self.document is not None:
            return False  # a Help button has opened a manual already
        self.say("")
        if self.chooser.get_active_id():
            self.cb_manual(self.chooser)  # chosen before the reader was here
            return False
        manual = default_manual(self.manuals + self.missing)
        if manual is None:
            self.say(_("There is no manual PDF in %s") % OfflineHelpFolders.for_downloads())
        else:
            self.chooser.set_active_id(manual.file)  # runs cb_manual
        return False

    # -- downloading a manual -----------------------------------------------
    def cb_destroy(self, _box):
        self.closed = True
        if self in self.views:
            self.views.remove(self)

    views = []  # every viewer that has been seen

    def refresh(self):
        """The PDF reader or manuals were downloaded, here or elsewhere."""
        self.fill_chooser()
        if self.document is None:
            self.open_first()
        elif self.offered:
            self.cb_manual(self.chooser)
        if self.trouble:
            self.say(self.trouble, error=True)

    def first_items(self):
        """The manual to download with the reader: none if one is here."""
        if any(manual.kind != "help" for manual in self.manuals):
            return []
        first = OfflineHelpDownload.first_manual([manual.item for manual in self.missing])
        return [first] if first else []

    def fill_chooser(self):
        """The manuals that are here, then the ones to download."""
        found = find_manuals()
        self.missing = missing_manuals(found)
        # The one that is open stays the same object
        self.manuals = [self.manual if self.manual and self.manual.file == manual.file
                        else manual for manual in found]
        self.manuals += self.guides
        chosen = self.chooser.get_active_id()
        self.chooser.handler_block(self.chooser_id)
        self.chooser.remove_all()
        for manual in self.manuals:
            self.chooser.append(manual.file, manual.title)
        for manual in self.missing:
            self.chooser.append(manual.file, _("%s (not downloaded)") % manual.title)
        if chosen:
            self.chooser.set_active_id(chosen)
        self.chooser.handler_unblock(self.chooser_id)
        self.show_choice()

    def in_group(self, group):
        return [manual for manual in self.manuals + self.missing if manual.group == group]

    def groups(self):
        """The documents, whatever their language: [(group, name)]. The manual
        of Gramps, the one of the addons, then any other PDF."""
        names = {known.group: known.group_name for known in self.manuals + self.missing}
        order = {"user": 0, "addons": 1}
        return sorted(names.items(), key=lambda item: (order.get(item[0], 2), item[1]))

    def show_title(self):
        """The window has the name of the document that is open."""
        if self.in_window and self.window is not None and self.manual is not None:
            self.window.set_title(self.manual.group_name)

    def chosen(self):
        """The Manual that is chosen, or None. It may not be downloaded."""
        name = self.chooser.get_active_id()
        return next((manual for manual in self.manuals + self.missing
                     if manual.file == name), None)

    def pick(self, group):
        """The manual to show when a group is chosen in the title: the one
        chosen last, else the one in the language of Gramps."""
        manuals = self.in_group(group)
        for manual in manuals:
            if manual.file == self.last_of.get(group):
                return manual
        return default_manual(manuals, manuals[0].kind) if manuals else None

    def show_choice(self):
        """Show the chosen manual in the title and in the menu."""
        manual = self.chosen()
        if manual:
            self.last_of[manual.group] = manual.file
        self.kinds.handler_block(self.kinds_id)
        self.kinds.remove_all()
        for group, name in self.groups():
            self.kinds.append(group, name)
        # Before the first one is chosen, the title names the manual of Gramps
        self.kinds.set_active_id(manual.group if manual else "user")
        self.kinds.handler_unblock(self.kinds_id)
        self.show_other_language(manual)
        # Later: this may run from an item of the menu itself
        GLib.idle_add(self.fill_menu)

    def usual_manual(self, manual):
        """What to go back to from a manual in another language than the usual
        one: of those on this computer, the one in the language of Gramps, or
        else in English. None when this is the usual language."""
        if manual is None or manual.item is not None:
            return None  # nothing, or it has to be downloaded first
        usual = default_manual([known for known in self.in_group(manual.group)
                                if known.item is None], manual.kind, last=False)
        return usual if usual and usual.lang != manual.lang else None

    def show_other_language(self, manual):
        usual = self.usual_manual(manual)
        if usual:
            OfflineHelpSigns.set_sign(self.flag, manual.lang)
            self.name_button(self.other_language, _(
                "This is in %(shown)s, not in the language of Gramps.\n"
                "Click to go back to %(usual)s.") % {
                    "shown": OfflineHelpDownload.language_label(manual.lang),
                    "usual": OfflineHelpDownload.language_label(usual.lang)})
        self.other_language.set_visible(usual is not None)

    def cb_usual_language(self, _button):
        """Forget the language that was chosen, and show the same section in
        the usual one."""
        manual = self.chosen()
        usual = self.usual_manual(manual)
        if usual is None:
            return
        if manual.kind != "help":  # the language of the guide is not kept
            self.last_of.clear()
            CONFIG.set("manual.last", "")
            save_config()
        self.chooser.set_active_id(usual.file)  # runs cb_manual

    def cb_kind(self, kinds):
        manual = self.pick(kinds.get_active_id())
        if manual:
            self.chooser.set_active_id(manual.file)  # runs cb_manual

    def fill_menu(self):
        """The menu: the documents, as in the title, the languages of this one,
        the page view, and what Help opens."""
        if self.closed:
            return False
        for item in self.menu.get_children():
            item.destroy()
        manual = self.chosen()
        self.add_to_menu(_("Document"), self.groups(), manual.group if manual else "user",
                         self.kinds.set_active_id)
        self.add_to_menu(
            _("Language"),
            [(known.file, known.language if known in self.manuals
              else _("%s (not downloaded)") % known.language)
             for known in self.in_group(manual.group if manual else "user")],
            manual.file if manual else None, self.chooser.set_active_id)
        self.add_to_menu(_("Page view"), self.MODES, self.view_mode, self.set_view_mode)
        in_gramps = CONFIG.get("help.in-pdf") and not CONFIG.get("help.in-program")
        self.help_items = self.add_to_menu(
            _("Help opens"),
            [("gramps", _("User Manual in %s") % "Gramps"),
             ("program", self.reader_label()),
             ("wiki", self.browser_label())],
            "wiki" if not CONFIG.get("help.in-pdf")
            else "program" if CONFIG.get("help.in-program") else "gramps", self.set_help,
            # In a sidebar there is no Help button to repeat: as Open does
            self.cb_help_again if self.in_window or not in_gramps else None)
        self.menu.show_all()
        return False

    def cb_menu(self, _menu):
        """The menu opens: the person may have other programs now."""
        if self.help_items:
            self.help_items["wiki"].set_label(self.browser_label())
            self.help_items["program"].set_label(self.reader_label())

    def cb_help_again(self, _item):
        """Help opens, in the menu: open it now, where the choice below says."""
        if self.help_again is not None:
            # Later: this window may close, and the menu is part of it
            GLib.idle_add(lambda: self.help_again() and False)
        elif CONFIG.get("help.in-pdf"):
            self.open_program()
        else:
            self.open_wiki(self.web_page())

    def position(self):
        """What is shown, to compare it with same_position()."""
        if self.pages is None:
            return None
        return (self.manual, self.stack.get_visible_child_name(), self.pages.layout.offset)

    def same_position(self, before):
        """Whether nothing has moved. Back does not need that place then."""
        now = self.position()
        if before is None or now is None or before[:2] != now[:2] or abs(before[2] - now[2]) > 1:
            return False
        if self.history and abs(self.history[-1] - now[2]) <= 1:
            self.history.pop()
            self.back.set_sensitive(bool(self.history))
        return True

    def add_to_menu(self, heading, choices, chosen, action, press=None):
        """A heading and its choices, [(id, text)]. action(id) is called.
        press: the heading can be chosen too, and shows the key for Help.
        Returns the items by their id."""
        if not choices:
            return {}
        if self.menu.get_children():
            self.menu.append(Gtk.SeparatorMenuItem())
        title = Gtk.MenuItem(label=heading, sensitive=press is not None)
        if press is not None:
            title.connect("activate", press)
            if self.in_window:  # elsewhere F1 is about what is active
                title.get_child().set_accel(*Gtk.accelerator_parse(
                    "<Primary>question" if sys.platform == "darwin" else "F1"))
        self.menu.append(title)

        def cb_choice(item, name):
            if item.get_active():  # it also comes for the one that goes off
                action(name)
        first, items = None, []
        for name, text in choices:
            item = Gtk.RadioMenuItem.new_with_label_from_widget(first, text)
            first = first or item
            item.set_active(name == chosen)
            self.menu.append(item)
            items.append((item, name))
        for item, name in items:
            item.connect("activate", cb_choice, name)
        return {name: item for item, name in items}

    def offer(self, manual, problem="", refused=False):
        """Show the download of a manual in the place of the pages. Or, with
        None, show the pages again."""
        self.offered = manual
        for row in self.controls:
            row.set_sensitive(manual is None)
        self.show_open()
        if manual is None:
            self.show_results(False)
            if self.pages is not None:
                self.cb_moved(self.pages)
            return
        # Not the page of the manual that was shown before this one
        self.page_entry.set_text("")
        self.page_total.set_text("")
        self.say("")
        self.search_row.set_visible(False)
        self.stack.set_visible_child_name("offer")
        self.contents.set_active(False)
        download = OfflineHelpDownload.RUNNING.get(manual.path)
        size = _("%d MB") % round(manual.item["bytes"] / 1e6)
        if refused:
            text = _("Gramps did not keep the file: it is not the one that this addon "
                     "expects. It may be damaged, or newer than the list of manuals.\n\n"
                     "Try again later, or look for an update of the addon Offline Help.")
        elif problem:
            text = _("The download did not work. %(problem)s\n\n"
                     "You can try again, or get the PDF with the web browser. Save it "
                     "as %(file)s in this folder, and restart Gramps:\n%(folder)s") % {
                         "problem": problem, "file": manual.file, "folder": os.path.dirname(manual.path)}
        elif download:
            text = _("Downloading %s") % manual.full_name
        else:
            text = _("%(title)s is not on this computer yet. It is a PDF of %(size)s, "
                     "from the Gramps files on SourceForge.") % {"title": manual.full_name, "size": size}
            wanted = glocale.language[0] if glocale.language else "en"
            if not any(known.lang in (wanted, wanted[:2])
                       for known in self.in_group(manual.group)):
                text += "\n\n" + OfflineHelpDownload.no_translation(manual.item)
        # What went wrong has the color of an error, what to do now has not
        wrong, _mark, text = text.partition("\n\n") if refused or problem else ("", "", text)
        OfflineHelpPages.show_text(self.offer_problem, wrong, error=True)
        self.offer_problem.set_visible(bool(wrong))
        self.offer_text.set_text(text)
        self.download.set_visible(not download)
        self.progress.set_visible(bool(download))
        self.cancel.set_visible(bool(download))
        # Not for a refused file: the browser would get the same one
        self.browse.set_visible(bool(problem) and not refused)
        # An older manual is better than none, but only when the person wants
        # it. It is checked in the same way.
        older = manual.item.get("previous")
        self.previous_build.set_visible(bool(problem and older))
        if older:
            self.previous_build.set_label(_("Get the older manual of %s") % older["build"])
        if download:
            self.show_progress(download)
            if download not in self.watched:
                self.watched.add(download)
                GLib.timeout_add(200, self.watch, download, manual)

    def show_progress(self, download):
        got, total = download.got / 1e6, download.total / 1e6
        self.progress.set_fraction(min(got / total, 1) if total else 0)
        self.progress.set_text(_("%(got)d of %(total)d MB") % {
            "got": got, "total": round(total)})

    def watch(self, download, manual):
        """Called a few times a second while a download is running."""
        if self.closed:
            return False
        shown = self.offered is not None and self.offered.file == manual.file
        if download.running and not download.cancelled:
            if shown:
                self.show_progress(download)
            return True
        self.watched.discard(download)
        if download.done:
            self.fill_chooser()
            if shown:
                self.cb_manual(self.chooser)
            use_unless_chosen()
        elif shown and not OfflineHelpDownload.RUNNING.get(manual.path):
            self.offer(self.offered, download.problem, download.refused)
        return False

    def cb_download(self, _button):
        OfflineHelpDownload.start(self.offered.item, self.offered.path)
        self.offer(self.offered)

    def cb_previous_build(self, _button):
        item = self.offered.item
        OfflineHelpDownload.start(dict(item, **item["previous"]), self.offered.path)
        self.offer(self.offered)

    def cb_cancel(self, _button):
        download = OfflineHelpDownload.RUNNING.get(self.offered.path)
        if download:
            download.cancel()
        self.offer(self.offered)

    def cb_browse(self, _button):
        item = self.offered.item
        display.display_url(item["page"] or item["url"])

    def offer_for_help(self):
        """The Help buttons were set to open the PDF: offer it if needed."""
        if not default_manual(self.manuals, "user"):
            manual = default_manual(self.missing, "user")
            if manual:
                self.chooser.set_active_id(manual.file)

    def cb_get_engine(self, _button):
        """Get the PDF reader, and the first manuals, or cancel that."""
        running = OfflineHelpDownload.Together.now
        if running:
            running.cancel()
            return
        self.trouble = ""
        self.watch_together(OfflineHelpDownload.start_together(
            self.first_items(), OfflineHelpFolders.for_downloads(), get_reader))

    def watch_together(self, together):
        self.get_engine.set_label(_("Cancel"))
        self.get_engine.show()
        if together not in self.watched:
            self.watched.add(together)
            self.look_at(together)
            GLib.timeout_add(200, self.look_at, together)

    def look_at(self, together):
        """Called a few times a second while they are downloaded."""
        if self.closed:
            return False
        if together.running:
            self.say(_("Downloading: %(got)d of %(total)d MB") % {
                "got": together.got / 1e6, "total": round(together.total / 1e6)})
            return True
        self.watched.discard(together)
        self.get_engine.hide()
        if together.problem:
            self.trouble = _("The download did not work. %s") % together.problem
        self.say("")
        self.refresh()
        return False

    def cb_manual(self, chooser):
        self.show_choice()
        for manual in self.missing:
            if manual.file == chooser.get_active_id():
                self.offer(manual)
                return
        if self.offered:
            self.offer(None)
            if self.manual and self.manual.file == chooser.get_active_id():
                return  # it is still open
        if OfflineHelpEngine.load_engine():
            self.open_first()  # offers the PDF reader first
            return
        for manual in self.manuals:
            if manual.file == chooser.get_active_id():
                # Help goes to a place of its own
                here = self.whereabouts() if self.remember_manual else None
                listed = self.stack.get_visible_child_name() == "results"
                self.open_manual(manual)
                if here and manual is self.manual:
                    self.go_to_same(here)
                    self.show_results(listed and bool(self.wanted))
                if manual is self.manual and self.remember_manual and manual.kind != "help" and (
                        manual is not default_manual(self.manuals + self.missing)):
                    CONFIG.set("manual.last", manual.file)
                    save_config()

    def whereabouts(self):
        """(manual, Book, page, top) of what is shown now, or None."""
        if self.document is None:
            return None
        layout, book = self.pages.layout, OfflineHelpMatch.Book(
            self.manual.path, self.document, self.anchors, self.places)
        # With one page at a time, and at the end of the manual, the place
        # gone to can be anywhere in the window
        if self.spot and (layout.one_page or layout.offset >= layout.limits()[1] - 0.5):
            down = layout.starts[self.spot[0]] + self.spot[1] - layout.offset
            if 0 <= down <= layout.height / layout.scale:
                return (self.manual, book) + self.spot
        page = layout.page
        # go() leaves 8 points above a place
        top = layout.offset + 8 - layout.starts[page]
        return self.manual, book, page, min(max(top, 0), self.document.sizes[page][1])

    def go_to_same(self, here):
        """Go to the place that was shown in the manual of another language."""
        manual, book, page, top = here
        if manual.kind != self.manual.kind or manual is self.manual:
            return
        if manual.kind == "help":
            # The guide has the same sections in every language
            starts = [chapter[1:] for chapter in book.places.chapters]
            number = sum(start <= (page, top + 12) for start in starts) - 1
            if 0 <= number < len(self.places.chapters):
                self.jump(*self.places.chapters[number][1:])
            return
        try:
            place = OfflineHelpMatch.same_place(book, OfflineHelpMatch.Book(
                self.manual.path, self.document, self.anchors, self.places), page, top)
        except Exception:  # pylint: disable=broad-except
            # The manual is open; only its start is shown
            LOG.warning("Cannot find the same place in %s", self.manual.file, exc_info=True)
            return
        if place:
            self.jump(*place)

    def open_manual(self, manual):
        try:
            document = OfflineHelpEngine.Document(manual.path)
        except Exception as err:  # pylint: disable=broad-except
            self.say(_("Cannot open %(file)s: %(error)s")
                     % {"file": manual.file, "error": err}, error=True)
            return
        self.manual, self.document = manual, document
        self.show_title()
        self.show_open()
        self.history, self.spot = [], None
        self.back.set_sensitive(False)
        self.anchors = manual.read_index(len(document))
        self.places = Places(document, self.anchors.prefix)
        self.contents_store.clear()
        self.headings, self.content_places, self.glossary = [], [], set()
        self.search, self.reading = OfflineHelpEngine.Search(document), False
        self.found, self.wanted, self.current = [], "", None
        for title, page, top, headings in contents_of(self.places, self.anchors):
            # The rows that a next heading can belong to, outermost first
            above = [(1, self.contents_store.append(None, [title, "", page, top]))]
            self.headings.append((title, title, (page, top)))
            self.content_places.append((page, top, self.path_of(above[0][1])))
            for heading, name, level in headings:
                while above[-1][0] >= level:
                    above.pop()
                above.append((level, self.contents_store.append(
                    above[-1][1], [heading, name, 0, 0])))
                place = self.places.of_name(name)
                if place:
                    self.content_places.append(place + (self.path_of(above[-1][1]),))
                    row = heading, title, place
                    if name.startswith("Glossary-"):
                        if row in self.glossary:
                            continue  # a term with more than one anchor
                        self.glossary.add(row)
                    self.headings.append(row)
        self.contents.set_sensitive(len(self.contents_store) > 0)
        self.say("")
        self.show_pages()
        self.show_results(False)
        self.cb_search(self.entry)  # the same search, in the other manual
        if self.pending:
            name, self.pending = self.pending, None
            GLib.idle_add(lambda: self.goto_anchor(name) and False)

    def path_of(self, row):
        """The numbers of a row of the contents list, and of those above it."""
        return tuple(self.contents_store.get_path(row).get_indices())

    def show_pages(self):
        for child in self.place_for_pages.get_children():
            child.destroy()
        self.pages = OfflineHelpPages.PdfPages(self.document, self.view_mode)
        self.pages.connect("moved", self.cb_moved)
        self.pages.connect("link-clicked", self.cb_link)
        self.pages.connect("pressed", lambda _pages: self.contents.set_active(False))
        self.pages.describe = self.describe_link
        self.pages.describe_spot = self.describe_spot
        self.pages.more_items = self.page_menu
        self.pages.connect("pressed", self.cb_tip_seen)
        self.place_for_pages.pack_start(self.pages, True, True, 0)
        self.pages.show()
        self.cb_moved(self.pages)
        # The keys went to the pages that are gone, or to the first button
        if self.window is not None and not isinstance(self.window.get_focus(), Gtk.Entry):
            self.focus_page()

    def focus_page(self):
        """The keys go to the page, not to the first button."""
        if self.pages is not None:
            self.pages.area.grab_focus()

    # -- moving about -------------------------------------------------------
    def show_place(self, manual, place):
        """Go to a place in a manual: an anchor, or (page, top). Opens the
        manual first when another one, or none, is shown. Returns False when
        that fails."""
        if OfflineHelpEngine.load_engine():
            return False
        if manual.kind == "help" and not self.guides:
            self.guides = [Manual(path) for path in OfflineHelpFolders.guides()]
        if manual.file not in [known.file for known in self.manuals]:
            self.fill_chooser()  # downloaded in the gramplet
        if self.offered or self.manual is None or self.manual.file != manual.file:
            self.remember_manual = False  # Help chose it, not the person
            self.chooser.set_active_id(manual.file)  # runs cb_manual
            self.remember_manual = True
        if self.manual is None or self.manual.file != manual.file:
            return False
        if isinstance(place, str):
            return self.goto_anchor(place)
        self.say("")
        self.show_results(False)
        self.remember_place()
        self.jump(*place)
        return True

    def goto_anchor(self, text):
        """Go to an anchor, a heading, or the #section of a wiki address.
        Returns False when the manual has no such place."""
        if self.document is None:
            self.pending = text
            return True
        name = self.anchors.find(text)
        place = name and self.places.of_name(name)
        if not place:
            self.say(_("No heading found for: %s") % text)
            return False
        self.say("")
        self.show_results(False)
        self.remember_place()
        if self.pages.layout.one_page:
            place = self.places.past_break(*place)
        self.jump(*place)
        return True

    def jump(self, page, top=0):
        """Put this height of this page at the top of the viewer."""
        self.pages.change(self.pages.layout.go, page, top)
        self.spot = page, top
        if self.contents.get_active():  # the list is open: mark the new place
            GLib.idle_add(self.show_in_contents)

    # -- searching ----------------------------------------------------------
    def read_text(self, search):
        """Read a page for the search, when Gramps is idle."""
        if search is not self.search:
            return False  # another manual was opened
        more = search.read_page()
        if self.wanted and (not more or len(search.pages) % 100 == 0):
            self.find()
        self.reading = more
        return more

    def cb_search(self, entry):
        """The text in the search field has changed."""
        # A space at the start or the end counts: see OfflineHelpEngine.Search.parts
        wanted = entry.get_text() if entry.get_text().strip() else ""
        if wanted == self.wanted or self.document is None:
            return
        self.wanted = wanted if len(wanted) > 1 else ""
        self.current = None
        self.pages.layout.highlight()
        if self.wanted and not self.reading and not self.search.pages:
            self.reading = True
            GLib.idle_add(self.read_text, self.search)
        self.find()
        self.show_results(bool(self.wanted))

    def find(self):
        """Fill the list: the headings first, then the text as typed, then
        the pages that have all of its words, one row for
        each page. self.found has every place, for Next and Previous."""
        self.found = [heading for heading in self.headings if self.wanted and
                      self.search.has_all(self.search.words(heading[0]), self.wanted)]
        # A term of the Glossary explains the text, so it is at the top. Then
        # those with the text as typed; the rest stays in order
        self.found.sort(key=lambda heading: (self.glossary_rank(heading), not (
            self.search.has_whole(self.search.words(heading[0]), self.wanted))))
        n_headings = len(self.found)
        rows = [("<b>%s</b>\n%s" % (
            markup_escape_text(text),
            markup_escape_text(_("Heading, page %(page)d, %(chapter)s")
                               % {"page": place[0] + 1, "chapter": chapter})), number)
                for number, (text, chapter, place) in enumerate(self.found)]
        hits = self.search.find(self.wanted)
        layout = self.pages.layout
        layout.highlight(self.found_on if self.wanted else None, layout.current)
        self.pages.refresh()
        count = collections.Counter(hit.page for hit in hits)
        last = None
        for number, hit in enumerate(hits, n_headings):
            if hit.page != last and len(rows) < self.MOST_ROWS:
                before, text, after = map(markup_escape_text, self.search.around(hit))
                more = count[hit.page] - 1
                rows.append(("<b>%s</b>\n%s<b>%s</b>%s" % (
                    markup_escape_text(
                        (_("Page %(page)d, %(chapter)s") + (_(" (%(more)d more)") if more else ""))
                        % {"page": hit.page + 1, "chapter": self.chapter_of(hit.page),
                           "more": more}),
                    before, text, after), number))
            last = hit.page
        self.found += hits
        self.result_store.clear()
        for row in rows:
            self.result_store.append(row)
        self.show_count()

    def glossary_rank(self, heading):
        """0: a term of the Glossary that is the text as typed. 1: a term with
        a word that starts with that text. 2: any other heading."""
        parts = self.search.parts(self.wanted)
        whole = parts and self.search.whole(self.wanted, parts)
        if heading not in self.glossary or not whole:
            return 2
        term, (text, _starts, ends) = self.search.words(heading[0]), whole
        if term == text:
            return 0
        # Not in the middle of a word: "form" is not about "Informant"
        return 1 if next(self.search.spots(term, text, True, ends), None) is not None else 2

    def found_on(self, page):
        """What the viewer has to color on a page."""
        return self.search.on_page(page, self.wanted, self.search.apart)

    def chapter_of(self, page):
        """The title of the chapter that a page is in."""
        title = ""
        for chapter in self.places.chapters:
            if chapter[1] > page:
                break
            title = chapter[0]
        return title

    def show_count(self):
        """Tell how many places were found, or which one is shown."""
        if not self.found:
            text = _("Searching...") if self.reading else _("Nothing found")
        elif self.current is None:
            text = _("%d found") % len(self.found)
        else:
            text = _("%(number)d of %(count)d") % {
                "number": self.current + 1, "count": len(self.found)}
        self.count.set_text(text)
        for button in self.previous, self.next:
            button.set_sensitive(bool(self.found))

    def show_results(self, show):
        """Show the list of results in the place of the pages, or not."""
        self.stack.set_visible_child_name("results" if show else "pages")
        if show:
            self.contents.set_active(False)  # the drawer would hide the results
        self.search_row.set_visible(bool(self.wanted))
        self.list_button.set_visible(not show)

    def go_to_result(self, number):
        """Show a found place, and mark its text."""
        if self.current is None:
            self.remember_place()  # Back returns to before the search
        self.current = number
        found = self.found[number]
        self.show_results(False)
        layout = self.pages.layout
        layout.marked = None
        if isinstance(found, OfflineHelpEngine.Hit):
            layout.current = [found]
            self.pages.change(layout.show_current)
            boxes = layout.boxes_of(*found)
            self.spot = found.page, boxes[0][1] if boxes else 0
        else:
            layout.current = self.search.in_heading(*found[2], self.wanted)
            self.jump(*found[2])
        self.show_count()

    def step_result(self, step):
        if self.found:
            now = self.current
            if now is None:
                now = -1 if step > 0 else 0
            self.go_to_result((now + step) % len(self.found))

    def cb_result(self, _tree, path, _column):
        self.go_to_result(self.result_store[path][1])

    def cb_entry(self, entry):
        """Enter: the next place. An anchor name or the address of a wiki
        page goes straight there."""
        text = entry.get_text().strip()
        if text in self.anchors.names or "Wiki_Manual" in text or "Glossary#" in text:
            self.show_results(False)
            self.goto_anchor(text)
            return
        self.cb_search(entry)  # Enter may come before "search-changed"
        self.step_result(1)

    def cb_entry_key(self, _entry, event):
        if event.keyval == Gdk.KEY_Down and self.wanted and self.found:
            self.show_results(True)
            self.results.grab_focus()
            return True
        return False

    def cb_new_window(self, box, _old):
        """In a window of its own, the viewer also gets the keys typed when
        nothing in it is active. In the main window those are for Gramps."""
        if self.window is not None:
            self.window.disconnect(self.window_id)
            self.window.disconnect(self.page_key_id)
            self.window = None
        window = box.get_toplevel()
        if isinstance(window, Gtk.Window) and not isinstance(window, Gtk.ApplicationWindow):
            self.window = window
            # after: only the keys that the active control has not used
            self.window_id = window.connect_after("key-press-event", self.cb_typing)
            # before: GTK uses the arrows to go to another button
            self.page_key_id = window.connect("key-press-event", self.cb_page_key)
            self.show_title()

    def cb_page_key(self, window, event):
        """The keys that move through the manual work at once, and whichever
        button is active. Left goes back while the page is not wider than the
        window, and Alt+Left always does."""
        if (self.offered or self.pages is None
                or self.stack.get_visible_child_name() != "pages"):
            return False
        active = window.get_focus()
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        name = (Gdk.keyval_name(event.keyval) or "").replace("KP_", "")
        if name == "Left" and state == Gdk.ModifierType.MOD1_MASK:
            self.cb_back(None)
            return True
        if state:
            return False
        if name not in ("Page_Up", "Page_Down", "Prior", "Next"):
            # A text field, a list and a menu need the other keys themselves
            if name not in ("Up", "Down", "Left", "Right", "Home", "End") or (
                    isinstance(active, (Gtk.Entry, Gtk.TreeView)) or active is not None
                    and active.get_ancestor(Gtk.ComboBox) is not None):
                return False
            if name == "Left" and self.pages.layout.side_limit() <= 0.5:
                self.cb_back(None)
                return True
        elif isinstance(active, Gtk.TreeView):  # the contents list
            return False
        return self.pages.cb_key(self.pages.area, event)

    def cb_typing(self, _widget, event):
        """Typing anywhere, or Ctrl+F, goes to the search field. Tab and
        Shift+Tab go to the next and the previous match."""
        if self.offered:
            return False
        state = event.state & Gtk.accelerator_get_default_mod_mask()
        name = Gdk.keyval_name(event.keyval) or ""
        if name in ("Tab", "ISO_Left_Tab") and not state & ~Gdk.ModifierType.SHIFT_MASK:
            return self.tab_to_match(-1 if state or name != "Tab" else 1)
        if state == Gdk.ModifierType.CONTROL_MASK and name.lower() == "f":
            self.entry.grab_focus()
            self.entry.select_region(0, -1)
            return True
        letter = chr(Gdk.keyval_to_unicode(event.keyval))
        if (state & ~Gdk.ModifierType.SHIFT_MASK or letter == " "
                or not (letter.isprintable() or name.startswith("dead_"))):
            return False
        self.entry.grab_focus()
        self.entry.select_region(0, -1)  # a new search, in place of the last
        self.entry.handle_event(event)
        return True

    def tab_to_match(self, step):
        """Returns False when Tab has to go to the next button, as usual:
        without a search, or when a button is active."""
        if self.entry.has_focus():
            self.cb_search(self.entry)  # Tab may come before "search-changed"
        elif not (self.results.has_focus() or self.pages and self.pages.area.has_focus()):
            return False
        if not self.found:
            return False
        self.step_result(step)
        return True

    def cb_entry_click(self, _entry, _event):
        if self.wanted:
            self.show_results(True)
        return False

    def cb_stop_search(self, entry):
        """Esc in the search field."""
        entry.set_text("")
        self.cb_search(entry)

    def search_is_open(self):
        """Whether Esc has to end a search first."""
        return bool(self.wanted) and self.entry.has_focus()

    def cb_chapter(self, tree, path, _column):
        _text, name, page, top = tree.get_model()[path]
        self.contents.set_active(False)
        if name:
            self.goto_anchor(name)
        else:
            self.show_results(False)
            self.remember_place()
            self.jump(page, top)

    def remember_place(self):
        # A height in the document, whatever the zoom or the window size
        self.history.append(self.pages.layout.offset)
        self.back.set_sensitive(True)

    def describe_link(self, page, link):
        """The tooltip of a link: inside the manual, or in the browser."""
        if link.place:
            return _("Go to page %d") % (self.places.of_link(page, link)[0] + 1)
        return _("Opens in the web browser:\n%s") % link.address

    def cb_link(self, _pages, page, link):
        """A link in the manual was clicked."""
        if link.place:
            self.remember_place()
            self.jump(*self.places.of_link(page, link))
        elif link.address.startswith(("http://", "https://", "mailto:")):
            # Not through the patch of OfflineHelpButtons.py: the tooltip
            # says that the link opens in the browser
            browse = display.display_url
            getattr(browse, "manual_pdf_original", browse)(link.address)

    def cb_back(self, _button):
        self.show_results(False)
        if self.history:
            offset, layout = self.history.pop(), self.pages.layout
            layout.offset = offset  # first: it decides which page is shown
            self.pages.change(layout.move_to, offset)
        self.back.set_sensitive(bool(self.history))

    # -- page number and zoom -----------------------------------------------
    def cb_moved(self, pages):
        if not self.page_entry.has_focus():  # not while a number is typed
            self.show_page_number()
        self.page_total.set_text(_("of %d") % len(self.document))

    def show_page_number(self):
        self.page_entry.set_text(str(self.pages.layout.page + 1))

    def turn_page(self, step):
        if self.pages is not None:
            self.show_results(False)
            self.pages.change(self.pages.layout.turn, step)

    def cb_page_entry(self, entry):
        if self.pages is None:
            return
        try:
            page = int(entry.get_text())
        except ValueError:
            pass  # not a number: the page number is put back
        else:
            self.show_results(False)
            self.remember_place()
            self.jump(page - 1)
        self.show_page_number()

    def set_view_mode(self, mode):
        self.view_mode = mode
        CONFIG.set("view.mode", mode)
        save_config()
        if self.pages is not None:
            self.pages.set_mode(mode)

    def show_mode(self, mode, fit=False):
        """Use a page view without saving it. fit: also undo the zoom."""
        if fit or mode != self.view_mode:
            self.view_mode = mode
            if self.pages is not None:
                offset = self.pages.layout.offset
                self.pages.set_mode(mode)
                self.pages.change(self.pages.layout.move_to, offset, 0)
            GLib.idle_add(self.fill_menu)

    def cb_zoom_in(self, _button):
        if self.pages is not None:
            self.pages.change(self.pages.layout.zoom_by, 1)

    def cb_zoom_out(self, _button):
        if self.pages is not None:
            self.pages.change(self.pages.layout.zoom_by, -1)

    def cb_fit(self, _button):
        if self.pages is not None:
            self.pages.change(self.pages.layout.fit)


# -------------------------------------------------------------------------
# The gramplet
# -------------------------------------------------------------------------
def set_help_in_pdf(wanted, program=None):
    """Where the Help buttons go. The radio buttons of every viewer and the
    item in the Help menu show it. program: to the PDF program of the computer.
    None keeps that while it is PDF, and else it is the viewer. Returns False
    when it was wiki or PDF already."""
    global offline_after_download
    offline_after_download = False
    if program is None:
        program = CONFIG.get("help.in-pdf") and CONFIG.get("help.in-program")
    if bool(wanted and program) != CONFIG.get("help.in-program"):
        CONFIG.set("help.in-program", bool(wanted and program))
        save_config()
    for view in ManualView.views:
        GLib.idle_add(view.fill_menu)
    if not CONFIG.get("help.chosen"):
        CONFIG.set("help.chosen", True)
        save_config()
    if wanted == CONFIG.get("help.in-pdf"):
        return False
    CONFIG.set("help.in-pdf", wanted)  # also calls the Help menu
    save_config()
    for wiki, pdf in ManualView.help_choices:
        # A radio button goes off only when another one goes on
        (pdf if wanted else wiki).set_active(True)
    return True


def can_help_offline():
    """Whether the PDF reader and a manual of Gramps are on this computer."""
    return not OfflineHelpEngine.load_engine() and any(
        manual.kind == "user" for manual in find_manuals())


def use_unless_chosen():
    """Turn on offline Help when all it needs is here, unless the person has
    chosen between the wiki and the manuals before."""
    if not CONFIG.get("help.chosen") and can_help_offline():
        set_help_in_pdf(True)


def clear_settings():
    """Forget all that was chosen, as when the addon has just been installed.
    Help opens the manual then, if all it needs is here."""
    for key in ("manual.last", "view.mode", "window.width", "window.height",
                "window.maximized"):
        CONFIG.reset(key)
    for view in ManualView.views:
        view.last_of.clear()
        view.show_mode(CONFIG.get("view.mode"), fit=True)
    offline = can_help_offline()
    set_help_in_pdf(offline, False)
    CONFIG.set("help.chosen", offline)  # the wiki was not chosen: see use_unless_chosen()
    save_config()


# True after "Enable offline Help" was chosen while something was missing: it
# goes on as soon as that has been downloaded
offline_after_download = False
when_changed = []  # called after a download: the Help menu looks what is here


def refresh_views():
    for view in list(ManualView.views):
        view.refresh()
    if offline_after_download and can_help_offline():
        set_help_in_pdf(True)
    use_unless_chosen()
    for call in when_changed:
        call()
    return False


# It ends in a thread, and GTK has to be used from the main one
OfflineHelpDownload.AFTER[:] = [lambda: GLib.idle_add(refresh_views)]


class OfflineHelpViewer(Gramplet):
    """The viewer in a sidebar, a bottom bar or the Dashboard."""

    def init(self):
        self.view = ManualView()
        container = self.gui.get_container_widget()
        container.remove(self.gui.textview)
        container.add(self.view.box)
