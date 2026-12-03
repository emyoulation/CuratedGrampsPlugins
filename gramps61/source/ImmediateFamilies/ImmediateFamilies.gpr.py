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

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta). This deliberately stops
# the addon from loading after the next release, so it gets retested and
# re-evaluated. Do not widen it without testing.
if (5, 2, 0) <= VERSION_TUPLE <= (6, 2, 0):
    register(
        GRAMPLET,
        id="ImmediateFamilies",
        name=_("Immediate Families"),
        description=_(
            "A sortable list of the families within 3 degrees of the active person"
        ),
        version="0.1.0",  # build 20261203.0044
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="ImmediateFamilies.py",
        gramplet="ImmediateFamiliesPerson",
        gramplet_title=_("Immediate Families"),
        navtypes=["Person"],
        height=300,
        expand=True,
        detached_width=700,
        detached_height=400,
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/ImmediateFamilies",
    )

    register(
        GRAMPLET,
        id="ImmediateFamiliesFamily",
        name=_("Immediate Families (family)"),
        description=_(
            "A sortable list of the families within 3 degrees of the active "
            "family, and of the families of the active person"
        ),
        version="0.1.0",  # build 20261203.0044
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="ImmediateFamilies.py",
        gramplet="ImmediateFamiliesFamily",
        gramplet_title=_("Immediate Families"),
        navtypes=["Family"],
        height=400,
        expand=True,
        detached_width=700,
        detached_height=600,
        authors=["Claude AI"],
        maintainers=["Brian McCullough"],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/ImmediateFamilies",
    )
