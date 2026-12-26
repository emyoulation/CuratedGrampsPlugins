#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2016-2018  Sam Manzi (Type Cleanup, the window layout)
# Copyright (C) 2019-2020  Matthias Kemmer (Add/Remove Tag Tool, the filters)
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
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
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#

"""
Reorganize Tags: the Organize Tags window of Gramps, with tools to tidy tags.

Gramps has no merge for tags, so a tree that took in several imports often
holds tags that mean the same thing ("ToDo", "todo", "To Do") or tags that
nothing uses. This window lists every tag with its color, priority and
number of references, and lets the user:

- add a tag, rename it in the list, and color it from a color picker or by
  dragging a color onto it;
- change the priority order;
- see the objects that carry the selected tags, and open their editors;
- merge tags into one, or remove tags, keeping the change dates of the
  objects;
- add or remove a tag on the objects of one kind that a filter finds (from
  the Add/Remove Tag Tool by Matthias Kemmer).

It takes the place of the built-in Organize Tags dialog (Edit > Tag >
Organize Tags) and also opens from Tools > Utilities > Reorganize Tags. New
tags get a color from the palette of Gramps pull request 2164, and typing
in the tag list finds a tag by name, as in Gramps pull request 2427.
"""

# -------------------------------------------------------------------------
#
# Python modules
#
# -------------------------------------------------------------------------
from __future__ import annotations

import colorsys
import logging
import struct
from typing import Any, Callable

# -------------------------------------------------------------------------
#
# GTK modules
#
# -------------------------------------------------------------------------
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, Pango

# -------------------------------------------------------------------------
#
# Gramps modules
#
# -------------------------------------------------------------------------
from gramps.gen import filters as gramps_filters
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.db import DbTxn
from gramps.gen.errors import WindowActiveError
from gramps.gen.filters import GenericFilterFactory, rules
from gramps.gen.lib import Tag
from gramps.gen.plug import PluginRegister
from gramps.gen.utils.db import navigation_label
from gramps.gui.dialog import OkDialog, QuestionDialog2
from gramps.gui.display import display_url
from gramps.gui.managedwindow import ManagedWindow
from gramps.gui.plug import tool
from gramps.gui.utils import ProgressMeter, edit_object

# -------------------------------------------------------------------------
#
# Internationalization
#
# -------------------------------------------------------------------------
try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext
_CORE = glocale.translation.gettext  # strings Gramps itself translates

LOG = logging.getLogger(".ReorganizeTags")
PLUGIN_ID = "ReorganizeTags"

# ======================================================================
# BEGIN HELP BUTTON BLOCK -- paste from here to the END marker.
# Uses the host's own `_`; needs Gtk, PluginRegister and display_url.
# ======================================================================
# Help button: the color Help button of MarkdownUtils (README.md in
# Markdown Dash, else help_url), or a plain text Help button that opens
# help_url when MarkdownUtils is missing, too old, or fails to load.
try:
    # pylint: disable-next=import-error
    from MarkdownUtils import add_help_button
except Exception:  # pylint: disable=broad-except

    def add_help_button(container, uistate, plugin, *, size=16):
        """
        Pack a plain text "Help" button that opens the help_url of the
        plugin. Stand-in for MarkdownUtils.add_help_button(); *size* is
        accepted for the same call signature and not used.
        """
        if isinstance(plugin, str):
            plugin = PluginRegister.get_instance().get_plugin(plugin)
        button = Gtk.Button(label=_("Help"))
        help_url = getattr(plugin, "help_url", None)
        if help_url:
            button.connect("clicked", lambda _btn: display_url(help_url))
        else:
            button.set_sensitive(False)
        container.pack_start(button, False, False, 0)
        button.show()
        return button


# END HELP BUTTON BLOCK

# -------------------------------------------------------------------------
#
# Constants
#
# -------------------------------------------------------------------------
# (class name, plural label, rule that finds every object of the class)
CATEGORIES = (
    ("Person", _("People"), rules.person.Everyone),
    ("Family", _("Families"), rules.family.AllFamilies),
    ("Event", _("Events"), rules.event.AllEvents),
    ("Place", _("Places"), rules.place.AllPlaces),
    ("Source", _("Sources"), rules.source.AllSources),
    ("Citation", _("Citations"), rules.citation.AllCitations),
    ("Repository", _("Repositories"), rules.repository.AllRepos),
    ("Media", _("Media"), rules.media.AllMedia),
    ("Note", _("Notes"), rules.note.AllNotes),
)
CLASS_NAMES = [name for name, _label, _rule in CATEGORIES]

# Columns of the tag list model
(
    COL_NAME,
    COL_HANDLE,
    COL_REFS,
    COL_COLOR,
    COL_WEIGHT,
    COL_SORT,
    COL_HUE,
    COL_PRIORITY,
) = range(8)

# A dragged color, as a Gtk.ColorButton sends it: r g b a, 16 bits each
COLOR_TARGET = "application/x-color"

BLACK = "#000000000000"  # the color of a tag in Gramps 6.0 by default

# Default tag colors, from Gramps pull request 2164 by Doug Blank
# (https://github.com/gramps-project/gramps/pull/2164): medium-saturation
# colors that work on light and dark GTK themes.
DEFAULT_TAG_COLORS = [
    "#3584e4",  # Blue - GTK Adwaita blue
    "#c64600",  # Orange/Red
    "#26a269",  # Green - GTK Adwaita green
    "#986803",  # Brown/Yellow
    "#813d9c",  # Purple
    "#1c71d8",  # Bright Blue
    "#e66100",  # Orange
    "#2ec27e",  # Teal/Green
    "#a51d2d",  # Red
    "#1a5fb4",  # Dark Blue
    "#c2185b",  # Pink/Magenta
    "#0d52bf",  # Deep Blue
    "#ff7800",  # Bright Orange
    "#33d17a",  # Light Green
    "#9141ac",  # Purple
]


