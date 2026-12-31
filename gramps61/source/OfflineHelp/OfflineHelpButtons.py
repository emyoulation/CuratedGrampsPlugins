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
The Help buttons of Gramps open the manual PDF instead of the wiki.

Every Help button calls gramps.gui.display.display_help(), which works out
the address of a wiki page and hands it to display_url() of the same module.
load_on_reg() puts help_url() in the place of display_url() when Gramps
starts. No file of Gramps is changed.

add_menu_item() adds a switch to the Help menu: Enable offline Help, or Restore Wiki
Help. When the PDF reader or the manual is missing, it opens the tab Optional
extras of Addon Marketplace.

This is off until the person chooses PDF, next to the button Open, in the
Offline Help gramplet or in the window, or Enable offline Help in the Help menu.
The wiki page opens in the browser, as before, when
- Wiki is chosen there,
- the address is not a page of the user manual or of an addon,
- the manual has no place that matches it exactly, or no chapter for the addon,
- there is no manual or no PDF engine on this computer, or
- anything goes wrong.

OfflineHelpKey.py lets F1 in a gramplet open the help for that gramplet.
OfflineHelpExtras.py adds Recommended Addons to the Help menu.

The Help buttons that show the README.md of an addon (MarkdownUtils.py) still
do. They come here only for an addon that has no README.md.
"""

import logging
import os
import sys
import types
from xml.etree import ElementTree

from gi.repository import Gdk, Gio, GLib, Gtk

from gramps.gen.const import GRAMPS_LOCALE as glocale, URL_MANUAL_PAGE, URL_WIKISTRING
from gramps.gui import display
from gramps.gui.plug import PluginWindows
from gramps.gui.utils import open_file_with_default_application
from gramps.version import major_version

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.append(HERE)
import OfflineHelpPlaces  # noqa: E402

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".OfflineHelp")

ACTION = "OfflineHelp"  # of the item in the Help menu
# The first page of the manual on the wiki
WIKI = URL_WIKISTRING + URL_MANUAL_PAGE + display.EXTENSION
WIKI_ADDONS = URL_WIKISTRING + major_version + "_Addons" + display.EXTENSION


# The guide to this addon on the web: the help_url in OfflineHelp.gpr.py
GUIDE = ("https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/"
         "gramps61/source/OfflineHelp")
# Its section for a person who has the manual: tools/make_readme_pdf.py gives
# it this name in every language
GUIDE_SECTION = "switch-between-the-manual-and-the-wiki"


def find_modules():
    """Gramps has this folder in sys.path only while it loads a plugin, so
    after that it has to be added again."""
    if HERE not in sys.path:
        sys.path.append(HERE)


def get_viewer():
    """The module OfflineHelpViewer, loaded at the first Help and not at
    startup, to save time."""
    find_modules()
    import OfflineHelpViewer

    return OfflineHelpViewer


# -------------------------------------------------------------------------
# The patch
# -------------------------------------------------------------------------
def load_on_reg(dbstate, uistate, _plugin):
    """Called by Gramps at startup."""
    if uistate is not None:  # None: Gramps runs without windows
        patch()
        add_menu_item(dbstate, uistate)
        try:
            find_modules()
            import OfflineHelpKey

            OfflineHelpKey.install(uistate)
        except Exception:  # pylint: disable=broad-except
            LOG.warning("F1 does not open the help of a gramplet", exc_info=True)
        try:
            find_modules()
            import OfflineHelpExtras

            OfflineHelpExtras.install(dbstate, uistate)
        except Exception:  # pylint: disable=broad-except
            LOG.warning("Cannot add Recommended Addons to the Help menu", exc_info=True)
    return []


def add_menu_item(dbstate, uistate):
    """Below Help > User Manual: "Enable offline Help" or "Restore Wiki Help". It is
    a second switch for the radio buttons Wiki and PDF of the viewer."""
    try:
        manager = uistate.uimanager
        action = Gio.SimpleAction.new(ACTION, None)
        action.connect("activate", lambda *_args: switch_help(dbstate, uistate))
        manager.app.window.add_action(action)  # replaces an older one
        # Gramps can only replace a part of its menu that has an id, and the
        # Help menu has none inside. So add the item to the XML itself.
        if find_item(manager) is None:
            above = manager.et_xml.find(".//item/attribute[.='win.UserManual']/..")
            section = manager.et_xml.find(".//item/attribute[.='win.UserManual']/../..")
            item = ElementTree.Element("item")
            for name, text in (("action", "win." + ACTION), ("label", _("Enable _offline Help"))):
                ElementTree.SubElement(item, "attribute", name=name).text = text
            section.insert(list(section).index(above) + 1, item)
        # The setting is read when Gramps has started, so it does not wait
        GLib.idle_add(follow_setting, manager)
    except Exception:  # pylint: disable=broad-except
        # The Help menu of Gramps has changed: the gramplet still works
        LOG.warning("Cannot add the switch to the Help menu", exc_info=True)


def find_item(manager):
    return manager.et_xml.find(".//item/attribute[.='win.%s']/.." % ACTION)


def follow_setting(manager):
    """Show the label now, and whenever the setting changes. Turn on offline
    Help first when nobody has chosen yet and all it needs is here, as after
    the addon was installed again. Nothing would be left to install then, so
    nothing else would turn it on."""
    try:
        get_viewer().use_unless_chosen()
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot turn on offline Help", exc_info=True)
    show_label(manager, True)
    get_viewer().CONFIG.connect(
        "help.in-pdf", lambda *_args: GLib.idle_add(show_label, manager))
    return False


def show_label(manager, new=False):
    """The label says what a click does. new: the item is not shown yet."""
    label = _("Restore _Wiki Help") if is_on() else _("Enable _offline Help")
    part = find_item(manager).find("attribute[@name='label']")
    if new or part.text != label:
        part.text = label
        manager.update_menu()
    return False


def switch_help(dbstate, uistate):
    """The menu item was chosen."""
    try:
        viewer = get_viewer()
        if is_on():
            viewer.set_help_in_pdf(False)
        elif viewer.can_help_offline():
            viewer.set_help_in_pdf(True)
        else:
            viewer.offline_after_download = True
            if not show_extras(dbstate, uistate):
                open_window()  # it offers the downloads too
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot switch the Help", exc_info=True)


def show_extras(dbstate, uistate):
    """Open the tab Recommended Addons of Addon Marketplace. Returns False when
    there is none."""
    show = getattr(PluginWindows, "show_optional_extras", None)
    try:
        return bool(show and show(dbstate, uistate))
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot open the Addon Marketplace", exc_info=True)
        return False


def open_window():
    """The window of the manual, without a Help button."""
    browse = getattr(display.display_url, "manual_pdf_original", display.display_url)
    try:
        HelpWindow.get().open(browse)
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot open the manual PDF", exc_info=True)
        browse(WIKI)


# About the Help menu: page 198 of the English manual of July 2025
ABOUT_HELP = ("L10-Help", "L10-Hilfe")


def welcome_after(download, told=None):
    """For Recommended Addons: when this download has worked, turn on offline
    Help and show the manual. It does not need the window of Recommended
    Addons, which can be closed in the meantime. told(problem) is called when
    the manual did not open."""
    def look():
        if download.running:
            return True
        if download.done:
            problem = welcome([item["file"] for item in download.items])
            if problem and told:
                told(problem)
        return False
    GLib.timeout_add(250, look)


def welcome(files=()):
    """Turn on offline Help, and open the manual at the section about the
    Help menu. files: those just downloaded; a manual among them is the one
    to use from now on. The manual of the addons opens at its first page.
    The settings come first: the person asked for this by installing it, also
    when the manual does not open now. Until the reader works, Help opens the
    wiki. Returns "", or why the manual did not open."""
    try:
        viewer = get_viewer()
        manuals = viewer.find_manuals()
        if not any(manual.kind == "user" for manual in manuals):
            viewer.refresh_views()
            return ""  # only the manual of the addons is here
        manual = next((manual for manual in manuals
                       if manual.file in files and manual.kind == "user"), None)
        addons = next((manual for manual in manuals
                       if manual.file in files and manual.kind == "addons"), None)
        if manual:
            viewer.CONFIG.set("manual.last", manual.file)
            viewer.save_config()
        viewer.set_help_in_pdf(True)
        viewer.refresh_views()  # they do not know the new files yet
        return open_manual(manual or addons or viewer.default_manual(manuals, "user"))
    except Exception as err:  # pylint: disable=broad-except
        LOG.warning("Cannot open the manual that was downloaded", exc_info=True)
        return str(err) or err.__class__.__name__


def open_file(name):
    """For Recommended Addons: open a manual that is on this computer.
    Returns "", or why it did not open. It also turns on offline Help, unless
    the person has chosen before: after the addon is installed again, its
    settings are gone, but the reader and the manual are still here."""
    try:
        viewer = get_viewer()
        manual = next(manual for manual in viewer.find_manuals() if manual.file == name)
        problem = open_manual(manual)
        if not problem:
            viewer.use_unless_chosen()
        return problem
    except Exception as err:  # pylint: disable=broad-except
        LOG.warning("Cannot open %s", name, exc_info=True)
        return str(err) or err.__class__.__name__


def open_guide(parent=None):
    """Open the guide to this addon. It is a PDF in the addon, so it needs no
    internet. Until the PDF reader is installed, the PDF program of the
    computer shows it. It opens at the start, about installing a manual, or
    when there is one at the section GUIDE_SECTION. parent: a window, for an error message. Returns False
    when the guide is not there."""
    find_modules()
    import OfflineHelpFolders

    path = OfflineHelpFolders.guide()
    if path is None:
        return False
    try:
        viewer = get_viewer()
        if not viewer.OfflineHelpEngine.load_engine():
            place = None
            if viewer.can_help_offline():
                document = viewer.OfflineHelpEngine.Document(path)
                place = document.place(GUIDE_SECTION)
                document.close()
            if HelpWindow.get().show(viewer.Manual(path), place or (0, 0), WIKI, getattr(
                    display.display_url, "manual_pdf_original", display.display_url)):
                return True
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot show the guide in the Offline Help window", exc_info=True)
    open_file_with_default_application(path, types.SimpleNamespace(window=parent))
    return True


def open_manual(manual):
    """Open a manual at the section about the Help menu, or the one of the
    addons at its first page. Returns "", or why it did not open."""
    # After a start of Gramps, this can be the first use of the reader
    problem = get_viewer().OfflineHelpEngine.load_engine()
    if problem:
        LOG.warning("Cannot use the PDF reader: %s", problem)
        return problem
    place, link = "top", WIKI_ADDONS
    if manual.kind == "user":
        names = anchors_of(manual)[0].names
        place = next((name for name in ABOUT_HELP if name in names), "top")
        link = (URL_WIKISTRING + URL_MANUAL_PAGE + "_-_Navigation"
                + display.EXTENSION + "#Help")
    window = HelpWindow.get()
    if window.show(manual, place, link, getattr(
            display.display_url, "manual_pdf_original", display.display_url)):
        LOG.info("Opened %s at %s", manual.file, place)
        return ""
    problem = window.view.status.get_text() or "%s: %s" % (manual.file, place)
    LOG.warning("The manual did not open: %s", problem)
    return problem


def patch():
    """Put help_url() in the place of display_url(), once."""
    current = display.display_url
    # When the addon is loaded again, replace the old one, not wrap it
    original = getattr(current, "manual_pdf_original", current)

    def display_url(link, *args, **kwargs):
        if link == GUIDE and open_guide():
            return
        if not help_url(link, original):
            original(link, *args, **kwargs)

    display_url.manual_pdf_original = original
    # For Plugin Manager plus and Markdown Utils: does this help_url open the addons manual?
    display_url.manual_pdf_has_addon = has_addon
    display_url.manual_pdf_addon_place = addon_place
    # For the Wiki buttons of lists of plugins: the address that opens in a manual
    display_url.manual_pdf_plugin_url = plugin_url
    display_url.__doc__ = original.__doc__
    display.display_url = display_url


def is_on():
    """The setting of the Offline Help gramplet."""
    return get_viewer().CONFIG.get("help.in-pdf")


def help_url(link, browse):
    """Show the place of a wiki address in the manual. Returns False when
    the wiki page has to be opened. browse(link) opens the browser."""
    try:
        if OfflineHelpPlaces.split_addon(link)[0]:
            kind = "addons"
        elif OfflineHelpPlaces.split_address(link)[0]:
            kind = "user"
        else:
            return False  # not in a manual
        if not is_on():
            return False
        manual, place = find_place(link, kind)
        if place is None:
            LOG.info("Not in the manual PDF: %s", link)
            return False
        return HelpWindow.get().show(manual, place, link, browse)
    except Exception:  # pylint: disable=broad-except
        # Help has to work, whatever is wrong with this addon
        LOG.warning("Cannot show the help in the manual PDF", exc_info=True)
        return False


def has_addon(link):
    """True when a help page, as an address or as a help_url, opens in the
    PDF of a manual and not in the browser."""
    try:
        return bool(is_on()) and find_place(
            link, "addons" if OfflineHelpPlaces.split_addon(link)[0] else "user",
            translate=False)[1] is not None
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot read the manual", exc_info=True)
        return False


def addon_place(link):
    """(title, path, page) of the PDF that a help page opens in, or None when
    it opens in the browser. The first page is 1."""
    try:
        if not is_on():
            return None
        manual, place = find_place(
            link, "addons" if OfflineHelpPlaces.split_addon(link)[0] else "user")
        if place is None:
            return None
        if isinstance(place, str):  # an anchor
            page = next(page for name, _heading, page in anchors_of(manual)[0].rows
                        if name == place)
        else:
            page = place[0] + 1
        return manual.title, manual.path, page
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot read the manual", exc_info=True)
        return None


def plugin_url(pdata):
    """The address of the help for a plugin when that opens in the PDF of a
    manual, else None. pdata is its registration, or the entry of an addon in
    a list of addons that can be installed."""
    try:
        if not is_on():
            return None
        import OfflineHelpKeyWindows

        return OfflineHelpKeyWindows.plugin_url(pdata)
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot find the help of the plugin", exc_info=True)
        return None


_READ = {}  # (anchors, chapters) of a manual, by its path, size and date


def anchors_of(manual):
    """(anchors, chapters) of a manual."""
    stat = os.stat(manual.path)
    key = manual.path, stat.st_size, stat.st_mtime
    if key not in _READ:
        viewer = get_viewer()
        document = viewer.OfflineHelpEngine.Document(manual.path)
        anchors = manual.read_index(len(document))
        _READ[key] = anchors, viewer.Places(document, anchors.prefix).chapters
        document.close()
    return _READ[key]


_CHOSEN = {}  # for each kind: what it depends on, the manual, the others


def manual_for(viewer, kind):
    """The manual of a kind to use now, or None, and those in the other
    languages, the best one first. Plugin Manager plus asks for the help of
    all plugins at once, so it is remembered."""
    folder = viewer.OfflineHelpFolders.for_downloads()
    try:
        # A file that comes or goes changes the date of its folder
        now = folder, os.stat(folder).st_mtime_ns, viewer.CONFIG.get("manual.last")
    except OSError:
        return None, []  # nothing was downloaded
    if _CHOSEN.get(kind, (None,))[0] != now:
        manuals = viewer.find_manuals()
        manual = viewer.default_manual(manuals, kind)
        others = [other for other in manuals
                  if manual and other.kind == kind and other.lang != manual.lang]
        usual = viewer.default_manual(others, kind, last=False)
        others.sort(key=lambda other: (other is not usual, other.lang != "en"))
        _CHOSEN[kind] = now, manual, others
    return _CHOSEN[kind][1:]


_SAME = {}  # (page, top) or an anchor, by the two manuals and the anchor


def same_place(source, anchor, manual):
    """The place in a manual for an anchor in the one of another language:
    an anchor if a heading is there, else (page, top). None if unknown."""
    key = source.path, anchor, manual.path, os.stat(manual.path).st_mtime
    if key in _SAME:
        return _SAME[key]
    import OfflineHelpMatch

    if anchor in ABOUT_HELP:
        # The one section that this addon opens by itself: known exactly
        names = anchors_of(manual)[0].names
        return next((name for name in ABOUT_HELP if name in names), None)
    viewer, books = get_viewer(), []
    try:
        for one in source, manual:
            document = viewer.OfflineHelpEngine.Document(one.path)
            anchors = anchors_of(one)[0]
            books.append(OfflineHelpMatch.Book(
                one.path, document, anchors, viewer.Places(document, anchors.prefix)))
        first, second = books
        start = first.places.of_name(anchor)
        place = start and OfflineHelpMatch.same_place(first, second, *start)
        if place:
            number = second.number(*place)
            near = [(abs(head[0] - number), head[1])
                    for head in second.headings(second.chapter_at(number))]
            if near and min(near)[0] < 0.02:
                place = min(near)[1]
    finally:
        for book in books:
            book.document.close()
    _SAME[key] = place
    return place


def find_place(link, kind, others=True, translate=True):
    """(manual, place) of a wiki address, in the "user" manual or the one of
    the "addons": the one chosen last or the one in the language of Gramps.
    The place is an anchor, or (page, top) for the chapter of an addon. It
    is None when there is no such place. 

    Gramps gives the name of a section in its own language, or in English,
    and the person can have chosen a manual in a third. Then the section is
    looked up in the manuals of the other languages, and the result is the
    same place in this one. others=False: do not look there. translate=False:
    give the place in that other manual. That is much faster, and enough to
    know whether there is one."""
    viewer = get_viewer()
    if viewer.OfflineHelpEngine.load_engine():
        return None, None
    manual, more = manual_for(viewer, kind)
    if manual is None:
        return None, None
    anchors, chapters = anchors_of(manual)
    if kind == "addons":
        return manual, OfflineHelpPlaces.find_addon(link, chapters, anchors.rows)
    anchor, how = OfflineHelpPlaces.find_target(link, anchors.names)
    if how == "section":
        return manual, anchor
    for other in more if others else ():
        anchor, how = OfflineHelpPlaces.find_target(link, anchors_of(other)[0].names)
        if how != "section":
            continue
        if translate:
            try:
                place = same_place(other, anchor, manual)
                if place:
                    return manual, place
            except Exception:  # pylint: disable=broad-except
                LOG.warning("Cannot find the same place in %s", manual.file, exc_info=True)
        return other, anchor  # another language is better than the wiki
    return manual, None


# -------------------------------------------------------------------------
# The window
# -------------------------------------------------------------------------
def name_close(bar):
    """Give the close button in a title bar a tooltip. It has none, and it
    would show the one of the title bar."""
    def look(widget):
        if isinstance(widget, Gtk.Button) and widget.get_style_context().has_class("close"):
            widget.set_tooltip_text(_("Close (Esc)"))
        elif isinstance(widget, Gtk.Container):
            widget.forall(look)
    bar.forall(look)
    return False


class HelpWindow:
    """One window for all the Help buttons. It is hidden when closed."""

    _window = None

    @classmethod
    def get(cls):
        if cls._window is None:
            cls._window = cls()
        return cls._window

    def __init__(self):
        viewer = get_viewer()
        self.link = self.browse = None
        self.opener = None  # the window that had the Help button
        self.view = viewer.ManualView(in_window=True)
        self.window = Gtk.Window(title=_("Gramps manual"))
        # The window takes its name from the bar. The bar shows the menu, but
        # the desktop and screen readers need the name.
        bar = Gtk.HeaderBar(show_close_button=True, title=_("Gramps manual"))
        bar.pack_start(self.view.back_box)
        bar.set_custom_title(self.view.title_box)
        bar.set_tooltip_text(_("Double-click to maximize or restore the window"))
        bar.show_all()
        self.window.set_titlebar(bar)
        # GTK makes the close button itself, and again after some changes
        for signal in "map", "window-state-event":
            self.window.connect_after(signal, lambda *_args: GLib.idle_add(name_close, bar) and False)
        self.window.set_default_size(700, 850)
        # Many Help buttons are in a dialog that blocks the other windows of
        # Gramps. It blocks only the windows of its own group.
        self.group = Gtk.WindowGroup()
        self.group.add_window(self.window)
        self.window.connect("delete-event", self.cb_close)
        self.window.connect("key-press-event", self.cb_key)
        self.window.add(self.view.box)

    def show(self, manual, place, link, browse):
        """Show a place in a manual. Returns False when that fails."""
        if not self.view.show_place(manual, place):
            return False
        self.present(link, browse)
        return True

    def open(self, browse):
        """Show the window as it was left. The first time, it opens the
        manual itself, or offers to download it."""
        if self.window.get_mapped():
            self.present(self.link, self.browse)
        else:
            self.present(WIKI, browse)

    def present(self, link, browse):
        """Put the window in front. link is for the button Open."""
        self.link, self.browse = link, browse
        self.opener = next((window for window in self.others() if window.is_active()),
                           self.opener)
        if not self.window.get_mapped():
            self.window.set_transient_for(None)  # see cb_close
        self.view.set_wiki(link, browse)
        # On Windows a dialog blocks the windows of all groups, unless they
        # block in their turn. So there the manual has to be closed before
        # the dialog can be used again.
        self.window.set_modal(sys.platform == "win32" and self.dialog_is_open())
        self.window.present_with_time(Gtk.get_current_event_time())
        self.view.focus_page()

    def others(self):
        """The other windows of Gramps that are open."""
        return [window for window in Gtk.Window.list_toplevels()
                if isinstance(window, Gtk.Window) and window is not self.window
                and window.get_window_type() == Gtk.WindowType.TOPLEVEL
                and window.get_mapped()]

    def dialog_is_open(self):
        return any(window.get_modal() for window in self.others())

    def go_back_to(self):
        """The window of Gramps to return to: the one that had the Help
        button, or when that is closed a dialog, or the main window."""
        others = self.others()
        if self.opener in others:
            return self.opener
        return next((window for window in others if window.get_modal()),
                    next((window for window in others
                          if isinstance(window, Gtk.ApplicationWindow)), None))

    def cb_key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape and not self.view.search_is_open():
            return self.cb_close()
        return False

    def cb_close(self, *_args):
        self.window.set_modal(False)
        # The desktop may go to another application when a window closes. It
        # goes to the parent if there is one. The manual has none while it
        # is open, because it would then stay in front of Gramps.
        back = self.go_back_to()
        if back is not None:
            self.window.set_transient_for(back)
            back.present_with_time(Gtk.get_current_event_time())
        self.window.hide()
        self.opener = None
        return True  # do not destroy it
