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

"""PR Gedcom: the saved choices of the importer and the exporter."""

import logging
import os
import shutil

from gramps.gen.config import config

LOG = logging.getLogger(".PRGedcom")

# Saved choices, in PR Gedcom.ini next to this file. The file starts with a
# commented meta block:
#   ;; [meta]
#   ;; plugin_id='PR Gedcom'
#   ;; schema_version='1'
# A file without it, or of another plugin or schema version, is not loaded:
# the defaults are used, the old file is kept as PR Gedcom.ini.bak, and a
# fresh file is written at the next save.
PLUGIN_ID = "PR Gedcom"
META_START = "[meta]"
#: Raise when a settings change makes older files unreadable
CONFIG_SCHEMA_VERSION = 1
CONFIG = config.register_manager("PR Gedcom", __file__, use_plugins_path=False)
CONFIG.register("export.version", "5.5.1")
CONFIG.register("export.place-form", True)
# GEDZIP media: as-packed, matching or data-only (PRGedcomMedia modes)
CONFIG.register("import.gedzip-media", "as-packed")
# A different file with the same name, on the command line: keep, overwrite
# or rename
CONFIG.register("import.conflict-action", "keep")


def read_meta_block(path):
    """Return the values of the ";; [meta]" block at the top of the file; {} if none."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return {}
    meta = {}
    inside = False
    for line in lines:
        if not line.startswith(";;"):
            if inside:
                break
            continue
        text = line[2:].strip()
        if text == META_START:
            inside = True
        elif inside and "=" in text:
            key, value = text.split("=", 1)
            meta[key.strip()] = value.strip().strip("'\"")
    return meta if inside else {}


def meta_lines():
    """The meta block, as comment lines for CONFIG.save()."""
    return [
        META_START,
        f"plugin_id={PLUGIN_ID!r}",
        f"schema_version='{CONFIG_SCHEMA_VERSION}'",
    ]


def load_config():
    """Load PR Gedcom.ini if it is ours and of this schema; else keep the defaults."""
    if not os.path.exists(CONFIG.filename):
        return
    meta = read_meta_block(CONFIG.filename)
    if (
        meta.get("plugin_id") == PLUGIN_ID
        and meta.get("schema_version") == str(CONFIG_SCHEMA_VERSION)
    ):
        CONFIG.load()
        return
    backup = CONFIG.filename + ".bak"
    try:
        shutil.copyfile(CONFIG.filename, backup)
    except OSError:
        backup = "(no copy could be made)"
    LOG.warning(
        "%s is not a settings file of %s, schema %d (meta block: %s). "
        "Using the default settings; the old file is kept as %s.",
        CONFIG.filename,
        PLUGIN_ID,
        CONFIG_SCHEMA_VERSION,
        meta or "none",
        backup,
    )


def save_config():
    CONFIG.save(comments=meta_lines())


load_config()
