"""Native Cairo renderer for Contextual Family Trees (CFT type 3).

Layout uses normalized coordinates, with the origin at the lower left.
The Painter converts these coordinates to Cairo canvas coordinates. The same
drawing primitives serve preview, vector PDF, raster export and hit testing.
No Matplotlib, NumPy or external interpreter is required.
"""
from dataclasses import dataclass
from datetime import date
import math

MALE = '#c9e6ed'
FEMALE = '#ffa5a5'
INK = '#303030'
STROKE = '#555555'
UNION_LINE_WEIGHT = .9
UNION_MIN_WIDTH = .82
ASPECT = 1.618

# Shared visual preferences; export has a separate font-size setting.
DEFAULT_OPTIONS = {
    'font_factor': 1.0, 'title_font_factor': 1.3, 'name_length': 7, 'line_factor': 1.0,
    'arrow_return_clearance': 1.0,
    'arrow_curvature': 1.0, 'long_arrow_curvature': 1.0, 'arrowhead_factor': 1.0, 'ring_alpha': .45, 'missing_dot_factor': 1.0,
    'show_title': True, 'show_footer': True, 'show_dates': True, 'show_ages': True,
    'annotation': '', 'annotation_anchor_x': 1.5, 'annotation_anchor_y': 75.,
    'annotation_font_factor': 1.0,
    'annotation_width': 30,
    'multiple_marriages': True, 'show_interaction_hints': True, 'max_age': 95,
    'auto_couple_span': True, 'couple_time_span': 100,
    'male_color': MALE, 'female_color': FEMALE,
    'unknown_color': '#ffffff', 'background_color': '#ffffff',
}

OPTION_RANGES = {
    'font_factor': (.5, 2.0), 'title_font_factor': (.5, 2.0), 'name_length': (4, 30),
    'arrow_return_clearance': (.5, 2.5),
    'line_factor': (.5, 3.0), 'arrow_curvature': (0., 2.5), 'long_arrow_curvature': (0., 2.5), 'arrowhead_factor': (.3, 2.0),
    'ring_alpha': (0., 1.), 'missing_dot_factor': (.25, 2.), 'max_age': (65, 130),
    'couple_time_span': (100, 250), 'annotation_font_factor': (.5, 2.),
    'annotation_width': (10, 50),
    'annotation_anchor_x': (0., 100.), 'annotation_anchor_y': (0., 100.),
}


def visual_options(raw=None):
    """Merge and validate persisted visual preferences against supported ranges."""
    result = DEFAULT_OPTIONS.copy()
    if not isinstance(raw, dict):
        return result
    for key, (lo, hi) in OPTION_RANGES.items():
        try:
            n = float(raw.get(key, result[key]))
            if math.isfinite(n):
                result[key] = int(max(lo, min(hi, n))) if key in ('name_length', 'max_age', 'couple_time_span', 'annotation_width') else max(lo, min(hi, n))
        except (TypeError, ValueError):
            pass
    # Existing preferences retain their previous curvature on both link classes.
    if 'long_arrow_curvature' not in raw:
        result['long_arrow_curvature'] = result['arrow_curvature']
    for key in ('show_title', 'show_footer', 'show_dates', 'show_ages', 'multiple_marriages', 'show_interaction_hints', 'auto_couple_span'):
        if isinstance(raw.get(key), bool):
            result[key] = raw[key]
    if isinstance(raw.get('annotation'), str):
        result['annotation'] = raw['annotation']
    # Migrate the old right-corner selection without discarding the note.
    if 'annotation_anchor_x' not in raw and raw.get('annotation_position') == 'right':
        result['annotation_anchor_x'] = 98.5 - result['annotation_width']
    for key in ('male_color', 'female_color', 'unknown_color', 'background_color'):
        value = raw.get(key)
        if isinstance(value, str) and len(value) == 7 and value.startswith('#'):
            try:
                int(value[1:], 16)
                if all(c in '0123456789abcdefABCDEF' for c in value[1:]):
                    result[key] = value.lower()
            except ValueError:
                pass
    return result


@ dataclass(frozen=True)
class Position:
    """Normalized position of a couple in a binary generation slot."""
    row: int
    generation: int
    x: float
    y: float

@ dataclass(frozen=True)
class Layout:
    """Base glyph dimensions and generation-specific couple widths."""
    positions: tuple
    box_width: float
    box_height: float
    max_children: int
    max_age: int

    def width_at(self, generation):
        """Reserve more label space near the root, without changing heights."""
        return self.box_width * {0: 1.5, 1: 1.25}.get(generation, 1.0)


def number(row, key):
    """Read a finite numeric field from a preprocessed couple row."""
    try:
        v = float(row.get(key))
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def layout_for(rows, n, options=None):
    """Lay out binary slots using one shared temporal scale for all couples.

    Automatic mode preserves the original lifespan-based scale. Manual
    mode sets the years represented by the reference box height; it does
    not clip lifespans or change the genealogical estimates.
    """
    if not 2 <= n <= 7 or len(rows) != 2 ** (n + 1) - 1:
        raise ValueError('Expected complete binary slots with an auxiliary generation.')
    if any(r.get('id') != i + 1 for i, r in enumerate(rows)):
        raise ValueError('Non-consecutive binary slots.')
    h = min(.25, .975 / n)
    w = min(.08, .975 / 2 ** (n - 1) - .002) * (1.4 if n <= 4 else 1.)
    ys = [.25 if n < 4 else .20 if n == 4 else .15 if n == 5 else .10]
    for g in range(1, n + 1):
        if g == 1:
            y = .20 if n > 5 else .25 if n == 5 else ys[-1] + h * (.5 if n == 4 else 1.25)
        else:
            y = ys[-1] + h
        ys.append(y)
    pos = []
    for i in range(len(rows)):
        g = (i + 1).bit_length() - 1
        k = i - (2 ** g - 1)
        pos.append(Position(i, g, (k + .5) / 2 ** g, ys[g]))
    # Preserve the standalone minimum of 10 child positions, but accommodate
    # large sibships at every displayed depth rather than clipping them.
    max_children = max([10] + [int(number(r, 'filhos') or 0) for r in rows])
    ages = []
    for r in rows:
        for s in ('h', 'm'):
            b, d = number(r, 'nasc_' + s), number(r, 'last_' + s)
            if b is not None and d is not None:
                ages.append(d - b)
    max_age = max(100, 10 * math.ceil(max(ages, default=100) / 10))
    opts = visual_options(options)
    if not opts['auto_couple_span']:
        max_age = opts['couple_time_span']
    return Layout(tuple(pos), w, h, max_children, max_age)


def couple_key(row):
    """Identify a complete pair so repeated couples can be drawn once."""
    return (row['id_h'], row['id_m']) if row.get('id_h') and row.get('id_m') else None


def year_text(year, certain, living=False, current_year=None):
    """Format a year with its certainty marker; omit the living endpoint."""
    if year is None or (living and int(year) == current_year):
        return ''
    if certain == 'n':
        return '?'
    return {'e': '~', 'a': '<', 'd': '>'}.get(certain, '') + str(int(year))


def display_name(name, max_length=7):
    # Gramps commonly supplies "surname, given names". Do not display a
    # trailing comma or select a final Portuguese particle as the surname.
    """Extract the two abbreviated words used inside a CFT person box."""
    name = str(name or '').strip()
    if ',' in name:
        surname, given = name.split(',', 1)
        a = given.split()
        b = surname.split()
        words = [a[0] if a else '', b[-1] if b else '']
    else:
        a = name.split()
        words = [a[0] if a else '', a[-1] if len(a) > 1 else '']
    return tuple(s[:4] + '.' if len(s) > max_length else s for s in words)



# Common name particles are not useful as isolated abbreviated name words.
NAME_PARTICLES = frozenset(('de', 'da', 'do', 'e', 'd’', "d'",
                            'di', 'du', 'la', 'le', 'el'))


def extended_name(name, max_length=7, parts=None, fits=None):
    """Fit meaningful names into the two lines of the wider person boxes.

    Retain the first given name and last surname, preferentially in full.
    Add a second meaningful word only if it fits. If structured components
    are absent, use the display name; a single component may supply both
    lines without implying that the second word is a recorded surname.
    """
    def words(value):
        tokens = str(value or '').split()
        return [t for t in tokens if t.casefold().strip(',') not in NAME_PARTICLES] or tokens

    given, surname = parts or ('', '')
    if not given and not surname:
        if ',' in str(name or ''):
            surname, given = str(name).split(',', 1)
        else:
            given = name
    a, b = words(given), words(surname)
    if not a or not b:
        tokens = a or b
        if not tokens:
            return '', ''
        a, b = tokens[:1], tokens[1:]

    def line(tokens, primary_first):
        if not tokens:
            return ''
        primary = tokens[0 if primary_first else -1]
        optional = (tokens[1] if primary_first else tokens[-2]) if len(tokens) > 1 else ''
        def short(word):
            return word[:4] + '.' if len(word) > max_length else word
        def combine(main, extra):
            return ' '.join(t for t in ((main, extra) if primary_first else (extra, main)) if t)
        candidates = (combine(primary, optional), combine(primary, short(optional)),
                      primary, combine(short(primary), short(optional)), short(primary))
        if fits is None:
            return combine(short(primary), short(optional))
        for candidate in dict.fromkeys(candidates):
            if fits(candidate):
                return candidate
        # A very narrow box still gets the most informative word; Painter
        # handles any final ellipsis (including unusually large font settings).
        return short(primary)

    return line(a, True), line(b, False)


