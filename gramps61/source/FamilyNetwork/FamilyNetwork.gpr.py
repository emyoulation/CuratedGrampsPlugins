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
Registration for the Family Network gramplet.
"""

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta). This deliberately stops
# the addon from loading after the next release, so it is retested there.
if (5, 2) <= VERSION_TUPLE < (6, 2):
    register(
        GRAMPLET,
        id="FamilyNetwork",
        name=_("Family Network"),
        description=_(
            "A node and edge graph of the families and people up to three "
            "steps from the Active Family. Click a family to make it the "
            "Active Family, or a person to make them the Active Person."
        ),
        version="0.0.2",  # build 20261223.0738
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="FamilyNetwork.py",
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        gramplet="FamilyNetwork",
        gramplet_title=_("Family Network"),
        height=600,
        detached_width=800,  # undocked: the size Brian found good
        detached_height=650,
        expand=True,
        navtypes=["Family"],
        help_url=(
            "https://gramps.discourse.group/t/10398/4"
        ),
    )
