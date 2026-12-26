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
        id="PR NavigatorTweaks",
        name=_("PR Navigator Tweaks"),
        description=_(
            "A monkey patch for the Navigator sidebar: the sidebar type "
            "selector no longer widens the Navigator: it becomes a right-click "
            "menu, which also offers Hide Navigator. Dragging across the "
            "category buttons only changes the category after a short pause "
            "over a button. Navigator buttons that show a text label drop the "
            "tooltip that only repeats it. The chosen sidebar type is "
            "remembered between sessions. With the Navigator hidden, the View "
            "menu lists all categories and views. A view switch made while "
            "a view is still loading is no longer dropped."
        ),
        version="0.1.2",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR NavigatorTweaks.py",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        load_on_reg=True,
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_NavigatorTweaks",
    )
