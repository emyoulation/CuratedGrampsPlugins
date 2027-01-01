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
Puts a window of this addon in the Windows menu of Gramps while it is open.

The windows of Gramps are ManagedWindows, and that puts them in the menu. The
manual window is not one: it is hidden and used again, stays usable next to a
dialog that blocks Gramps, and goes back to the window that had the Help button.
So this has only the part of a ManagedWindow that GrampsWindowManager uses.
"""

import logging

LOG = logging.getLogger(".OfflineHelp")


class MenuItem:
    """The item of one window. close: hides or closes the window, and calls
    remove()."""

    submenu_label = None  # it has no windows of its own

    def __init__(self, uistate, window, label, close):
        self.manager = getattr(uistate, "gwm", None)
        self.uistate, self.window = uistate, window
        self.menu_label, self.close = label, close
        self.window_id, self.track, self.opened = None, [], False

    def add(self):
        """The window is open. It may be in the menu already."""
        if self.manager is None or self.opened:
            return
        try:
            self.window_id = id(self)
            self.opened = True
            self.track = self.manager.add_item([], self)
        except Exception:  # pylint: disable=broad-except
            # The window itself works without the menu
            LOG.warning("Cannot add %s to the Windows menu", self.menu_label, exc_info=True)

    def remove(self):
        """The window is closed."""
        if not self.opened:
            return
        self.opened = False  # first: the manager closes what is still open
        try:
            self.manager.close_track(self.track)
        except Exception:  # pylint: disable=broad-except
            LOG.warning("Cannot remove %s from the Windows menu", self.menu_label, exc_info=True)

    # What GrampsWindowManager calls
    def _present(self):
        self.window.present()

    def get_window(self):
        """None, because the manager would destroy it: the addon does that, or
        uses the window again."""
        return None
