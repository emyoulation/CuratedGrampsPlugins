"""In-memory CFT preprocessing, adapted from the standalone implementation.

The legacy field names and binary couple-slot conventions are retained to
preserve the semantics of the original CFT. This module has no dependency
on Gramps or GTK and never writes to the genealogy database.
"""
from collections import deque
from datetime import date
import re

# Legacy date tokens and date parsing.
MISSING = {'', 'NA', 'N/A', 'NULL', 'NONE', '163'}
MONTHS = {m: i for i, m in enumerate(('JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'), 1)}
DATE_TAGS = re.compile(r'\b(BET|AFT|EST|BEF|ABT|CAL)\b', re.I)
YEARS = re.compile(r'(?<!\d)(\d{4})(?!\d)')


def clean(v):
    """Normalize legacy missing-value tokens to an empty string."""
    if v is None:
        return ''
    x = str(v).strip()
    return '' if x.upper() in MISSING else x


def year(value, which=1):
    """Extract the first year, second year (which=2), or midpoint (which=3)."""
    nums = [int(x) for x in YEARS.findall(clean(value))]
    if not nums:
        return None
    if which == 2:
        return nums[1] if len(nums) > 1 else nums[0]
    if which == 3:
        return round(sum(nums[:2]) / 2) if len(nums) > 1 else nums[0]
    return nums[0]


def month(value):
    """Extract a recognized English month abbreviation for birth ordering."""
    return next((MONTHS[t] for t in clean(value).upper().split() if t in MONTHS), None)


def marriage_date_key(value):
    """Sort normalized marriage dates by recorded start year, month and day.

    Unknown dates sort last. Missing month/day sort before known ones in
    the same year/month; Python's stable sort preserves record order for
    equal keys. Qualified dates and ranges use their recorded start date,
    not a hypothetical exact wedding date.
    """
    tokens = DATE_TAGS.sub('', clean(value).upper().split(' AND ', 1)[0]).split()
    if not tokens or not tokens[-1].isdigit() or int(tokens[-1]) <= 0:
        return (True, 0, 0, 0)
    y = int(tokens[-1])
    m = month(' '.join(tokens)) or 0
    d = int(tokens[0]) if m and len(tokens) == 3 and tokens[0].isdigit() else 0
    return (False, y, m, d)


def certainty(value, *, death=False):
    """Classify the recorded date: s=exact, n=missing, a=before, d=after, e=estimated."""
    if not year(value):
        return 'n'
    tag = DATE_TAGS.search(clean(value))
    if not tag:
        return 's'
    tag = tag.group(1).upper()
    if tag == 'BEF' or (tag == 'BET' and death):
        return 'a'
    if tag in ('AFT', 'BET'):
        return 'd'
    return 'e'


def marriage_year(value):
    """Return the marriage year and the certainty used for drawing its line."""
    if year(value) is None:
        return None, 'n'
    tag = DATE_TAGS.search(clean(value))
    if tag and tag.group(1).upper() == 'BET':
        return year(value, 3), 's'
    return year(value), ('n' if tag else 's')

# Family and individual field construction.
def other_marriages(person, spouse_id):
    """Return the current partner order, count and other married partners."""
    if not person:
        return None, 0, []
    marriages = [m for m in person['marriages'] if m['status'] in ('M', 'D', 'A')]
    ordered = sorted(marriages, key=lambda m: marriage_date_key(m['date']))
    order = next((n for n, m in enumerate(ordered, 1) if m['spouse'] == spouse_id), None)
    return order, len(marriages), [m for m in ordered if m['spouse'] != spouse_id]


def couple_marriage(h, w):
    """Find the union between these two people from either partner record."""
    if not h or not w:
        return None
    return next((m for m in h['marriages'] if m['spouse'] == w['id']), None) or next((m for m in w['marriages'] if m['spouse'] == h['id']), None)


