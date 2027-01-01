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
Help. It is not there while the PDF library or the manual is missing.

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

import contextlib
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
import OfflineHelpWindows  # noqa: E402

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
WINDOW_SECTION = "the-manual-window"  # for F1 in the manual window itself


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
        HelpWindow.uistate = uistate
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
        if find_item(manager) is None and not hasattr(manager, "offline_help_item"):
            above = manager.et_xml.find(".//item/attribute[.='win.UserManual']/..")
            section = manager.et_xml.find(".//item/attribute[.='win.UserManual']/../..")
            item = ElementTree.Element("item")
            for name, text in (("action", "win." + ACTION), ("label", _("Enable _offline Help"))):
                ElementTree.SubElement(item, "attribute", name=name).text = text
            section.insert(list(section).index(above) + 1, item)
            manager.offline_help_item = item  # it is taken out while there is no choice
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
    viewer = get_viewer()
    viewer.CONFIG.connect(
        "help.in-pdf", lambda *_args: GLib.idle_add(show_label, manager))
    # After a download there can be a choice, while the setting stays the same
    viewer.when_changed[:] = [lambda: GLib.idle_add(show_label, manager)]
    return False


def show_label(manager, new=False):
    """The label says what a click does. While the PDF library or the manual
    is missing there is no choice, because Help can only open the wiki: then
    the item is not in the menu. Recommended Addons, below it, gets what is
    missing. The setting stays as it is. new: the menu was not made yet."""
    label = _("Restore _Wiki Help") if is_on() else _("Enable _offline Help")
    item = manager.offline_help_item
    part = item.find("attribute[@name='label']")
    shown, wanted = find_item(manager) is not None, get_viewer().can_help_offline()
    if new or part.text != label or shown != wanted:
        part.text = label
        section = manager.et_xml.find(".//item/attribute[.='win.UserManual']/../..")
        if shown and not wanted:
            section.remove(item)
        elif wanted and not shown:
            above = manager.et_xml.find(".//item/attribute[.='win.UserManual']/..")
            section.insert(list(section).index(above) + 1, item)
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


def open_guide(parent=None, section=GUIDE_SECTION):
    """Open the guide to this addon. It is a PDF in the addon, so it needs no
    internet. Until the PDF reader is installed, the PDF program of the
    computer shows it. It opens at the start, about installing a manual, or
    when there is one at a section. parent: a window, for an error message.
    Returns False when the guide is not there."""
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
                place = document.place(section)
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


@contextlib.contextmanager
def settings_for(defaults):
    """Inside this, Help opens with the saved settings. defaults=True clears
    them first, and the manual window opens anew."""
    viewer = get_viewer()
    if defaults:
        viewer.clear_settings()
    viewer.use_defaults = defaults
    try:
        yield
    finally:
        viewer.use_defaults = False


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
        if get_viewer().CONFIG.get("help.in-program"):
            # It opens at its start: the program cannot be told a section
            open_file_with_default_application(
                manual.path, types.SimpleNamespace(window=None))
            return True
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


# On a Mac the buttons of a window are at the left: red, yellow and green, with
# their signs only under the mouse, and gray while another window is in use.
MAC_LAYOUT = "close,minimize,maximize:"
MAC_CSS = b"""
headerbar.offline-help-mac button.titlebutton {
    min-width: 14px; min-height: 14px; padding: 0; margin: 0 1px;
    border: 1px solid rgba(0, 0, 0, 0.2); border-radius: 50%;
    background-image: none; box-shadow: none; text-shadow: none;
    -gtk-icon-shadow: none; -gtk-icon-transform: scale(0.75); color: transparent; }
headerbar.offline-help-mac button.titlebutton.close { background-color: #ff5f57; }
headerbar.offline-help-mac button.titlebutton.minimize { background-color: #febc2e; }
headerbar.offline-help-mac button.titlebutton.maximize { background-color: #28c840; }
headerbar.offline-help-mac button.titlebutton:hover { color: rgba(0, 0, 0, 0.7); }
headerbar.offline-help-mac:backdrop button.titlebutton:not(:hover) {
    background-color: #c8c8c8; }
"""


_MAC_STYLE = []  # it is added once, for all windows


