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
# along with this program; if not, see <https://www.gnu.org/licenses/>.
#
"""
The signs on the buttons for the zoom and the table of contents.

The icons of the theme for these are small and white on black. These are
larger, and plain lines in the color of the text, so they follow the theme.
"""

from gi.repository import Gtk


def draw(cr, sign, width, height):
    """Draw a sign in the middle of this room, with the color that is set.
    out: a minus. in: a plus. fit: an arrow both ways between two edges.
    left, right: a triangle that fills the width."""
    cr.set_line_cap(1)  # round
    cr.set_line_join(1)
    x, y = width / 2, height / 2
    if sign in ("left", "right"):
        # Taller than wide: the button is a narrow one
        way = 1 if sign == "right" else -1
        half = width / 2 - 0.5
        cr.move_to(x - way * half, y - 2 * half)
        cr.line_to(x + way * half, y)
        cr.line_to(x - way * half, y + 2 * half)
        cr.close_path()
        cr.fill()
        return
    size = min(width, height) / 2 - 2
    cr.set_line_width(max(2, size / 4))
    if sign in ("out", "in"):
        cr.move_to(x - size, y)
        cr.line_to(x + size, y)
        if sign == "in":
            cr.move_to(x, y - size)
            cr.line_to(x, y + size)
    else:
        for way in (-1, 1):
            cr.move_to(x + way * size, y - size * 0.8)
            cr.line_to(x + way * size, y + size * 0.8)
            tip = x + way * size * 0.62
            cr.move_to(x, y)
            cr.line_to(tip, y)
            cr.move_to(tip - way * size * 0.32, y - size * 0.32)
            cr.line_to(tip, y)
            cr.line_to(tip - way * size * 0.32, y + size * 0.32)
    cr.stroke()


def new_sign(sign, width, height):
    """A widget for in a button. Change its sign with set_sign()."""
    area = Gtk.DrawingArea()
    area.set_size_request(width, height)
    area.sign = sign
    area.connect("draw", cb_draw)
    return area


def set_sign(area, sign):
    area.sign = sign
    area.queue_draw()


def cb_draw(area, cr):
    # Also gray when the button cannot be used
    color = area.get_style_context().get_color(area.get_state_flags())
    cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
    draw(cr, area.sign, area.get_allocated_width(), area.get_allocated_height())
    return False
