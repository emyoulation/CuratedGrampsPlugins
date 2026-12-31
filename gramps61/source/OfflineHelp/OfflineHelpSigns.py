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

import math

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


def cb_draw(area, cr, draw=draw):
    # Also gray when the button cannot be used
    color = area.get_style_context().get_color(area.get_state_flags())
    cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
    draw(cr, area.sign, area.get_allocated_width(), area.get_allocated_height())
    return False


# -------------------------------------------------------------------------
# Flags. As text (emoji) they are only two letters on Windows, so they are
# drawn. The regions are those that Gramps has for these languages.
# -------------------------------------------------------------------------
WHITE, RED = "ffffff", "d52b1e"
# Whether the bands stand upright, and their colors
BANDS = {
    "de": (False, ("000000", "dd0000", "ffce00")),
    "fr": (True, ("0055a4", WHITE, "ef4135")),
    "nl": (False, ("ae1c28", WHITE, "21468b")),
    "ru": (False, (WHITE, "0039a6", RED)),
}


def set_color(cr, color):
    cr.set_source_rgb(*(int(color[n:n + 2], 16) / 255 for n in (0, 2, 4)))


def draw_flag(cr, lang, width, height):
    """Draw the flag for a language, 3 wide and 2 high, in the middle of this
    room. A language without one gets its code. The color that is set is
    that of the text."""
    text = cr.get_source()
    high = min(height, width * 2 / 3)
    wide = high * 1.5
    cr.save()
    cr.translate((width - wide) / 2, (height - high) / 2)

    def box(color, x, y, w, h):
        set_color(cr, color)
        cr.rectangle(x * wide, y * high, w * wide, h * high)
        cr.fill()
    if lang in BANDS:
        upright, colors = BANDS[lang]
        for number, color in enumerate(colors):
            # Up to the far edge, so no line shows between two bands
            at = number / 3
            box(color, *((at, 0, 1 - at, 1) if upright else (0, at, 1, 1 - at)))
    elif lang == "en":
        for number in range(13):
            box(WHITE if number % 2 else "b22234", 0, number / 13, 1, 1 - number / 13)
        box("3c3b6e", 0, 0, 0.42, 7 / 13)
        set_color(cr, WHITE)
        for row in range(3):  # 50 stars would be a blur at this size
            for column in range(4):
                cr.arc((0.06 + column * 0.1) * wide, (0.1 + row * 0.17) * high,
                       high * 0.035, 0, 2 * math.pi)
                cr.fill()
    elif lang == "he":
        box(WHITE, 0, 0, 1, 1)
        box("0038b8", 0, 0.1, 1, 0.15)
        box("0038b8", 0, 0.75, 1, 0.15)
        cr.set_line_width(max(1, high * 0.05))
        for start in (90, 270):
            for corner in range(3):
                angle = math.radians(start + corner * 120)
                cr.line_to(wide / 2 + math.cos(angle) * high * 0.2,
                           high / 2 + math.sin(angle) * high * 0.2)
            cr.close_path()
            cr.stroke()
    else:
        cr.set_source(text)
        cr.set_font_size(high * 0.8)
        code = lang[:2].upper()
        size = cr.text_extents(code)
        cr.move_to((wide - size.width) / 2 - size.x_bearing,
                   (high - size.height) / 2 - size.y_bearing)
        cr.show_text(code)
        cr.restore()
        return
    # An edge, or white would run into the title bar
    cr.set_source_rgb(0.45, 0.45, 0.45)
    cr.set_line_width(1)
    cr.rectangle(0.5, 0.5, wide - 1, high - 1)
    cr.stroke()
    cr.restore()


def new_flag(width, height):
    """A widget for in a button. Change its language with set_sign()."""
    area = Gtk.DrawingArea()
    area.set_size_request(width, height)
    area.sign = ""
    area.connect("draw", cb_draw, draw_flag)
    return area
