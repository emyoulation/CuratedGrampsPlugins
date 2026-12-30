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
"""Finds the same place in the manual of another language.

The headings are translated, and a translation may lack some sections. What
stays the same is the order of the chapters and the numbers of the figures:
"Fig. 5.10" is "Abb. 5.10" in German. So within a chapter the figures are
the landmarks. Between them the headings are paired by place, level and text.
"""

import bisect
import difflib
import re

import OfflineHelpPlaces

CHAPTER = re.compile(r"(?:L\d+(?:-\d+)?|App-[A-Z]|Glossary)(?=-|$)")
# "Fig. 5.10" at the start of a line, in any language
FIGURE = re.compile(r"^\W*[^\W\d_]{1,12}\.?\s*((?:\d+|[A-Z])(?:\.\d+)+)(?!\d)", re.MULTILINE)


class Book:
    """What is needed of one manual. A place is a number here: the page,
    and as a fraction the height on it."""

    def __init__(self, path, document, anchors, places):
        self.path = path  # of the PDF
        self.document, self.anchors, self.places = document, anchors, places
        # A chapter that starts with the first line starts with the page
        self.starts = [self.number(page, 0 if top <= places.TOP else top)
                       for _title, page, top in places.chapters]

    def number(self, page, top):
        return page + top / self.document.sizes[page][1]

    def place(self, number):
        page = min(int(number), len(self.document) - 1)
        return page, (number - page) * self.document.sizes[page][1]

    def chapter_at(self, number):
        return max(0, bisect.bisect_right(self.starts, number + 0.001) - 1)

    def span(self, chapter):
        """(start, end) of a chapter."""
        after = self.starts[chapter + 1:chapter + 2] or [len(self.document)]
        return self.starts[chapter], after[0]

    def headings(self, chapter):
        """[(number, anchor, level, text)] of the headings of a chapter."""
        start, end = self.span(chapter)
        result = []
        for name, text, page in self.anchors.rows:
            if start - 1 <= page - 1 <= end and name != "top":
                place = self.places.of_name(name)
                if (place and start <= self.number(*place) < end
                        and CHAPTER.sub("", name)):  # not the chapter itself
                    result.append((self.number(*place), name,
                                   self.anchors.levels.get(name, 2), text))
        return sorted(result)

    def figures(self, chapter):
        """{number of the figure: [places]} in a chapter."""
        start, end = self.span(chapter)
        result = {}
        for page in range(int(start), min(int(end) + 1, len(self.document))):
            text = self.document.page(page).get_textpage().get_text_range()
            # PDFium counts a letter above U+FFFF, here always an icon, as two
            text = re.sub("[\U00010000-\U0010ffff]", "  ", text)
            found = list(FIGURE.finditer(text))
            if not found:
                continue
            tops = {letter[0]: letter[2] for letter in self.document.letters(page)}
            for match in found:
                number = self.number(page, tops.get(match.start(1), 0))
                if start <= number < end:
                    result.setdefault(match.group(1), []).append(number)
        return result


def in_order(pairs):
    """The longest row of pairs that go forward in both manuals."""
    pairs = sorted(set(pairs))
    best = []  # (length, index of the pair before)
    for index, (one, two) in enumerate(pairs):
        before = max((best[i] + (i,) for i in range(index)
                      if pairs[i][0] < one and pairs[i][1] < two), default=None)
        best.append((before[0] + 1, before[2]) if before else (1, None))
    result = []
    index = max(range(len(pairs)), key=lambda i: best[i][0], default=None)
    while index is not None:
        result.append(pairs[index])
        index = best[index][1]
    return result[::-1]


def between(pairs, number):
    """The place that belongs to number, going evenly from pair to pair."""
    index = min(max(bisect.bisect_right(pairs, (number, float("inf"))), 1), len(pairs) - 1)
    (one, two), (next_one, next_two) = pairs[index - 1:index + 1]
    part = (number - one) / (next_one - one) if next_one > one else 0
    return two + min(max(part, 0), 1) * (next_two - two)


def match_chapter(one, two, chapter):
    """[(place, place)] that belong together in a chapter of two Books, in
    order. The first is its start, and the last its end."""
    ends = list(zip(one.span(chapter), two.span(chapter)))
    figures, others = one.figures(chapter), two.figures(chapter)
    marks = in_order([(a, b) for name in figures for a in figures[name]
                      for b in others.get(name, [])])
    marks = in_order(marks + ends)
    left, right = one.headings(chapter), two.headings(chapter)

    # Pair the headings, in order, for the highest sum of likeness
    def likeness(head, other, guess):
        text = difflib.SequenceMatcher(None, OfflineHelpPlaces.plain(head[3]),
                                       OfflineHelpPlaces.plain(other[3])).ratio()
        return (0.6 * (head[2] == other[2]) + (2 * text if text > 0.55 else 0)
                - 2.0 * abs(guess - other[0]))

    table = [[0.0] * (len(right) + 1) for _ in range(len(left) + 1)]
    chosen = {}
    for i, head in enumerate(left, 1):
        guess = between(marks, head[0])
        for j, other in enumerate(right, 1):
            best = max(table[i - 1][j], table[i][j - 1])
            if abs(guess - other[0]) < 1.5:
                score = likeness(head, other, guess)
                if score > 0 and table[i - 1][j - 1] + score > best:
                    best = table[i - 1][j - 1] + score
                    chosen[i, j] = True
            table[i][j] = best
    pairs = []
    i, j = len(left), len(right)
    while i and j:
        if chosen.get((i, j)):
            i, j = i - 1, j - 1
            pairs.append((left[i][0], right[j][0]))
        elif table[i - 1][j] >= table[i][j - 1]:
            i -= 1
        else:
            j -= 1
    return in_order(marks + pairs)


_MATCHED = {}  # (file, file, chapter): the result of match_chapter


def same_place(one, two, page, top):
    """(page, top) in the second Book for a place in the first. None when
    the manuals do not have the same chapters."""
    if not one.starts or len(one.starts) != len(two.starts):
        return None
    number = one.number(page, top)
    if number < one.starts[0]:
        return two.place(number)
    chapter = one.chapter_at(number)
    # The terms of the glossary are in another order, but most have the same
    # name in all languages
    above = [heading for heading in one.headings(chapter) if heading[0] <= number + 0.002]
    if above and above[-1][1].startswith("Glossary-") and above[-1][1] in two.anchors.names:
        return two.places.of_name(above[-1][1])
    key = one.path, two.path, chapter
    if key not in _MATCHED:
        pairs = match_chapter(one, two, chapter)
        _MATCHED[key] = pairs
        _MATCHED[key[1], key[0], chapter] = [(b, a) for a, b in pairs]
    return two.place(between(_MATCHED[key], number))
