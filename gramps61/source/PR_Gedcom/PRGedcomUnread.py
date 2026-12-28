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
"""
GEDCOM data the importer did not read is kept as attributes named
"GEDCOM <tag>", whose value is the GEDCOM lines. This module reads such an
attribute back into lines, so the exporters can write the data again.

Two forms are stored:

- from a GEDCOM 5.5.1 import, the structure alone, on the object it was
  found under (person, family, event, citation, source or media object);
- from a GEDCOM 7 import, on the record's object: the lines leading to the
  structure from the record (the context), then the structure.

The structure is the first line whose tag is the one in the attribute name;
the lines above it are the context.
"""

import re

UNREAD_PREFIX = "GEDCOM "
EXTENSION = re.compile(r"_[A-Z0-9_]+")

# Registered EXID type of a FamilySearch Family Tree person ID, which
# GEDCOM 5.5.1 files carry as _FSFTID (GEDCOM-registries, exid-types)
FAMILYSEARCH_PERSON = "https://gedcom.io/exid-type/FamilySearch-PersonId"
MEDIA_ENUMS = {
    "AUDIO", "BOOK", "CARD", "ELECTRONIC", "FICHE", "FILM", "MAGAZINE",
    "MANUSCRIPT", "MAP", "NEWSPAPER", "PHOTO", "TOMBSTONE", "VIDEO",
}


def is_unread(attribute):
    """Say whether an attribute holds GEDCOM data the importer did not read."""
    return str(attribute.get_type()).startswith(UNREAD_PREFIX)


def extension_tag(attribute):
    """
    The extension tag an attribute is named for, such as _FSFTID or _MEDI,
    which the importers keep as the attribute type; else None.
    """
    name = str(attribute.get_type())
    return name if EXTENSION.fullmatch(name) else None


def value_lines(tag, value):
    """An attribute value as lines of one structure, CONT for new lines."""
    parts = (value or "").split("\n")
    return [(0, tag, parts[0])] + [(1, "CONT", part) for part in parts[1:]]


def unread_attributes(obj):
    """The attributes of an object that hold unread GEDCOM data."""
    if obj is None or not hasattr(obj, "get_attribute_list"):
        return []
    return [attr for attr in obj.get_attribute_list() if is_unread(attr)]


def parse_line(text):
    """(level, tag, payload) of one GEDCOM line; None if it is not one."""
    parts = text.split(" ", 2)
    if len(parts) < 2 or not parts[0].isdigit():
        return None
    level, tag = int(parts[0]), parts[1]
    payload = parts[2] if len(parts) > 2 else ""
    if tag.startswith("@") and tag.endswith("@") and len(parts) > 2:
        # "0 @X1@ _TAG payload": a whole record; keep the tag, drop the id
        rest = payload.split(" ", 1)
        tag, payload = rest[0], rest[1] if len(rest) > 1 else ""
    return level, tag, payload


def split_unread(attribute):
    """
    (context, lines) of an unread attribute: context is a list of
    (tag, payload) from the record down; lines is a list of
    (level, tag, payload), the structure first at level 0.
    """
    tag = str(attribute.get_type())[len(UNREAD_PREFIX):]
    parsed = [p for p in map(parse_line, attribute.get_value().split("\n")) if p]
    if not parsed:
        return [], []
    start = next((i for i, p in enumerate(parsed) if p[1] == tag), 0)
    context = [(p[1], p[2]) for p in parsed[:start]]
    base = parsed[start][0]
    lines = [(max(p[0] - base, 0), p[1], p[2]) for p in parsed[start:]]
    return context, lines


VOID = "@VOID@"


def is_pointer(payload):
    return len(payload) > 2 and payload.startswith("@") and payload.endswith("@") and " " not in payload


def same_payload(written, stored):
    """
    Say whether a written line matches a context line. Payloads that only
    flag an event (empty or Y) match each other, and two pointers match,
    as record identifiers may change between files.
    """
    written, stored = (written or "").strip(), (stored or "").strip()
    if written == stored:
        return True
    if written in ("", "Y") and stored in ("", "Y"):
        return True
    if is_pointer(written) and is_pointer(stored):
        return True
    return not stored  # a context line with no payload matches any


# GEDCOM 7 structures that hold a link to a record, never text
POINTER_TAGS = {
    "ALIA", "ANCI", "ASSO", "CHIL", "DESI", "FAMC", "FAMS", "HUSB", "OBJE", "REPO",
    "SNOTE", "SOUR", "SUBM", "WIFE",
}


def gedcom7_tree(lines, records_xrefs):
    """
    The GEDCOM 7 structure for the lines. CONT lines join the text above
    them. A pointer payload stays a pointer if the export has that record.
    If not, a standard link such as FAMC becomes @VOID@, the GEDCOM 7 way to
    say that the record is not in the file, and any other tag gets text.
    """
    from gedcom7 import types as g7types

    root = None
    stack = []
    for level, tag, payload in lines:
        if tag == "CONT" and stack:
            stack[-1][1].text += "\n" + payload
            continue
        if tag == "CONC" and stack:
            stack[-1][1].text += payload
            continue
        node = g7types.GedcomStructure(tag=tag)
        if is_pointer(payload) and payload in records_xrefs:
            node.pointer = payload
        elif payload == VOID or (is_pointer(payload) and tag in POINTER_TAGS):
            node.pointer = VOID
        else:
            node.text = payload
        while stack and stack[-1][0] >= level:
            stack.pop()
        if stack:
            stack[-1][1].append_child(node)
        elif root is None:
            root = node
        else:
            continue  # a second top line: not part of this structure
        stack.append((level, node))
    return root