def bezier_controls(points, curvature, arrival_side=None):
    """Return cubic controls, preserving ordinary short connectors.

    Long or shallow links need a visible bend at both ends. Give them
    local vertical clearance and an angled arrival from the outside of
    the target box. Blend the change continuously, using normalized
    canvas coordinates; the curvature control scales the bend.
    """
    a, b = points[0], points[-1]
    controls = []
    for i, point in enumerate(points[1:-1], 1):
        t = i / (len(points) - 1)
        chord = tuple(a[j] + t * (b[j] - a[j]) for j in (0, 1))
        controls.append(tuple(chord[j] + curvature * (point[j] - chord[j])
                              for j in (0, 1)))
    if len(controls) == 1:
        c = controls[0]
        c1 = tuple(a[j] + 2 * (c[j] - a[j]) / 3 for j in (0, 1))
        c2 = tuple(b[j] + 2 * (c[j] - b[j]) / 3 for j in (0, 1))
    else:
        c1, c2 = controls
    span = abs(b[0] - a[0])
    if arrival_side not in ('h', 'm') or span < .04 or curvature <= 0:
        return c1, c2

    def smooth(value):
        t = max(0., min(1., value))
        return t * t * (3 - 2 * t)

    height = abs(b[1] - a[1])
    long_weight = smooth((span - .18) / .12)
    shallow_weight = smooth((span - .04) / .10) * smooth((.50 - height / span) / .35)
    blend = max(long_weight, shallow_weight)
    if blend == 0:
        return c1, c2

    # Dip below the endpoints for shallow links, including a collapsed
    # pedigree link directly to the root. The vertical arrival handle
    # avoids a nearly straight, horizontal approach to the marriage line.
    #
    # Use span-aware soft limits instead of small hard caps. Otherwise the
    # long-link curvature slider saturates early (around 1.7 for some links),
    # with most of the visible effect concentrated on the very longest root
    # connectors. Shallow long links in the outer generations should still
    # respond progressively at higher settings.
    shallow_ratio = height / max(span, .001)
    shallow_bias = 1. - smooth((shallow_ratio - .38) / .42)
    extra = max(0., curvature - 1.)
    bend_base = max(.040, span * .16, height * .38)
    bend_scale = 1. + .32 * extra + .10 * extra * extra
    bend_limit = max(.14, min(.30, .11 + .30 * span + .12 * shallow_bias + .05 * height))
    bend = min(bend_limit, bend_base * bend_scale)

    departure_limit = max(.17, min(.30, .12 + .22 * span + .10 * shallow_bias))
    departure = max(.0, min(departure_limit, bend * (.90 + .25 * shallow_bias) + max(0., a[1] - b[1]) * .25))
    local1 = (a[0], a[1] - departure)

    offset = min(.10, max(.025, span * (.15 + .05 * shallow_bias)))
    arrival_limit = max(.075, min(.16, .05 + .22 * span + .05 * shallow_bias))
    arrival_drop = min(arrival_limit, bend * (.58 + .18 * shallow_bias))
    # Preserve a downward approach for links with a clear vertical drop;
    # shallow links approach upwards from below the marriage line.
    steep = smooth((a[1] - b[1]) / span / .50)
    local2 = (b[0] + (-offset if arrival_side == 'h' else offset),
              b[1] + arrival_drop * (2 * steep - 1))
    return tuple(tuple(old[j] + blend * (new[j] - old[j]) for j in (0, 1))
                 for old, new in ((c1, local1), (c2, local2)))


def connector_curvature(points, options):
    """Select curvature by horizontal span in normalized tree coordinates.

    Use the existing long-link threshold, independent of zoom and export size.
    The same selection is used for horizontal fitting and drawing.
    """
    key = 'long_arrow_curvature' if abs(points[-1][0] - points[0][0]) >= .18 else 'arrow_curvature'
    return 1.4 * options[key]


def arrival_controls(points, curvature, arrival_side=None, target_size=None, return_clearance=1.0):
    """Use symmetric, open bends for descending, nearly vertical connectors.

    Blend continuously into the original geometry as the horizontal span
    increases. The same rule serves fitting, preview and export.
    """
    if arrival_side in ('h', 'm') and target_size is not None and curvature > 0:
        a, b = points[0], points[-1]
        dy = a[1] - b[1]
        span = abs(a[0] - b[0])
        if dy > .001 and span < .12 and span < .75 * dy:
            def smooth(t):
                t = max(0., min(1., t))
                return t * t * (3. - 2. * t)

            weight = (1. - smooth((span / dy - .30) / .45))
            weight *= 1. - smooth((span - .075) / .045)
            outward = -1 if arrival_side == 'h' else 1
            width, _ = target_size
            factor = .70 + .35 * curvature
            # Make the bend start higher, and place both handles outside
            # the target edge. Mirror the construction for either spouse.
            signed_span = outward * (a[0] - b[0])
            offset = max(.36 * width, .24 * dy) * factor
            first_offset = max(offset, signed_span + .09 * width * factor)
            last_offset = max(.27 * width * factor, .78 * offset)
            if signed_span < 0:
                last_offset *= return_clearance
            open1 = (b[0] + outward * first_offset, a[1] - .36 * dy)
            # A slightly raised final handle gives an oblique rather than
            # exactly horizontal arrival. Bound the rise by the vertical span.
            arrival_rise = min(.14 * dy, .45 * last_offset)
            open2 = (b[0] + outward * last_offset, b[1] + arrival_rise)
            if weight >= 1.:
                return open1, open2
            old = _original_arrival_controls(points, curvature, arrival_side, target_size, return_clearance)
            return tuple(tuple(p[j] + weight * (q[j] - p[j]) for j in (0, 1))
                         for p, q in zip(old, (open1, open2)))
    return _original_arrival_controls(points, curvature, arrival_side, target_size, return_clearance)


def _original_arrival_controls(points, curvature, arrival_side=None, target_size=None, return_clearance=1.0):
    """Refine the cubic arrival without introducing detour segments.

    Nearby reverse links with vertical separation approach the destination
    from above or below rather than making a deep return past its endpoint.
    Longer and shallow links retain the previous arrival geometry.
    """
    c1, c2 = bezier_controls(points, curvature, arrival_side)
    if arrival_side not in ('h', 'm') or target_size is None:
        return c1, c2
    a, b = points[0], points[-1]
    outward = -1 if arrival_side == 'h' else 1
    span = abs(a[0] - b[0])
    reverse = outward * (a[0] - b[0]) < 0
    outside = outward * (c2[0] - b[0])
    if not reverse and outside > 0:
        return c1, c2
    width, height = target_size
    factor = .70 + .35 * curvature
    if reverse:
        # The end of the curve must move outside the destination box, but
        # only enough to create a visible, organic return. Scale mostly
        # with the destination box and only mildly with the link span.
        offset = max(.018, outside, .34 * width * factor, .12 * span * factor)
        drop = max(.018, abs(c2[1] - b[1]), .22 * height * factor, .55 * offset)
        c2 = (b[0] + outward * offset, b[1] - drop)
        # Soften the overall turn by moving the first control point a
        # little towards the destination, without changing its side.
        c1 = (c1[0] + (b[0] - c1[0]) * .10, c1[1] + (b[1] - c1[1]) * .06)

        # A nearby source already has room to turn while descending (or
        # ascending). Avoid forcing it below the endpoint before returning.
        # Fade this local correction out with separation and keep the existing
        # geometry for long and nearly horizontal reverse connections.
        def smooth(value):
            t = max(0., min(1., value))
            return t * t * (3. - 2. * t)

        dy = a[1] - b[1]
        close = (1. - smooth((span / width - .25) / .40))
        close *= 1. - smooth((span - .055) / .055)
        close *= 1. - smooth((abs(dy) / height - .70) / .40)
        steep = smooth((abs(dy) / max(span, .001) - .40) / .70)
        weight = close * steep
        if weight > 0.:
            # Keep a small positive outward tangent, with both controls
            # between the source and destination heights. This produces a
            # continuous, compact turn rather than a pointed hook.
            compact_offset = width * (.12 + .045 * curvature) + .15 * span
            compact1 = (a[0] + .45 * (b[0] - a[0]), a[1] - .55 * dy)
            compact2 = (b[0] + outward * compact_offset, b[1] + .24 * dy)
            c1, c2 = tuple(tuple(p[j] + weight * (q[j] - p[j]) for j in (0, 1))
                           for p, q in ((c1, compact1), (c2, compact2)))
        # Scale only the final outward handle of reverse-side links.
        # A factor of 1 preserves the previous geometry exactly.
        c2 = (b[0] + (c2[0] - b[0]) * return_clearance, c2[1])
    else:
        # The unmodified handle is on the wrong side or at the endpoint.
        offset = max(.012, .22 * width * factor)
        c2 = (b[0] + outward * offset, c2[1])
    return c1, c2


