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
Registration for the Offline Help gramplet, and for the plugin that lets the
Help buttons of Gramps open the manual.
"""

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta). This deliberately stops
# the addon from loading after the next release, so it is retested there.
if (5, 2) <= VERSION_TUPLE < (6, 2):
    register(
        GRAMPLET,
        id="OfflineHelpViewer",
        name=_("Offline Help"),
        description=_(
            "Shows the Gramps reference manuals from PDF files on this "
            "computer. It searches them, and goes to a heading."
            " It needs the Python module pypdfium2, which Recommended Addons "
            "in the Help menu can install."
        ),
        version="0.0.6",  # build 20270102.0233
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="OfflineHelpViewer.py",
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        gramplet="OfflineHelpViewer",
        gramplet_title=_("Offline Help"),
        height=500,
        expand=True,
        detached_width=620,
        detached_height=800,
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/"
            "gramps61/source/OfflineHelp"
        ),
    )

    register(
        GENERAL,
        id="OfflineHelpButtons",
        name=_("Offline Help switch, buttons and F1"),
        description=_(
            "The Help buttons of Gramps can open the manual PDF on this "
            "computer at the section for that topic. Turn it on with Enable "
            "offline Help in the Help menu. A topic that is not in the PDF opens on the "
            "wiki. F1 opens the help for what is active: a view, a gramplet, "
            "a report, a tool or another window. The Help "
            "menu also gets Recommended Addons."
            " It needs the Python module pypdfium2, which Recommended Addons "
            "in the Help menu can install."
        ),
        version="0.0.6",  # build 20270102.0233
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="OfflineHelpButtons.py",
        load_on_reg=True,
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/"
            "gramps61/source/OfflineHelp"
        ),
    )
