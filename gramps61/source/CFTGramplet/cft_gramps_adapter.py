"""Read-only bridge from Gramps 6.0 records to the CFT people schema.

Converts event dates and family relationships into the compact format used
by preprocessing, retaining Gramps handles for interactive record lookup.
"""
from gramps.gen.lib import Date, EventType, EventRoleType, Person, FamilyRelType
from gramps.gen.display.name import displayer
from cft_preprocessing import marriage_date_key

MONTHS = ('', 'JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC')


def date_text(d):
    """Convert a Gramps Date to the legacy date syntax, retaining qualifiers."""

    def part(t):
        day, month, year, _ = t
        if not year:
            return ''
        return ' '.join(([str(day)] if day else []) + ([MONTHS[month]] if 0 < month < 13 else []) + [str(year)])
    start = part(d.get_start_date())
    if not start:
        return ''
    mod = d.get_modifier()
    if mod in (Date.MOD_RANGE, Date.MOD_SPAN):
        stop = part(d.get_stop_date())
        if stop:
            return f'BET {start} AND {stop}'
    prefix = {Date.MOD_BEFORE: 'BEF', Date.MOD_AFTER: 'AFT', Date.MOD_ABOUT: 'ABT', Date.MOD_FROM: 'AFT', Date.MOD_TO: 'BEF'}.get(mod, '')
    if not prefix:
        prefix = {Date.QUAL_ESTIMATED: 'EST', Date.QUAL_CALCULATED: 'CAL'}.get(d.get_quality(), '')
    return (prefix + ' ' + start).strip()


def event_from_ref(db, ref):
    """Resolve an event reference, returning None for absent or stale handles."""
    if ref and ref.ref and db.has_event_handle(ref.ref):
        return db.get_event_from_handle(ref.ref)
    return None


def event_date(event):
    """Return the normalized date of an event, or an empty string."""
    return date_text(event.get_date_object()) if event is not None else ''


def date_key(value):
    """Provide the chronological sort key used when merging union events."""
    return marriage_date_key(value)


def earliest_date(a, b):
    """Return the earliest non-empty date according to the legacy sort key."""
    return min((x for x in (a, b) if x), key=date_key, default='')


def latest_date(a, b):
    """Return the latest non-empty date according to the legacy sort key."""
    return max((x for x in (a, b) if x), key=date_key, default='')


def merge_unions(a, b):
    """One partner entry even when Gramps contains several family records."""
    if b['status'] not in ('M', 'D', 'A'):
        return
    if a['status'] not in ('M', 'D', 'A'):
        a.update(b)
        return
    a['date'] = earliest_date(a['date'], b['date'])
    if b['status'] in ('D', 'A') and (a['status'] not in ('D', 'A') or latest_date(a['split'], b['split']) == b['split']):
        a['status'] = b['status']
        a['split'] = latest_date(a['split'], b['split'])


# Only event types that normally attest to the person's life. Do not use
# burial, probate, cause of death, posthumous events or arbitrary custom types.
LIFE_EVENT_NAMES = (
    'ADOPT', 'ADULT_CHRISTEN', 'BAPTISM', 'BAR_MITZVAH', 'BAS_MITZVAH',
    'BLESS', 'CHRISTEN', 'CONFIRMATION', 'FIRST_COMMUN', 'ORDINATION',
    'CENSUS', 'RESIDENCE', 'OCCUPATION', 'RETIREMENT', 'EDUCATION',
    'DEGREE', 'GRADUATION', 'ELECTED', 'MILITARY_SERV', 'EMIGRATION',
    'IMMIGRATION', 'NATURALIZATION', 'ENGAGEMENT', 'MARRIAGE', 'WILL',
)


def life_event_dates(db, person):
    """Collect dated personal life events, not posthumous records or mentions.

    Accept the primary role; accept explicit living participants in shared
    events too. Date bounds and chronology are validated in preprocessing.
    """
    types = tuple(getattr(EventType, name) for name in LIFE_EVENT_NAMES
                  if hasattr(EventType, name))
    roles = tuple(getattr(EventRoleType, name) for name in
                  ('PRIMARY', 'FAMILY', 'BRIDE', 'GROOM', 'WITNESS', 'GODPARENT',
                   'CELEBRANT', 'CLERGY', 'AIDE', 'INFORMANT')
                  if hasattr(EventRoleType, name))
    dates = []
    for ref in person.get_event_ref_list():
        event = event_from_ref(db, ref)
        if event is None or ref.get_role() not in roles or event.get_type() not in types:
            continue
        value = event_date(event)
        if value:
            dates.append(value)
    return dates