def mac_buttons(bar):
    """Give a title bar the window buttons of a Mac. The bar itself stays: it
    has controls of the manual, which would need a row of their own."""
    bar.set_decoration_layout(MAC_LAYOUT)
    bar.get_style_context().add_class("offline-help-mac")
    screen = Gdk.Screen.get_default()
    if screen is not None and not _MAC_STYLE:
        _MAC_STYLE.append(screen)
        provider = Gtk.CssProvider()
        provider.load_from_data(MAC_CSS)
        Gtk.StyleContext.add_provider_for_screen(
            screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def pointer_monitor(shown):
    """The screen with the mouse pointer. None on Wayland, which does not tell
    where the pointer is: there the desktop uses that screen by itself."""
    if on_wayland():
        return None
    _screen, across, down = shown.get_default_seat().get_pointer().get_position()
    return shown.get_monitor_at_point(across, down)


def first_place(near=None, size=(0, 0), bar=0, part=0.95):
    """Where a new window goes: x, y, width, height, in the middle of the
    screen. size: the one that the person gave it before, or zeros to take
    this part of the screen. It is the screen with the mouse pointer, or the
    one of the window near when nobody knows where the pointer is. bar: the
    height of the title bar, which GTK does not count in the height."""
    shown = Gdk.Display.get_default()
    monitor = None
    if shown is not None:
        monitor = pointer_monitor(shown)
        if monitor is None and near is not None and near.get_window() is not None:
            monitor = shown.get_monitor_at_window(near.get_window())
        monitor = monitor or shown.get_primary_monitor() or shown.get_monitor(0)
    if monitor is None:
        return (0, 0) + (tuple(size) if all(size) else (700, 850))
    area = monitor.get_workarea()  # without the menu bar and the Dock
    if all(size):  # perhaps from a larger screen
        wide, high = min(size[0], area.width), min(size[1] + bar, area.height)
    else:
        wide, high = int(area.width * part), int(area.height * part)
    return (area.x + (area.width - wide) // 2, area.y + (area.height - high) // 2,
            wide, high - bar)


def on_wayland():
    """On Wayland the desktop chooses the place of a window. GNOME also
    maximizes a new one that is larger than 80% of the screen."""
    return "Wayland" in Gdk.Display.get_default().__gtype__.name


class HelpWindow:
    """One window for all the Help buttons. It is hidden when closed, and a
    new one takes its place when it opens again. The viewer in it stays."""

    _window = None
    uistate = None  # of Gramps: it has the Windows menu
    size = None  # as it opened, or as it was saved: see keep_size
    size_timer = 0
    drawn = 0  # the signal handler of hold_size
    before_guide = None  # what show() needs to go back: see help_or_back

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
        # Many Help buttons are in a dialog that blocks the other windows of
        # Gramps. It blocks only the windows of its own group.
        self.group = Gtk.WindowGroup()
        self.window = None
        self.menu_item = OfflineHelpWindows.MenuItem(
            self.uistate, None, _("Gramps manual"), self.cb_close)
        self.new_window()

    def new_window(self):
        """Put the viewer in a new window. One that was closed cannot be used
        again: GTK still takes it for maximized if it was, and then draws no
        border and shadow. On Wayland it also keeps the parent that cb_close
        gave it, so it would open on that screen and stay in front."""
        view, old = self.view, self.window
        if old is not None:
            bar = old.get_titlebar()
            bar.remove(view.back_box)
            bar.set_custom_title(None)
            old.remove(view.box)
            old.destroy()
        view.box.set_size_request(-1, -1)  # see hold_size
        self.drawn = 0
        self.window = self.menu_item.window = Gtk.Window(title=_("Gramps manual"))
        # The window takes its name from the bar. The bar shows the menu, but
        # the desktop and screen readers need the name.
        bar = Gtk.HeaderBar(show_close_button=True, title=_("Gramps manual"))
        bar.pack_start(view.back_box)
        bar.set_custom_title(view.title_box)
        bar.set_tooltip_text(_("Double-click to maximize or restore the window"))
        if sys.platform == "darwin":
            mac_buttons(bar)
        bar.show_all()
        self.window.set_titlebar(bar)
        # GTK makes the close button itself, and again after some changes
        for signal in "map", "window-state-event":
            self.window.connect_after(signal, lambda *_args: GLib.idle_add(name_close, bar) and False)
        for signal in "configure-event", "window-state-event":
            self.window.connect(signal, self.cb_size)
        self.group.add_window(self.window)
        self.window.connect("delete-event", self.cb_close)
        self.window.connect("key-press-event", self.cb_key)
        self.window.add(view.box)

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
        if get_viewer().use_defaults and self.window.get_mapped():
            self.hide()  # to open it again at its first size and place
        if not self.window.get_mapped():
            self.set_place()
        self.view.set_wiki(link, browse)
        # On Windows a dialog blocks the windows of all groups, unless they
        # block in their turn. So there the manual has to be closed before
        # the dialog can be used again.
        self.window.set_modal(sys.platform == "win32" and self.dialog_is_open())
        self.window.present_with_time(Gtk.get_current_event_time())
        self.view.focus_page()
        self.menu_item.add()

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

    def set_place(self):
        """Before the window opens: its size, in the middle of the screen."""
        if self.window.get_realized():  # it has been open before
            self.new_window()
        config = get_viewer().CONFIG
        near = next((window for window in self.others() if window.is_active()),
                    self.go_back_to())
        left, top, wide, high = first_place(
            near, (config.get("window.width"), config.get("window.height")),
            self.window.get_titlebar().get_preferred_height()[1])
        if self.size_timer:  # after Ctrl+F1: a size that is not wanted any more
            GLib.source_remove(self.size_timer)
            self.size_timer = 0
        self.size = None  # what it opens with is not a change by the person
        self.window.set_default_size(wide, high)
        self.window.move(left, top)  # on Wayland the desktop chooses the place
        if config.get("window.maximized"):
            self.window.maximize()
        elif on_wayland():
            self.hold_size(wide, high)

    def hold_size(self, wide, high):
        """Open with a fixed size. The desktop does not maximize such a window.
        When it is on the screen, its size can be changed again."""
        self.view.box.set_size_request(wide, high)
        self.window.set_resizable(False)
        if not self.drawn:
            self.drawn = self.window.connect_after("draw", self.cb_drawn)

    def cb_drawn(self, *_args):
        self.window.disconnect(self.drawn)
        self.drawn = 0
        # The desktop has placed it then
        GLib.timeout_add(200, self.free_size, self.window)
        return False

    def free_size(self, window):
        if window is self.window:  # and not closed and opened again
            window.set_resizable(True)
            self.view.box.set_size_request(-1, -1)
        return False

    def cb_size(self, *_args):
        """The size changed, perhaps with more to come. Wait for the end."""
        if self.size_timer:
            GLib.source_remove(self.size_timer)
        self.size_timer = GLib.timeout_add(500, self.keep_size)
        return False

    def keep_size(self):
        """Save the size if the person changed it, for the next time that
        Gramps runs."""
        self.size_timer = 0
        state = self.window.get_window().get_state() if self.window.get_mapped() else None
        if state is None or state & (Gdk.WindowState.FULLSCREEN | Gdk.WindowState.ICONIFIED):
            return False
        large = bool(state & Gdk.WindowState.MAXIMIZED)
        # A maximized window goes back to the size it had before
        size = large, None if large else tuple(self.window.get_size())
        before, self.size = self.size, size
        if before is None or before == size:  # None: it has just opened
            return False
        viewer = get_viewer()
        viewer.CONFIG.set("window.maximized", large)
        if not large:
            viewer.CONFIG.set("window.width", size[1][0])
            viewer.CONFIG.set("window.height", size[1][1])
        viewer.save_config()
        return False

    def cb_key(self, _window, event):
        import OfflineHelpKeyWindows

        defaults = OfflineHelpKeyWindows.defaults_for(event)
        if defaults is False:  # F1
            return self.help_or_back()
        if defaults:  # Ctrl+F1
            with settings_for(True):
                self.present(self.link, self.browse)  # the same place
            return True
        if event.keyval == Gdk.KEY_Escape and not self.view.search_is_open():
            return self.cb_close()
        return False

    def help_or_back(self):
        """F1 in this window: the guide, at the section about the window. In
        the guide: back to the place in the manual where F1 was pressed."""
        manual = self.view.manual
        if manual is not None and manual.kind == "help":
            if self.before_guide:
                back, self.before_guide = self.before_guide, None
                self.show(*back)
            return True
        here = self.view.whereabouts()
        self.before_guide = here and (here[0], here[2:], self.link, self.browse)
        return open_guide(self.window, WINDOW_SECTION)

    def hide(self):
        """Hide the window, and first the tooltip that it may have. GTK does
        that after the key, and warns about a popup without a parent."""
        for window in Gtk.Window.list_toplevels():
            if (isinstance(window, Gtk.Window) and window.get_mapped()
                    and window.get_type_hint() == Gdk.WindowTypeHint.TOOLTIP):
                window.hide()
        self.window.hide()

    def cb_close(self, *_args):
        if self.size_timer:
            GLib.source_remove(self.size_timer)
            self.keep_size()
        self.window.set_modal(False)
        # The desktop may go to another application when a window closes. It
        # goes to the parent if there is one. The manual has none while it
        # is open, because it would then stay in front of Gramps.
        back = self.go_back_to()
        if back is not None:
            self.window.set_transient_for(back)
            back.present_with_time(Gtk.get_current_event_time())
        self.hide()
        self.opener = None
        self.menu_item.remove()
        return True  # do not destroy it
