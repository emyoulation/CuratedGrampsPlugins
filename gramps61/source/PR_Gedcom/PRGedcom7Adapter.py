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
"""
Every use PR Gedcom makes of the internal (not public) parts of
gramps-gedcom7, in one place.

PR Gedcom calls the public functions of the library where it can. For the
rest it reaches into internal functions, which a new release may rename or
change. Each such use is a "feature" here. Before a feature is used, the
parts it needs are checked; if one is gone, that feature alone is turned
off, a warning names it in the log, and import and export carry on with
what the library does on its own.

After updating gramps-gedcom7:

1. start Gramps with --debug=.PRGedcom and read the "gramps-gedcom7" lines;
2. run the round-trip test: python3 -sP PR_Gedcom/test/PRGedcom_test.py;
3. if all passes, add the version to TESTED_VERSIONS.
"""

import importlib
import logging

LOG = logging.getLogger(".PRGedcom")

# The gramps-gedcom7 versions the round-trip test has passed with.
TESTED_VERSIONS = ("0.6.1",)

# feature: (what it does, [(module, attribute), ...])
FEATURES = {
    "place_types": (
        "keep FORM place types the library does not know",
        [("gramps_gedcom7.event", "_map_place_type")],
    ),
    "import_hooks": (
        "keep unread data, unique IDs, FamilySearch IDs, birth and death",
        [
            ("gramps_gedcom7.process", "_build_objects"),
            ("gramps_gedcom7.process", "summarize_unread"),
            ("gramps_gedcom7.process", "add_objects_to_database"),
        ],
    ),
    "export_build": (
        "write unread data back, the Gramps header and PLAC.FORM on export",
        [
            ("gramps_gedcom7.export.exporter", "_build"),
            ("gramps_gedcom7.export.exporter", "_validate"),
            ("gramps_gedcom7.export.util", "add"),
            ("gramps_gedcom7.export.util", "allows"),
            ("gramps_gedcom7.export.exporter", "ExportContext"),
        ],
    ),
    "attribute_structure": (
        "write _UID as UID and _FSFTID as EXID, and unread data not as FACT",
        [("gramps_gedcom7.export.util", "_attribute_structure")],
    ),
    "default_enums": (
        "leave out SEX U and QUAY 2 that the file never had",
        [
            ("gramps_gedcom7.export.individual", "SEX_ENUMS"),
            ("gramps_gedcom7.export.citation", "CONFIDENCE_ENUMS"),
        ],
    ),
}

_STATE = {"checked": False, "off": set()}


def library_version():
    """The installed gramps-gedcom7 version, or None if it does not load."""
    try:
        import gramps_gedcom7
    except ImportError:
        return None
    return getattr(gramps_gedcom7, "__version__", "unknown")


def _lookup(module, attribute):
    """The attribute of a module, or None if either is missing."""
    try:
        return getattr(importlib.import_module(module), attribute, None)
    except ImportError:
        return None


def missing_parts(feature):
    """The parts of a feature that the installed library lacks."""
    return [
        "%s.%s" % (module, attribute)
        for module, attribute in FEATURES[feature][1]
        if _lookup(module, attribute) is None
    ]


def check():
    """
    Check the library once: log a warning for an untested version and for
    each feature turned off. Return {feature: [missing parts]}.
    """
    report = {}
    for feature in FEATURES:
        parts = missing_parts(feature)
        if parts:
            report[feature] = parts
    if _STATE["checked"]:
        return report
    _STATE["checked"] = True
    version = library_version()
    if version is None:
        return report
    if version not in TESTED_VERSIONS:
        LOG.warning(
            "gramps-gedcom7 %s has not been tested with PR Gedcom (tested: %s); "
            "run the round-trip test in PR_Gedcom/test",
            version,
            ", ".join(TESTED_VERSIONS),
        )
    for feature, parts in report.items():
        LOG.warning(
            "gramps-gedcom7 %s: turned off '%s' (%s): missing %s",
            version,
            feature,
            FEATURES[feature][0],
            ", ".join(parts),
        )
    _STATE["off"] = set(report)
    return report


