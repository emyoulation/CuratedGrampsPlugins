#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2026  Brian McCullough
# Copyright (C) 2026  Claude AI (wish coding by Brian McCullough)
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License along
# with this program; if not, see <https://www.gnu.org/licenses/>.
#
"""
Show tag colors where tags are chosen: the Tag menus and tag lists.

Colored text is the main cue. Where text cannot show the color (the
hovered menu item, the selected list row, or a color too hard to read on
the theme) a color mark stands in: a bar on a menu item, a square in a
list.

GTK 3 menus built from a GMenu model take plain-text labels only, so menu
items are styled with CSS classes added to the real Gtk.MenuItem widgets.
"""

# -------------------------------------------------------------------------
#
# Python modules
#
# -------------------------------------------------------------------------
import logging
import re

# -------------------------------------------------------------------------
#
# GTK/Gnome modules
#
# -------------------------------------------------------------------------
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

LOG = logging.getLogger(".tagcolors")

CLASS_PREFIX = "tag-color-"
BAR_WIDTH = 6  # pixels
SWATCH_SIZE = 14  # pixels
MIN_CONTRAST = 3.0  # WCAG contrast ratio needed before text is colored


# -------------------------------------------------------------------------
#
# Color helpers
#
# -------------------------------------------------------------------------
def parse_tag_color(text):
    """
    Return a Gdk.RGBA for a tag color, or None for no color.

    Black, the default for every new tag, counts as "no color chosen".
    """
    rgba = Gdk.RGBA()
    if not text or not rgba.parse(text):
        return None
    if rgba.red == 0 and rgba.green == 0 and rgba.blue == 0:
        return None
    return rgba


def _luminance(rgba):
    def chan(value):
        if value <= 0.03928:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    return (
        0.2126 * chan(rgba.red) + 0.7152 * chan(rgba.green) + 0.0722 * chan(rgba.blue)
    )


def text_is_readable(rgba, widget):
    """
    True when rgba text is readable on the theme background of widget.

    The background is estimated from the theme text color: dark text means
    a light background and light text a dark one.
    """
    try:
        theme_fg = widget.get_style_context().get_color(Gtk.StateFlags.NORMAL)
        bg_lum = 1.0 if _luminance(theme_fg) < 0.5 else 0.03
    except Exception:  # no widget yet; assume a light theme
        bg_lum = 1.0
    lum = _luminance(rgba)
    return (max(lum, bg_lum) + 0.05) / (min(lum, bg_lum) + 0.05) >= MIN_CONTRAST


def _swatch(rgba):
    pixbuf = GdkPixbuf.Pixbuf.new(
        GdkPixbuf.Colorspace.RGB, False, 8, SWATCH_SIZE, SWATCH_SIZE
    )
    pixbuf.fill(
        (int(rgba.red * 255) << 24)
        | (int(rgba.green * 255) << 16)
        | (int(rgba.blue * 255) << 8)
        | 0xFF
    )
    return pixbuf


def _blank_swatch():
    pixbuf = GdkPixbuf.Pixbuf.new(
        GdkPixbuf.Colorspace.RGB, True, 8, SWATCH_SIZE, SWATCH_SIZE
    )
    pixbuf.fill(0x00000000)
    return pixbuf


