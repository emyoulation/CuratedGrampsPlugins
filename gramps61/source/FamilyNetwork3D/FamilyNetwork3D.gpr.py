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
Registration for the Family Network 3D gramplet.
"""

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta), as in Family Network.
if (5, 2) <= VERSION_TUPLE < (6, 2):
    register(
        GRAMPLET,
        id="FamilyNetwork3D",
        name=_("Family Network 3D"),
        description=_(
            "The Family Network graph with time as the third dimension: each "
            "person is a line from birth to death. Turn it to look from "
            "above, from the side or tilted. Needs the Family Network addon."
        ),
        version="0.0.1",  # build 20261227.2040
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="FamilyNetwork3D.py",
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        gramplet="FamilyNetwork3D",
        gramplet_title=_("Family Network 3D"),
        height=600,
        detached_width=900,
        detached_height=750,
        expand=True,
        navtypes=["Family"],
        depends_on=["FamilyNetwork"],
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/"
            "gramps61/source/FamilyNetwork3D"
        ),
    )
