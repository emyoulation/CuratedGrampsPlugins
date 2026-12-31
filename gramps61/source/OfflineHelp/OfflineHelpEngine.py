# A copy of PDFtools/PdfEngine/PdfEngine.py, made by tools/copy_engine.py.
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
PDF Engine: shows PDF files in Gramps, the same way on every system.

It uses PDFium, the engine of the Chrome browser, through the Python module
pypdfium2. The Evince library of Linux is not in the Gramps packages for
Windows and macOS.

There is no GTK in this file, so all of it can be tested without a window.
OfflineHelpPages.py has the widget. Heights are in points, measured from the top of
the page. Pages count from 0.
"""

import bisect
import collections
import ctypes
import errno
import hashlib
import http.client
import importlib
import io
import os
import platform
import re
import shutil
import socket
import ssl
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.request
import zipfile

import cairo

from gramps.gen.const import GRAMPS_LOCALE as glocale, LIB_PATH

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

if LIB_PATH not in sys.path:
    sys.path.append(LIB_PATH)

pdfium = raw = None  # set by load_engine()

# -------------------------------------------------------------------------
# Getting the engine. Gramps would install a module with pip, but its
# packages for Windows and macOS may have no usable pip. A wheel is a ZIP
# file, so it is enough to unpack the right one. The version and the
# checksums are fixed here: any other file is refused.
# -------------------------------------------------------------------------
ENGINE_VERSION = "5.16.1"
WHEEL_SITE = "https://files.pythonhosted.org/packages/"
WHEELS = {
    "mac-arm64": (
        "e1/5c/ae116b98fd9368374dd43ee57257ac6c27f722ecea6ca10287642b60bec0/pypdfium2-5.16.1-py3-none-macosx_13_0_arm64.whl",
        "246cf71341f33834457aa06832d7814764848cbc8ebd3ca846931cb7c00215e9"),
    "mac-x86_64": (
        "b6/cf/d67dbbad674abf2e448116894ae8fe329294d7fb84450012c4021dd24e64/pypdfium2-5.16.1-py3-none-macosx_13_0_x86_64.whl",
        "b2fd874c439ec9118c63520b7c6ac46fad4e161d0193698e55e077e9d4f3ddc5"),
    "linux-aarch64": (
        "fa/93/101c80a8f2b543078d65321a0ccc3f4ce97f7d1f9d19cdf3f1de02085221/pypdfium2-5.16.1-py3-none-manylinux_2_17_aarch64.manylinux2014_aarch64.whl",
        "79cdfe0c2eb9c51748742f644530493199f7e3714a4eff906e895ac2b7c447cc"),
    "linux-x86_64": (
        "b9/53/cd274fdf1992f05bfd748f9b59748857367bb7782f4105ad18d867464b0d/pypdfium2-5.16.1-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
        "d0267f03985910f8e43e7b59047a8e89a26c64d842c7f30e3328f560edcb2f98"),
    "win-amd64": (
        "27/50/73023b28115d518e2e6a5b8f55e597bc6f64302bedc0fb80abb90fbe2e1c/pypdfium2-5.16.1-py3-none-win_amd64.whl",
        "90e3484ee3eec10daddf2d1509e7d7bd06e845437b76941e870720633df13391"),
    "win-arm64": (
        "cf/23/cbb214a7da642a325eeddd03690da9975ccab79a379bab7ee820c1d96152/pypdfium2-5.16.1-py3-none-win_arm64.whl",
        "10752356c7b1a3921bb0ab47a123cebc9e28e54fe178d70ac2ccb901e2c75b59"),
}
FOLDERS = ("pypdfium2", "pypdfium2_raw", "pypdfium2_cfg",
           "pypdfium2-%s.dist-info" % ENGINE_VERSION)


def system_key(system=None, machine=None):
    """The key of WHEELS for this computer, or for the one described."""
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    arm = machine in ("arm64", "aarch64")
    if system == "win32":
        return "win-arm64" if arm else "win-amd64"
    if system == "darwin":
        return "mac-arm64" if arm else "mac-x86_64"
    return "%s-%s" % (system, "aarch64" if arm else machine)


def load_engine():
    """Import the engine. Returns "" or the reason why it cannot be used."""
    global pdfium, raw
    if pdfium is None:
        # Python remembers which folders were not there. On a new computer
        # that is the folder that the engine was just downloaded to.
        importlib.invalidate_caches()
    try:
        import pypdfium2
        import pypdfium2.raw as pypdfium2_raw
    except Exception as err:  # pylint: disable=broad-except
        # Not only ImportError: a library for another system raises OSError
        return str(err) or err.__class__.__name__
    pdfium, raw = pypdfium2, pypdfium2_raw
    return ""


def fetch(address):
    with urllib.request.urlopen(address, timeout=60) as reply:
        return reply.read()


def explain(err):
    """What went wrong with a download, in words for the person. The log has
    the words of Python."""
    reason = getattr(err, "reason", err)  # URLError wraps the real one
    if isinstance(err, urllib.error.HTTPError):
        if err.code in (404, 410):
            return _("The website no longer has this file. Look for an update of the addon.")
        return _("The website has a problem (error %d). Try again later.") % err.code
    if isinstance(reason, socket.gaierror):
        return _("Gramps could not reach the internet. Check your connection, "
                 "and then try again.")
    if isinstance(reason, ssl.SSLCertVerificationError):
        return _("Gramps could not make a secure connection to the website. Check "
                 "the date and time of your computer, and then try again.")
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return _("The website took too long to answer. Try again later.")
    if isinstance(reason, PermissionError):
        return _("Gramps is not allowed to write in this folder: %s") % (
            os.path.dirname(reason.filename or "") or reason.filename)
    if getattr(reason, "errno", None) == errno.ENOSPC:
        return _("There is not enough space on the disk.")
    if isinstance(err, urllib.error.URLError):
        return _("Gramps could not connect to the website. Check your internet "
                 "connection, or try again later.")
    if isinstance(reason, (ConnectionError, http.client.HTTPException)):
        return _("The connection was lost. Try again.")
    return str(err) or err.__class__.__name__


def download_engine(folder=LIB_PATH, key=None, get=fetch):
    """Download the engine for this computer and unpack it in folder.
    Raises OSError or ValueError with a message when that is not possible."""
    key = key or system_key()
    if key not in WHEELS:
        raise ValueError(_("There is no PDF reader for this kind of computer (%s).") % key)
    address, checksum = WHEELS[key]
    data = get(WHEEL_SITE + address)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError(_("The file was damaged on the way. Try again."))
    os.makedirs(folder, exist_ok=True)
    # Unpack beside the goal first, so a failure leaves nothing half done
    with tempfile.TemporaryDirectory(dir=folder) as work:
        with zipfile.ZipFile(io.BytesIO(data)) as wheel:
            for name in wheel.namelist():
                if name.split("/")[0] in FOLDERS and ".." not in name.split("/"):
                    wheel.extract(name, work)
        for name in os.listdir(work):
            goal = os.path.join(folder, name)
            if os.path.isdir(goal):
                shutil.rmtree(goal)
            shutil.move(os.path.join(work, name), goal)


# -------------------------------------------------------------------------
# A document
# -------------------------------------------------------------------------
# A link: its box on the page (left, top, right, bottom), and either a place
# in the PDF, (page, top), or the address of a web page
Link = collections.namedtuple("Link", "box place address")


class Document:
    """A PDF file."""

    def __init__(self, path):
        self.pdf = pdfium.PdfDocument(path)
        self.sizes = [self.pdf.get_page_size(n) for n in range(len(self.pdf))]
        self.boxes = collections.OrderedDict()  # see letters()

    def close(self):
        self.pdf.close()

    def __len__(self):
        return len(self.sizes)

    def page(self, number):
        """The page object of pypdfium2."""
        return self.pdf[number]

    def outline(self):
        """(page, box) to draw a frame around, or None. A form gives the box
        that is being typed in."""
        return None

    def _place(self, dest):
        page = raw.FPDFDest_GetDestPageIndex(self.pdf.raw, dest) if dest else -1
        if not 0 <= page < len(self):
            return None
        flags = [ctypes.c_int() for _n in range(3)]
        spot = [ctypes.c_float() for _n in range(3)]
        found = raw.FPDFDest_GetLocationInPage(
            dest, *(ctypes.byref(item) for item in flags + spot))
        if not found or not flags[1].value:
            return page, 0.0
        return page, max(0.0, self.sizes[page][1] - spot[1].value)

    def place(self, name):
        """(page, top) of a named anchor, or None."""
        return self._place(raw.FPDF_GetNamedDestByName(self.pdf.raw, name.encode("utf-8")))

    def chapters(self):
        """[(title, page, top)] of the outermost bookmarks."""
        result = []
        for item in self.pdf.get_toc(max_depth=1):
            dest = item.get_dest()
            place = self._place(dest.raw) if dest else None
            if place:
                result.append((item.get_title(),) + place)
        return result

    def links(self, number):
        """The links of a page that can be clicked."""
        result = []
        height = self.sizes[number][1]
        page = self.page(number)
        position, link = ctypes.c_int(0), raw.FPDF_LINK()
        while raw.FPDFLink_Enumerate(page.raw, ctypes.byref(position), ctypes.byref(link)):
            box = raw.FS_RECTF()
            if not raw.FPDFLink_GetAnnotRect(link, ctypes.byref(box)):
                continue
            if box.right - box.left < 1 or abs(box.top - box.bottom) < 1:
                continue
            place, address = self._place(raw.FPDFLink_GetDest(self.pdf.raw, link)), None
            action = raw.FPDFLink_GetAction(link)
            if place is None and action and (
                    raw.FPDFAction_GetType(action) == raw.PDFACTION_URI):
                size = raw.FPDFAction_GetURIPath(self.pdf.raw, action, None, 0)
                text = ctypes.create_string_buffer(size)
                raw.FPDFAction_GetURIPath(self.pdf.raw, action, text, size)
                address = text.value.decode("utf-8", "replace")
            if place or address:
                high, low = max(box.top, box.bottom), min(box.top, box.bottom)
                result.append(Link((box.left, height - high, box.right, height - low),
                                   place, address))
        return result

    def letters(self, number):
        """[(index, left, top, right, bottom)] of the letters of a page. The
        boxes of a line have the full height of its font. The line breaks
        that PDFium adds have no box, and are left out."""
        if number not in self.boxes:
            page = self.page(number).get_textpage()
            height, result = self.sizes[number][1], []
            for index in range(page.count_chars()):
                left, low, right, high = page.get_charbox(index, loose=True)
                if right > left and high > low:
                    result.append((index, left, height - high, right, height - low))
            self.boxes[number] = result
            while len(self.boxes) > 8:
                self.boxes.popitem(last=False)
        return self.boxes[number]

    def is_empty_below(self, number, top, foot):
        """Whether a page has no text or picture between two heights."""
        if any(top < letter[2] < foot for letter in self.letters(number)):
            return False
        height = self.sizes[number][1]
        for item in self.page(number).get_objects(filter=(raw.FPDF_PAGEOBJ_IMAGE,)):
            low, high = item.get_bounds()[1::2]
            if top < height - (low + high) / 2 < foot:
                return False
        return True

    def count_letters(self, number):
        return self.page(number).get_textpage().count_chars()

    def text(self, number, start=0, end=None):
        """The text of a page, from one letter up to another."""
        page = self.page(number).get_textpage()
        end = page.count_chars() if end is None else end
        if end <= start:
            return ""
        text = page.get_text_range(start, end - start)
        # PDFium marks a word divided at the end of a line with U+FFFE or 2
        return (text.replace("\r\n", "\n").replace("\ufffe", "-")
                .replace("\x02", "-"))

    def picture(self, number, scale):
        """A page as a cairo surface, at scale pixels a point."""
        bitmap = self.page(number).render(scale=scale, prefer_bgrx=True)
        # A copy, because the memory of the bitmap belongs to PDFium. BGRx
        # is what cairo calls RGB24 on the processors that Gramps runs on.
        return cairo.ImageSurface.create_for_data(
            bytearray(bitmap.buffer), cairo.FORMAT_RGB24,
            bitmap.width, bitmap.height, bitmap.stride)


# -------------------------------------------------------------------------
# Searching the text
# -------------------------------------------------------------------------
Hit = collections.namedtuple("Hit", "page start end")  # letters start to end


class Search:
    """Finds words in a document, whatever their capitals and accents.

    PDFium needs about 2 seconds for the text of 500 pages, and has to be
    called from one thread. So the owner calls read_page() when Gramps is
    idle, until it returns False. find() searches the pages read so far.
    """

    _plain = {}  # letter: how it is compared
    QUOTES = re.compile("[\u201c\u201d\u201e\u00ab\u00bb]")  # the same as "

    def __init__(self, document):
        self.document = document
        self.pages = []  # (text, text to compare, the letter of each place)
        self.apart = False  # the last find() also looked for the words apart

    @classmethod
    def plain(cls, letter):
        """É -> e, ß -> ss; a space for every kind of space."""
        if letter not in cls._plain:
            parts = unicodedata.normalize("NFKD", letter)
            cls._plain[letter] = " " if letter.isspace() else "".join(
                part for part in parts if not unicodedata.combining(part)).casefold()
        return cls._plain[letter]

    def words(self, text):
        """What a person typed, ready to compare."""
        return " ".join("".join(self.plain(letter) for letter in text).split())

    def parts(self, text):
        """[(word, starts, ends)] of what a person typed. A space before the
        first word means that a word has to start there, and a space after
        the last one that a word has to end there: "CLI " is not in click.
        What is in quotes is one phrase, with the same rule for a space at
        its start or end: "family tree" is in family trees, and
        "family tree " is not."""
        text = self.QUOTES.sub('"', text)
        if '"' in text:
            found = [(self.words(phrase or word), phrase[:1].isspace(), phrase[-1:].isspace())
                     for phrase, word in re.findall(r'"([^"]*)"?|([^\s"]+)', text)]
            return [part for part in found if part[0]]
        words = self.words(text).split()
        return [(word, number == 0 and text[:1].isspace(),
                 number == len(words) - 1 and text[-1:].isspace())
                for number, word in enumerate(words)]

    def whole(self, text, parts):
        """The part that is all of the text as typed. None for a phrase in
        quotes with something next to it: those may be apart."""
        if len(parts) == 1:
            return parts[0]
        if '"' in self.QUOTES.sub('"', text):
            return None
        return self.words(text), parts[0][1], parts[-1][2]

    @staticmethod
    def spots(compare, word, starts, ends):
        """Where a word, or a few, are in a text to compare. Next to them
        may be a space or a mark such as a comma, where a word has to start
        or end."""
        at = compare.find(word)
        while at >= 0:
            end = at + len(word)
            if (starts and compare[at - 1:at].isalnum()) or (
                    ends and compare[end:end + 1].isalnum()):
                end = at + 1
            else:
                yield at
            at = compare.find(word, end)

    def has_all(self, compare, text):
        """Whether all the words that a person typed are in a text."""
        parts = self.parts(text)
        return bool(parts) and all(
            next(self.spots(compare, *part), None) is not None for part in parts)

    def has_whole(self, compare, text):
        """Whether what a person typed is in a text as typed."""
        parts = self.parts(text)
        whole = parts and self.whole(text, parts)
        return bool(whole) and next(self.spots(compare, *whole), None) is not None

    def read_page(self):
        """Read the next page. Returns False when all have been read."""
        if len(self.pages) >= len(self.document):
            return False
        self.pages.append(self.read(len(self.pages)))
        return len(self.pages) < len(self.document)

    def read(self, page):
        """(text, text to compare, the letter of each place) of a page."""
        if page < len(self.pages):
            return self.pages[page]
        text = self.document.page(page).get_textpage().get_text_range()
        # PDFium counts a letter above U+FFFF, here always an icon, as two
        text = re.sub("[\U00010000-\U0010ffff]", "  ", text)
        compare, places, divided = [], [], False
        for place, letter in enumerate(text):
            if letter in "\ufffe\x02\xad":  # a word divided at the end of a line
                divided = True
                continue
            plain = self.plain(letter)
            if plain == " " and (divided or not compare or compare[-1] == " "):
                continue
            divided = False
            compare.extend(plain)
            places.extend([place] * len(plain))
        return text, "".join(compare), places

    def find(self, text):
        """The Hits for a text as typed, in the order of the pages. Then, for
        a few words, the other pages that have all of them, one Hit each."""
        parts = self.parts(text)
        self.apart = False
        if not parts:
            return []
        result = [hit for page in range(len(self.pages)) for hit in self.on_page(page, text)]
        if len(parts) == 1:
            return result
        self.apart = True
        done = {hit.page for hit in result}
        for page, (_text, compare, places) in enumerate(self.pages):
            if page not in done and self.has_all(compare, text):
                # Mark the longest word: the one that says the most
                part = max(parts, key=lambda part: len(part[0]))
                word, at = part[0], next(self.spots(compare, *part))
                result.append(Hit(page, places[at], places[at + len(word) - 1] + 1))
        return result

    def on_page(self, page, text, apart=False):
        """The Hits for a text on one page, which may not have been read
        yet; apart: when it is not there, the Hits for each of its words."""
        _text, compare, places = self.read(page)
        parts, result = self.parts(text), []
        if not parts:
            return []
        whole = self.whole(text, parts)
        for part in ([whole] if whole else []) + (parts if apart else []):
            for at in self.spots(compare, *part):
                result.append(Hit(page, places[at], places[at + len(part[0]) - 1] + 1))
            if result and part == whole:
                break
        return result

    def in_heading(self, page, top, text):
        """The Hits for a text, or its words, in the heading at this height
        of a page: the first ones from there on."""
        heights = {letter[0]: letter[2] for letter in self.document.letters(page)}
        result = []
        for hit in self.on_page(page, text, True):
            word = self.words(self.read(page)[0][hit.start:hit.end])
            if heights.get(hit.start, -1) >= top - 6 and word not in [w for w, _ in result]:
                result.append((word, hit))
        return [hit for _word, hit in result]

    def around(self, hit, before=40, after=90):
        """The text (before, of, after) a Hit, on one line."""
        text = self.pages[hit.page][0]
        first, last = max(0, hit.start - before), hit.end + after
        parts = [re.sub(r"\s+", " ", re.sub("[\ufffe\x02\xad]\\s*", "", part)) for part in
                 (text[first:hit.start], text[hit.start:hit.end], text[hit.end:last])]
        if first and " " in parts[0]:
            parts[0] = "\u2026" + parts[0].split(" ", 1)[1]
        return tuple(parts)


# -------------------------------------------------------------------------
# The pages, one below the other
# -------------------------------------------------------------------------
class Layout:
    """Which part of the document is in a window of a given size.

    The position is kept in points from the top of the document, so it does
    not change with the zoom or the size of the window.
    """

    GAP = 8  # points between two pages
    KEEP = 8  # pictures of pages kept in memory
    ZOOMS = (0.5, 0.67, 0.8, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6)

    HALF = 0.53  # of the page: more than 0.5, so no line is cut in both halves

    def __init__(self, document, one_page=False, half=False):
        self.document = document
        self.starts, total = [], 0
        for _width, height in document.sizes:
            self.starts.append(total)
            total += height + self.GAP
        self.total = total - self.GAP
        self.broadest = max(size[0] for size in document.sizes)
        self.width = self.height = 1  # of the window, in pixels
        self.one_page = one_page  # stay on a page until it is turned
        self.half = half  # with one_page: show half of it, and turn halves
        self.zoom = None  # pixels a point; None: fit the window
        self.offset = 0.0  # the height at the top of the window
        self.side = 0.0  # points hidden at the left
        self.pictures = collections.OrderedDict()
        self.link_lists = {}
        # The selected text, from one (page, letter) to another; the second
        # may be the earlier one
        self.marked = None
        # The text that a search has found
        self.finder = None  # page: [Hit] to color on that page
        self.found = {}  # page: the boxes of its Hits
        self.current = []  # the Hits of the place the search is at

    # -- sizes ------------------------------------------------------------
    @property
    def page(self):
        """The page at the top of the window."""
        return max(0, bisect.bisect_right(self.starts, self.offset + 1) - 1)

    @property
    def scale(self):
        if self.zoom:
            return self.zoom
        if self.one_page:
            width, height = self.document.sizes[self.page]
            if self.half:
                height *= self.HALF
            return max(0.1, min(self.width / width, self.height / height))
        return max(0.1, self.width / self.broadest)

    def limits(self):
        """(lowest, highest) position: in the whole document, or the page."""
        low, high = 0, self.total
        if self.one_page:
            low = self.starts[self.page]
            high = low + self.document.sizes[self.page][1]
        return low, max(low, high - self.height / self.scale)

    def side_limit(self):
        """How far the pages can move to the left."""
        width = self.document.sizes[self.page][0] if self.one_page else self.broadest
        return max(0, width - self.width / self.scale)

    def move_to(self, offset, side=None):
        low, high = self.limits()
        self.offset = min(max(offset, low), high)
        self.side = min(max(self.side if side is None else side, 0), self.side_limit())

    # -- going somewhere --------------------------------------------------
    def go(self, page, top=0.0):
        """Put a height of a page at the top of the window."""
        page = min(max(page, 0), len(self.document) - 1)
        self.offset = self.starts[page]  # first, because limits() needs it
        self.move_to(self.starts[page] + max(0, top - 8))

    def turn(self, step):
        """Go to the next (1) or previous (-1) page, or half of a page."""
        if self.one_page and self.half:
            low, high = self.limits()
            part = self.document.sizes[self.page][1] / 2
            if step > 0 and self.offset < high - 0.5:
                self.move_to(self.offset + part)
                return
            if step < 0 and self.offset > low + 0.5:
                self.move_to(self.offset - part)
                return
            if step < 0 and self.page > 0:
                self.go(self.page - 1)
                self.move_to(self.limits()[1])
                return
            if step > 0 and self.page + 1 == len(self.document):
                return
        self.go(self.page + step)

    def scroll(self, points):
        """Scroll; with one page at a time, turn the page at its end."""
        low, high = self.limits()
        if self.one_page and points > 0 and self.offset >= high - 0.5:
            if self.page + 1 < len(self.document):
                self.turn(1)
        elif self.one_page and points < 0 and self.offset <= low + 0.5:
            if self.page > 0:
                self.turn(-1)
                self.move_to(self.limits()[1])
        else:
            self.move_to(self.offset + points)

    def highlight(self, finder=None, current=()):
        """Color the text that a search has found. finder(page) gives the
        Hits of a page; current has the Hits of the place it is at."""
        self.finder, self.current, self.found = finder, list(current), {}

    def show_current(self):
        """Bring the place that the search is at into sight."""
        hit = self.current[0]
        boxes = self.boxes_of(*hit)
        self.go(hit.page, boxes[0][1] - 60 if boxes else 0)
        if boxes:
            self.show_box(hit.page, boxes[0])

    def found_boxes(self, page):
        """The boxes of all that the search has found on a page."""
        if self.finder is None:
            return []
        if page not in self.found:
            self.found[page] = [box for hit in self.finder(page)
                                for box in self.boxes_of(*hit)]
        return self.found[page]

    def match_at(self, x, y):
        """What the search has found at a spot in the window: "current" for
        the place it is at, "other", or "" for nothing."""
        if self.finder is None:
            return ""
        page, across, down = self.spot_at(x, y)

        def here(boxes):
            return any(left <= across <= right and top <= down <= bottom
                       for left, top, right, bottom in boxes)
        if here(box for hit in self.current if hit.page == page for box in self.boxes_of(*hit)):
            return "current"
        return "other" if here(self.found_boxes(page)) else ""

    def show_box(self, page, box, margin=24):
        """Scroll as little as needed to have a box of a page in sight."""
        if self.one_page and page != self.page:
            self.go(page)
        high, wide = self.height / self.scale, self.width / self.scale
        top, bottom = self.starts[page] + box[1], self.starts[page] + box[3]
        offset, side = self.offset, self.side
        if top - margin < offset:
            offset = top - margin
        elif bottom + margin > offset + high:
            offset = min(bottom + margin - high, top - margin)
        if box[0] - margin < side:
            side = box[0] - margin
        elif box[2] + margin > side + wide:
            side = min(box[2] + margin - wide, box[0] - margin)
        self.move_to(offset, side)

    def zoom_by(self, step):
        now = self.scale
        choice = ([zoom for zoom in self.ZOOMS if zoom > now * 1.02][:1] if step > 0
                  else [zoom for zoom in self.ZOOMS if zoom < now / 1.02][-1:])
        if choice:
            self.zoom = choice[0]
            self.move_to(self.offset)

    def fit(self):
        self.zoom = None
        self.move_to(self.offset, 0)

    def resize(self, width, height):
        self.width, self.height = max(1, width), max(1, height)
        self.move_to(self.offset)

    # -- drawing ----------------------------------------------------------
    def visible(self):
        """[(page, x, y)] of the pages in the window, in pixels."""
        scale, first, result = self.scale, self.page, []
        for page in range(first, len(self.document)):
            y = (self.starts[page] - self.offset) * scale
            if y >= self.height or (self.one_page and page != first):
                break
            width, height = (size * scale for size in self.document.sizes[page])
            x = max(0, (self.width - width) / 2) - self.side * scale
            if self.one_page:
                y += max(0, (self.height - height) / 2)
            result.append((page, round(x), round(y)))
        return result

    def picture(self, page, pixels):
        """The picture of a page, from memory when it was drawn before."""
        key = page, round(pixels, 4)
        if key in self.pictures:
            self.pictures.move_to_end(key)
        else:
            self.pictures[key] = self.document.picture(page, pixels)
            while len(self.pictures) > self.KEEP:
                self.pictures.popitem(last=False)
        return self.pictures[key]

    def draw(self, context, density=1):
        """Draw the window. density is the pixels of the screen for each
        pixel of GTK: 2 on many high resolution screens."""
        context.set_source_rgb(0.55, 0.55, 0.55)
        context.paint()
        for page, x, y in self.visible():
            surface = self.picture(page, self.scale * density)
            surface.set_device_scale(density, density)
            context.set_source_surface(surface, x, y)
            context.paint()
            self.draw_found(context, page, x, y)
            context.set_source_rgba(0.1, 0.4, 0.9, 0.35)
            self.add_boxes(context, self.marked_boxes(page), x, y)
            context.fill()
            outline = self.document.outline()
            if outline and outline[0] == page:
                left, top, right, bottom = (value * self.scale for value in outline[1])
                context.set_source_rgb(0.1, 0.4, 0.9)
                context.set_line_width(2)
                context.rectangle(x + left - 1, y + top - 1,
                                  right - left + 2, bottom - top + 2)
                context.stroke()

    def add_boxes(self, context, boxes, x, y):
        """Add boxes of a page to the path of cairo."""
        for left, top, right, bottom in boxes:
            context.rectangle(x + left * self.scale, y + top * self.scale,
                              (right - left) * self.scale, (bottom - top) * self.scale)

    def draw_found(self, context, page, x, y):
        """Yellow for all that the search has found; bright green for
        the place it is at."""
        current = [box for hit in self.current if hit.page == page
                   for box in self.boxes_of(*hit)]
        others = [box for box in self.found_boxes(page) if box not in current]
        context.save()
        context.set_operator(cairo.OPERATOR_MULTIPLY)  # the letters stay dark
        context.set_source_rgb(1, 0.92, 0.1)
        self.add_boxes(context, others, x, y)
        context.fill()
        context.set_source_rgb(0.35, 1, 0.3)
        self.add_boxes(context, current, x, y)
        context.fill()
        context.restore()

    def forget(self, pages):
        """Draw these pages anew: something on them changed."""
        for key in [key for key in self.pictures if key[0] in pages]:
            del self.pictures[key]

    # -- selecting text ---------------------------------------------------
    def spot_at(self, x, y):
        """(page, across, down) in points, of the page at or nearest to a
        spot in the window."""
        best = None
        for page, left, top in self.visible():
            bottom = top + self.document.sizes[page][1] * self.scale
            away = max(top - y, y - bottom, 0)
            if best is None or away < best[0]:
                best = away, (page, (x - left) / self.scale, (y - top) / self.scale)
        return best[1]

    def letter_at(self, x, y):
        """(page, letter): the place between two letters nearest to a spot
        in the window. Letter 5 is the place before the letter 5."""
        page, across, down = self.spot_at(x, y)
        letters = self.document.letters(page)
        if not letters:
            return page, 0
        index, left, _top, right, _bottom = min(letters, key=lambda box: (
            max(box[2] - down, down - box[4], 0), max(box[1] - across, across - box[3], 0)))
        return page, index + (across > (left + right) / 2)

    def on_text(self, x, y):
        """Whether there is a letter at a spot in the window."""
        page, across, down = self.spot_at(x, y)
        return any(box[1] <= across <= box[3] and box[2] <= down <= box[4]
                   for box in self.document.letters(page))

    def mark_word(self, x, y):
        """Select the word at a spot in the window."""
        page, across, down = self.spot_at(x, y)
        self.marked = None
        for index, left, top, right, bottom in self.document.letters(page):
            if left <= across <= right and top <= down <= bottom:
                break
        else:
            return
        text = [self.document.text(page, n, n + 1) for n in
                range(max(0, index - 60), index + 60)]
        here = index - max(0, index - 60)

        def in_word(place):
            return (0 <= place < len(text)
                    and (text[place].isalnum() or text[place] in ("_", "'", "\u2019")))

        first = last = here
        while in_word(here) and in_word(first - 1):
            first -= 1
        while in_word(here) and in_word(last + 1):
            last += 1
        self.marked = (page, index - here + first), (page, index - here + last + 1)

    def mark_page(self):
        """Select the text of the page at the top of the window."""
        page = self.page
        self.marked = (page, 0), (page, self.document.count_letters(page))

    def marked_part(self, page):
        """(start, end) of the selected letters of a page; end is None when
        all the rest of the page is selected."""
        if not self.marked:
            return 0, 0
        first, last = sorted(self.marked)
        if not first[0] <= page <= last[0]:
            return 0, 0
        return (first[1] if page == first[0] else 0,
                last[1] if page == last[0] else None)

    def marked_boxes(self, page):
        """The boxes to color for the selection."""
        return self.boxes_of(page, *self.marked_part(page))

    def boxes_of(self, page, start, end):
        """The boxes of some letters of a page, one for each run of them."""
        if end is not None and end <= start:
            return []
        result = []
        for index, left, top, right, bottom in self.document.letters(page):
            if index < start or (end is not None and index >= end):
                continue
            last = result[-1] if result else None
            if (last and abs(last[1] - top) < 1 and abs(last[3] - bottom) < 1
                    and -1 < left - last[2] < bottom - top):
                last[2] = max(last[2], right)
            else:
                result.append([left, top, right, bottom])
        return result

    def marked_text(self):
        """The selected text."""
        if not self.marked:
            return ""
        first, last = sorted(self.marked)
        return "\n".join(self.document.text(page, *self.marked_part(page))
                         for page in range(first[0], last[0] + 1)).strip("\n")

    def link_at(self, x, y):
        """(page, Link) at a spot in the window, or None."""
        for page, left, top in self.visible():
            across, down = (x - left) / self.scale, (y - top) / self.scale
            if page not in self.link_lists:
                self.link_lists[page] = self.document.links(page)
            for link in self.link_lists[page]:
                box = link.box
                if box[0] <= across <= box[2] and box[1] <= down <= box[3]:
                    return page, link
        return None
