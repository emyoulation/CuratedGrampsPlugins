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

# Forked from the Gramps 6.0 GEDCOM importer and exporter
if (6, 0, 0) <= VERSION_TUPLE < (6, 3, 0):
    _DESCRIPTION = _(
        "GEDCOM 5.5.1 and GEDCOM 7. Import reads the version the file "
        "states; export lets you choose it. Place types travel as PLAC "
        "FORM: once in the file header, and for each place that differs."
    )
    register(
        IMPORT,
        id="PR GedcomImport",
        name=_("GEDCOM 5.5.1 or 7"),
        description=_DESCRIPTION,
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR GedcomImport.py",
        import_function="importData",
        extension="ged",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_Gedcom",
    )
    register(
        IMPORT,
        id="PR GedzipImport",
        name=_("GEDZIP (GEDCOM 7 with media)"),
        description=_("A GEDCOM 7 file and its media files in one ZIP archive."),
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR GedcomImport.py",
        import_function="importGedzip",
        extension="gdz",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_Gedcom",
    )
    register(
        EXPORT,
        id="PR GedcomExport",
        name=_("GEDCOM 5.5.1 or 7"),
        name_accell=_("GE_DCOM 5.5.1 or 7"),
        description=_DESCRIPTION,
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR GedcomExport.py",
        export_function="export_data",
        export_options="GedcomOptionBox",
        export_options_title=_("GEDCOM export options"),
        extension="ged",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_Gedcom",
    )
    register(
        GENERAL,
        id="PR GedcomReplace",
        name=_("PR Gedcom: hide the built-in GEDCOM"),
        description=_(
            "Hides the built-in GEDCOM importer and exporter while the PR "
            "Gedcom importer and exporter are registered, so that .ged files "
            "open with PR Gedcom and the export list has one GEDCOM entry."
        ),
        version="0.1.1",  # build 20261226.2229
        gramps_target_version=major_version,
        status=EXPERIMENTAL,
        fname="PR GedcomReplace.py",
        authors=["Claude AI"],
        authors_email=[""],
        maintainers=["Brian McCullough"],
        maintainers_email=[""],
        help_url="https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/PR_Gedcom",
        load_on_reg=True,
    )
