#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2026  Brian McCullough
# Copyright (C) 2026  Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#

from gramps.version import major_version, VERSION_TUPLE

# Upper limit = the version in Gramps master (beta). This deliberately stops
# the addon from loading after the next release, so it gets retested.
if (5, 2, 0) <= VERSION_TUPLE <= (6, 1, 0):
    register(
        GENERAL,
        # Identity
        id="TagMenuColors",
        name=_("Tag Menu Colors"),
        description=_(
            "Shows each tag in its own tag color in the Edit > Tag menu "
            "and the toolbar Tag button menu."
        ),
        version="0.1.0",  # build 20261209.1821
        # Compatibility and status
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        # Loading
        fname="TagMenuColors.py",
        load_on_reg=True,
        # People
        authors=["Brian McCullough"],
        maintainers=["Brian McCullough"],
        # Help
        help_url=(
            "https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/"
            "gramps61/source/TagMenuColors"
        ),
    )