def rgb(hexstr):
    """Convert a validated hexadecimal colour to Cairo RGB components."""
    return tuple(int(hexstr[i:i + 2], 16) / 255 for i in (1, 3, 5))


@ dataclass(frozen=True)
class HitRegion:
    """Clickable rectangle in unzoomed canvas coordinates."""
    person_id: str
    x: float
    y: float
    width: float
    height: float
    kind: str

    def contains(self, x, y):
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height


def hit_person(regions, x, y):
    """Prefer actual glyphs to the optional name-label hit regions."""
    for labels in (False, True):
        for region in reversed(regions):
            if (region.kind == 'label') == labels and region.contains(x, y):
                return region.person_id
    return None


def generation_line_scale(ancestor_generations):
    """Root is generation zero; legend uses the original line width."""
    return {5: .6, 6: .35, 7: .25}.get(ancestor_generations, 1.0)


class Painter:
    """Draw normalized CFT glyphs and optionally collect their hit regions."""

    def __init__(self, cr, width, height, pango=None, options=None, dot_scale=1.0, hit_regions=None, hit_offset=(0, 0), line_scale=1.0, hit_clip=None):
        self.cr = cr
        self.w = width
        self.h = height
        self.pango = pango
        self.scale = width / 1600
        self.dot_scale = dot_scale
        self.line_scale = line_scale
        self.options = visual_options(options)
        self.hit_regions = hit_regions
        self.hit_offset = hit_offset
        self.hit_clip = hit_clip or (0, 0, width, height)

    def target(self, person_id, x, y, w, h, kind):
        """Register a clipped clickable region for a known person ID."""
        if self.hit_regions is None or not person_id:
            return
        # Match the same clipping rectangle as the painter.
        X, Y = self.xy(x, y + h)
        W, H = w * self.w, h * self.h
        left, top, clip_right, clip_bottom = self.hit_clip
        right, bottom = min(clip_right, X + W), min(clip_bottom, Y + H)
        X, Y = max(left, X), max(top, Y)
        if right > X and bottom > Y:
            self.hit_regions.append(HitRegion(person_id, X + self.hit_offset[0], Y + self.hit_offset[1], right - X, bottom - Y, kind))

    def xy(self, x, y):
        """Convert normalized bottom-up coordinates to Cairo top-down coordinates."""
        return x * self.w, (1 - y) * self.h

    def color(self, c, alpha=1):
        self.cr.set_source_rgba(*rgb(c), alpha)

    def stroke(self, color=STROKE, lw=1, dashed=False, min_width=0.):
        """Apply configured line thickness, including generation-dependent scaling."""
        self.color(color)
        self.cr.set_line_width(max(min_width, lw * self.scale * self.options['line_factor'] * self.line_scale))
        self.cr.set_dash([5 * self.scale, 4 * self.scale] if dashed else [])
        self.cr.stroke()
        self.cr.set_dash([])

    def rect(self, x, y, w, h, fill, dashed=False, rounded=False):
        if h <= 0 or w <= 0:
            return
        cr = self.cr
        X, Y = self.xy(x, y + h)
        W, H = w * self.w, h * self.h
        r = min(W, H) * .1 if rounded else 0
        cr.new_path()
        if r:
            for cx, cy, a, b in [(X + W - r, Y + r, -math.pi / 2, 0), (X + W - r, Y + H - r, 0, math.pi / 2), (X + r, Y + H - r, math.pi / 2, math.pi), (X + r, Y + r, math.pi, 1.5 * math.pi)]:
                cr.arc(cx, cy, r, a, b)
            cr.close_path()
        else:
            cr.rectangle(X, Y, W, H)
        self.color(fill)
        cr.fill_preserve()
        self.stroke(lw=.85, dashed=dashed)

    def line(self, points, lw=.9, dashed=False, min_width=0.):
        cr = self.cr
        cr.new_path()
        cr.move_to(*self.xy(*points[0]))
        for point in points[1:]:
            cr.line_to(*self.xy(*point))
        self.stroke(lw=lw, dashed=dashed, min_width=min_width)

    def dots(self, x1, x2, y):
        """Outline-coloured dots directly on the endpoint, without a white halo.

        Keep at least three separate marks even on narrow boxes. Scale with
        the whole figure so PNG and preview retain the same visual encoding.
        """
        cr = self.cr
        start, Y = self.xy(x1, y)
        end, _ = self.xy(x2, y)
        span = end - start
        if span <= 0:
            return
        radius = min(4.2 * self.scale * self.options['missing_dot_factor'], span / 8) * self.dot_scale
        gap = max(3.5 * radius / self.dot_scale, 5 * self.scale)
        count = max(2, round(span / gap))
        for i in range(count + 1):
            X = start + span * i / count
            cr.new_path()
            cr.arc(X, Y, radius, 0, 2 * math.pi)
            self.color(STROKE)
            cr.fill()

    def _rounded_polygon(self, vertices, fill, lw=.8, trim_factor=.08):
        """Draw a subtly rounded polygon from canvas-space vertices."""
        cr = self.cr
        if len(vertices) < 3:
            return
        trim = trim_factor * min(math.dist(v, vertices[i - 1])
                                 for i, v in enumerate(vertices))

        def towards(v, other):
            length = math.dist(v, other)
            fraction = trim / length if length else 0.
            return tuple(a + fraction * (b - a) for a, b in zip(v, other))

        cr.new_path()
        for i, v in enumerate(vertices):
            a = towards(v, vertices[i - 1])
            b = towards(v, vertices[(i + 1) % len(vertices)])
            if i == 0:
                cr.move_to(*a)
            else:
                cr.line_to(*a)
            # Quadratic corner through v, expressed as a cubic Cairo path.
            c1 = tuple(x + (y - x) * 2 / 3 for x, y in zip(a, v))
            c2 = tuple(x + (y - x) * 2 / 3 for x, y in zip(b, v))
            cr.curve_to(*c1, *c2, *b)
        cr.close_path()
        self.color(fill)
        if lw > 0:
            cr.fill_preserve()
            self.stroke(lw=lw)
        else:
            cr.fill()

    def triangle(self, points, fill):
        """Soften child-symbol vertices without changing their nominal geometry."""
        self._rounded_polygon([self.xy(*point) for point in points], fill, lw=.8, trim_factor=.08)

    def circle(self, x, y, r, fill):
        cr = self.cr
        cr.new_path()
        cr.arc(*self.xy(x, y), r * self.w, 0, 2 * math.pi)
        self.color(fill, self.options['ring_alpha'])
        cr.fill_preserve()
        self.stroke(lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)

    def text_fits(self, text, size, max_width):
        """Measure unellipsized text using the same font as the painter."""
        cr = self.cr
        cr.save()
        try:
            if self.pango:
                Pango, PangoCairo = self.pango
                lay = PangoCairo.create_layout(cr)
                font = Pango.FontDescription('Sans')
                font.set_absolute_size(size * self.scale * Pango.SCALE)
                lay.set_font_description(font)
                lay.set_text(text, -1)
                _, logical = lay.get_extents()
                measured = logical.width / Pango.SCALE
            else:
                cr.select_font_face('Sans')
                cr.set_font_size(size * self.scale)
                extents = cr.text_extents(text)
                measured = max(extents.width, extents.x_advance)
            return measured <= max_width * self.w
        finally:
            cr.restore()

    def text(self, x, y, s, size=12, align='center', max_width=None):
        if not s:
            return
        cr = self.cr
        X, Y = self.xy(x, y)
        size = size * self.scale
        self.color(INK)
        if self.pango:
            Pango, PangoCairo = self.pango
            lay = PangoCairo.create_layout(cr)
            font = Pango.FontDescription('Sans')
            font.set_absolute_size(size * Pango.SCALE)
            lay.set_font_description(font)
            lay.set_text(str(s), -1)
            if max_width is not None:
                lay.set_width(max(1, int(max_width * self.w * Pango.SCALE)))
                lay.set_ellipsize(Pango.EllipsizeMode.END)
                lay.set_alignment(Pango.Alignment.CENTER if align == 'center' else Pango.Alignment.LEFT)
                lay.set_single_paragraph_mode(True)
            _, logical = lay.get_pixel_extents()
            cr.move_to(X - logical.x - (logical.width / 2 if align == 'center' else logical.width if align == 'right' else 0), Y - logical.y - logical.height / 2)
            PangoCairo.show_layout(cr, lay)
        else:
            # Used for standalone headless testing; Gramps supplies PangoCairo.
            cr.select_font_face('Sans')
            cr.set_font_size(size)
            s = str(s)
            if max_width is not None:
                while len(s) > 1 and cr.text_extents(s).width > max_width * self.w:
                    s = s[:-2] + '…'
            e = cr.text_extents(s)
            cr.move_to(X - e.x_bearing - (e.width / 2 if align == 'center' else e.width if align == 'right' else 0), Y - e.y_bearing - e.height / 2)
            cr.show_text(s)

    def arrow(self, points, arrival_side=None, target_size=None):
        """Draw a Bézier connector and an independently scaled arrowhead."""
        cr = self.cr
        a, b = self.xy(*points[0]), self.xy(*points[-1])
        controls = arrival_controls(points, connector_curvature(points, self.options), arrival_side, target_size,
                                    self.options['arrow_return_clearance'])
        c1, c2 = (self.xy(*point) for point in controls)
        cr.save()
        cr.new_path()
        cr.move_to(*a)
        cr.curve_to(*c1, *c2, *b)
        cr.set_line_cap(1)
        cr.set_line_join(1)
        self.stroke(lw=.8)
        cr.restore()
        dx, dy = b[0] - c2[0], b[1] - c2[1]
        norm = math.hypot(dx, dy)
        if norm < 1e-8:
            return
        ux, uy = dx / norm, dy / norm
        # Reference size is the former factor 1.5; 1.0 is now neutral.
        head_scale = self.scale * self.line_scale * (1.5 * self.options['arrowhead_factor'])
        length = 5 * head_scale
        half = 1.8 * head_scale
        left = (b[0] - ux * length - uy * half, b[1] - uy * length + ux * half)
        right = (b[0] - ux * length + uy * half, b[1] - uy * length - ux * half)
        self._rounded_polygon([b, left, right], STROKE, lw=0, trim_factor=.12)