def person_fields(p, prefix, marriage, marriage_c, reference_year, max_age, avg_age, wed_age):
    """Construct one partner’s lifespan fields for drawing.

    When dates are missing, use the existing age heuristics to estimate the
    geometry. Preserve the missing-date flags so estimates are not presented
    as recorded dates.
    """
    female = prefix == 'm'
    fields = {f'id_{prefix}': None, f'nome_{prefix}': None, f'name_parts_{prefix}': None, f'sex_{prefix}': None, f'nasc_{prefix}': None,
              f'nasc_{prefix}_month': None, f'nasc_{prefix}_c': None,
              f'last_{prefix}': None, f'last_{prefix}_c': None,
              ('viva_m' if female else 'vivo_h'): None, f'pai_{prefix}': None, f'mae_{prefix}': None}
    if not p:
        return fields
    b, d = year(p['birth']), year(p['death'])
    bc, dc = certainty(p['birth']), certainty(p['death'], death=True)
    alive = p['alive'].upper()
    if alive in ('TRUE', '1'):
        alive = 'Y'
    if alive in ('FALSE', '0'):
        alive = 'N'
    if d is not None:
        alive = 'N'
    fields.update({f'id_{prefix}': p['id'], f'nome_{prefix}': p['name'], f'name_parts_{prefix}': p.get('name_parts'), f'sex_{prefix}': p.get('sex'), f'pai_{prefix}': p['father'] or None,
                   f'mae_{prefix}': p['mother'] or None, f'nasc_{prefix}': b, f'nasc_{prefix}_month': None, f'nasc_{prefix}_c': bc})
    if d is not None:
        last = year(p['death'], 2) if 'BET' in p['death'].upper() else d
        if b is None:
            b = marriage - wed_age if marriage is not None and marriage_c == 's' else d - avg_age
    elif b is not None:
        if alive == 'N' or reference_year - b > max_age:
            last = min(b + avg_age, reference_year)
            dc = 'n'
            alive = 'N'
        else:
            last = reference_year
            dc = 's'
    elif marriage is not None and marriage_c == 's':
        b = marriage - wed_age
        if reference_year - b > max_age:
            last = b + avg_age
            alive = 'N'
            dc = 'n'
        else:
            last = reference_year
            dc = 's'
    else:
        last = None
    fields[f'nasc_{prefix}'] = b
    fields[f'last_{prefix}'] = last
    fields[f'last_{prefix}_c'] = dc if last is not None else None
    fields['viva_m' if female else 'vivo_h'] = alive or None
    return fields


def child_life_age(child, reference_year, max_age):
    """Age indicating presumed or last-known life; None means insufficient news.

    A recorded but undated death prevents a living assumption. For older
    people, use the latest valid evidence of life, not the date of death
    or a posthumous event. A BEF date is only an upper bound and does not
    establish survival to that year; ranges use their first year.
    """
    b = year(child['birth'])
    if b is None or b > reference_year:
        return None
    age = reference_year - b
    dead = str(child.get('alive', '')).upper() in ('N', 'FALSE', '0')
    if not dead and age <= max_age:
        return age
    evidence = []
    for value in child.get('life_events', ()):
        if certainty(value) == 'a':
            continue
        event_year = year(value)
        if event_year is not None and b <= event_year <= reference_year:
            evidence.append(event_year - b)
    return max(evidence, default=None)


def child_status(child, ancestor_id, descendant_ids, marriage_date, reference_year, max_age, minor_age, infant_age):
    """Classify a child; s includes presumed or last-known life and adult deaths."""
    b, d = year(child['birth']), year(child['death'])
    if child['id'] == ancestor_id:
        return 'a'
    if child['id'] in descendant_ids:
        return 'g'
    if child['marriages']:
        return 'c'
    if d is None:
        return 's' if child_life_age(child, reference_year, max_age) is not None else 'n'
    if b is None:
        return 's' if marriage_date is not None and d - marriage_date > 40 else 'n'
    age = d - b
    if age < infant_age:
        return 'i'
    if age < minor_age:
        return 'm'
    return 's'


def adjust_spouses(r):
    """Align estimated dates with the partner when the existing rules permit it."""
    for field in ('nasc', 'last'):
        h, m = f'{field}_h', f'{field}_m'
        if r.get(h) is None or r.get(m) is None:
            continue
        ch, cm = r.get(h + '_c'), r.get(m + '_c')
        if ch == cm == 'n':
            r[h] = r[m] = (r[h] + r[m]) / 2
        elif ch == 'n' and cm != 'n' and (field == 'nasc' or r.get('vivo_h') == 'N'):
            r[h] = r[m]
        elif ch != 'n' and cm == 'n' and (field == 'nasc' or r.get('viva_m') == 'N'):
            r[m] = r[h]

