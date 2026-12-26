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
A record of each import, kept in the tree, and import change times that
come only from the file.

The same file is in PR Gedcom (PRGedcomImportRecord.py) and in Package
Import Options (PackageImportRecord.py), so that each addon installs on its
own: change one, then copy it over the other. If the importers become part
of Gramps, the copies can become one shared module.

- record_import: a citation of the source "<importer> importer" (one source
  for each importer addon, used again by every import), dated the day of
  the import, with the file path as its Volume/Page, and a note under it
  with the consolidated report, linking to each object it names. All three
  are private, so exports that leave out private data leave them out. When
  the Gramps preference to add a source on import is on, that citation is
  also added to each imported person, family and media object that has no
  citation, in place of a source of its own.
- change_times_from_file: while an import runs, new objects keep the
  change time the file gives, or none, instead of the time of the import,
  also when a tag or the import citation is added to them.
- tag_imported: the Gramps "tag on import" preference, for importers that
  do not apply it themselves.
"""

import logging
import os
import time
from contextlib import contextmanager

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.db import DbTxn
from gramps.gen.lib import (
    Citation,
    Date,
    Note,
    NoteType,
    Source,
    StyledText,
    StyledTextTag,
    StyledTextTagType,
    Tag,
)
from gramps.gen.config import config

_ = glocale.translation.gettext
LOG = logging.getLogger("." + os.path.basename(os.path.dirname(os.path.abspath(__file__))).replace(" ", ""))

NOTE_TYPE = "Import report"
UNREAD_PREFIX = "GEDCOM "  # attributes holding data a GEDCOM importer did not read

KINDS = (
    ("person", "Person", _("People")),
    ("family", "Family", _("Families")),
    ("event", "Event", _("Events")),
    ("place", "Place", _("Places")),
    ("source", "Source", _("Sources")),
    ("citation", "Citation", _("Citations")),
    ("repository", "Repository", _("Repositories")),
    ("media", "Media", _("Media")),
    ("note", "Note", _("Notes")),
)


COMMITTED_KINDS = (
    "person", "family", "event", "place", "source",
    "citation", "repository", "media", "note",
)


@contextmanager
def change_times_from_file(database, before):
    """
    While an import runs, a new object keeps the change time the file gives
    it (a GEDCOM CHAN, a Gramps XML change attribute), and one with none
    keeps none (0), instead of Gramps stamping it with the time of the
    import. Adding a tag or a citation during the import does not change
    that. A sync then sees the file's own dates, and an export writes a
    change date only where the file had one.

    Gramps' commit stamps the present time unless it is given a time; 0
    counts as none, so 0.5 is given, which int() turns into 0.
    """
    old = set().union(*before.values())
    saved = {}
    for kind in COMMITTED_KINDS:
        name = "commit_" + kind
        original = getattr(database, name)
        saved[name] = original

        def commit(obj, transaction, change_time=None, _original=original):
            if not change_time and obj.handle not in old:
                change_time = obj.change or 0.5
            return _original(obj, transaction, change_time)

        setattr(database, name, commit)
    try:
        yield
    finally:
        for name in saved:
            delattr(database, name)  # the class's own method shows again


def tag_imported(database, before):
    """
    Add the Gramps "tag on import" tag to every new object, keeping its
    change time; for importers that do not do it themselves.
    """
    if database.get_feature("skip-import-additions") or not config.get(
        "preferences.tag-on-import"
    ):
        return
    name = time.strftime(config.get("preferences.tag-on-import-format"))
    with DbTxn(_("Tag imported objects"), database) as trans:
        tag = database.get_tag_from_name(name)
        if tag is None:
            tag = Tag()
            tag.set_name(name)
            database.add_tag(tag, trans)
        for kind in COMMITTED_KINDS:
            get = getattr(database, "get_%s_from_handle" % kind)
            commit = getattr(database, "commit_" + kind)
            for handle in set(getattr(database, "get_%s_handles" % kind)()) - before[kind]:
                obj = get(handle)
                if tag.handle not in obj.get_tag_list():
                    obj.add_tag(tag.handle)
                    commit(obj, trans, obj.change or 0.5)


def snapshot(database):
    """The handles of every object, by kind, before an import."""
    return {
        kind: set(getattr(database, "get_%s_handles" % kind)())
        for kind, _class, _label in KINDS
    }


class _Text:
    """Note text with links to Gramps objects."""

    def __init__(self):
        self.parts = []
        self.length = 0
        self.tags = []

    def add(self, text, link=None, mono=False):
        start = self.length
        self.parts.append(text)
        self.length += len(text)
        if link:
            self.tags.append(
                StyledTextTag(StyledTextTagType.LINK, link, [(start, self.length)])
            )
        if mono:
            self.tags.append(
                StyledTextTag(StyledTextTagType.FONTFACE, "Monospace", [(start, self.length)])
            )

    def line(self, text="", **kwargs):
        self.add(text, **kwargs)
        self.add("\n")

    def bold(self, text):
        start = self.length
        self.line(text)
        self.tags.append(
            StyledTextTag(StyledTextTagType.BOLD, None, [(start, start + len(text))])
        )

    def styled(self):
        return StyledText("".join(self.parts), self.tags)


def _label(database, kind, obj):
    """An object named the way Gramps lists it: ID and name or title."""
    from gramps.gen.display.name import displayer as name_displayer

    name = ""
    if kind == "person":
        name = name_displayer.display(obj)
    elif kind in ("source",):
        name = obj.get_title()
    elif kind == "place":
        name = obj.get_title() or obj.get_name().get_value()
    elif kind in ("event", "media"):
        name = obj.get_description() or (str(obj.get_type()) if kind == "event" else "")
    elif kind == "repository":
        name = obj.get_name()
    elif kind == "citation":
        name = obj.get_page()
    elif kind == "note":
        name = obj.get()[:60].replace("\n", " ")
    return ("%s %s" % (obj.get_gramps_id(), name)).strip()


def record_import(
    database, filename, before, importer, description, version, messages, extra=None
):
    """
    Add the citation and its report note for an import that has just ended.

    :param before: the snapshot taken before the import
    :param importer: the importer addon's name, such as "PR Gedcom"; the
        source is "<importer> importer"
    :param description: what the importer reads, for the source
    :param version: the format read, for the note, such as "GEDCOM 5.5.1"
    :param messages: the problems the importer reported
    :param extra: more lines for the note, such as the media files extracted
    :returns: the citation's Gramps ID, or None
    """
    if database.get_feature("skip-import-additions"):
        return None
    try:
        return _record(
            database, filename, before, importer, description, version, messages, extra or []
        )
    except Exception:  # never lose the import over its record
        LOG.warning("could not record the import", exc_info=True)
        return None


def _record(database, filename, before, importer, description, version, messages, extra):
    filename = os.path.abspath(filename)
    after = snapshot(database)
    new = {kind: after[kind] - before[kind] for kind in after}

    text = _Text()
    text.bold(_("Import of %s") % filename)
    text.line(
        _("Imported on %(date)s by %(importer)s, as %(version)s.")
        % {"date": time.strftime("%Y-%m-%d %H:%M"), "importer": importer, "version": version}
    )
    counts = [
        "%s: %d" % (label, len(new[kind])) for kind, _c, label in KINDS if new[kind]
    ]
    text.line(_("New objects:") + " " + (", ".join(counts) or _("none")))
    if extra:  # such as the media files extracted and the base media path
        text.line()
        text.bold(_("Media files"))
        for line in extra:
            text.line(line)

    # Objects that hold data the importer did not read, as attributes
    unread = []
    for kind, class_name, _label_text in KINDS:
        if kind not in ("person", "family", "event", "citation", "source", "media"):
            continue
        get = getattr(database, "get_%s_from_handle" % kind)
        for handle in sorted(new[kind]):
            obj = get(handle)
            tags = [
                str(a.get_type())
                for a in obj.get_attribute_list()
                if str(a.get_type()).startswith(UNREAD_PREFIX)
            ]
            if tags:
                unread.append((class_name, handle, _label(database, kind, obj), tags))
    # Notes the 5.5.1 importer wrote for records it could not take in
    skipped = []
    for handle in sorted(new["note"]):
        note = database.get_note_from_handle(handle)
        if str(note.get_type()) == _("GEDCOM import"):  # the 5.5.1 importer's
            skipped.append((handle, _label(database, "note", note)))

    if messages:
        text.line()
        text.bold(_("Problems the importer reported (%d)") % len(messages))
        for message in messages:
            text.line(message.rstrip("\n"), mono=True)
    if unread:
        text.line()
        text.bold(
            _("Objects with data the importer did not read, kept as attributes (%d)")
            % len(unread)
        )
        for class_name, handle, label, tags in unread:
            text.add("%s %s" % (_(class_name), label), link="gramps://%s/handle/%s" % (class_name, handle))
            text.line(": " + ", ".join(tags))
    if skipped:
        text.line()
        text.bold(_("Notes with records that were not imported (%d)") % len(skipped))
        for handle, label in skipped:
            text.line(_("Note") + " " + label, link="gramps://Note/handle/%s" % handle)
    if not (messages or unread or skipped):
        text.line()
        text.line(_("No problems were reported."))

    title = "%s importer" % importer
    with DbTxn(_("Record of the import"), database) as trans:
        # One source for each importer addon; each import adds a citation
        source = None
        for handle in database.get_source_handles():
            candidate = database.get_source_from_handle(handle)
            if candidate.get_title() == title:
                source = candidate
                break
        if source is None:
            source = Source()
            source.set_title(title)
            source.set_author("Gramps addon %s" % importer)
            source.set_publication_info(description)
            source.set_privacy(True)
            database.add_source(source, trans)

        note = Note()
        note.set_styledtext(text.styled())
        note_type = NoteType()
        note_type.set((NoteType.CUSTOM, NOTE_TYPE))
        note.set_type(note_type)
        note.set_privacy(True)
        database.add_note(note, trans)

        citation = Citation()
        citation.set_reference_handle(source.get_handle())
        citation.set_page(filename)
        today = time.localtime()
        date = Date()
        date.set_yr_mon_day(today.tm_year, today.tm_mon, today.tm_mday)
        citation.set_date_object(date)
        citation.add_note(note.get_handle())
        citation.set_privacy(True)
        database.add_citation(citation, trans)

        # The Gramps preference to add a source on import ("Source GEDCOM
        # import"): the import citation goes on each new person, family
        # and media object with no citation, as Gramps' GEDCOM import does
        # with a source of its own. Their change times are kept.
        cited = 0
        if config.get("preferences.default-source"):
            for kind in ("person", "family", "media"):
                get = getattr(database, "get_%s_from_handle" % kind)
                commit = getattr(database, "commit_" + kind)
                for handle in new[kind]:
                    obj = get(handle)
                    if not obj.get_citation_list():
                        obj.add_citation(citation.get_handle())
                        commit(obj, trans, obj.change or 0.5)
                        cited += 1
    LOG.debug(
        "import: recorded as citation %s, cited by %d objects", citation.get_gramps_id(), cited
    )
    return citation.get_gramps_id()
