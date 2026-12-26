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
        id="PR FormatEditorChoice",
        name=_("PR Format Editor Choice"),
        description=_(
            "A monkey patch for the Name format and Place format editors in "
            "Preferences: each editor opens with the format chosen in "
            "Preferences selected, and when it closes, Preferences chooses "
            "the format that was selected last in the editor (instead of "
            "going back to the first format)."
        ),
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR FormatEditorChoice.py",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_FormatEditorChoice",
        load_on_reg=True,
    )
