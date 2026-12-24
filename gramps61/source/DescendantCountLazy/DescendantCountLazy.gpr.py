#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2009       Douglas S. Blank <doug.blank@gmail.com>
# Copyright (C) 2017       Paul Culley <paulr2787@gmail.com>
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#

from gramps.version import major_version, VERSION_TUPLE

if (5, 2, 0) <= VERSION_TUPLE < (6, 3, 0):
    register(
        GRAMPLET,
        id="DescendantCountLazy",
        name=_("Descendant Count (Lazy)"),
        description=_(
            "A fork of the Descendant Count gramplet for large trees: it "
            "counts only the people on screen in the main view, the active "
            "person's family, the families of that family, or everyone, "
            "remembers the counts, and after "
            "an edit recounts only the ancestors it affects, when they are "
            "shown."
        ),
        version="0.0.1",  # build 20261224.1915
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="DescendantCountLazy.py",
        authors=["Douglas S. Blank", "Paul Culley", "Claude AI"],
        authors_email=["doug.blank@gmail.com", "paulr2787@gmail.com", ""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        height=300,
        expand=True,
        gramplet="DescendantCountLazyGramplet",
        gramplet_title=_("Descendant Count (Lazy)"),
        navtypes=["Person", "Family"],
        detached_width=600,
        detached_height=400,
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/DescendantCountLazy",
    )
