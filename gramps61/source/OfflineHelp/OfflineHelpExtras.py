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
"""
Help > Recommended Addons, during the beta test of the manual PDFs.

It shows the tab Recommended Addons of Addon Marketplace in a window of its own,
for a person who does not have Addon Marketplace. OptionalExtras.py is a copy
of the file in AddonMarketplace: change it there, and copy it again.
"""

import importlib.util
import os
import sys
from xml.etree import ElementTree

from gi.repository import Gdk, Gio, GLib, Gtk

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gui import display
from gramps.gui.plug import _windows as PluginWindows

import OfflineHelpWindows

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

HERE = os.path.dirname(os.path.abspath(__file__))
ACTION = "OfflineHelpExtras"  # of the item in the Help menu


# -------------------------------------------------------------------------
# The menu item
# -------------------------------------------------------------------------
def install(dbstate, uistate):
    """Add the item to the Help menu: below Enable offline Help, or else below
    User Manual."""
    def show(dbstate=dbstate, uistate=uistate):
        ExtrasWindow.show(uistate)
        return True

    manager = uistate.uimanager
    action = Gio.SimpleAction.new(ACTION, None)
    action.connect("activate", lambda *_args: show())
    manager.app.window.add_action(action)  # replaces an older one
    if find_item(manager, ACTION) is None:
        above = find_item(manager, "OfflineHelp")
        if above is None:
            above = find_item(manager, "UserManual")
        section = manager.et_xml.find(".//item/attribute[.='win.UserManual']/../..")
        item = ElementTree.Element("item")
        for name, text in (("action", "win." + ACTION), ("label", _("_Recommended Addons..."))):
            ElementTree.SubElement(item, "attribute", name=name).text = text
        section.insert(list(section).index(above) + 1, item)
        GLib.idle_add(update_menu, manager)
    # Enable offline Help opens the tab of Addon Marketplace when something is
    # missing. Without Addon Marketplace, it opens this window.
    if not hasattr(PluginWindows, "show_optional_extras"):
        PluginWindows.show_optional_extras = show


def find_item(manager, action):
    return manager.et_xml.find(".//item/attribute[.='win.%s']/.." % action)


def update_menu(manager):
    manager.update_menu()
    return False


def load_extras():
    """The copy of OptionalExtras.py, under a name of its own: Addon
    Marketplace can have loaded another version under the usual name."""
    name = "OfflineHelp_OptionalExtras"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, os.path.join(HERE, "OptionalExtras.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[name] = module
    return sys.modules[name]


# -------------------------------------------------------------------------
# The window
# -------------------------------------------------------------------------
class ExtrasWindow:
    """One window. Closing it does not stop a download."""

    _window = None

    @classmethod
    def show(cls, uistate):
        if cls._window is None:
            cls._window = cls(uistate, load_extras().ExtrasPage)
        cls._window.page.fill()
        cls._window.window.show_all()
        cls._window.window.present()
        cls._window.menu_item.add()

    def __init__(self, uistate, make_page):
        # What to do for a missing addon: there is none, this is the addon
        self.page = make_page(lambda _name: None)
        self.window = Gtk.Window(title=_("Recommended Addons"))
        self.window.set_transient_for(uistate.window)
        self.window.set_default_size(620, 420)
        # Addon Marketplace has a Help button of its own, below its tabs. So
        # this one belongs to the window, and not to the page.
        of_gramps = glocale.translation.gettext  # this word is in Gramps itself
        help_button = Gtk.Button(label=of_gramps("_Help"), use_underline=True)
        help_button.connect("clicked", self.cb_help)
        row = Gtk.Box(margin=6)
        row.pack_start(help_button, False, False, 0)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.pack_start(self.page, True, True, 0)
        box.pack_start(row, False, False, 0)
        self.window.add(box)
        self.window.connect("delete-event", self.cb_close)
        self.window.connect("key-press-event", self.cb_key)
        self.menu_item = OfflineHelpWindows.MenuItem(
            uistate, self.window, _("Recommended Addons"), self.close)

    def cb_help(self, _button):
        import OfflineHelpButtons

        if not OfflineHelpButtons.open_guide(self.window):
            display.display_url(OfflineHelpButtons.get_viewer().FORUM)

    def cb_key(self, _window, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def cb_close(self, *_args):
        self.close()
        return True  # close() has done it

    def close(self, *_args):
        ExtrasWindow._window = None
        self.menu_item.remove()
        self.window.destroy()