def available(feature):
    """True if the installed library has every part a feature needs."""
    check()
    return feature not in _STATE["off"] and not missing_parts(feature)


def _patch(module_name, attribute, make_replacement, marker):
    """
    Replace module.attribute with make_replacement(original), once.
    Return False if the module or attribute is missing.
    """
    try:
        module = importlib.import_module(module_name)
    except ImportError:
        return False
    if getattr(module, marker, False):
        return True
    original = getattr(module, attribute, None)
    if original is None:
        return False
    setattr(module, attribute, make_replacement(original))
    setattr(module, marker, True)
    return True


# ------------------------------------------------------------------------
# Import
# ------------------------------------------------------------------------


def patch_place_types(map_place_type):
    """Use map_place_type(form_word) for the place types of PLAC.FORM."""
    if not available("place_types"):
        return False
    return _patch(
        "gramps_gedcom7.event",
        "_map_place_type",
        lambda original: map_place_type,
        "_pr_gedcom_types",
    )


def patch_import(make_build, make_summarize, make_add):
    """
    Wrap the three import steps of gramps_gedcom7.process. Each make_*
    function receives the original and returns its replacement:

    - _build_objects(gedcom_structures, db, xref_handle_map, ...)
    - summarize_unread(structures)
    - add_objects_to_database(objects, db, ...)
    """
    if not available("import_hooks"):
        return False
    module = importlib.import_module("gramps_gedcom7.process")
    if getattr(module, "_pr_gedcom_unread", False):
        return True
    module._build_objects = make_build(module._build_objects)
    module.summarize_unread = make_summarize(module.summarize_unread)
    module.add_objects_to_database = make_add(module.add_objects_to_database)
    module._pr_gedcom_unread = True
    return True


# ------------------------------------------------------------------------
# Export
# ------------------------------------------------------------------------


def build_export(db, settings, progress):
    """
    (records, context) for the tree, before it is validated and written;
    None if the library no longer offers this step, in which case the
    caller writes the file with the public export_gedcom.
    """
    if not available("export_build"):
        return None
    build = _lookup("gramps_gedcom7.export.exporter", "_build")
    return build(db, settings, progress)


def validate_export(records, context):
    """Validate the records, raising ExportValidationError as the library does."""
    _lookup("gramps_gedcom7.export.exporter", "_validate")(records, context)


def add_structure():
    """The library's add(parent, tag, payload, ...) for new substructures."""
    return _lookup("gramps_gedcom7.export.util", "add")


def allows(parent, tag):
    """True if GEDCOM 7 allows a tag under the parent structure."""
    return _lookup("gramps_gedcom7.export.util", "allows")(parent, tag)


def own_origin(context, structure):
    """
    The Gramps object a structure was written for, or None: only the
    structure itself, not the nearest one above it as context.origin gives.
    """
    origins = getattr(context, "origins", None)
    if origins is None:
        return None
    return origins.get(id(structure))


def patch_attribute_structure(make_replacement):
    """Wrap export.util._attribute_structure(attribute)."""
    if not available("attribute_structure"):
        return False
    return _patch(
        "gramps_gedcom7.export.util",
        "_attribute_structure",
        make_replacement,
        "_pr_gedcom_unread",
    )


def drop_default_enums(sex_unknown, confidence_normal):
    """Leave SEX and QUAY out for Gramps' default sex and confidence."""
    if not available("default_enums"):
        return False
    _lookup("gramps_gedcom7.export.individual", "SEX_ENUMS").pop(sex_unknown, None)
    _lookup("gramps_gedcom7.export.citation", "CONFIDENCE_ENUMS").pop(
        confidence_normal, None
    )
    return True
