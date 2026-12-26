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
The report window of PR Gedcom: the lines are logged, can be saved to a
text file, and are shown in a window that works on top of the modal Export
Assistant, with selectable text and a Copy button.
"""

import logging
import time

from gramps.gen.const import GRAMPS_LOCALE as glocale

_ = glocale.translation.gettext
LOG = logging.getLogger(".PRGedcom")

RESPONSE_COPY = 1


def save_report(path, title, lines, source=None):
    """Write the report to a text file; return the path, or None on error."""
    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(title + "\n")
            if source:
                handle.write(source + "\n")
            handle.write(time.strftime("%Y-%m-%d %H:%M") + "\n\n")
            handle.write("\n".join(lines) + "\n")
    except OSError as err:
        LOG.warning("Could not save the report %s: %s", path, err)
        return None
    return path


def show_report(user, title, lines, saved=None, note=None):
    """
    Log every line, then show them. saved is the path of a report file
    already written, named in the window; note is a line above the list.
    """
    LOG.info("%s", title)
    for line in lines:
        LOG.info("  %s", line)
    if saved:
        LOG.info("Report saved to %s", saved)
    try:
        from gramps.gui.user import User as GuiUser
    except ImportError:
        GuiUser = None
    if GuiUser is None or not isinstance(user, GuiUser):
        text = "\n".join(([note] if note else []) + lines)
        if saved:
            text += "\n" + _("Saved to: %s") % saved
        user.info(title, text)
        return
    ReportWindow(getattr(user, "parent", None), title, lines, saved, note)


class ReportWindow:
    """A modal window with the lines in a selectable, copyable text view."""

    def __init__(self, parent, title, lines, saved=None, note=None):
        from gi.repository import Gdk, Gtk

        dialog = Gtk.Dialog(title="%s - Gramps" % title, modal=True)
        if parent:
            dialog.set_transient_for(parent)
        dialog.set_default_size(760, 420)
        dialog.add_button(_("_Copy"), RESPONSE_COPY)
        dialog.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
        dialog.set_default_response(Gtk.ResponseType.CLOSE)

        box = dialog.get_content_area()
        box.set_spacing(8)
        box.set_border_width(12)
        heading = Gtk.Label(xalign=0)
        heading.set_markup(
            '<span weight="bold" size="larger">%s</span>'
            % glocale_escape(title)
        )
        heading.set_line_wrap(True)
        box.pack_start(heading, False, False, 0)
        for text in (note, _("Saved to: %s") % saved if saved else None):
            if text:
                label = Gtk.Label(label=text, xalign=0)
                label.set_selectable(True)
                label.set_line_wrap(True)
                box.pack_start(label, False, False, 0)

        view = Gtk.TextView(editable=False, cursor_visible=True, monospace=True)
        view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text("\n".join(lines))
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        scroll.add(view)
        box.pack_start(scroll, True, True, 0)

        # Modal and transient for the Export Assistant, which is modal too:
        # GTK hands the input to the newest modal window, and on closing
        # the window manager gives the focus back to the Assistant. The
        # Assistant's own modal setting is left alone, so it stays the
        # window that is next in line.
        dialog.show_all()
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        while dialog.run() == RESPONSE_COPY:
            clipboard.set_text("\n".join(lines), -1)
            clipboard.store()
        dialog.destroy()
        if parent:
            from gi.repository import GLib

            # After the dialog is gone, not before, or the window manager
            # picks the main Gramps window itself.
            GLib.idle_add(_present, parent)


def _present(window):
    """Give a window the focus, once; for GLib.idle_add."""
    from gi.repository import Gtk

    window.present_with_time(Gtk.get_current_event_time())
    return False


def glocale_escape(text):
    """Escape text for Pango markup."""
    from gi.repository import GLib

    return GLib.markup_escape_text(text)
