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
PR Gedcom: a monkey patch that hides the built-in GEDCOM importer and
exporter while the PR Gedcom ones are registered.

Gramps picks the first importer whose extension matches, and the built-in
one comes first, so without this a .ged file would never reach PR Gedcom.
Hiding it in the registry lists covers the Import dialog, the Export
Assistant, the Family Trees manager and the command line. Disable this
plugin in the Plugin Manager to get the built-in entries back.
"""

import logging

from gramps.gen.config import config
from gramps.gen.plug import BasePluginManager

LOG = logging.getLogger(".PRGedcom")

# built-in id -> the PR Gedcom id that replaces it
REPLACED = {"im_ged": "PR GedcomImport", "ex_ged": "PR GedcomExport"}


def without_builtin(plugins):
    # A PR Gedcom entry hidden in the Plugin Manager does not replace anything
    hidden = set(config.get("plugin.hiddenplugins"))
    ids = {pdata.id for pdata in plugins} - hidden
    return [
        pdata
        for pdata in plugins
        if not (pdata.id in REPLACED and REPLACED[pdata.id] in ids)
    ]


def patch():
    if getattr(BasePluginManager, "_pr_gedcom_patched", False):
        return
    orig_importers = BasePluginManager.get_reg_importers
    orig_exporters = BasePluginManager.get_reg_exporters

    def get_reg_importers(self):
        return without_builtin(orig_importers(self))

    def get_reg_exporters(self):
        return without_builtin(orig_exporters(self))

    BasePluginManager.get_reg_importers = get_reg_importers
    BasePluginManager.get_reg_exporters = get_reg_exporters
    BasePluginManager._pr_gedcom_patched = True

    # Lists built before this patch are built again on next use
    manager = BasePluginManager.get_instance()
    manager._BasePluginManager__import_plugins = []
    manager._BasePluginManager__export_plugins = []
    LOG.debug("built-in GEDCOM importer and exporter hidden")


def load_on_reg(dbstate, uistate, plugin):
    patch()
