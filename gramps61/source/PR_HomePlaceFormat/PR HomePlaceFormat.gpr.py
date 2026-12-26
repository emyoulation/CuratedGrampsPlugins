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

if (5, 2, 0) <= VERSION_TUPLE < (6, 3, 0):
    register(
        GENERAL,
        id="PR HomePlaceFormat",
        name=_("PR Home Place Format"),
        description=_(
            "A monkey patch that adds 'Relative to home place' place "
            "formats. Each such format has its own home place, chosen in "
            "the place format editor, and stops each place name at the "
            "first place it shares with that home place: with Hickory "
            "township in the home place, 'Laurel School District, Hickory "
            "township, Lawrence county, Pennsylvania, USA' shows as 'Laurel "
            "School District, Hickory township'. Optionally the shared "
            "places show as ⌂, with a tooltip saying what ⌂ stands for. The "
            "formats, their home places and the chosen place format are "
            "kept with the family tree."
        ),
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR HomePlaceFormat.py",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_HomePlaceFormat",
        load_on_reg=True,
    )