@ dataclass
class Geometry:
    """Return the marriage level and child anchors for subsequent edge drawing."""
    marriage_y: float
    anchors: dict
    base: float


# Reduced rectangles are reserved for recorded deaths before adulthood.
CHILD_BAR_FRACTIONS = {'i': .20, 'm': .66, 's': 1., 'c': 1., 'g': 1., 'a': 1.}


def label_distances(ideal, halves, boundaries, gap):
    """Place at most three text lines away from the marriage level.

    Distances are positive in the direction of the block. Keep the ideal
    positions when possible; fit the whole block inside the first boundary
    if a small translation suffices. Otherwise move only the colliding
    line and its suffix outside. No text measurement or global search.
    """
    if not ideal:
        return []
    positions = [max(ideal[0], halves[0] + gap)]
    for i in range(1, len(ideal)):
        step = max(ideal[i] - ideal[i-1], halves[i-1] + halves[i] + .15 * gap)
        positions.append(positions[-1] + step)
    # A boundary at the marriage line is already covered by its margin.
    edges = sorted(set(b for b in boundaries if b > 0))
    if edges:
        edge = edges[0]
        shift = max(0., positions[-1] + halves[-1] + gap - edge)
        # Fit all lines inside, but never move them through the marriage line.
        if shift <= positions[0] - halves[0] - gap + 1e-12:
            positions = [v - shift for v in positions]
    for i, half in enumerate(halves):
        # Earlier lines may already have moved. Preserve order and spacing.
        if i:
            positions[i] = max(positions[i], positions[i-1] +
                               max(ideal[i] - ideal[i-1], halves[i-1] + half + .15 * gap))
        for edge in edges:
            if abs(positions[i] - edge) < half + gap:
                positions[i] = edge + half + gap
    return positions


def name_block_distances(ideal, font_height, lower, upper, gap):
    """Keep names together, prioritising the space inside the person box.

    Try the normal geometry first, then tighter margins, then compact
    leading. Use a small estimated ink envelope only as a last attempt
    inside the box. Never change the font size or split a name block.
    Distances are measured upwards from the marriage level.
    """
    half = .62 * font_height
    if not ideal:
        return [], half
    floor = max(0., lower)

    def fit(half, margin, compact_step=None):
        earliest = floor + half + margin
        start = max(ideal[0], earliest)
        step = 0.
        if len(ideal) == 2:
            step = max(ideal[1] - ideal[0], 2 * half + .15 * margin)
            if compact_step is not None:
                step = max(compact_step, 2 * half + .15 * margin)
        latest = upper - half - margin - step
        if latest + 1e-12 < earliest:
            return None
        start = min(start, latest)
        return [start + i * step for i in range(len(ideal))]

    small_gap = min(gap, .025 * font_height)
    # First reduce margins, then leading. The final envelope estimates
    # visible glyphs rather than the full logical line height (Sans).
    for envelope, margin, step in (
        (half, gap, None),
        (half, small_gap, None),
        (.54 * font_height, small_gap, 1.09 * font_height),
        (.47 * font_height, small_gap, .96 * font_height),
    ):
        positions = fit(envelope, margin, step)
        if positions is not None:
            return positions, envelope
    # Truly insufficient space: keep the whole name above the boundary.
    start = max(ideal[0], max(0., upper) + half + gap)
    step = max(ideal[-1] - ideal[0], 2 * half + .15 * gap)
    return [start + i * step for i in range(len(ideal))], half


