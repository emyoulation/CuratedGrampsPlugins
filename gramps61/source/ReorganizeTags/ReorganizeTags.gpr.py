#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2019-2020  Matthias Kemmer
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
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
Registration for Reorganize Tags: the Organize Tags window of Gramps, with
tools to add, rename, color, order, merge and remove tags, and to add or
remove a tag on the objects a filter finds.
"""

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta). This deliberately stops
# the addon from loading after the next release, so the author retests it.
if (5, 2, 0) <= VERSION_TUPLE < (6, 2, 0):
    # Tools > Utilities > Reorganize Tags
    register(
        TOOL,
        id="ReorganizeTags",
        name=_("Reorganize Tags"),
        description=_(
            "Organize Tags with cleanup: add, rename, color and order tags, "
            "merge tags that mean the same, remove unused tags, and add or "
            "remove a tag on the objects a filter finds."
        ),
        version="0.0.1",  # build 20261226.0155
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="ReorganizeTags.py",
        authors=["Claude AI", "Matthias Kemmer"],
        authors_email=["", "matt.familienforschung@gmail.com"],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        category=TOOL_UTILS,
        toolclass="ReorganizeTags",
        optionclass="ReorganizeTagsOptions",
        tool_modes=[TOOL_MODE_GUI],
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main"
            "/gramps61/source/ReorganizeTags"
        ),
    )

    # Edit > Tag > Organize Tags opens the same window, in place of the
    # built-in dialog. Disable this entry in the Plugin Manager to get the
    # built-in dialog back.
    register(
        GENERAL,
        id="ReorganizeTagsPatch",
        name=_("Reorganize Tags: replace Organize Tags"),
        description=_(
            "Edit > Tag > Organize Tags opens Reorganize Tags in place of the "
            "built-in dialog, and new tags get a color instead of black."
        ),
        version="0.0.1",  # build 20261226.0155
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="ReorganizeTags.py",
        load_on_reg=True,
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main"
            "/gramps61/source/ReorganizeTags"
        ),
    )
