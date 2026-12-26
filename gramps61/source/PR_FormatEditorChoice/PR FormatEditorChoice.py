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
Monkey patch: the Name format and Place format editors follow the choice
made in Preferences, in both directions.

In Gramps 6.0:
- the Place Format Editor always opens on the first format (Full), and
  on closing, Preferences is set back to the first format;
- the Display Name Editor opens with no particular format selected, and
  the choice in Preferences is not changed by what was edited.

With this addon:
- each editor opens with the format chosen in Preferences selected;
- on closing, Preferences chooses the format selected last in the editor.
"""

import logging

from gi.repository import Gtk

from gramps.gen.config import config

LOG = logging.getLogger(".FormatEditorChoice")


# ------------------------------------------------------------------------
# Place Format Editor
# ------------------------------------------------------------------------
def patch_place_format_editor():
    from gramps.gui.editors.editplaceformat import EditPlaceFormat

    if getattr(EditPlaceFormat, "_fc_patched", False):
        return
    orig_init = EditPlaceFormat.__init__
    orig_close = EditPlaceFormat._EditPlaceFormat__close

    def __init__(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        try:
            row = config.get("preferences.place-format")
            if 0 < row < len(self.formats):
                self.model.select_row(row)
        except Exception:
            LOG.warning("could not select the chosen place format", exc_info=True)

    def close(self, *obj):
        row = self.model.get_selected_row()
        preferences = getattr(self.callback, "__self__", None)
        orig_close(self, *obj)  # Gramps sets Preferences to the first format
        try:
            if row < 0:
                return
            combo = getattr(preferences, "pformat", None)
            if combo is not None:
                combo.set_active(row)  # also sets the config and refreshes views
            else:
                config.set("preferences.place-format", row)
        except Exception:
            LOG.warning("could not choose the edited place format", exc_info=True)

    EditPlaceFormat.__init__ = __init__
    EditPlaceFormat._EditPlaceFormat__close = close
    EditPlaceFormat._fc_patched = True


# ------------------------------------------------------------------------
# Display Name Editor (name formats)
# ------------------------------------------------------------------------
def find_tree(widget):
    if isinstance(widget, Gtk.TreeView):
        return widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            found = find_tree(child)
            if found is not None:
                return found
    return None


def patch_name_format_editor():
    from gramps.gui.configure import DisplayNameEditor

    if getattr(DisplayNameEditor, "_fc_patched", False):
        return
    orig_init = DisplayNameEditor.__init__
    orig_close = DisplayNameEditor.close

    def __init__(self, uistate, dbstate, track, dialog):
        orig_init(self, uistate, dbstate, track, dialog)
        try:
            tree = find_tree(self.window)
            active = dialog.fmt_obox.get_active_iter()
            if tree is not None and active is not None:
                path = dialog.fmt_model.get_path(active)
                tree.get_selection().select_path(path)
                tree.scroll_to_cell(path, None, False, 0, 0)
        except Exception:
            LOG.warning("could not select the chosen name format", exc_info=True)

    def close(self, *obj):
        dialog = self.dialog
        path = None
        try:
            if getattr(dialog, "iter", None) is not None:
                path = dialog.fmt_model.get_path(dialog.iter)
        except Exception:
            path = None
        orig_close(self, *obj)
        try:
            if path is not None:
                dialog.fmt_obox.set_active_iter(dialog.fmt_model.get_iter(path))
        except Exception:
            LOG.warning("could not choose the edited name format", exc_info=True)

    DisplayNameEditor.__init__ = __init__
    DisplayNameEditor.close = close
    DisplayNameEditor._fc_patched = True


def load_on_reg(dbstate, uistate, plugin):
    if uistate is None:
        return
    for patch in (patch_place_format_editor, patch_name_format_editor):
        try:
            patch()
        except Exception:
            LOG.warning("%s failed", patch.__name__, exc_info=True)