def snapshot(db):
    """Read people and families once and return (people, families, warnings).

    Family records distinguish married, divorced, annulled and other unions.
    Multiple records for the same partner are merged for the central glyph;
    Gramps records are not modified.
    """
    people = {}
    handles = {}
    family_data = {}
    warnings = []
    persons = list(db.iter_people())
    for person in persons:
        handles[person.handle] = person.get_gramps_id()
    for family in db.iter_families():
        hid = handles.get(family.get_father_handle(), '')
        mid = handles.get(family.get_mother_handle(), '')
        marriage = ''
        split = ''
        has_marriage = False
        split_status = None
        is_married = family.get_relationship() == FamilyRelType.MARRIED
        for ref in family.get_event_ref_list():
            event = event_from_ref(db, ref)
            if event is None:
                continue
            kind = event.get_type()
            if kind == EventType.MARRIAGE:
                candidate = event_date(event)
                marriage = earliest_date(marriage, candidate)
                has_marriage = True
            elif kind in (EventType.DIVORCE, EventType.ANNULMENT):
                candidate = event_date(event)
                if not split_status or latest_date(split, candidate) == candidate:
                    split = latest_date(split, candidate)
                    split_status = 'A' if kind == EventType.ANNULMENT else 'D'
        status = split_status or ('M' if has_marriage or is_married else 'O')
        family_data[family.handle] = {'id': family.get_gramps_id(), 'father': hid, 'mother': mid, 'date': marriage, 'split': split, 'status': status}
    for person in persons:
        pid = handles[person.handle]
        birth = event_from_ref(db, person.get_birth_ref())
        death = event_from_ref(db, person.get_death_ref())
        parents = family_data.get(person.get_main_parents_family_handle(), {})
        if len(person.get_parent_family_handle_list()) > 1:
            warnings.append(f'{pid}: main parental family used')
        p = {'id': pid, 'handle': person.handle, 'name': displayer.display(person), 'sex': {Person.MALE: 'M', Person.FEMALE: 'F'}.get(person.get_gender(), 'U'),
           'birth': event_date(birth), 'death': event_date(death), 'life_events': life_event_dates(db, person), 'alive': 'N' if death is not None else 'Y',
           'father': parents.get('father', ''), 'mother': parents.get('mother', ''), 'marriages': []}
        # Read name components separately from the user's display format.
        primary = person.get_primary_name()
        p['name_parts'] = (primary.get_first_name(), primary.get_surname())
        for fh in person.get_family_handle_list():
            f = family_data.get(fh)
            if not f:
                continue
            partner = f['mother'] if f['father'] == pid else f['father'] if f['mother'] == pid else ''
            if partner:
                m = {'spouse': partner, 'date': f['date'], 'split': f['split'], 'status': f['status']}
                existing = next((x for x in p['marriages'] if x['spouse'] == partner), None)
                if existing is None:
                    p['marriages'].append(m)
                else:
                    merge_unions(existing, m)
                    warnings.append(f'{pid}: repeated union with {partner}; combined')
        people[pid] = p
    return people, family_data, warnings


class SnapshotCache:
    """One read-only snapshot for the active database, shared on GTK's main thread.

    Callers must not mutate the returned mappings. Record-change signals
    invalidate the snapshot before a controller requests another scene.
    """

    def __init__(self):
        self.clear()

    def clear(self):
        """Release the database and all cached data."""
        self._db = None
        self._data = None
        self._name_format = None

    def select(self, db):
        """Discard data from a different database, comparing object identity."""
        if self._db is not db:
            self.clear()
            self._db = db

    def invalidate(self, db):
        """Discard the snapshot only if it belongs to the changed database."""
        if self._db is db:
            self._data = None

    def get(self, db):
        """Read lazily; reuse data until records or name formats change."""
        self.select(db)
        name_format = (displayer.get_default_format(),
                       tuple(displayer.get_name_format(only_active=False)))
        if self._data is None or self._name_format != name_format:
            self._data = None
            self._data = snapshot(db)
            self._name_format = name_format
        return self._data


SNAPSHOTS = SnapshotCache()