# Binary ancestry traversal.
def compute(people, root_h, root_m, generations=5, reference_year=None, max_age=95, avg_age=65, wed_age=20, minor_age=18, infant_age=5):
    """Build breadth-first binary couple slots and additional marriage records.

    The internal root slot and generation are both 1; children of slot k
    occupy slots 2*k and 2*k+1. The controller requests one extra generation
    for the child-to-ancestor links at the upper boundary. Empty slots are
    retained, and children are sorted by birth year and month. Returns
    (couple_rows, other_marriages); the input people mapping is not modified.
    """
    if root_h not in people or root_m not in people:
        raise ValueError('Both root IDs must be known.')
    if not 1 <= generations <= 20:
        raise ValueError('generations must be between 1 and 20.')
    reference_year = reference_year or date.today().year
    # Indexes give the same membership and insertion order as the original scans.
    children_by_parents = {}
    descendant_ids = set()
    for p in people.values():
        children_by_parents.setdefault((p['father'], p['mother']), []).append(p)
        descendant_ids.update(x for x in (p['father'], p['mother']) if x)
    # The final internal generation supplies connector anchors, not extra visible couples.
    queue = deque([(1, 1, root_h, root_m, '')])
    output = []
    others = []
    while queue:
        slot, generation, hid, mid, ancestor_id = queue.popleft()
        h, w = people.get(hid), people.get(mid)
        marriage = couple_marriage(h, w)
        cas, cas_c = marriage_year(marriage['date'] if marriage else '')
        split, split_c = marriage_year(marriage['split'] if marriage else '')
        has_couple = h is not None and w is not None
        r = {'id': slot, 'ger': generation, 'cas': cas, 'cas_c': cas_c if has_couple else None,
           'cas_status': marriage['status'] if marriage else None, 'cas_split': split,
           'cas_split_c': ('s' if marriage and not marriage['split'] else split_c) if has_couple else None}
        r.update(person_fields(h, 'h', cas, cas_c, reference_year, max_age, avg_age, wed_age))
        r.update(person_fields(w, 'm', cas, cas_c, reference_year, max_age, avg_age, wed_age))
        for p, spouse, suffix in ((h, mid, 'h'), (w, hid, 'm')):
            order, total, additional = other_marriages(p, spouse)
            r[f'cas_order_{suffix}'] = order
            r[f'cas_total_{suffix}'] = total
            if order is not None:
                r[f'cas_before_{suffix}'] = order - 1
            else:
                # Without a central marriage, compare known other marriages to the estimated label position.
                births = [year(v['birth']) for v in (h, w) if v]
                known_births = [b for b in births if b is not None]
                ref = max(known_births) + 25 if known_births else None
                r[f'cas_before_{suffix}'] = sum(ref is not None and year(item['date']) is not None and year(item['date']) < ref for item in additional)
            for index, item in enumerate(additional, 2):
                others.append({'couple_slot': slot, 'person_role': suffix, 'marriage_index': index, 'spouse_id': item['spouse'],
                    'marriage_date': item['date'], 'marriage_year': year(item['date']), 'status': item['status'], 'split_date': item['split']})
                if index <= 5:
                    r[f'cas{index}d_{suffix}'] = year(item['date'])
                    r[f'cas{index}s_{suffix}'] = item['spouse']
        if h or w:
            children = sorted(children_by_parents.get((hid, mid), []), key=lambda p: (year(p['birth']) is None, year(p['birth']) or 0, month(p['birth']) or 0))
            r['child_ids'] = [p['id'] for p in children]
            r['filhos'] = len(children)
            r['genero'] = ''.join(p['sex'] for p in children)
            r['status'] = ''.join(child_status(p, ancestor_id, descendant_ids, cas, reference_year, max_age, minor_age, infant_age) for p in children)
        else:
            r.update(filhos=None, genero=None, status=None)
        adjust_spouses(r)
        output.append(r)
        if generation < generations:
            for side, person in enumerate((h, w)):
                father = person['father'] if person else ''
                mother = person['mother'] if person else ''
                known = bool(father and mother and father in people and mother in people)
                queue.append((slot * 2 + side, generation + 1, father if known else '', mother if known else '', person['id'] if known else ''))
    return output, others