def medium_under_call_number(record, value):
    """
    Write a source's _MEDI as GEDCOM 7's MEDI under the call number of its
    repository link, when it has one with no MEDI yet. Return True if done.
    """
    from gedcom7 import types as g7types

    for reference in record.children:
        if reference.tag != "REPO":
            continue
        for call_number in reference.children:
            if call_number.tag != "CALN":
                continue
            word = (value or "").strip().upper()
            for child in call_number.children:
                if child.tag == "MEDI":
                    # the same medium is there already: nothing more to write
                    phrase = [c.text for c in child.children if c.tag == "PHRASE"]
                    return child.text == word or word in (p.upper() for p in phrase)
            medium = g7types.GedcomStructure(tag="MEDI")
            call_number.append_child(medium)
            if word in MEDIA_ENUMS:
                medium.text = word
            else:
                medium.text = "OTHER"
                medium.append_child(g7types.GedcomStructure(tag="PHRASE", text=value.strip()))
            return True
    return False


def find_context(structure, context):
    """The structure under which the context leads, or None."""
    node = structure
    for tag, payload in context:
        for child in node.children:
            text = child.pointer if child.pointer else child.text
            if child.tag == tag and same_payload(str(text or ""), payload):
                node = child
                break
        else:
            return None
    return node


def add_unread_gedcom7(records, context, database):
    """
    Write the unread data, and the attributes named for an extension tag,
    of every person, family, event, citation, source and media object back
    into the GEDCOM 7 records, under the structure
    the context leads to, else under the object's own structure. Return
    the lines for the report: structures GEDCOM 7 has no place for.
    """
    from PRGedcom7Adapter import allows, own_origin

    kinds = {"Person", "Family", "Event", "Citation", "Source", "Media"}
    xrefs = {record.xref for record in records if record.xref}
    targets = []
    stack = list(records)
    while stack:
        structure = stack.pop()
        stack.extend(structure.children)
        origin = own_origin(context, structure)
        if origin is not None and origin.kind in kinds:
            targets.append((structure, origin))
    cache = {}
    messages = []
    written = 0
    for structure, origin in targets:
        key = (origin.kind, origin.handle)
        if key not in cache:
            get = getattr(database, "get_%s_from_handle" % origin.kind.lower())
            obj = get(origin.handle)
            # extension tags first, as unread data may be placed under them
            items = []
            for attr in obj.get_attribute_list() if obj else []:
                tag = extension_tag(attr)
                if tag == "_MEDI" and origin.kind == "Source":
                    if medium_under_call_number(structure, attr.get_value()):
                        continue  # the standard place: REPO.CALN.MEDI
                if tag and tag not in ("_UID", "_FSFTID"):
                    items.append((attr, [], value_lines(tag, attr.get_value())))
            items += [(attr, *split_unread(attr)) for attr in unread_attributes(obj)]
            cache[key] = items
            if origin.kind == "Citation" and obj:
                # gramps-gedcom7 leaves other citation attributes out unsaid
                for attr in obj.get_attribute_list():
                    name = str(attr.get_type())
                    if not (is_unread(attr) or extension_tag(attr) or name.startswith("EVEN")):
                        messages.append(
                            "%s: attribute %s not written, GEDCOM 7.0 having no FACT under SOUR"
                            % (origin, name)
                        )
        for attribute, path, lines in cache[key]:
            node = gedcom7_tree(lines, xrefs)
            if node is None:
                continue
            parent = find_context(structure, path) if path else structure
            if parent is None:
                parent = structure
            if not node.tag.startswith("_") and not allows(parent, node.tag):
                messages.append(
                    "%s: %s not written, GEDCOM 7.0 having no %s under %s"
                    % (origin, attribute.get_type(), node.tag, parent.tag)
                )
                continue
            parent.append_child(node)
            written += 1
    return written, messages


def standard_identifiers(objects):
    """
    On GEDCOM 7 import: keep a FamilySearch person ID as the _FSFTID
    attribute, as the GEDCOM 5.5.1 import does, whether the file has the
    standard EXID or the _FSFTID extension. A GEDCOM 5.5.1 export then
    writes _FSFTID for programs such as Ancestry, and a GEDCOM 7 export the
    standard EXID.
    """
    exid = "EXID:" + FAMILYSEARCH_PERSON
    for obj in objects:
        for attr in getattr(obj, "get_attribute_list", lambda: [])():
            name = str(attr.get_type())
            value = attr.get_value()
            if name == exid:
                attr.set_type("_FSFTID")
            elif name == UNREAD_PREFIX + "_FSFTID" and "\n" not in value:
                parsed = parse_line(value)
                if parsed and parsed[1] == "_FSFTID":
                    attr.set_type("_FSFTID")
                    attr.set_value(parsed[2])


def keep_unread_out_of_facts():
    """
    gramps-gedcom7 writes an attribute it does not know as a FACT. Leave
    the unread data out of that, and attributes named for an extension
    tag: they are written back as GEDCOM lines. Where GEDCOM 7 has a
    standard form, that is used: _UID as UID, _FSFTID as EXID with the
    registered FamilySearch type, a source's _MEDI as MEDI under the call
    number of its repository link.
    """
    import PRGedcom7Adapter

    def make_replacement(original):
        return lambda attribute: attribute_structure(original, attribute)

    PRGedcom7Adapter.patch_attribute_structure(make_replacement)


def attribute_structure(original, attribute):
    """
    The (tag, value, type) to write an attribute as, or None to leave it out
    of the FACTs; original is the library's own choice for the rest.
    """
    if is_unread(attribute):
        return None
    tag = extension_tag(attribute)
    if tag == "_UID":
        return "UID", attribute.get_value(), None
    if tag == "_FSFTID":
        return "EXID", attribute.get_value(), FAMILYSEARCH_PERSON
    if tag:
        return None  # written as the extension tag it was read from
    return original(attribute)
