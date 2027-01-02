# A copy of PDFtools/PdfEngine/PdfPages.py, made by tools/copy_engine.py.
# Change it there, and copy it again.
#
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
The widget of the PDF Engine: the pages of a PDF, with scroll bars.

It draws only what is in sight. A widget as tall as a whole manual would be
too large for the window systems of Linux and Windows.
"""

import logging
import threading

from gi.repository import Gdk, GLib, GObject, Gtk

from gramps.gen.const import GRAMPS_LOCALE as glocale

import OfflineHelpEngine
from OfflineHelpEngine import Layout

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".OfflineHelpEngine")


def show_text(label, text, error=False):
    """Set the text of a label. An error has the color that Gramps gives it
    in its own editors: the class "error", see gramps.css."""
    label.set_text(text)
    style = label.get_style_context()
    if error:
        style.add_class("error")
    else:
        style.remove_class("error")


class PdfPages(Gtk.Grid):
    """The pages of an OfflineHelpEngine.Document.

    link-clicked: the page of the link, and the OfflineHelpEngine.Link
    moved: the position, the page or the zoom changed

    Text is selected by dragging, with a double click (a word), or with a
    click and Shift+click. Ctrl+C or the right button copies it.
    """

    __gsignals__ = {
        "link-clicked": (GObject.SignalFlags.RUN_FIRST, None, (int, object)),
        "moved": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "pressed": (GObject.SignalFlags.RUN_FIRST, None, ()),  # a mouse button
    }
    STEP = 60  # pixels for an arrow key, or a step of the mouse wheel
    SLOW = 6  # pixels for each step while the button is held on the scroll bar

    def __init__(self, document, mode="scroll"):
        Gtk.Grid.__init__(self)
        self.layout = Layout(document, mode != "scroll", mode == "half")
        self.busy = False  # True while the scroll bars follow the layout
        self.pressed = None  # the link under the mouse button
        self.anchor = None  # where the button went down: x, y, (page, letter)
        self.dragging = False  # True while text is being selected
        self.pointer = 0, 0
        self.timer = 0  # scrolls while the mouse is dragged past the edge
        self.bar_timer = 0  # scrolls while the scroll bar is pressed
        self.menu = None
        self.menu_hook = None  # menu_hook(event): the owner's own menu
        self.more_items = None  # more_items(page, down): [(label, callback)] for the menu
        self.describe = None  # describe(page, link): the tooltip of a link
        self.describe_spot = None  # describe_spot(x, y): the tooltip elsewhere
        self.area = Gtk.DrawingArea(can_focus=True, hexpand=True, vexpand=True)
        self.area.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.SCROLL_MASK
            | Gdk.EventMask.SMOOTH_SCROLL_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.area.connect("draw", self.cb_draw)
        self.area.connect("size-allocate", self.cb_size)
        self.area.connect("scroll-event", self.cb_scroll)
        self.area.connect("key-press-event", self.cb_key)
        self.area.connect("button-press-event", self.cb_press)
        self.area.connect("button-release-event", self.cb_release)
        self.area.connect("motion-notify-event", self.cb_motion)
        self.down = Gtk.Adjustment()
        self.across = Gtk.Adjustment()
        self.down.connect("value-changed", self.cb_bar)
        self.across.connect("value-changed", self.cb_bar)
        self.attach(self.area, 0, 0, 1, 1)
        down_bar = Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.down)
        down_bar.set_tooltip_text(
            _("Drag to scroll through the pages.\n"
              "Left-click for snap scrolling.\n"
              "Ctrl left-click for page scrolling.\n"
              "Right-click for smooth scrolling."))
        # Before the scroll bar itself, which snaps and drags by itself
        down_bar.connect("button-press-event", self.cb_bar_press)
        for signal in "button-release-event", "grab-broken-event", "unmap":
            down_bar.connect(signal, self.cb_bar_release)
        self.attach(down_bar, 1, 0, 1, 1)
        self.side_bar = Gtk.Scrollbar(orientation=Gtk.Orientation.HORIZONTAL,
                                      adjustment=self.across)
        self.attach(self.side_bar, 0, 1, 1, 1)
        self.show_all()
        self.side_bar.set_no_show_all(True)
        self.side_bar.hide()

    # -- what the owner uses ----------------------------------------------
    def change(self, action, *args):
        """Call a method of the layout, such as go or zoom_by, and show the
        result."""
        action(*args)
        self.refresh()

    def set_mode(self, mode):
        """scroll (through the document), page (one at a time) or half."""
        page = self.layout.page
        self.layout.one_page = mode != "scroll"
        self.layout.half = mode == "half"
        self.layout.zoom = None
        self.change(self.layout.go, page)

    def refresh(self):
        """Let the scroll bars and the picture follow the layout."""
        layout = self.layout
        low, high = layout.limits()
        seen = layout.height / layout.scale
        side, wide = layout.side_limit(), layout.width / layout.scale
        step = self.STEP / layout.scale
        self.busy = True
        self.down.configure(layout.offset, low, high + seen, step, seen * 0.9, seen)
        self.across.configure(layout.side, 0, side + wide, step, wide * 0.9, wide)
        self.busy = False
        self.side_bar.set_visible(side > 0.5)
        self.area.queue_draw()
        self.emit("moved")
        return False  # for GLib.idle_add

    # -- events -----------------------------------------------------------
    def cb_draw(self, area, context):
        self.layout.draw(context, area.get_scale_factor())
        return True

    def cb_size(self, _area, box):
        if (box.width, box.height) != (self.layout.width, self.layout.height):
            self.layout.resize(box.width, box.height)
            # Not now: GTK is still placing the widgets
            GLib.idle_add(self.refresh)

    def cb_bar(self, _adjustment):
        if not self.busy:
            self.change(self.layout.move_to, self.down.get_value(), self.across.get_value())

    def cb_bar_press(self, bar, event):
        """A button on the scroll bar. Left is for GTK, as in the other lists
        of Gramps: it goes to that place at once, or drags the slider. Right:
        scroll slowly towards the mouse pointer, as long as it is held. Ctrl
        and left: the same by the screen."""
        by_screen = event.button == 1 and bool(event.state & Gdk.ModifierType.CONTROL_MASK)
        if event.button != 3 and not by_screen:
            return False
        if event.type != Gdk.EventType.BUTTON_PRESS:
            return True  # a double click: both clicks have been handled
        self.cb_bar_release()
        # The slider fills the bar when a page fits in the window: then its
        # upper half is for the previous page
        start, end = bar.get_slider_range()
        way = -1 if event.y < (start + end) / 2 else 1
        self.bar_step(way, by_screen, self.STEP)
        # Wait a little: most clicks are short
        self.bar_timer = GLib.timeout_add(400, self.cb_bar_hold, bar, event.y, way, by_screen)
        return True

    def cb_bar_release(self, *_args):
        if self.bar_timer:
            GLib.source_remove(self.bar_timer)
            self.bar_timer = 0
        return False

    def cb_bar_hold(self, bar, place, way, by_screen):
        """The button is still held. The first time, start the repetition."""
        self.bar_timer = GLib.timeout_add(
            200 if by_screen else 30, self.cb_bar_repeat, bar, place, way, by_screen)
        return False

    def cb_bar_repeat(self, bar, place, way, by_screen):
        start, end = bar.get_slider_range()
        if place >= start if way < 0 else place <= end:
            self.bar_timer = 0
            return False  # the slider has come to the mouse pointer
        self.bar_step(way, by_screen, self.SLOW)
        return True

    def bar_step(self, way, by_screen, pixels):
        layout = self.layout
        if by_screen and layout.half:
            self.change(layout.turn, way)
        else:
            pixels = 0.9 * layout.height if by_screen else pixels
            self.change(layout.scroll, way * pixels / layout.scale)

    def cb_scroll(self, _area, event):
        found, across, down = event.get_scroll_deltas()
        if not found:
            across = {Gdk.ScrollDirection.LEFT: -1,
                      Gdk.ScrollDirection.RIGHT: 1}.get(event.direction, 0)
            down = {Gdk.ScrollDirection.UP: -1,
                    Gdk.ScrollDirection.DOWN: 1}.get(event.direction, 0)
        layout = self.layout
        if event.state & Gdk.ModifierType.CONTROL_MASK:
            if down:
                self.change(layout.zoom_by, -1 if down > 0 else 1)
            return True
        if across:
            layout.move_to(layout.offset, layout.side + across * self.STEP / layout.scale)
        if down:
            layout.scroll(down * self.STEP / layout.scale)
        self.refresh()
        return True

    def cb_key(self, _area, event):
        layout = self.layout
        if event.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            if event.state & Gdk.ModifierType.CONTROL_MASK:
                name = (Gdk.keyval_name(event.keyval) or "").lower()
                if name == "c" and layout.marked:
                    self.copy()
                    return True
                if name == "a":
                    self.change(layout.mark_page)
                    return True
            return False
        step, screen = self.STEP / layout.scale, 0.9 * layout.height / layout.scale
        action = {
            "Down": (layout.scroll, step), "Up": (layout.scroll, -step),
            "Page_Down": (layout.scroll, screen), "Page_Up": (layout.scroll, -screen),
            # The names of these keys on the number pad
            "Next": (layout.scroll, screen), "Prior": (layout.scroll, -screen),
            "space": (layout.scroll, screen),
            "Home": (layout.go, 0),
            "End": (layout.go, len(layout.document) - 1, layout.total),
            "Left": (layout.move_to, layout.offset, layout.side - step),
            "Right": (layout.move_to, layout.offset, layout.side + step),
        }.get((Gdk.keyval_name(event.keyval) or "").replace("KP_", ""))
        if action is None:
            return False
        if layout.half and action[0] == layout.scroll and abs(action[1]) == screen:
            action = layout.turn, (1 if action[1] > 0 else -1)
        self.change(*action)
        return True

    def cb_press(self, area, event):
        area.grab_focus()
        self.emit("pressed")
        layout = self.layout
        if event.button == 3:
            (self.menu_hook or self.show_menu)(event)
        elif event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS:
            self.anchor = self.pressed = None
            layout.mark_word(event.x, event.y)
            area.queue_draw()
        elif event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            spot = layout.letter_at(event.x, event.y)
            if event.state & Gdk.ModifierType.SHIFT_MASK and layout.marked:
                layout.marked = layout.marked[0], spot
                self.anchor = self.pressed = None
            else:
                # An empty selection: the start for a Shift+click
                layout.marked = spot, spot
                self.anchor = event.x, event.y, spot
                self.pressed = layout.link_at(event.x, event.y)
            area.queue_draw()
        return True

    def cb_release(self, _area, event):
        if event.button != 1:
            return True
        found, dragged = self.layout.link_at(event.x, event.y), self.dragging
        pressed, self.pressed, self.anchor = self.pressed, None, None
        self.dragging = False
        if found and found == pressed and not dragged:
            self.emit("link-clicked", *found)
        return True

    def drag(self, area, x, y):
        """Select the text from where the button went down to here."""
        start_x, start_y, spot = self.anchor
        if not self.dragging:
            if not area.drag_check_threshold(int(start_x), int(start_y), int(x), int(y)):
                return
            self.dragging = True
        self.pointer = x, y
        self.layout.marked = spot, self.layout.letter_at(x, y)
        area.queue_draw()
        if not self.timer and not 0 <= y <= self.layout.height:
            self.timer = GLib.timeout_add(50, self.cb_edge)

    def cb_edge(self):
        """Scroll while the mouse is dragged above or below the window."""
        (x, y), layout = self.pointer, self.layout
        if not self.dragging or 0 <= y <= layout.height or not self.area.get_mapped():
            self.timer = 0
            return False
        past = y if y < 0 else y - layout.height
        self.change(layout.move_to, layout.offset + min(max(past, -40), 40) / layout.scale)
        layout.marked = self.anchor[2], layout.letter_at(x, y)
        return True

    def copy(self, text=None):
        """Copy the selected text, or the text given, to the clipboard."""
        text = text or self.layout.marked_text()
        if text:
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(text, -1)
            clipboard.store()

    def show_menu(self, event):
        found = self.layout.link_at(event.x, event.y)
        self.menu = Gtk.Menu()
        item = Gtk.MenuItem(label=_("Copy"))
        item.set_sensitive(bool(self.layout.marked_text()))
        item.connect("activate", lambda _item: self.copy())
        self.menu.append(item)
        if found and found[1].address:
            item = Gtk.MenuItem(label=_("Copy the link address"))
            item.connect("activate", lambda _item: self.copy(found[1].address))
            self.menu.append(item)
        item = Gtk.MenuItem(label=_("Select the text of this page"))
        item.connect("activate", lambda _item: self.change(self.layout.mark_page))
        self.menu.append(item)
        page, _across, down = self.layout.spot_at(event.x, event.y)
        more = self.more_items(page, down) if self.more_items else ()
        if more:
            self.menu.append(Gtk.SeparatorMenuItem())
        for label, callback in more:
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _item, call=callback: call())
            self.menu.append(item)
        self.menu.attach_to_widget(self.area, None)
        self.menu.show_all()
        self.menu.popup_at_pointer(event)

    def cb_motion(self, area, event):
        if self.anchor and event.state & Gdk.ModifierType.BUTTON1_MASK:
            self.drag(area, event.x, event.y)
            if self.dragging:
                return True
        found = self.layout.link_at(event.x, event.y)
        window = area.get_window()
        if window:
            shape = ("pointer" if found else
                     "text" if self.layout.on_text(event.x, event.y) else None)
            window.set_cursor(shape and Gdk.Cursor.new_from_name(area.get_display(), shape))
        text = None
        if found:
            text = self.describe(*found) if self.describe else found[1].address
        elif self.describe_spot:
            text = self.describe_spot(event.x, event.y)
        area.set_tooltip_text(text)
        return False


class EngineDownload(Gtk.Box):
    """The button that downloads PDFium, with a line of text above it.

    ready: PDFium is on this computer now, and loaded
    """

    __gsignals__ = {"ready": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, text):
        Gtk.Box.__init__(self, orientation=Gtk.Orientation.VERTICAL, spacing=8,
                         border_width=12, valign=Gtk.Align.START)
        self.label = Gtk.Label(label=text, wrap=True, xalign=0)
        self.button = Gtk.Button(label=_("Download the PDF reader (4 MB)"),
                                 halign=Gtk.Align.START)
        self.button.connect("clicked", self.cb_download)
        self.pack_start(self.label, False, False, 0)
        self.pack_start(self.button, False, False, 0)
        self.show_all()

    def cb_download(self, button):
        """In the background, so Gramps does not freeze."""
        button.set_sensitive(False)
        show_text(self.label, _("Downloading the PDF reader..."))

        def work():
            try:
                OfflineHelpEngine.download_engine()
                problem = OfflineHelpEngine.load_engine()
            except Exception as err:  # pylint: disable=broad-except
                LOG.warning("Cannot download the PDF reader: %s", err)
                problem = OfflineHelpEngine.explain(err)
            GLib.idle_add(done, problem)

        def done(problem):
            button.set_sensitive(True)
            if problem:
                LOG.warning("PDF engine: %s", problem)
                show_text(self.label, _("The PDF reader could not be added. %s") % problem,
                          error=True)
            else:
                self.emit("ready")
            return False

        threading.Thread(target=work, daemon=True).start()


PRINT_SCALE = 300 / 72  # pixels a point: 300 dots an inch


def print_document(document, name, parent, done):
    """Print an OfflineHelpEngine.Document with the print dialog of GTK. A page larger
    than the paper is made to fit. done(error) is called at the end; error
    is None, or the text of the problem."""
    operation = Gtk.PrintOperation(n_pages=len(document), job_name=name,
                                   use_full_page=True, unit=Gtk.Unit.POINTS)

    def cb_setup(_operation, _context, number, setup):
        width, height = document.sizes[number]
        setup.set_orientation(Gtk.PageOrientation.LANDSCAPE if width > height
                              else Gtk.PageOrientation.PORTRAIT)

    def cb_draw(_operation, context, number):
        draw_print_page(document, number, context.get_cairo_context(),
                        context.get_width(), context.get_height())

    def cb_done(operation, result):
        error = None
        if result == Gtk.PrintOperationResult.ERROR:
            try:
                operation.get_error()
                error = _("unknown error")
            except GLib.Error as err:
                error = err.message
        done(error)

    operation.connect("request-page-setup", cb_setup)
    operation.connect("draw-page", cb_draw)
    operation.connect("done", cb_done)
    try:
        operation.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent)
    except GLib.Error as err:
        done(err.message)


def draw_print_page(document, number, context, paper_width, paper_height):
    """Draw a page in the middle of the paper, in its own size when it fits."""
    width, height = document.sizes[number]
    scale = min(1, paper_width / width, paper_height / height)
    context.translate((paper_width - width * scale) / 2,
                      (paper_height - height * scale) / 2)
    context.scale(scale / PRINT_SCALE, scale / PRINT_SCALE)
    context.set_source_surface(document.picture(number, PRINT_SCALE), 0, 0)
    context.paint()