# -------------------------------------------------------------------------
#
# TagMenuStyler
#
# -------------------------------------------------------------------------
class TagMenuStyler:
    """
    Color the tag items of the Tag menus with CSS.

    set_tags() takes the labels of each colored tag; style_menu_shell()
    adds the matching CSS class to every item with one of those labels.
    """

    def __init__(self):
        self.provider = Gtk.CssProvider()
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, self.provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
        self.label_map = {}
        self.menubar = None
        self.restyle_pending = False

    def set_tags(self, entries, widget):
        """
        Rebuild the CSS rules.

        entries: list of (handle, color text, [menu item labels]).
        widget: any widget of the window, for the theme colors.
        """
        self.label_map = {}
        rules = []
        for handle, color_text, labels in entries:
            rgba = parse_tag_color(color_text)
            if rgba is None:
                continue
            css_class = CLASS_PREFIX + re.sub(r"[^A-Za-z0-9_-]", "_", handle)
            for label in labels:
                self.label_map[label] = css_class
            color = rgba.to_string()
            bar = "box-shadow: inset %dpx 0 0 %s;" % (BAR_WIDTH, color)
            if text_is_readable(rgba, widget):
                rules.append(
                    "menuitem.%s:not(:hover) label { color: %s; }" % (css_class, color)
                )
                rules.append("menuitem.%s:hover { %s }" % (css_class, bar))
            else:
                rules.append("menuitem.%s { %s }" % (css_class, bar))
        try:
            self.provider.load_from_data("\n".join(rules).encode("utf-8"))
        except GLib.Error as err:
            LOG.warning("Tag color CSS not loaded: %s", err)

    def style_menu_shell(self, shell):
        """Add the tag CSS classes to the items of a menu and its submenus."""
        for item in shell.get_children():
            if not isinstance(item, Gtk.MenuItem):
                continue
            ctx = item.get_style_context()
            for cls in ctx.list_classes():
                if cls.startswith(CLASS_PREFIX):
                    ctx.remove_class(cls)
            css_class = self.label_map.get(item.get_label() or "")
            if css_class:
                ctx.add_class(css_class)
            submenu = item.get_submenu()
            if submenu is not None:
                self.style_menu_shell(submenu)

    def watch_menubar(self, window):
        """
        Restyle the menubar of window whenever Gramps rebuilds its items.

        The menubar is an internal child of the Gtk.ApplicationWindow. On
        desktops that show it outside the window, there is none to style.
        """
        if self.menubar is None:
            children = []
            window.forall(children.append)
            for child in children:
                if isinstance(child, Gtk.MenuBar):
                    self.menubar = child
                    child.connect("insert", self._cb_menubar_insert)
                    break
        self._cb_menubar_insert()

    def _cb_menubar_insert(self, *args):
        if self.menubar is not None and not self.restyle_pending:
            self.restyle_pending = True
            GLib.idle_add(self._restyle_menubar)

    def _restyle_menubar(self):
        self.restyle_pending = False
        self.style_menu_shell(self.menubar)
        return False


# -------------------------------------------------------------------------
#
# Tag lists
#
# -------------------------------------------------------------------------
def color_tag_view(view, db, key_column=0, name_column=None):
    """
    Add tag colors to the tag name column of a Gtk.TreeView of tags.

    key_column holds the tag handle, or the tag name if name_column is
    None and handles are not stored. The name column is the first visible
    column with a text renderer. Other addons can call this for their own
    tag lists.
    """
    colors = {}
    for handle in db.get_tag_handles():
        tag = db.get_tag_from_handle(handle)
        rgba = parse_tag_color(tag.get_color()) if tag else None
        if rgba is None:
            continue
        entry = (_swatch(rgba), rgba if text_is_readable(rgba, view) else None)
        colors[handle] = entry
        colors[tag.get_name()] = entry
    blank = _blank_swatch()
    selection = view.get_selection()

    def lookup(model, itr):
        entry = colors.get(model.get_value(itr, key_column))
        if entry is None and name_column is not None:
            entry = colors.get(model.get_value(itr, name_column))
        return entry

    def pix_func(_col, cell, model, itr, _data):
        entry = lookup(model, itr)
        show = entry is not None and (
            entry[1] is None or selection.iter_is_selected(itr)
        )
        cell.set_property("pixbuf", entry[0] if show else blank)

    def text_func(_col, cell, model, itr, _data):
        entry = lookup(model, itr)
        if entry and entry[1] is not None and not selection.iter_is_selected(itr):
            cell.set_property("foreground-rgba", entry[1])
        else:
            cell.set_property("foreground-set", False)

    for column in view.get_columns():
        if not column.get_visible():
            continue
        text_cells = [
            c for c in column.get_cells() if isinstance(c, Gtk.CellRendererText)
        ]
        if not text_cells:
            continue
        pix_cell = Gtk.CellRendererPixbuf()
        column.pack_start(pix_cell, False)
        column.reorder(pix_cell, 0)
        column.set_cell_data_func(pix_cell, pix_func)
        column.set_cell_data_func(text_cells[0], text_func)
        break
