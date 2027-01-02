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
F1 in a gramplet opens the help for that gramplet.

Gramps opens the user manual at F1, wherever the focus is. Here the window
looks first at what has the focus. Many gramplets show only text or a picture
and do not take the focus: there the last click of the mouse counts. In a gramplet of a sidebar, a bottom bar or
the Dashboard, or in one that is detached, F1 opens:
- its README.md, when Markdown Utils is there to show it, or else
- its help_url: in the manual PDF or in the wiki, like a Help button.
Elsewhere in the main window F1 opens the help for the view that is shown. For
that, and for the window of a report or a tool: see OfflineHelpKeyWindows.py.
Help > User Manual does what it did.

install() is called by OfflineHelpButtons.py. No file of Gramps is changed.
"""

import logging
import sys
from urllib.parse import quote

from gi.repository import GLib, GObject, Gtk

from gramps.gen.const import URL_MANUAL_PAGE
from gramps.gen.plug import PluginRegister
from gramps.gui import display

import OfflineHelpFolders
import OfflineHelpKeyWindows

LOG = logging.getLogger(".OfflineHelp")

PAGE = URL_MANUAL_PAGE + "_-_Gramplets"
LIST = PAGE + "#Gramplet_List"  # what nearly all gramplets of Gramps have


grampletbar = grampletpane = None  # modules of Gramps: see load_modules()


def show_mac_key(app):
    """Let Help > User Manual show Command+? on a Mac. F1 stays, as the second
    key: a menu shows only the first. Not when the person chose another key."""
    action = "win.UserManual"
    if app.get_accels_for_action(action) == ["F1"]:
        app.set_accels_for_action(action, ["<Primary>question", "F1"])
    return False


def load_modules():
    """They need a screen, so not when this file is only imported."""
    global grampletbar, grampletpane
    from gramps.gui.widgets import grampletbar, grampletpane


def install(uistate):
    """Called when Gramps starts, or loads the addon again."""
    window = uistate.window
    load_modules()
    old = getattr(window, "manual_pdf_help_key", None)
    if old:
        window.disconnect(old)
    # Before the window looks for F1 in the menu
    window.manual_pdf_help_key = window.connect(
        "key-press-event", cb_key, None, uistate)
    if sys.platform == "darwin":
        # When Gramps has started: it gives the menu its own keys first
        GLib.idle_add(show_mac_key, uistate.uimanager.app)
    if not CLICK.hooked:
        CLICK.hooked = True
        # Sees every click first, whatever the widget does with it
        GObject.add_emission_hook(Gtk.Widget, "button-press-event", cb_click)
    for kind in grampletbar.DetachedWindow, grampletpane.GrampletWindow:
        original = getattr(kind, "manual_pdf_init", kind.__init__)

        def init(self, *args, original=original, **kwargs):
            original(self, *args, **kwargs)
            self.window.connect("key-press-event", cb_key, self.gramplet)
        kind.manual_pdf_init, kind.__init__ = original, init
    OfflineHelpKeyWindows.install()
    OfflineHelpKeyWindows.install_buttons()


class CLICK:
    """The last click of the mouse."""
    hooked = False
    time = None
    gramplet = None  # the one that was clicked, or None
    focus = None  # what had the focus after the click


def cb_click(widget, event):
    """Called for the widget that was clicked, and then for those around it."""
    try:
        if event.time != CLICK.time:
            CLICK.time = event.time
            CLICK.gramplet = gramplet_of(widget) or gramplet_at(widget, event)
            CLICK.focus = None
            GLib.idle_add(after_click, widget.get_toplevel())
    except Exception:  # pylint: disable=broad-except
        LOG.debug("Cannot tell what was clicked", exc_info=True)
    return True  # go on calling this


def after_click(window):
    CLICK.focus = window.get_focus() if isinstance(window, Gtk.Window) else None
    return False


def active_gramplet(window):
    """The gramplet that was clicked last, unless the keyboard has moved the
    focus since, or another view is shown; else the one with the focus."""
    focus, gramplet = window.get_focus(), CLICK.gramplet
    if gramplet is not None and focus is CLICK.focus:
        frame = getattr(gramplet, "mainframe", gramplet)
        if frame.get_mapped() and frame.get_toplevel() is window:
            return gramplet
    return gramplet_of(focus)


def cb_key(window, event, gramplet=None, uistate=None):
    """A key in a window. gramplet: the one that the window is for. uistate:
    only for the main window."""
    defaults = OfflineHelpKeyWindows.defaults_for(event)
    if defaults is None:
        return False
    try:
        import OfflineHelpButtons

        with OfflineHelpButtons.settings_for(defaults):
            gramplet = gramplet or active_gramplet(window)
            if gramplet is not None:
                show_help(gramplet)
                return True
            view = uistate.viewmanager.active_page if uistate else None
            if view and OfflineHelpKeyWindows.show_view_help(view):
                return True
            if not defaults and not OfflineHelpKeyWindows.is_mac_help_key(event):
                return False  # F1: the menu of Gramps does it
            display.display_help(URL_MANUAL_PAGE)
            return True
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot show the help of the gramplet or view", exc_info=True)
        return False  # the user manual is better than nothing


def gramplet_of(widget):
    """The gramplet that a widget is in, or None."""
    inside = []
    while widget is not None:
        if isinstance(widget, grampletpane.GuiGramplet):
            return widget  # in a sidebar the gramplet is a widget itself
        if isinstance(widget, grampletbar.GrampletBar):  # a tab was clicked
            page = widget.get_nth_page(widget.get_current_page())
            return page if isinstance(page, grampletpane.GuiGramplet) else None
        if isinstance(widget, grampletpane.GrampletPane):  # the Dashboard
            return next((gramplet for gramplet in widget.gramplet_map.values()
                         if gramplet is not None and gramplet.mainframe in inside), None)
        inside.append(widget)
        widget = widget.get_parent()
    return None


def gramplet_at(widget, event):
    """The gramplet of the Dashboard at the place of a click that went to the
    Dashboard itself, such as on the border of a gramplet; or None."""
    pane = widget
    while pane is not None and not isinstance(pane, grampletpane.GrampletPane):
        pane = pane.get_parent()
    for gramplet in pane.gramplet_map.values() if pane is not None else ():
        frame = gramplet and gramplet.mainframe
        if frame and frame.get_mapped():
            place = widget.translate_coordinates(frame, int(event.x), int(event.y))
            if place and (0 <= place[0] < frame.get_allocated_width()
                          and 0 <= place[1] < frame.get_allocated_height()):
                return gramplet
    return None


def show_help(gramplet):
    pdata = PluginRegister.get_instance().get_plugin(gramplet.gname)
    utils = sys.modules.get("MarkdownUtils")  # it is loaded when Gramps starts
    if (utils and pdata and utils.find_local_readme(pdata)
            and utils.resolve_markdown_dash_opener()):
        utils.cb_show_help(None, gramplet.uistate, pdata)
        return
    url = (pdata.help_url if pdata else gramplet.help_url) or LIST
    if url.startswith(("http://", "https://")):
        display.display_url(url)
    else:
        display.display_help(own_section(url, gramplet.gname))


# The id of a gramplet, and its section when that has quite another name
OTHER_NAMES = {
    "Metadata Viewer": "Image Metadata",
    "Records Gramplet": "Records",
    "SoundEx Generator": "SoundEx",
    "Geography coordinates for Person Events": "Events Coordinates",
    "Geography coordinates for Family Events": "Events Coordinates",
}


def own_section(url, name):
    """The gramplets of Gramps all have the address of the list of gramplets.
    Most have a section of their own; then that address."""
    if url != LIST:
        return url
    sections = sections_of_gramplets()
    name = OTHER_NAMES.get(name, name).replace("Backlinks", "References")
    # Person Filter is under Filter, and Descendant under Descendants
    for section in name, name + "s", name.partition(" ")[2]:
        # As display_help() writes it
        if quote(section.replace(" ", "_")).replace("%", ".") in sections:
            return PAGE + "#" + section
    return url


def sections_of_gramplets():
    """The sections of the chapter Gramplets of the English manual."""
    return {anchor[4:] for anchor in OfflineHelpFolders.english_anchors()
            if anchor.startswith("L12-")}