def couple(p, row, x, y, w, h, layout, year, visible=True, generation=None):
    """Draw a couple and its children, or compute anchors for a hidden slot.

    The common chronological scale preserves relative lifespan and date
    positions within the pair. The auxiliary generation and collapsed
    repetitions still supply geometry for the connector pass.
    """
    x0 = x - w / 2
    y0 = y - h / 2
    life = .9 * h
    tri = .02 * h
    strip = .06 * h
    # Keep the original chronological origin and reserve the original slot.
    # Shorten only the child glyphs, moving their triangles and anchors with them.
    base = y0 + .10 * h
    child_bottom = base - strip - tri
    ends = [number(row, 'last_' + s) for s in ('h', 'm')]
    ymax = max((v for v in ends if v is not None), default=year)

    def ordinate(v):
        return base + (ymax - v) * life / layout.max_age
    births = [number(row, 'nasc_' + s) for s in ('h', 'm')]
    known = [b for b in births if b is not None]
    wedding = number(row, 'cas')
    if wedding is not None and known:
        my = ordinate(wedding)
        known_wedding = row.get('cas_c') == 's'
    elif known:
        my = ordinate(max(known) + 25)
        known_wedding = False
    else:
        my = base + .3 * life
        known_wedding = False
    status = str(row.get('cas_status') or '').upper()
    has = status in ('M', 'D', 'A') and bool(row.get('id_h') and row.get('id_m'))
    known_wedding = known_wedding and has
    n = int(number(row, 'filhos') or 0)
    statuses = str(row.get('status') or '')
    genders = str(row.get('genero') or '')
    # Widen only the person boxes, not the comparative child glyphs.
    cw = layout.box_width / layout.max_children
    anchors = {}
    if row.get('id_h') and row.get('id_m'):
        for j in range(n):
            cx = x + (j - (n - 1) / 2) * cw
            anchors[j] = cx
            if not visible:
                continue
            ids = row.get('child_ids', [])
            if j < len(ids):
                p.target(ids[j], cx - cw / 2, child_bottom, cw, tri + strip, 'child')
            st = statuses[j].lower() if j < len(statuses) else 'n'
            sex = genders[j].upper() if j < len(genders) else 'U'
            color = p.options['male_color'] if sex in ('M', 'H') else p.options['female_color'] if sex == 'F' else p.options['unknown_color']
            if st in CHILD_BAR_FRACTIONS:
                bh = strip * CHILD_BAR_FRACTIONS[st]
                p.rect(cx - cw / 2, base - bh, cw, bh, color, rounded=True)
            else:
                p.triangle([(cx - cw / 2, base - strip * .33), (cx - cw / 2, base), (cx + cw / 2, base)], color)
            if st in ('a', 'g'):
                p.triangle([(cx, child_bottom), (cx + cw / 2, child_bottom + tri), (cx - cw / 2, child_bottom + tri)], color)
            elif st == 'c':
                p.triangle([(cx, child_bottom + tri), (cx + cw / 2, child_bottom), (cx - cw / 2, child_bottom)], color)
    if not visible:
        return Geometry(my, anchors, child_bottom)

    def sex_color(side):
        sex = row.get('sex_' + side)
        if sex is None:
            sex = 'M' if side == 'h' else 'F'
        return p.options['male_color'] if sex in ('M', 'H') else p.options['female_color'] if sex == 'F' else p.options['unknown_color']
    box_bounds = {}
    for i, side in enumerate(('h', 'm')):
        color = sex_color(side)
        if not row.get('id_' + side):
            continue
        birth, last = births[i], ends[i]
        xx = x0 + i * w / 2
        if birth is None or last is None:
            low, high = base, base + life
            box_bounds[side] = (low, high)
            p.target(row['id_' + side], xx, base, w / 2, life, 'person')
            p.rect(xx, base, w / 2, life, '#ffffff', dashed=True, rounded=True)
        else:
            low, high = ordinate(last), ordinate(birth)
            box_bounds[side] = (low, high)
            p.target(row['id_' + side], xx, low, w / 2, max(high - low, .001), 'person')
            p.rect(xx, low, w / 2, max(high - low, .001), color, rounded=True)
            if row.get('nasc_' + side + '_c') == 'n':
                p.dots(xx + w * .05, xx + w * .45, high)
            living = row.get('vivo_h' if side == 'h' else 'viva_m') == 'Y'
            if row.get('last_' + side + '_c') == 'n' and not living:
                p.dots(xx + w * .05, xx + w * .45, low)
    if known_wedding:
        # Preserve the visibility of known dates even in deep trees.
        p.line([(x0, my), (x0 + w, my)], lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)

    def rings(yy):
        r = min(layout.box_width, h) * .035
        spacing = .6 * r
        p.circle(x - spacing, yy, r, sex_color('h'))
        p.circle(x + spacing, yy, r, sex_color('m'))
        return r
    if has:
        rings(my)
    if p.options['multiple_marriages']:
        for side in ('h', 'm'):
            if not row.get('id_' + side):
                continue
            total = int(number(row, 'cas_total_' + side) or 0)
            order = int(number(row, 'cas_order_' + side) or 1)
            before = int(number(row, 'cas_before_' + side) if row.get('cas_before_' + side) is not None else(order - 1 if has else 0))
            after = max(0, total - before - int(has))
            edge = x0 if side == 'h' else x0 + w
            inward = 1 if side == 'h' else -1
            for offset in range(1, before + 1):
                yy = my + offset * .025 * h
                p.line([(edge, yy), (edge + inward * w * .025, yy)])
            for offset in range(1, after + 1):
                yy = my - offset * .025 * h
                p.line([(edge, yy), (edge + inward * w * .025, yy)])
    split = number(row, 'cas_split')
    sy = None
    if has and status in ('D', 'A') and split is not None and known:
        sy = ordinate(split)
        if row.get('cas_split_c') == 's':
            p.line([(x0, sy), (x0 + w, sy)], dashed=True, lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)
    elif has and status in ('D', 'A') and known:
        endpoint = min((v for v in ends if v is not None), default=ymax)
        ref = wedding if wedding is not None else max(known) + 25
        sy = base + ((ymax - endpoint) + (endpoint - ref) * .3) * life / layout.max_age
    if sy is not None:
        r = rings(sy)
        p.line([(x - r * 1.45, sy + r * .30), (x + r * 1.45, sy - r * .30)], lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)
    # Keep the original font scale: extra width is for longer names.
    fs = min(14, max(2.6, layout.box_width * 1600 * .092)) * p.options['font_factor']
    ds = fs * .78

    # Convert nominal text size to normalized height. The conservative
    # envelope covers ordinary Sans ascenders/descenders without a new
    # Pango layout for every line. The gap also scales with the font.
    unit = p.scale / p.h
    gap = max(.004 * h, .12 * ds * unit)

    for i, side in enumerate(('h', 'm')):
        if not row.get('id_' + side):
            continue
        xx = x0 + w * (.25 + i * .5)
        low, high = box_bounds.get(side, (base, base + life))
        if generation in (0, 1):
            first, last = extended_name(row.get('nome_' + side), p.options['name_length'],
                                        row.get('name_parts_' + side),
                                        fits=lambda text: p.text_fits(text, fs, w * .46))
        else:
            first, last = display_name(row.get('nome_' + side), p.options['name_length'])
        name_lines = [line for line in (first, last) if line]
        name_ideal = ([.060 * h] if len(name_lines) == 1 else
                      [.036 * h, .086 * h] if name_lines else [])
        name_dist, name_half = name_block_distances(name_ideal, fs * unit,
                                                    low - my, high - my, gap)
        name_positions = [my + d for d in reversed(name_dist)]
        birth, ending = births[i], ends[i]
        bc = row.get('nasc_' + side + '_c')
        ec = row.get('last_' + side + '_c')
        living = row.get('vivo_h' if side == 'h' else 'viva_m') == 'Y'
        bt = year_text(birth, bc)
        dt = year_text(ending, ec, living, year)
        meta_lines = []
        if bt and p.options['show_dates']:
            meta_lines.append(('left', 'b. ' + bt, ds))
        if dt and p.options['show_dates']:
            meta_lines.append(('left', 'd. ' + dt, ds))
        if (p.options['show_ages'] and birth is not None and ending is not None and bc in ('s', 'e', 'c')
                and (ec in ('s', 'e') or living)):
            mark = '~' if bc == 'e' or ec == 'e' else ''
            meta_lines.append(('center', f'({mark}{int(ending-birth)})', ds * .89))
        meta_ideal = [(.042 + .040 * j) * h for j in range(len(meta_lines))]
        meta_halves = [.62 * size * unit for _, _, size in meta_lines]
        meta_dist = label_distances(meta_ideal, meta_halves,
                                    (my - high, my - low), gap)
        meta_positions = [my - d for d in meta_dist]
        if name_positions:
            top_name = max(name_positions) + name_half
            bottom_name = min(name_positions) - name_half
            p.target(row['id_' + side], xx - w * .23, bottom_name, w * .46,
                     top_name - bottom_name, 'label')
        for y, line in zip(name_positions, name_lines):
            p.text(xx, y, line, fs, max_width=w * .46)
        for y, (align, label, size) in zip(meta_positions, meta_lines):
            if align == 'left':
                p.text(xx - w * .195, y, label, size, 'left', w * .42)
            else:
                p.text(xx, y, label, size, max_width=w * .46)
    return Geometry(my, anchors, child_bottom)


def route(source, dest, side, index):
    """Choose control points for the original side-dependent connector geometry."""
    x1, y1 = source
    x2, y2 = dest
    arc = .025
    sx = abs(x1 - x2) < .02
    sy = abs(y1 - y2) < .02
    if side == 'h':
        if (x1 <= x2 or sx) and (y1 >= y2 or sy):
            if index <= 3:
                return [source, (x1 + arc / 2, y1 - (y1 - y2) * .75), dest]
            if sx:
                return [source, (x1 - arc, y1 - arc if sy else y1 - (y1 - y2) * .75), dest]
            if x2 - x1 >= .3 and not sy:
                return [source, (x1, y1 - (y1 - y2) * .28), (x2 - arc * 1.5, y2), dest]
            return [source, (x1 + arc / 2, y1 - arc if sy else y1 - (y1 - y2) * .75), dest]
        if x1 > x2 and y1 < y2:
            y3 = y1 - (y2 - y1) * .25
            return [source, (x1 - arc / 2, y3), (x2 - arc * 1.5, y3), dest]
        if x1 > x2 and y1 > y2:
            y3 = y1 - (y1 - y2) * .25
            return [source, (x1 - arc / 2, y3), (x2 - arc, y3), dest]
        y3 = y1 - (y2 - y1) * .25
        return [source, (x1 + arc / 2, y3), (x2 - arc, y3), dest]
    if (x1 >= x2 or sx) and (y1 >= y2 or sy):
        if index <= 3:
            return [source, (x1 - arc / 2, y1 - (y1 - y2) * .75), dest]
        return [source, (x1 + arc if sx else x1 - arc / 2, y1 - arc if sy else y1 - (y1 - y2) * .75), dest]
    if x1 < x2 and y1 < y2:
        y3 = y1 - (y2 - y1) * .25
        return [source, (x1 + arc / 2, y3), (x2 + arc * 1.5, y3), dest]
    if x1 < x2 and y1 > y2:
        y3 = y1 - (y1 - y2) * .25
        return [source, (x1 + arc / 2, y3), (x2 + arc, y3), dest]
    y3 = y1 - (y2 - y1) * .25
    return [source, (x1 - arc / 2, y3), (x2 + arc, y3), dest]


def root_title(row):
    """Full given names followed by surnames, regardless of display format."""
    def name(side):
        parts = row.get('name_parts_' + side)
        if parts:
            full = ' '.join(str(part or '').strip() for part in parts).strip()
            if full:
                return full
        full = str(row.get('nome_' + side) or '?').strip()
        if ',' in full:
            surname, given = full.split(',', 1)
            return ' '.join(part.strip() for part in (given, surname) if part.strip())
        return full
    return f'CFT for {name("h")} and {name("m")}'


def figure_footer(payload, generated_on=None):
    """Identify the source tree and the date this figure is rendered."""
    tree = ' '.join(str(payload.get('tree_name') or '').split())
    stamp = (generated_on or date.today()).isoformat()
    return f'{tree}  |  Generated on {stamp}' if tree else f'Generated on {stamp}'


def tree_top(rows, lay, visible, year):
    """Upper extent of visible person boxes, including unusually old spouses."""
    top = 0.
    seen = set()
    for row, pos in zip(rows[:visible], lay.positions):
        key = couple_key(row)
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        h = lay.box_height
        base = pos.y - .4 * h
        life = .9 * h
        ends = [number(row, 'last_' + side) for side in ('h', 'm')]
        ymax = max((v for v in ends if v is not None), default=year)
        for side, ending in zip(('h', 'm'), ends):
            if not row.get('id_' + side):
                continue
            birth = number(row, 'nasc_' + side)
            if birth is None or ending is None:
                high = base + life
            else:
                low = base + (ymax - ending) * life / lay.max_age
                high = max(low + .001, base + (ymax - birth) * life / lay.max_age)
            top = max(top, high)
    return top