# -------------------------------------------------------------------------
#
# Helper functions
#
# -------------------------------------------------------------------------
def default_tag_color(db: Any = None) -> str:
    """
    Return a color for a new tag.

    The color is the next one of the palette by the number of tags,
    skipping colors that other tags have already, where possible.

    :param db: the open tree, or None for the first palette color
    :returns: the color as "#rrggbb"
    """
    index = db.get_number_of_tags() if db else 0
    color = DEFAULT_TAG_COLORS[index % len(DEFAULT_TAG_COLORS)]
    if db:
        used = {
            db.get_tag_from_handle(handle).get_color()
            for handle in db.get_tag_handles()
        }
        for step in range(len(DEFAULT_TAG_COLORS)):
            candidate = DEFAULT_TAG_COLORS[(index + step) % len(DEFAULT_TAG_COLORS)]
            if candidate not in used:
                color = candidate
                break
    return color


def rgba_hex(rgba: Gdk.RGBA) -> str:
    """
    Return a color as Gramps stores tag colors.

    :param rgba: the color
    :returns: the color as "#rrggbb"
    """
    red, green, blue = (int(part * 255) for part in (rgba.red, rgba.green, rgba.blue))
    return f"#{red:02x}{green:02x}{blue:02x}"


def parse_color(color: str | None) -> Gdk.RGBA:
    """
    Return a tag color as a Gdk.RGBA; black when it cannot be read.

    :param color: "#rrggbb", "#rrrrggggbbbb" or a color name
    :returns: the color
    """
    rgba = Gdk.RGBA()
    if not rgba.parse(color or BLACK):
        rgba.parse(BLACK)
    return rgba


def swatch(color: str | None, width: int = 28, height: int = 14) -> GdkPixbuf.Pixbuf:
    """
    Return a small picture filled with a color, with a gray edge.

    A picture stays visible on a selected row, where a cell background is
    hidden by the selection.

    :param color: the tag color
    :param width: the width in pixels
    :param height: the height in pixels
    :returns: the picture
    """
    rgba = parse_color(color)
    pixbuf = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, width, height)
    pixbuf.fill(0x808080FF)  # the edge
    inner = pixbuf.new_subpixbuf(1, 1, width - 2, height - 2)
    inner.fill(
        (int(rgba.red * 255) << 24)
        | (int(rgba.green * 255) << 16)
        | (int(rgba.blue * 255) << 8)
        | 0xFF
    )
    return pixbuf


def color_order(color: str | None) -> float:
    """
    Return the sort key of the Color column.

    Grays come first, from black to white, then the colors around the color
    wheel: red, yellow, green, blue, purple.

    :param color: the tag color
    :returns: -2.0 (black) to -1.0 (white) for grays, else the hue, 0 to 1
    """
    rgba = Gdk.RGBA()
    if not rgba.parse(color or BLACK):
        return -2.0
    hue, saturation, value = colorsys.rgb_to_hsv(rgba.red, rgba.green, rgba.blue)
    if saturation < 0.15:
        return value - 2.0
    return hue


def custom_filters(namespace: str) -> list:
    """
    Return the custom filters of one kind of object.

    Gramps loads the custom filters after the addons are registered, so
    they are looked up when needed, not when this module is imported.

    :param namespace: a class name such as "Person"
    :returns: the custom filters
    """
    if gramps_filters.CustomFilters is None:
        gramps_filters.reload_custom_filters()
    return gramps_filters.CustomFilters.get_filters(namespace)


def similar_key(name: str) -> str:
    """
    Return the key that similar tag names share.

    Names that differ only in capitals, spaces, hyphens or underscores are
    similar: "ToDo", "todo", "To Do" and "to-do" all give "todo".

    :param name: a tag name
    :returns: the key
    """
    return "".join(
        char for char in name.casefold() if not char.isspace() and char not in "-_"
    )


def retag(
    db: Any, trans: DbTxn, old: str, new: str | None = None, progress: Any = None
) -> int:
    """
    Take a tag off every object that carries it, optionally putting another
    tag in its place.

    Each object keeps its change date: tidying the tags is not an edit of
    the object, and a sync should not see it as one. Gramps stamps the
    present time unless it is given a time, and 0 counts as none, so 0.5 is
    given for an object without a date, which int() turns into 0.

    :param db: the open tree
    :param trans: the transaction of the change
    :param old: the handle of the tag to take off
    :param new: the handle of the tag to put in its place, or None
    :param progress: a ProgressMeter to step once for each object, or None
    :returns: the number of objects changed
    """
    changed = 0
    for objclass, handle in list(db.find_backlink_handles(old)):
        obj = db.method("get_%s_from_handle", objclass)(handle)
        if obj is None:
            continue
        obj.remove_tag(old)
        if new and new not in obj.get_tag_list():
            obj.add_tag(new)
        db.method("commit_%s", objclass)(obj, trans, obj.change or 0.5)
        changed += 1
        if progress:
            progress.step()
    return changed


