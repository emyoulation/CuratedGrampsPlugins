"""Read-only contextual details for a selected CFT individual or child.

Display recorded Gramps events, not the estimates used in CFT geometry.
An absent event, date or place remains absent from the detail view.
"""
from gramps.gen.lib import EventType, FamilyRelType
from gramps.gen.datehandler import displayer as date_displayer
from gramps.gen.display.place import displayer as place_displayer
from cft_gramps_adapter import event_from_ref, event_date
from cft_preprocessing import marriage_date_key


def full_name(person):
    """Return the unabridged primary name, falling back to the Gramps ID."""
    return person.get_primary_name().get_regular_name().strip() or person.get_gramps_id()


def event_details(db, event):
    """Return the formatted recorded date and place, when available."""
    if event is None:
        return '', ''
    date = date_displayer.display(event.get_date_object())
    place = ''
    handle = event.get_place_handle()
    if handle and db.has_place_handle(handle):
        place = place_displayer.display_event(db, event)
    return date or '', place or ''


def has_complete_couple(db, handle):
    """Check whether the person can serve as a root with a recorded partner."""
    if not db.has_person_handle(handle):
        return False
    person = db.get_person_from_handle(handle)
    for fh in person.get_family_handle_list():
        if not db.has_family_handle(fh):
            continue
        family = db.get_family_from_handle(fh)
        father, mother = family.get_father_handle(), family.get_mother_handle()
        if (father and mother and father != mother and handle in (father, mother)
                and db.has_person_handle(father) and db.has_person_handle(mother)):
            return True
    return False


def details(db, handle):
    """Read the selected person’s recorded events and marriage details.

    Repeated event handles are suppressed. Missing values remain empty;
    no preprocessing estimates are used.
    """
    if not db.has_person_handle(handle):
        return None
    person = db.get_person_from_handle(handle)
    marriages = []
    seen = set()
    for fh in person.get_family_handle_list():
        if not db.has_family_handle(fh):
            continue
        family = db.get_family_from_handle(fh)
        father, mother = family.get_father_handle(), family.get_mother_handle()
        if handle not in (father, mother):
            continue
        partner = mother if handle == father else father
        partner_name = full_name(db.get_person_from_handle(partner)) if partner and db.has_person_handle(partner) else 'Unknown partner'
        events = []
        ended = False
        for ref in family.get_event_ref_list():
            event = event_from_ref(db, ref)
            if event is None:
                continue
            kind = event.get_type()
            if kind == EventType.MARRIAGE:
                events.append(event)
            elif kind in (EventType.DIVORCE, EventType.ANNULMENT):
                ended = True
        if not events and (ended or family.get_relationship() == FamilyRelType.MARRIED):
            events = [None]
        for event in events:
            key = (partner, event.handle if event is not None else None)
            if key in seen:
                continue
            seen.add(key)
            marriages.append((marriage_date_key(event_date(event)),
                              (partner_name, *event_details(db, event))))
    marriages.sort(key=lambda item: item[0])
    return dict(name=full_name(person), id=person.get_gramps_id(),
                birth=event_details(db, event_from_ref(db, person.get_birth_ref())),
                death=event_details(db, event_from_ref(db, person.get_death_ref())),
                marriages=[item[1] for item in marriages])