def tree_geometry(rows, lay, visible, year):
    """Prepare canonical slots and connector paths once for fitting and drawing."""
    canonical = {}
    geo = []
    drawn = []
    for i, pos in enumerate(lay.positions):
        key = couple_key(rows[i])
        first = canonical.setdefault(key, i) if key else i
        if i < visible and first == i:
            drawn.append(i)
        # The hidden-slot path computes anchors without drawing any glyphs.
        geo.append(couple(None, rows[i], pos.x, pos.y, lay.width_at(pos.generation),
                          lay.box_height, lay, year, False, generation=pos.generation))
    # Second pass: route edges between the visible canonical couples.
    done = set()
    edges = []
    for i, pos in enumerate(lay.positions[1:], 1):
        target = (i - 1) // 2
        side = 'h' if i % 2 == 1 else 'm'
        row = rows[i]
        key = couple_key(row)
        if not key or not rows[target].get('id_' + side):
            continue
        source = canonical[key]
        if source >= visible:
            continue
        targetkey = couple_key(rows[target])
        target_display = canonical.get(targetkey, target)
        if target_display >= visible:
            continue
        statuses = str(row.get('status') or '')
        genders = str(row.get('genero') or '')
        allowed = ('M', 'H') if side == 'h' else('F',)
        matches = [j for j, (st, sx) in enumerate(zip(statuses, genders)) if st.lower() == 'a' and sx.upper() in allowed]
        # Never draw a speculative connection from an incorrect child.
        if len(matches) != 1 or matches[0] not in geo[i].anchors:
            raise ValueError(f'Invalid direct-ancestor child in slot {i+1} ({side}).')
        edge = (source, target_display, rows[target]['id_' + side], side)
        if edge in done:
            continue
        done.add(edge)
        cx = geo[i].anchors[matches[0]] + lay.positions[source].x - pos.x
        destpos = lay.positions[target_display]
        dx = destpos.x + (-1 if side == 'h' else 1) * lay.width_at(destpos.generation) / 2
        edges.append((route((cx, geo[source].base), (dx, geo[target_display].marriage_y), side, i + 1),
                      side, (lay.width_at(destpos.generation), lay.box_height)))
    return drawn, edges


def cubic_x_bounds(a, c1, c2, b):
    """Exact horizontal bounds of a cubic Bézier, not its control polygon."""
    x0, x1, x2, x3 = (point[0] for point in (a, c1, c2, b))
    A = -x0 + 3 * x1 - 3 * x2 + x3
    B = 2 * (x0 - 2 * x1 + x2)
    C = x1 - x0
    candidates = []
    if abs(A) < 1e-12:
        if abs(B) >= 1e-12:
            candidates.append(-C / B)
    else:
        disc = B * B - 4 * A * C
        if disc >= 0:
            r = math.sqrt(disc)
            candidates.extend(((-B - r) / (2 * A), (-B + r) / (2 * A)))
    values = [x0, x3]
    for t in candidates:
        if 0 < t < 1:
            u = 1 - t
            values.append(u**3 * x0 + 3 * u*u*t*x1 + 3 * u*t*t*x2 + t**3*x3)
    return min(values), max(values)


def tree_horizontal_factor(rows, lay, drawn, edges, opts):
    """Fit visible boxes and actual connector curves inside symmetric margins.

    Keep the root centred. The 2% safety inset also covers strokes and
    arrowheads at their maximum supported size. Never enlarge the tree.
    """
    left = right = .5
    for i in drawn:
        row, pos = rows[i], lay.positions[i]
        if row.get('id_h') or row.get('id_m'):
            half = lay.width_at(pos.generation) / 2
            left, right = min(left, pos.x - half), max(right, pos.x + half)
    for points, side, size in edges:
        c1, c2 = arrival_controls(points, connector_curvature(points, opts), side, size,
                                  opts['arrow_return_clearance'])
        lo, hi = cubic_x_bounds(points[0], c1, c2, points[-1])
        left, right = min(left, lo), max(right, hi)
    radius = max(.5 - left, right - .5, .001)
    return min(1., .48 / radius)


PAPER_DOI_URL = 'https://doi.org/10.1177/1473871619845095'


def fit_footer_size(p, lines, max_width, size):
    """Fit complete lines, without ellipsizing or measuring tree labels."""
    while size > .01 and any(not p.text_fits(line, size, max_width) for line in lines):
        size *= .9
    return size


def wrap_annotation(p, text, width, size):
    """Wrap at the chosen font size, preserving explicit line breaks."""
    result = []
    for line in text.splitlines():
        if p.text_fits(line, size, width):
            result.append(line)
            continue
        current = ''
        for word in line.split():
            candidate = f'{current} {word}' if current else word
            if p.text_fits(candidate, size, width):
                current = candidate
                continue
            if current:
                result.append(current)
                current = ''
            # Break a single oversized word only when necessary. Binary
            # search avoids repeatedly measuring every possible prefix.
            while not p.text_fits(word, size, width) and len(word) > 1:
                lo, hi = 1, len(word) - 1
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if p.text_fits(word[:mid], size, width):
                        lo = mid
                    else:
                        hi = mid - 1
                result.append(word[:lo])
                word = word[lo:]
            current = word
        result.append(current)
    return result


def annotation_layout(p, opts, bottom=.015):
    """Keep the note inside the canvas without changing its font or saved anchor.

    Wrap to the available width, moving left only if less than the minimum
    usable width remains. Move up if the wrapped block would cross the bottom.
    If even a full-height block cannot fit, mark the omitted text explicitly.
    """
    margin = .015
    right = 1. - margin
    width = opts['annotation_width'] / 100.
    size = 12. * opts['annotation_font_factor']
    step = 1.4 * size * p.scale / p.h
    min_width = min(width, .10)
    x = max(margin, min(opts['annotation_anchor_x'] / 100., right - min_width))
    available_width = min(width, right - x)
    text = opts['annotation'].strip()
    if not text:
        return x, 0., step, size, []
    lines = wrap_annotation(p, text, available_width, size)
    capacity = max(0, math.floor((1. - margin - bottom) / step))
    if len(lines) > capacity and available_width < width:
        # Prefer a complete note to preserving an anchor that is too far right.
        x = right - width
        available_width = width
        lines = wrap_annotation(p, text, available_width, size)
    if len(lines) > capacity:
        lines = lines[:capacity]
        if lines:
            last = lines[-1].rstrip()
            while last and not p.text_fits(last + '…', size, available_width):
                last = last[:-1].rstrip()
            lines[-1] = last + '…'
    top = min(1. - margin, max(1. - opts['annotation_anchor_y'] / 100.,
                               bottom + len(lines) * step))
    return x, top, step, size, lines


def paint_plot_footer(p, payload, opts, root_left, root_right, corner_top):
    """Draw footer and anchored annotation independently of tree geometry."""
    unit = p.scale / p.h
    right = .985
    bottom = .015
    # Leave room for the root couple; the article citation belongs to GTK only.
    footer_width = right - root_right - .015
    if opts['show_footer'] and footer_width > .005:
        footer = figure_footer(payload)
        size = fit_footer_size(p, [footer], footer_width, min(10., .035 / unit))
        y = max(.015, size * unit)
        p.text(right, y, footer, size, align='right')
        bottom = max(bottom, y + size * unit)
    if not opts['annotation'].strip():
        return
    x, top, step, size, lines = annotation_layout(p, opts, bottom)
    for i, line in enumerate(lines):
        y = top - (i + .5) * step
        p.text(x, y, line, size, align='left')


def paint(cr, width, height, payload, pango=None, options=None, fit_preview=True, hit_regions=None):
    """Render directly onto a GTK Cairo context (or a test image surface)."""
    if width <= 0 or height <= 0:
        return
    rows = payload['couples']
    n = payload['visible_generations']
    opts = visual_options(options)
    lay = layout_for(rows, n, opts)
    w = min(width, height * ASPECT) if fit_preview else width
    h = w / ASPECT if fit_preview else height
    cr.save()
    try:
        cr.set_source_rgb(*rgb(opts['background_color']))
        cr.paint()
        cr.translate((width - w) / 2, (height - h) / 2)
        cr.rectangle(0, 0, w, h)
        cr.clip()
        year = payload.get('reference_year', date.today().year)
        visible = 2 ** n - 1
        # Reserve an independent title band. Fit the complete title instead
        # of abbreviating the names, and uniformly shrink the tree only if
        # its actual highest visible box would encroach on that band.
        title_painter = Painter(cr, w, h, pango, opts)
        title = root_title(rows[0])
        title_size = min(16 * opts['title_font_factor'], .10 * h / title_painter.scale)
        if opts['show_title']:
            while not title_painter.text_fits(title, title_size, .96):
                title_size *= .9
            title_px = title_size * title_painter.scale
            band = max(.045 * h, 2.4 * title_px)
        else:
            band = 0.
        available_top = max(.01, 1 - band / h)
        extent = tree_top(rows, lay, visible, year) + .012
        drawn, edges = tree_geometry(rows, lay, visible, year)
        factor = min(1., available_top / max(extent, .001),
                     tree_horizontal_factor(rows, lay, drawn, edges, opts))
        # With no title, reclaim the upper margin by modestly enlarging
        # the vertical scale. Keep the horizontal fit and the bottom anchor,
        # so names, rings and line weights retain their reference sizes.
        # Limit expansion to 10% of the fitted height on sparse trees and
        # preserve the existing safety inset above the highest visible box.
        vertical_factor = factor
        if not opts['show_title']:
            vertical_factor = min(factor * 1.10, 1. / max(extent, .001))
        tw, th = w * factor, h * vertical_factor
        tx, ty = (w - tw) / 2, h - th
        # Clip independently of the title; clickable regions follow the
        # exact same translation and clipping, even for boxes above y=1.
        cr.save()
        cr.rectangle(0, band, w, h - band)
        cr.clip()
        cr.translate(tx, ty)
        p = Painter(cr, tw, th, pango, opts, dot_scale=.42, hit_regions=hit_regions,
                    hit_offset=((width - w) / 2 + tx, (height - h) / 2 + ty),
                    line_scale=generation_line_scale(n - 1),
                    hit_clip=(-tx, band - ty, w - tx, h - ty))
        try:
            for i in drawn:
                pos = lay.positions[i]
                couple(p, rows[i], pos.x, pos.y, lay.width_at(pos.generation),
                       lay.box_height, lay, year, True, generation=pos.generation)
            for points, side, size in edges:
                p.arrow(points, arrival_side=side, target_size=size)
        finally:
            cr.restore()
        if opts['show_title']:
            title_painter.text(.5, 1 - band / (2 * h), title, title_size)
        root = lay.positions[0]
        root_left = (tx + tw * (root.x - lay.width_at(0) / 2)) / w
        root_right = (tx + tw * (root.x + lay.width_at(0) / 2)) / w
        corner_top = (th / h) * (lay.positions[1].y - lay.box_height / 2)
        paint_plot_footer(title_painter, payload, opts, root_left, root_right,
                          corner_top)
    finally:
        cr.restore()