# -------------------------------------------------------------------------
#
# ReorganizeTagsWindow
#
# -------------------------------------------------------------------------
class ReorganizeTagsWindow(ManagedWindow):
    """
    The tag window: Organize Tags with cleanup tools.

    It opens from Edit > Tag > Organize Tags, in place of the built-in
    dialog, and from Tools > Utilities > Reorganize Tags. Only one is open at
    a time. It follows the open tree, and stays open, grayed out, while no
    tree is open.
    """

    def __init__(self, dbstate: Any, uistate: Any, track: list) -> None:
        """
        Build and show the window.

        :param dbstate: the database state of Gramps
        :param uistate: the display state of Gramps
        :param track: the ManagedWindow track of the opener
        """
        self.window_name = _("Reorganize Tags")
        ManagedWindow.__init__(self, uistate, track, self.__class__)
        self.dbstate = dbstate
        self.target_handles: list[str] = []
        self.filters: list = []
        self.color_dialog: Gtk.ColorChooserDialog | None = None
        self._db_keys: list[tuple[Any, int]] = []
        self._state_keys: list[int] = []
        self._refresh_pending = False

        window = Gtk.Window()
        window.set_default_size(900, 560)
        self.set_window(window, None, self.window_name)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vbox.set_border_width(6)
        window.add(vbox)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        vbox.pack_start(paned, True, True, 0)
        paned.pack1(self._build_tag_list(), True, False)
        paned.pack2(self._build_reference_list(), True, False)
        paned.set_position(420)
        vbox.pack_start(self._build_merge_row(), False, False, 0)
        vbox.pack_start(self._build_filter_row(), False, False, 0)

        # Bottom row: Smart Help at the left, without a button outline; Close
        buttons = Gtk.Box(spacing=6)
        help_button = add_help_button(buttons, self.uistate, PLUGIN_ID)
        help_button.set_relief(Gtk.ReliefStyle.NONE)
        close_btn = Gtk.Button(label=_("Close"))
        close_btn.connect("clicked", self.close)
        buttons.pack_end(close_btn, False, False, 0)
        vbox.pack_start(buttons, False, False, 0)
        # Everything but the bottom row, grayed out while no tree is open
        self.tree_widgets = vbox.get_children()[:-1]

        self.cb_category_changed(self.category)
        self.load_tags()
        self.show()

        # Refresh when another tree is opened, or when tags change elsewhere
        self._state_keys = [
            self.dbstate.connect("no-database", self.cb_no_database),
            self.dbstate.connect("database-changed", self.cb_database_changed),
        ]
        self.connect_db_signals()

    # ------------------------------------------------------------------
    # Building the window
    # ------------------------------------------------------------------
    def _build_tag_list(self) -> Gtk.Box:
        """
        Build the tag list and the row of buttons under it.

        :returns: the box holding both
        """
        self.model = Gtk.ListStore(
            str, str, int, GdkPixbuf.Pixbuf, int, str, float, int
        )
        self.model.set_sort_column_id(COL_SORT, Gtk.SortType.ASCENDING)
        self.view = Gtk.TreeView(model=self.model)
        self.view.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.view.get_selection().connect("changed", self.cb_selection_changed)

        self.color_column = Gtk.TreeViewColumn(_("Color"))
        cell = Gtk.CellRendererPixbuf()
        self.color_column.pack_start(cell, False)
        self.color_column.add_attribute(cell, "pixbuf", COL_COLOR)
        self.color_column.set_sort_column_id(COL_HUE)
        self.view.append_column(self.color_column)
        self.view.connect("row-activated", self.cb_row_activated)

        # The name is edited in place: click a selected name, or press F2
        cell = Gtk.CellRendererText(editable=True)
        cell.connect("edited", self.cb_name_edited)
        self.name_column = Gtk.TreeViewColumn(
            _("Tag"), cell, text=COL_NAME, weight=COL_WEIGHT
        )
        self.name_column.set_expand(True)
        self.name_column.set_sort_column_id(COL_SORT)
        self.view.append_column(self.name_column)

        for title, col in (
            (_CORE("Priority"), COL_PRIORITY),
            (_CORE("References"), COL_REFS),
        ):
            column = Gtk.TreeViewColumn(
                title, Gtk.CellRendererText(xalign=1.0), text=col
            )
            column.set_sort_column_id(col)
            self.view.append_column(column)

        self.view.connect("key-press-event", self.cb_key_press)
        # Typing jumps to a tag by name (Gramps pull request 2427)
        self.view.set_search_column(COL_NAME)
        self.view.set_enable_search(True)
        # A color dragged from the color button (or any GTK color button)
        # and dropped on a tag sets its color
        self.view.drag_dest_set(
            Gtk.DestDefaults.ALL,
            [Gtk.TargetEntry.new(COLOR_TARGET, 0, 0)],
            Gdk.DragAction.COPY,
        )
        self.view.connect("drag-motion", self.cb_drag_motion)
        self.view.connect("drag-data-received", self.cb_color_dropped)

        scrolled = Gtk.ScrolledWindow(min_content_width=360, vexpand=True)
        scrolled.add(self.view)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        left.pack_start(scrolled, True, True, 0)

        # Under the tag list: new tag, priority up and down, color to drag
        row = Gtk.Box(spacing=4)
        left.pack_start(row, False, False, 0)
        self.add_btn = self._icon_button(
            "list-add", _("Add a new tag and type its name"), self.cb_add
        )
        self.up_btn = self._icon_button(
            "go-up", _("Move the selected tag up: a higher priority"), self.cb_up
        )
        self.down_btn = self._icon_button(
            "go-down", _("Move the selected tag down: a lower priority"), self.cb_down
        )
        for button in (self.add_btn, self.up_btn, self.down_btn):
            row.pack_start(button, False, False, 0)

        # The color to drag: a button showing the color. A click opens the
        # color picker without blocking this window; a drag carries the
        # color, as the drag of a Gtk.ColorButton does.
        self.drag_rgba = parse_color(DEFAULT_TAG_COLORS[0])
        self.color_image = Gtk.Image.new_from_pixbuf(
            swatch(rgba_hex(self.drag_rgba), 36, 18)
        )
        self.color_btn = Gtk.Button()
        self.color_btn.set_image(self.color_image)
        self.color_btn.set_tooltip_text(
            _(
                "Click to pick a color, then drag it from this button onto a tag. "
                "Drop it on a selected tag to color all the selected tags."
            )
        )
        self.color_btn.connect("clicked", self.cb_pick_drag_color)
        self.color_btn.drag_source_set(
            Gdk.ModifierType.BUTTON1_MASK,
            [Gtk.TargetEntry.new(COLOR_TARGET, 0, 0)],
            Gdk.DragAction.COPY,
        )
        self.color_btn.connect("drag-begin", self.cb_color_drag_begin)
        self.color_btn.connect("drag-data-get", self.cb_color_drag_get)
        row.pack_end(self.color_btn, False, False, 0)
        row.pack_end(Gtk.Label(label=_("Drag a color onto a tag:")), False, False, 0)
        return left

    @staticmethod
    def _icon_button(icon: str, tip: str, handler: Callable) -> Gtk.Button:
        """
        Build a button showing an icon.

        :param icon: the icon name
        :param tip: the tooltip
        :param handler: the "clicked" callback
        :returns: the button
        """
        button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
        button.set_tooltip_text(tip)
        button.connect("clicked", handler)
        return button

    def _build_reference_list(self) -> Gtk.ScrolledWindow:
        """
        Build the list of the objects that carry the selected tags.

        :returns: the scrolled list
        """
        self.model_r = Gtk.ListStore(str, str, str, str)
        view = Gtk.TreeView(model=self.model_r)
        for index, title in ((0, _("Type")), (1, _("Name"))):
            column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=index)
            column.set_sort_column_id(index)
            column.set_resizable(True)
            view.append_column(column)
        view.connect("row-activated", self.cb_edit)
        scrolled = Gtk.ScrolledWindow(hexpand=True)
        scrolled.add(view)
        return scrolled

    def _build_merge_row(self) -> Gtk.Box:
        """
        Build the row of Merge and Remove.

        The two big actions sit at opposite ends of the row, so that one is
        not clicked for the other: Merge [into: tag] ... Remove.

        :returns: the row
        """
        row = Gtk.Box(spacing=6)
        self.merge_btn = Gtk.Button(label=_("Merge"))
        self.merge_btn.set_tooltip_text(
            _(
                "Replace the selected tags by the tag to keep on every object, "
                "then remove them."
            )
        )
        self.merge_btn.connect("clicked", self.cb_merge)
        row.pack_start(self.merge_btn, False, False, 0)
        row.pack_start(Gtk.Label(label=_("into:")), False, False, 0)

        self.target_model = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
        self.target = Gtk.ComboBox(model=self.target_model)
        cell = Gtk.CellRendererPixbuf()
        self.target.pack_start(cell, False)
        self.target.add_attribute(cell, "pixbuf", 0)
        cell = Gtk.CellRendererText()
        self.target.pack_start(cell, True)
        self.target.add_attribute(cell, "text", 1)
        self.target.set_tooltip_text(
            _("The tag to keep. Its name, color and priority stay as they are.")
        )
        self.target.connect("changed", self.cb_update_buttons)
        row.pack_start(self.target, True, True, 0)

        unused_btn = Gtk.Button(label=_("Select unused"))
        unused_btn.set_tooltip_text(_("Select the tags no object carries."))
        unused_btn.connect("clicked", self.cb_select_unused)
        row.pack_start(unused_btn, False, False, 0)

        self.remove_btn = Gtk.Button(label=_("Remove"))
        self.remove_btn.set_tooltip_text(
            _("Remove the selected tags from every object and delete them.")
        )
        self.remove_btn.connect("clicked", self.cb_remove)
        self.remove_btn.set_margin_start(36)
        row.pack_end(self.remove_btn, False, False, 0)
        return row

    def _build_filter_row(self) -> Gtk.Box:
        """
        Build the row that adds or removes a tag on filtered objects.

        :returns: the row
        """
        row = Gtk.Box(spacing=6)
        self.action = Gtk.ComboBoxText()
        self.action.append_text(_("Add the selected tag to"))
        self.action.append_text(_("Remove the selected tag from"))
        self.action.set_active(0)
        row.pack_start(self.action, False, False, 0)
        self.category = Gtk.ComboBoxText()
        for _name, label, _rule in CATEGORIES:
            self.category.append_text(label)
        self.category.set_active(0)
        self.category.connect("changed", self.cb_category_changed)
        row.pack_start(self.category, False, False, 0)
        row.pack_start(Gtk.Label(label=_("found by")), False, False, 0)
        self.filter_combo = Gtk.ComboBoxText()
        row.pack_start(self.filter_combo, True, True, 0)
        self.apply_btn = Gtk.Button(label=_("Apply"))
        self.apply_btn.connect("clicked", self.cb_apply_filter)
        row.pack_start(self.apply_btn, False, False, 0)
        return row

    # ------------------------------------------------------------------
    # The open tree and its signals
    # ------------------------------------------------------------------
    @property
    def db(self) -> Any:
        """
        The tree open now.

        It is never kept, so a tree change cannot leave a closed tree behind.
        """
        return self.dbstate.db

    def build_menu_names(self, _obj: Any) -> tuple[str, None]:
        """
        Return the names of the window for the Windows menu.

        Override :class:`.ManagedWindow` method.
        """
        return (self.window_name, None)

    def connect_db_signals(self) -> None:
        """Follow the tags of the tree that is open now."""
        database = self.db
        for signal in ("tag-add", "tag-update", "tag-delete", "tag-rebuild"):
            self._db_keys.append(
                (database, database.connect(signal, self.cb_tags_changed))
            )

    def disconnect_db_signals(self) -> None:
        """Stop following the tags of the tree they were connected to."""
        for database, key in self._db_keys:
            try:
                database.disconnect(key)
            except Exception:  # pylint: disable=broad-except
                pass  # the tree was closed already
        self._db_keys = []

    def clear_lists(self) -> None:
        """Empty the lists, so that nothing of a closed tree can be clicked."""
        self.view.get_selection().unselect_all()
        self.model.clear()
        self.model_r.clear()
        self.target_model.clear()
        self.target_handles = []
        if self.color_dialog is not None:
            self.color_dialog.destroy()

    def cb_no_database(self) -> None:
        """The tree is about to close: empty the lists at once."""
        LOG.debug("tree closing; lists cleared")
        self.disconnect_db_signals()
        self.clear_lists()

    def cb_database_changed(self, _database: Any) -> None:
        """
        Show the tags of the tree that was opened.

        Switching trees closes the old tree before the new one opens, so
        while no tree is open the window stays open and grayed out.
        """
        is_open = self.dbstate.is_open()
        LOG.debug("tree changed (open: %s)", is_open)
        self.disconnect_db_signals()
        self.clear_lists()
        for widget in self.tree_widgets:
            widget.set_sensitive(is_open)
        if not is_open:
            self.window.set_title(f"{self.window_name} ({_('no family tree open')})")
            return
        self.window.set_title(self.window_name)
        self.connect_db_signals()
        self.cb_category_changed(self.category)
        self.load_tags(select=[])

    def cb_tags_changed(self, *_handles: Any) -> None:
        """Tags changed, here or elsewhere: refresh once, when Gramps is idle."""
        if not self._refresh_pending:
            self._refresh_pending = True
            GLib.idle_add(self.cb_idle_refresh)

    def cb_idle_refresh(self) -> bool:
        """
        Reload the tag list.

        :returns: False, to run once
        """
        self._refresh_pending = False
        if self.window is not None and self.dbstate.is_open():
            self.load_tags()
        return False

    def close(self, *args: Any) -> None:
        """
        Stop following signals, then close.

        Override :class:`.ManagedWindow` method.
        """
        self.disconnect_db_signals()
        for key in self._state_keys:
            self.dbstate.disconnect(key)
        self._state_keys = []
        ManagedWindow.close(self, *args)

    # ------------------------------------------------------------------
    # The lists
    # ------------------------------------------------------------------
    def load_tags(self, select: list[str] | None = None) -> None:
        """
        Fill the tag list and the choices of the tag to keep.

        :param select: the handles of the tags to select; None selects the
            tags that were selected before
        """
        if select is None:
            select = [handle for handle, _name in self.selected_tags()]
        tags = list(self.db.iter_tags())
        keys: dict[str, int] = {}
        for tag in tags:
            key = similar_key(tag.get_name())
            keys[key] = keys.get(key, 0) + 1
        self.model.clear()
        self.target_model.clear()
        self.target_handles = []
        for tag in sorted(
            tags, key=lambda t: (similar_key(t.get_name()), t.get_name())
        ):
            refs = sum(1 for _link in self.db.find_backlink_handles(tag.handle))
            key = similar_key(tag.get_name())
            self.model.append(
                (
                    tag.get_name(),
                    tag.handle,
                    refs,
                    swatch(tag.get_color()),
                    Pango.Weight.BOLD if keys[key] > 1 else Pango.Weight.NORMAL,
                    f"{key}\t{tag.get_name()}",
                    color_order(tag.get_color()),
                    tag.get_priority(),
                )
            )
            self.target_model.append(
                (swatch(tag.get_color()), f"{tag.get_name()} ({refs})")
            )
            self.target_handles.append(tag.handle)
        self.model_r.clear()
        selection = self.view.get_selection()
        for row in self.model:
            if row[COL_HANDLE] in select:
                selection.select_iter(row.iter)
        self.cb_update_buttons()

    def selected_tags(self) -> list[tuple[str, str]]:
        """
        Return the selected tags.

        :returns: (handle, name) of each selected tag
        """
        model, paths = self.view.get_selection().get_selected_rows()
        return [(model[path][COL_HANDLE], model[path][COL_NAME]) for path in paths]

    def row_of(self, handle: str) -> Gtk.TreeModelRow | None:
        """
        Return the row of a tag in the tag list.

        :param handle: the tag handle
        :returns: the row, or None
        """
        for row in self.model:
            if row[COL_HANDLE] == handle:
                return row
        return None

    def target_handle(self) -> str | None:
        """
        Return the tag chosen to keep in a merge.

        :returns: the tag handle, or None
        """
        index = self.target.get_active()
        return self.target_handles[index] if index >= 0 else None

    def cb_selection_changed(self, _selection: Gtk.TreeSelection) -> None:
        """
        Show the objects that carry the selected tags, and suggest the tag
        to keep: the one with the most references among the similar names.
        """
        self.model_r.clear()
        if not self.dbstate.is_open():
            return
        seen = set()
        selected = self.selected_tags()
        for handle, _name in selected:
            for objclass, obj_handle in self.db.find_backlink_handles(handle):
                if obj_handle in seen:
                    continue
                seen.add(obj_handle)
                label = navigation_label(self.db, objclass, obj_handle)[0]
                self.model_r.append((_(objclass), label, obj_handle, objclass))
        if selected:
            key = similar_key(selected[0][1])
            best = None
            for row in self.model:
                if similar_key(row[COL_NAME]) == key and (
                    best is None or row[COL_REFS] > best[1]
                ):
                    best = (row[COL_HANDLE], row[COL_REFS])
            if best:
                self.target.set_active(self.target_handles.index(best[0]))
        self.cb_update_buttons()

    def cb_update_buttons(self, *_args: Any) -> None:
        """Make the buttons available that suit the selection."""
        selected = [handle for handle, _name in self.selected_tags()]
        target = self.target_handle()
        self.merge_btn.set_sensitive(
            bool(target) and any(handle != target for handle in selected)
        )
        self.remove_btn.set_sensitive(bool(selected))
        self.apply_btn.set_sensitive(len(selected) == 1 and bool(self.filters))
        self.up_btn.set_sensitive(len(selected) == 1)
        self.down_btn.set_sensitive(len(selected) == 1)

    def cb_edit(self, _view: Gtk.TreeView, path: Gtk.TreePath, _column: Any) -> None:
        """Open the editor of an object in the reference list."""
        row = self.model_r[path]
        try:
            edit_object(self.dbstate, self.uistate, row[3], row[2])
        except WindowActiveError:
            pass

    def cb_select_unused(self, _button: Gtk.Button) -> None:
        """Select the tags that no object carries."""
        selection = self.view.get_selection()
        selection.unselect_all()
        for row in self.model:
            if row[COL_REFS] == 0:
                selection.select_iter(row.iter)

    # ------------------------------------------------------------------
    # Organizing: new tag, name, priority
    # ------------------------------------------------------------------
    def cb_add(self, _button: Gtk.Button) -> None:
        """Add a tag at the lowest priority, and start typing its name."""
        names = {tag.get_name() for tag in self.db.iter_tags()}
        name, number = _CORE("New Tag"), 1
        while name in names:
            number += 1
            name = f"{_CORE('New Tag')} {number}"
        tag = Tag()
        tag.set_name(name)
        tag.set_color(default_tag_color(self.db))
        tag.set_priority(self.db.get_number_of_tags())
        with DbTxn(_CORE("Add Tag (%s)") % name, self.db) as trans:
            self.db.add_tag(tag, trans)
        self.view.get_selection().unselect_all()
        self.load_tags(select=[tag.handle])
        row = self.row_of(tag.handle)
        if row is not None:
            self.view.set_cursor(row.path, self.name_column, True)

    def cb_key_press(self, _view: Gtk.TreeView, event: Gdk.EventKey) -> bool:
        """
        Start editing the name of the selected tag on F2.

        :returns: True when the key was used
        """
        if event.keyval == Gdk.KEY_F2:
            selected = self.selected_tags()
            row = self.row_of(selected[0][0]) if len(selected) == 1 else None
            if row is not None:
                self.view.set_cursor(row.path, self.name_column, True)
                return True
        return False

    def cb_name_edited(
        self, _cell: Gtk.CellRendererText, path: str, new_name: str
    ) -> None:
        """Rename a tag; a name that another tag has offers a merge."""
        handle = self.model[path][COL_HANDLE]
        new_name = new_name.strip()
        tag = self.db.get_tag_from_handle(handle)
        if tag is None or not new_name or new_name == tag.get_name():
            return
        other = self.db.get_tag_from_name(new_name)
        if other is not None and other.handle != handle:
            if QuestionDialog2(
                _("Merge into '%s'?") % new_name,
                _("A tag named '%(name)s' exists already. Merge '%(old)s' into it?")
                % {"name": new_name, "old": tag.get_name()},
                _("Merge"),
                _("Cancel"),
                parent=self.window,
            ).run():
                self.merge([(handle, tag.get_name())], other.handle)
            return
        with DbTxn(_CORE("Edit Tag (%s)") % new_name, self.db) as trans:
            tag.set_name(new_name)
            self.db.commit_tag(tag, trans)
        self.load_tags(select=[handle])

    def move(self, step: int) -> None:
        """
        Move the selected tag one place in priority order.

        The priorities are then numbered 0, 1, 2 ... from the top, as the
        built-in Organize Tags does, and the list is shown in priority order.

        :param step: -1 to move up (a higher priority), 1 to move down
        """
        selected = self.selected_tags()
        if len(selected) != 1:
            return
        tags = sorted(
            self.db.iter_tags(), key=lambda t: (t.get_priority(), t.get_name())
        )
        index = [tag.handle for tag in tags].index(selected[0][0])
        other = index + step
        if not 0 <= other < len(tags):
            return
        tags[index], tags[other] = tags[other], tags[index]
        with DbTxn(_CORE("Change Tag Priority"), self.db) as trans:
            for priority, tag in enumerate(tags):
                if tag.get_priority() != priority:
                    tag.set_priority(priority)
                    self.db.commit_tag(tag, trans)
        self.model.set_sort_column_id(COL_PRIORITY, Gtk.SortType.ASCENDING)
        self.load_tags()
        row = self.row_of(selected[0][0])
        if row is not None:
            self.view.scroll_to_cell(row.path, None, False, 0, 0)

    def cb_up(self, _button: Gtk.Button) -> None:
        """Raise the priority of the selected tag."""
        self.move(-1)

    def cb_down(self, _button: Gtk.Button) -> None:
        """Lower the priority of the selected tag."""
        self.move(1)

    # ------------------------------------------------------------------
    # Colors
    # ------------------------------------------------------------------
    def open_color_picker(
        self, title: str, color: str | None, chosen: Callable[[Gdk.RGBA], None]
    ) -> None:
        """
        Open the color picker without making it modal.

        GNOME attaches a modal dialog to its parent window, so the two
        cannot be moved apart, and a modal dialog blocks the tag list. This
        picker moves on its own and leaves the tag list free to scroll.
        Only one picker is open at a time.

        :param title: the window title
        :param color: the color to start from
        :param chosen: called with the color when one is selected
        """
        if self.color_dialog is not None:
            self.color_dialog.destroy()
        dialog = Gtk.ColorChooserDialog(
            title=title, transient_for=self.window, modal=False
        )
        dialog.set_destroy_with_parent(True)
        dialog.set_rgba(parse_color(color))

        def cb_response(widget: Gtk.ColorChooserDialog, answer: int) -> None:
            picked = widget.get_rgba()
            widget.destroy()
            if answer == Gtk.ResponseType.OK:
                chosen(picked)

        def cb_destroyed(widget: Gtk.ColorChooserDialog) -> None:
            if self.color_dialog is widget:
                self.color_dialog = None

        dialog.connect("response", cb_response)
        dialog.connect("destroy", cb_destroyed)
        self.color_dialog = dialog
        dialog.show()

    def cb_row_activated(
        self, _view: Gtk.TreeView, path: Gtk.TreePath, column: Gtk.TreeViewColumn
    ) -> None:
        """Open the color picker for a tag on a double-click on its swatch."""
        if column is not self.color_column:
            return
        handle = self.model[path][COL_HANDLE]
        tag = self.db.get_tag_from_handle(handle)
        if tag is None:
            return

        def chosen(rgba: Gdk.RGBA) -> None:
            if self.db.get_tag_from_handle(handle) is not None:  # not removed
                self.set_color([handle], rgba_hex(rgba))

        self.open_color_picker(
            _("Color of tag '%s'") % tag.get_name(), tag.get_color(), chosen
        )

    def cb_pick_drag_color(self, _button: Gtk.Button) -> None:
        """Pick the color that the color button carries when dragged."""

        def chosen(rgba: Gdk.RGBA) -> None:
            self.drag_rgba = rgba
            self.color_image.set_from_pixbuf(swatch(rgba_hex(rgba), 36, 18))

        self.open_color_picker(
            _("Color to drag onto tags"), rgba_hex(self.drag_rgba), chosen
        )

    def cb_color_drag_begin(
        self, _button: Gtk.Button, context: Gdk.DragContext
    ) -> None:
        """Show a swatch of the color while it is dragged."""
        Gtk.drag_set_icon_pixbuf(
            context, swatch(rgba_hex(self.drag_rgba), 36, 18), 0, 0
        )

    def cb_color_drag_get(
        self,
        _button: Gtk.Button,
        _context: Gdk.DragContext,
        data: Gtk.SelectionData,
        _info: int,
        _time: int,
    ) -> None:
        """Hand over the color as a Gtk.ColorButton does: r g b a, 16 bits each."""
        rgba = self.drag_rgba
        data.set(
            Gdk.Atom.intern(COLOR_TARGET, False),
            16,
            struct.pack(
                "=HHHH",
                int(rgba.red * 65535),
                int(rgba.green * 65535),
                int(rgba.blue * 65535),
                0xFFFF,
            ),
        )

    def cb_drag_motion(
        self, view: Gtk.TreeView, _context: Gdk.DragContext, x: int, y: int, _time: int
    ) -> bool:
        """
        Highlight the tag that a dragged color would go to.

        :returns: False, so that GTK goes on handling the drag
        """
        found = view.get_dest_row_at_pos(x, y)
        if found:
            view.set_drag_dest_row(found[0], Gtk.TreeViewDropPosition.INTO_OR_BEFORE)
        return False

    def cb_color_dropped(
        self,
        view: Gtk.TreeView,
        _context: Gdk.DragContext,
        x: int,
        y: int,
        data: Gtk.SelectionData,
        _info: int,
        _time: int,
    ) -> None:
        """
        Color the tag that a color was dropped on, or all the selected tags
        when it was dropped on one of them.
        """
        found = view.get_dest_row_at_pos(x, y)
        raw = data.get_data()
        if not found or not raw or len(raw) < 6:
            return
        red, green, blue = struct.unpack("=HHH", raw[:6])
        color = f"#{red >> 8:02x}{green >> 8:02x}{blue >> 8:02x}"
        handle = self.model[found[0]][COL_HANDLE]
        selected = [tag_handle for tag_handle, _name in self.selected_tags()]
        self.set_color(selected if handle in selected else [handle], color)

    def set_color(self, handles: list[str], color: str) -> None:
        """
        Give tags a color, as one Undo step.

        :param handles: the tag handles
        :param color: the color as "#rrggbb"
        """
        with DbTxn(_("Tag color %s") % color, self.db) as trans:
            for handle in handles:
                tag = self.db.get_tag_from_handle(handle)
                if tag is not None:
                    tag.set_color(color)
                    self.db.commit_tag(tag, trans)
        LOG.debug("color %s on %d tags", color, len(handles))
        self.load_tags()

    # ------------------------------------------------------------------
    # Merge, remove, filter
    # ------------------------------------------------------------------
    def cb_merge(self, _button: Gtk.Button) -> None:
        """Merge the selected tags into the tag to keep, after asking."""
        target = self.target_handle()
        if target is None:
            return
        merged = [
            (handle, name) for handle, name in self.selected_tags() if handle != target
        ]
        keep = self.db.get_tag_from_handle(target).get_name()
        if QuestionDialog2(
            _("Merge tags into '%s'?") % keep,
            _(
                "These tags will be replaced by '%(keep)s' on every object "
                "that carries them, then removed:\n\n%(names)s"
            )
            % {"keep": keep, "names": ", ".join(name for _handle, name in merged)},
            _("Merge"),
            _("Cancel"),
            parent=self.window,
        ).run():
            self.merge(merged, target)

    def merge(self, merged: list[tuple[str, str]], target: str) -> None:
        """
        Put one tag in place of others on every object, then delete them.

        :param merged: (handle, name) of each tag to merge
        :param target: the handle of the tag to keep
        """
        keep = self.db.get_tag_from_handle(target).get_name()
        total = sum(
            1
            for handle, _name in merged
            for _link in self.db.find_backlink_handles(handle)
        )
        progress = ProgressMeter(self.window_name, can_cancel=False, parent=self.window)
        progress.set_pass(_("Merging tags"), total)
        changed = 0
        with DbTxn(_("Merge tags into %s") % keep, self.db) as trans:
            for handle, _name in merged:
                changed += retag(self.db, trans, handle, target, progress)
                self.db.remove_tag(handle, trans)
        progress.close()
        LOG.debug(
            "merged %s into %s on %d objects",
            ", ".join(name for _handle, name in merged),
            keep,
            changed,
        )
        self.load_tags(select=[target])

    def cb_remove(self, _button: Gtk.Button) -> None:
        """Remove the selected tags from every object and delete them, after asking."""
        selected = self.selected_tags()
        if not QuestionDialog2(
            _("Remove tags?"),
            _("These tags will be removed from every object and deleted:\n\n%s")
            % ", ".join(name for _handle, name in selected),
            _("Remove"),
            _("Cancel"),
            parent=self.window,
        ).run():
            return
        total = sum(
            1
            for handle, _name in selected
            for _link in self.db.find_backlink_handles(handle)
        )
        progress = ProgressMeter(self.window_name, can_cancel=False, parent=self.window)
        progress.set_pass(_("Removing tags"), total)
        changed = 0
        with DbTxn(_("Remove tags"), self.db) as trans:
            for handle, _name in selected:
                changed += retag(self.db, trans, handle, None, progress)
                self.db.remove_tag(handle, trans)
        progress.close()
        LOG.debug("removed %d tags from %d objects", len(selected), changed)
        self.load_tags()

    def cb_category_changed(self, _combo: Gtk.ComboBoxText) -> None:
        """List the custom filters of the chosen kind of object, after "All"."""
        name, label, rule = CATEGORIES[self.category.get_active()]
        all_filter = GenericFilterFactory(name)()
        all_filter.set_name(_("All %s") % label)
        all_filter.add_rule(rule([]))
        self.filters = [all_filter] + [
            fltr
            for fltr in custom_filters(name)
            if fltr.get_name() != all_filter.get_name()
        ]
        self.filter_combo.remove_all()
        for fltr in self.filters:
            self.filter_combo.append_text(fltr.get_name())
        self.filter_combo.set_active(0)
        self.cb_update_buttons()

    def cb_apply_filter(self, _button: Gtk.Button) -> None:
        """
        Add the selected tag to, or remove it from, the objects the filter
        finds. This is an edit the user asks for, so the objects get the
        time of the change as their change date.
        """
        selected = self.selected_tags()
        if len(selected) != 1:
            return
        tag_handle, tag_name = selected[0]
        remove = self.action.get_active() == 1
        objclass = CLASS_NAMES[self.category.get_active()]
        fltr = self.filters[self.filter_combo.get_active()]
        handles = fltr.apply(
            self.db, list(self.db.method("get_%s_handles", objclass)())
        )
        progress = ProgressMeter(self.window_name, can_cancel=False, parent=self.window)
        progress.set_pass(_("Processing tags"), len(handles))
        changed = 0
        title = (_("Remove tag %s") if remove else _("Add tag %s")) % tag_name
        with DbTxn(title, self.db) as trans:
            for handle in handles:
                progress.step()
                obj = self.db.method("get_%s_from_handle", objclass)(handle)
                has_tag = tag_handle in obj.get_tag_list()
                if remove and has_tag:
                    obj.remove_tag(tag_handle)
                elif not remove and not has_tag:
                    obj.add_tag(tag_handle)
                else:
                    continue
                self.db.method("commit_%s", objclass)(obj, trans)
                changed += 1
        progress.close()
        self.load_tags()
        message = (
            _("Tag '%(tag)s' was removed from %(count)d %(kind)s.")
            if remove
            else _("Tag '%(tag)s' was added to %(count)d %(kind)s.")
        )
        OkDialog(
            _("Reorganize Tags"),
            message
            % {
                "tag": tag_name,
                "count": changed,
                "kind": CATEGORIES[self.category.get_active()][1],
            },
            parent=self.window,
        )


