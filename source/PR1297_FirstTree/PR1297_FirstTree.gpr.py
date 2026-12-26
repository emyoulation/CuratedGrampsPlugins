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
Registration for the First Time monkey-patch addon
(field-test port of Gramps PR 1297 by Serge Noiraud).
https://github.com/gramps-project/gramps/pull/1297
"""

from gramps.version import major_version, VERSION_TUPLE

if (5, 2) <= VERSION_TUPLE < (6, 2):
    register(
        GENERAL,
        id="PR1297_FirstTree",
        name=_("PR1297 First Tree"),
        description=_(
            "Adds a First Time button to the Family Trees manager. It starts "
            "a first Family Tree from a GEDCOM or Gramps file, or from a small "
            "example family around you, so the chart views have a person to "
            "start from. Field-test port of Gramps PR 1297."
        ),
        version="0.1.0",  # build 20261214.2206
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR1297_FirstTree.py",
        load_on_reg=True,
        authors=["Claude AI", "Serge Noiraud (PR 1297)"],
        maintainers=["Brian McCullough"],
        help_url="https://github.com/gramps-project/gramps/pull/1297",
    )
