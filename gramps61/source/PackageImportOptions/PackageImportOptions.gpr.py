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
# You should have received a copy of the GNU General Public License along
# with this program; if not, see <https://www.gnu.org/licenses/>.
#

"""
Registration for Package Import Options: a monkey patch that adds media
choices to the core Gramps XML Package (.gpkg) importer, and options to the
core Gramps XML (.gramps) and Package exporters.
"""

from gramps.version import major_version, VERSION_TUPLE

if (5, 2, 0) <= VERSION_TUPLE < (6, 2, 0):
    register(
        GENERAL,
        id="PackageImportOptions",
        name=_("Package Import Options"),
        description=_(
            "Adds media choices when importing a Gramps XML Package (.gpkg): "
            "Tree Data only, media as packed, or media with tidied folders. "
            "Adds options when exporting Gramps XML: only Places, Repositories "
            "or Sources, a description, and an Inventory file in packages."
        ),
        version="0.2.2",  # build 20261227.1657
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PackageImportOptions.py",
        load_on_reg=True,
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PackageImportOptions",
    )