# -------------------------------------------------------------------------
#
# ReorganizeTags
#
# -------------------------------------------------------------------------
class ReorganizeTags(tool.Tool):
    """Tools > Utilities > Reorganize Tags: opens the tag window."""

    def __init__(
        self,
        dbstate: Any,
        user: Any,
        options_class: Any,
        name: str,
        callback: Callable | None = None,  # pylint: disable=unused-argument
    ) -> None:
        """
        Open the tag window, or bring it to the front when it is open.

        :param dbstate: the database state of Gramps
        :param user: the User of Gramps, with its uistate
        :param options_class: the options class of the tool
        :param name: the name of the tool
        :param callback: not used
        """
        tool.Tool.__init__(self, dbstate, options_class, name)
        try:
            ReorganizeTagsWindow(dbstate, user.uistate, [])
        except WindowActiveError:
            pass  # ManagedWindow brought the open window to the front


# -------------------------------------------------------------------------
#
# ReorganizeTagsOptions
#
# -------------------------------------------------------------------------
class ReorganizeTagsOptions(tool.ToolOptions):
    """Reorganize Tags has no saved options."""

    def __init__(self, name: str, person_id: str | None = None) -> None:
        """
        :param name: the name of the tool
        :param person_id: not used
        """
        tool.ToolOptions.__init__(self, name, person_id)