# Export profiles and physical/pixel dimension validation.
PAPER_PRESETS = {'A2': (420., 594.), 'A3': (297., 420.),
                 'A4': (210., 297.), 'A5': (148., 210.),
                 'A6': (105., 148.), 'A7': (74., 105.)}
SCREEN_PRESETS = {'Standard': (1920, 1080), 'High': (3840, 2160),
                  'Very high': (7680, 4320), 'Ultra high': (12288, 6912)}
# Preserve previously saved resolutions, including retired presets.
LEGACY_SCREEN_WIDTHS = {'HD': 1280, 'Full HD': 1920, 'QHD': 2560,
                        '4K': 3840, '8K': 7680}
DEFAULT_EXPORT = {'mode': 'paper', 'paper': 'A3', 'orientation': 'landscape',
                  'screen': 'Very high', 'screen_width': 7680, 'unit': 'mm', 'width': 420., 'height': 297.,
                  'dpi': 600, 'file_type': 'png', 'jpeg_quality': 95,
                  'font_factor': 1.0}
# Cairo image surface coordinate limit; memory availability is checked by Cairo.
MAX_SIDE = 32767


def page_dimensions(raw):
    """Return width, height and units independently of raster resolution."""
    mode = raw['mode']
    if mode == 'paper':
        w, h = PAPER_PRESETS[raw['paper']]
        if raw['orientation'] == 'landscape':
            w, h = h, w
        return w, h, 'mm'
    if mode == 'screen':
        preset = raw['screen']
        if preset in SCREEN_PRESETS:
            w = float(SCREEN_PRESETS[preset][0])
        elif preset == 'custom':
            w = float(raw['screen_width'])
        else:
            raise ValueError('Choose a valid image resolution.')
        if not math.isfinite(w) or w != round(w) or w <= 0:
            raise ValueError('Enter a positive whole-pixel screen width.')
        return int(w), round(w * 9 / 16), 'px'
    if mode == 'custom' and raw['unit'] in ('mm', 'px'):
        w, h = float(raw['width']), float(raw['height'])
        if all(math.isfinite(v) and v > 0 for v in (w, h)):
            return w, h, raw['unit']
    raise ValueError('Choose positive dimensions and a valid export mode.')


def max_dpi(w, h):
    """Calculate the DPI ceiling implied by the supported raster side length."""
    return min(1200, math.floor(min(MAX_SIDE / w, MAX_SIDE / h) * 25.4))


def export_dimensions(raw):
    """Resolve physical or pixel dimensions to a raster width, height and DPI."""
    w, h, unit = page_dimensions(raw)
    # Pixel dimensions are authoritative in screen/pixel modes. 96 DPI is
    # conventional metadata only, not a setting that affects the image.
    dpi = int(raw['dpi']) if unit == 'mm' else 96
    if unit == 'mm':
        if not 72 <= dpi <= 1200:
            raise ValueError('Resolution must be between 72 and 1200 DPI.')
        limit = max_dpi(w, h)
        if dpi > limit:
            raise ValueError(f'Maximum resolution for this page: {limit} DPI ({MAX_SIDE} px per side).')
        w, h = w * dpi / 25.4, h * dpi / 25.4
    w, h = round(w), round(h)
    if min(w, h) < 100 or max(w, h) > MAX_SIDE:
        raise ValueError(f'Choose 100–{MAX_SIDE} pixels per side.')
    return w, h, dpi


def pdf_dimensions(raw):
    """Resolve the chosen page dimensions to PDF points."""
    w, h, unit = page_dimensions(raw)
    # A screen-shaped vector PDF has no DPI; 96 px/in is only the conversion
    # convention for its physical page size.
    if unit == 'px':
        w, h = w * 25.4 / 96, h * 25.4 / 96
    if not all(math.isfinite(v) and 1 <= v <= 5080 for v in (w, h)):
        raise ValueError('PDF dimensions must be between 1 and 5080 mm.')
    return w * 72 / 25.4, h * 72 / 25.4


def validate_export(raw):
    """Validate an export profile and return its resolved output dimensions."""
    factor = float(raw.get('font_factor', 1.0))
    if not math.isfinite(factor) or not .5 <= factor <= 2:
        raise ValueError('Font size factor must be between 0.5 and 2.0.')
    kind = raw.get('file_type', 'png')
    if kind == 'pdf':
        return pdf_dimensions(raw)
    if kind not in ('png', 'jpg'):
        raise ValueError('Unknown file type.')
    if kind == 'jpg' and not 1 <= int(raw.get('jpeg_quality', 95)) <= 100:
        raise ValueError('JPEG quality must be between 1 and 100.')
    return export_dimensions(raw)


def export_options(raw=None):
    """Load saved settings, migrating older export profiles when necessary."""
    result = DEFAULT_EXPORT.copy()
    if not isinstance(raw, dict):
        return result
    # Migrate previous saved preferences; retired GR becomes custom mm.
    old = raw.get('format')
    if 'mode' not in raw and old:
        raw = dict(raw)
        if old in PAPER_PRESETS:
            raw.update(mode='paper', paper=old, orientation='landscape')
        elif old == 'GR':
            raw.update(mode='custom', unit='mm', width=600., height=600. / ASPECT)
        elif old in ('px', 'mm'):
            raw.update(mode='custom', unit=old)
    try:
        result.update({k: raw[k] for k in result if k in raw})
        if result['screen'] in LEGACY_SCREEN_WIDTHS:
            w = raw.get('screen_width', LEGACY_SCREEN_WIDTHS[result['screen']])
            result['screen_width'] = w
            result['screen'] = next((k for k, v in SCREEN_PRESETS.items() if v[0] == w), 'custom')
        elif result['screen'] in SCREEN_PRESETS:
            result['screen_width'] = SCREEN_PRESETS[result['screen']][0]
        if result['paper'] not in PAPER_PRESETS or result['screen'] not in (*SCREEN_PRESETS, 'custom') or result['orientation'] not in ('portrait', 'landscape') or result['unit'] not in ('mm', 'px'):
            raise ValueError('Invalid preset.')
        validate_export(result)
        return result
    except (ValueError, TypeError, KeyError, OverflowError):
        return DEFAULT_EXPORT.copy()


# File rendering. Never reuse or upscale a screenshot of the preview.
def paint_export(cr, width, height, payload, pango, options, settings):
    """Use a stable logical canvas for every DPI and both vector/raster output."""
    w, h, _ = page_dimensions(settings)
    logical_w = 1600.
    logical_h = logical_w * h / w
    opts = visual_options(options)
    opts['font_factor'] = settings.get('font_factor', opts['font_factor'])
    cr.save()
    try:
        cr.scale(width / logical_w, height / logical_h)
        import cairo
        font_options = cr.get_font_options()
        font_options.set_hint_metrics(cairo.HINT_METRICS_OFF)
        font_options.set_hint_style(cairo.HINT_STYLE_NONE)
        cr.set_font_options(font_options)
        paint(cr, logical_w, logical_h, payload, pango, opts, fit_preview=False)
    finally:
        cr.restore()


def _write_png_resolution(path, dpi):
    """Store real print resolution in PNG pHYs (pixels per metre)."""
    import struct, zlib
    with open(path, 'rb') as f:
        data = f.read()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Invalid PNG signature')
    ppm = round(dpi / 0.0254)
    body = b'pHYs' + struct.pack('>IIB', ppm, ppm, 1)
    chunk = struct.pack('>I', 9) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)
    out = bytearray(data[:8])
    pos = 8
    while pos < len(data):
        size = struct.unpack_from('>I', data, pos)[0]
        kind = data[pos + 4:pos + 8]
        end = pos + 12 + size
        if kind != b'pHYs':
            out.extend(data[pos:end])
        if kind == b'IHDR':
            out.extend(chunk)
        pos = end
    with open(path, 'wb') as f:
        f.write(out)


