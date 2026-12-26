# encoding:utf-8
#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2009 Benny Malengier
# Copyright (C) 2011 Nick Hall
# Copyright (C) 2011 Tim G L Lyons
# Copyright (C) 2023-2024 Brian McCullough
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

# ------------------------------------------------------------------------
#
# Gramps modules
#
# ------------------------------------------------------------------------

# from gramps.gen.plug._pluginreg import register, STABLE, BETA, EXPERIMENTAL, UNSTABLE, DEVELOPER, GRAMPLET
# from gramps.gen.const import GRAMPS_LOCALE as glocale
# _ = glocale.translation.sgettext

from gramps.version import major_version, VERSION_TUPLE

# ------------------------------------------------------------------------
#
# Retired: superseded by the WhatsNext addon
#
# Beta What's Next has been replaced by the WhatsNext addon (folder
# WhatsNext, same "What's Next" id). This registration is switched off, so
# Gramps does not load this copy and the addon listing (.json) built from
# this file leaves it out: both only see plugins that call register().
# Two active copies with the same id would replace each other at random,
# depending on the order the plugin folders are scanned.
#
# The registration below is kept as a record. Set RETIRED to False only to
# test this old copy, with the WhatsNext folder removed.
#
# ------------------------------------------------------------------------
RETIRED = True

if not RETIRED and (5, 2, 0) <= VERSION_TUPLE <= (6, 2, 0):
    register(
        GRAMPLET,
        id="What's Next",
        name=_("What's Next"),
        description=_("Gramplet suggesting items to research"),
        version="1.1.0",  # build 20261127.1401
        gramps_target_version=major_version,
        status=STABLE,
        audience=EVERYONE,
        authors=["Reinhard Mueller"],
        authors_email=[""],
        maintainers=["Jakim Friant", "Brian McCullough"],
        maintainers_email=["jmodule@friant.org", "emyoulation@yahoo.com"],
        fname="Betawhatsnext.py",
        height=300,
        expand=True,
        gramplet="WhatNextGramplet",
        gramplet_title=_("What's Next?"),
        help_url="https://github.com/emyoulation/_BetaDashboards",
        # help_url="Gramps_5.2_Wiki_Manual_-_Gramplets#What.27s_Next",
    )