# -------------------------------------------------------------------------
#
# Edit > Tag > Organize Tags and New Tag
#
# -------------------------------------------------------------------------
def organize_tags(_db: Any, uistate: Any, track: list) -> None:
    """
    Open the tag window: the stand-in for OrganizeTagsDialog(db, uistate,
    track) of gramps.gui.views.tags.

    :param _db: not used; the window follows the open tree itself
    :param uistate: the display state of Gramps
    :param track: the ManagedWindow track of the opener
    """
    try:
        ReorganizeTagsWindow(uistate.viewmanager.dbstate, uistate, track)
    except WindowActiveError:
        pass


def load_on_reg(dbstate: Any, uistate: Any, _plugin: Any) -> list:
    """
    Put the tag window in place of the built-in Organize Tags dialog, and
    give tags made with Edit > Tag > New Tag a palette color.

    Only gramps.gui.views.tags is changed: tags made by importers stay
    black, so the Pedigree view and the list views do not color every
    imported object.

    :param dbstate: the database state of Gramps
    :param uistate: the display state of Gramps, or None without a GUI
    :param _plugin: not used
    :returns: an empty list
    """
    # pylint: disable=import-outside-toplevel
    if uistate is None:
        return []
    from gramps.gui.views import tags

    if getattr(tags.OrganizeTagsDialog, "reorganize_tags", False):
        return []  # done already
    organize_tags.reorganize_tags = True  # type: ignore[attr-defined]
    organize_tags.core = tags.OrganizeTagsDialog  # type: ignore[attr-defined]
    tags.OrganizeTagsDialog = organize_tags

    core_tag = tags.Tag

    def new_tag(source: Tag | None = None) -> Tag:
        tag = core_tag(source)
        if source is None and dbstate is not None and dbstate.is_open():
            tag.set_color(default_tag_color(dbstate.db))
        return tag

    tags.Tag = new_tag
    LOG.debug("Organize Tags opens Reorganize Tags; new tags get palette colors")
    return []