def export_png(filename, payload, pango=None, options=None, export=None):
    """Export the same native painter at a chosen size and print resolution."""
    import cairo
    import os
    import tempfile
    width, height, dpi = export_dimensions(DEFAULT_EXPORT if export is None else export)
    filename = os.path.abspath(os.fspath(filename))
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    tmp = None
    try:
        cr = cairo.Context(surface)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        paint_export(cr, width, height, payload, pango, options, DEFAULT_EXPORT if export is None else export)
        surface.flush()
        fd, tmp = tempfile.mkstemp(prefix='.cft-', suffix='.png', dir=os.path.dirname(filename))
        os.close(fd)
        surface.write_to_png(tmp)
        _write_png_resolution(tmp, dpi)
        os.replace(tmp, filename)
        tmp = None
    finally:
        surface.finish()
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass
    return width, height


def export_file(filename, payload, pango=None, options=None, export=None):
    """Export PNG, vector PDF or JPEG using only Gramps' native stack."""
    import cairo
    import os
    import tempfile
    settings = DEFAULT_EXPORT if export is None else export
    kind = settings.get('file_type', 'png')
    dimensions = validate_export(settings)
    if kind == 'png':
        return export_png(filename, payload, pango, options, settings)
    filename = os.path.abspath(os.fspath(filename))
    fd, tmp = tempfile.mkstemp(prefix='.cft-', suffix='.' + kind, dir=os.path.dirname(filename))
    os.close(fd)
    source = None
    try:
        if kind == 'pdf':
            w, h = dimensions
            surface = cairo.PDFSurface(tmp, w, h)
            try:
                cr = cairo.Context(surface)
                cr.set_source_rgb(1, 1, 1)
                cr.paint()
                paint_export(cr, w, h, payload, pango, options, settings)
                cr.show_page()
            finally:
                surface.finish()
        else:
            from gi.repository import GdkPixbuf
            fd, source = tempfile.mkstemp(prefix='.cft-', suffix='.png', dir=os.path.dirname(filename))
            os.close(fd)
            export_png(source, payload, pango, options, settings)
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(source)
            dpi = str(dimensions[2])
            if not pixbuf.savev(tmp, 'jpeg', ['quality', 'x-dpi', 'y-dpi'],
                                [str(int(settings.get('jpeg_quality', 95))), dpi, dpi]):
                raise RuntimeError('JPEG encoding failed.')
        os.replace(tmp, filename)
        tmp = None
        return dimensions[:2]
    finally:
        for path in (tmp, source):
            if path is not None:
                try:
                    os.unlink(path)
                except OSError:
                    pass


# Standalone key, based on the original integrated CFT legend.
# Legend glyphs use the original line and missing-value marker sizes.
LEGEND_STATES = (
    ('n', MALE, 'Without further news'),
    ('i', FEMALE, 'Died in infancy (under 5 years)'),
    ('m', MALE, 'Died as a minor (5–17 years)'),
    ('s', MALE, 'Alive or died with no recorded descendants'),
    ('c', FEMALE, 'With partner but no recorded descendants'),
    ('g', FEMALE, 'With recorded descendants'),
    ('a', MALE, 'Direct ancestor (arrow to the next couple)'),
)


def legend_child(p, x, y, width, height, state, color):
    """Draw one representative child glyph for the standalone legend."""
    l, r = x - width / 2, x + width / 2
    tri = height * .28
    if state == 'n':
        p.triangle([(l, y + height * .67), (l, y + height), (r, y + height)], color)
        return
    used = height * CHILD_BAR_FRACTIONS[state]
    p.rect(l, y + height - used, width, used, color, rounded=True)
    if state in ('a', 'g'):
        p.triangle([(x, y - tri), (r, y), (l, y)], color)
    elif state == 'c':
        p.triangle([(x, y), (r, y - tri), (l, y - tri)], color)


def paint_legend(cr, width, height, pango=None, options=None):
    """Fixed full-couple legend, independently scaled from the main CFT."""
    if width <= 0 or height <= 0:
        return
    w = min(width, height * 660 / 760)
    h = w * 760 / 660
    cr.save()
    try:
        opts = visual_options(options)
        opts['arrowhead_factor'] = 2 / 3  # Preserve the original explanatory arrowhead size.
        male, female = opts['male_color'], opts['female_color']
        cr.set_source_rgb(*rgb(opts['background_color']))
        cr.paint()
        cr.translate((width - w) / 2, (height - h) / 2)
        p = Painter(cr, w, h, pango, opts)
        p.scale = w / 660
        states = [(state, male if color == MALE else female, label) for state, color, label in LEGEND_STATES]
        p.text(.5, .965, 'Contextual Family Trees — Legend', 20)
        left, mid, right = .29, .49, .69
        bottom, mt, ft = .58, .89, .84
        p.rect(left, bottom, mid - left, mt - bottom, male, rounded=True)
        p.rect(mid, bottom, right - mid, ft - bottom, female, rounded=True)
        wedding, divorce = .765, .64
        p.line([(left, wedding), (right, wedding)], lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)
        p.line([(left, divorce), (right, divorce)], dashed=True, lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)
        for yy in (wedding, divorce):
            p.circle(mid - .008, yy, .013, male)
            p.circle(mid + .008, yy, .013, female)
        p.line([(mid - .019, divorce + .009), (mid + .019, divorce - .009)], lw=UNION_LINE_WEIGHT, min_width=UNION_MIN_WIDTH)
        p.text(.39, .805, 'Husband', 15)
        p.text(.59, .805, 'Wife', 15)
        for xx, birth, death in ((.315, '1900', '?'), (.515, '1910', '1970')):
            p.text(xx, .735, 'b. ' + birth, 13, 'left')
            p.text(xx, .708, 'd. ' + death, 13, 'left')
        p.text(.59, .675, '(60)', 12)
        p.dots(left + .012, mid - .012, bottom)
        # Endpoint/event annotations, with no label over a glyph.
        for x, y, x2, label, tx in ((left, mt, .265, '1900', .225), (right, ft, .715, '1910', .755),
            (left, bottom, .265, '?', .225), (right, bottom, .715, '1970', .755)):
            p.line([(x, y), (x2, y)], lw=.8)
            p.text(tx, y, label, 13)
        # Rings encode recorded events; the horizontal lines encode dates.
        # Offset the ring callouts from the date callouts so their leaders
        # terminate at distinct graphical elements of the central couple.
        p.text(.135, .815, 'Marriage recorded', 12, max_width=.24)
        p.line([(.255, .815), (.31, .785), (.46, .785), (mid - .013, wedding + .011)], lw=.65)
        p.text(.135, wedding, 'Marriage date known', 12, max_width=.24)
        p.line([(.255, wedding), (left, wedding)], lw=.65)
        p.text(.135, divorce, 'Divorce date known', 12, max_width=.24)
        p.line([(.255, divorce), (left, divorce)], lw=.65, dashed=True)
        p.text(.135, .605, 'Divorce recorded', 12, max_width=.24)
        p.line([(.255, .605), (.31, .61), (.46, .61), (mid - .013, divorce - .011)], lw=.65)
        p.text(.15, .548, 'Missing value', 13)
        p.line([(.225, .548), (.32, .58)], lw=.65)
        # One tick per other marriage: above/below the current wedding.
        # Explain the marks even when they are disabled in the tree settings.
        for yy, label in ((.805, 'Previous marriage'), (.69, 'Subsequent marriage')):
            p.line([(right, yy), (right - (right - left) * .025, yy)])
            p.line([(right + .007, yy), (.735, yy)], lw=.55)
            p.text(.855, yy, label, 12, max_width=.24)
        for j, (state, color, _) in enumerate(states):
            legend_child(p, .315 + j * .05, .542, .043, .038, state, color)
        # The original example shows the whole couple first and the individual
        # child statuses below it, in the same order as the child strip.
        # The colour key applies to both spouses and children. Equal squares.
        for xx, color, label in ((.12, male, 'Male'), (.38, female, 'Female'),
                                 (.64, opts['unknown_color'], 'Unknown sex')):
            p.rect(xx, .485 - 9 / 760, 18 / 660, 18 / 760, color)
            p.text(xx + .045, .485, label, 14, 'left')
        p.text(.12, .442, 'Children', 15, 'left')
        for j, (state, color, label) in enumerate(states):
            y = .399 - j * .047
            height = .029
            # Centre each example within its row, including its triangle.
            used = height * (.33 if state == 'n' else CHILD_BAR_FRACTIONS[state])
            base = y - height + used / 2
            if state in ('a', 'g', 'c'):
                base += height * .28 / 2
            legend_child(p, .095, base, .037, height, state, color)
            if state == 'a':
                tip = base - height * .28
                p.arrow([(.095, tip), (.105, tip - .013), (.145, tip - .011)])
            p.text(.16, y, label, 14, 'left', .81)
        p.text(.05, .055, 'Dotted endpoint: missing date estimated for drawing.', 12, 'left')
        p.text(.05, .033, 'Date prefixes: ~ estimated, < before, > after, ? unknown.', 12, 'left')
        p.text(.05, .011, 'Dashed empty box: insufficient dates; one edge tick per other marriage.', 12, 'left')
    finally:
        cr.restore()
