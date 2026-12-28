#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2000-2006  Donald N. Allingham
# Copyright (C) 2011       Tim G L Lyons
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
# You should have received a copy of the GNU General Public License along
# with this program; if not, see <https://www.gnu.org/licenses/>.
#

"""
PR Gedcom: import GEDCOM 5.5.1 (a fork of Gramps 6.0 importgedcom.py, with
PLAC.FORM support) or GEDCOM 7 (gramps-gedcom7 by David Straub), chosen by
the version the file states in its header.
"""

# ------------------------------------------------------------------------
#
# Set up logging
#
# ------------------------------------------------------------------------
import logging

LOG = logging.getLogger(".PRGedcom")

# ------------------------------------------------------------------------
#
# Gramps modules
#
# ------------------------------------------------------------------------
from gramps.gen.const import GRAMPS_LOCALE as glocale

_trans = glocale.translation
_ = _trans.gettext
from gramps.gen.errors import DbError, GedcomError
from gramps.plugins.lib.libmixin import DbMixin
from gramps.gen.utils.libformatting import ImportInfo
from gramps.gen.utils.file import media_path, media_path_full
import importlib
import os
import time

from PRGedcomSettings import CONFIG, save_config
from PRGedcomReport import show_report
from PRGedcomImportRecord import change_times_from_file, record_import, snapshot, tag_imported

import PRGedcomPlaces
import PRGedcomLib as libgedcom

# Reload the helpers too when Plugin Manager > Reload is used
importlib.reload(PRGedcomPlaces)
importlib.reload(libgedcom)

from gramps.gen.config import config


# -------------------------------------------------------------------------
#
# importData
#
# -------------------------------------------------------------------------
IMPORTER = "PR Gedcom"
IMPORTER_DESCRIPTION = _("GEDCOM 5.5.1 and 7 importer")


def gedcom_version(filename):
    """
    Return the GEDCOM version the header states (HEAD.GEDC.VERS), such as
    "5.5.1" or "7.0"; "" when there is none.
    """
    try:
        with open(filename, "rb") as ifile:
            head = ifile.read(8192)
    except OSError:
        return ""
    for encoding in ("utf-8-sig", "utf-16"):
        try:
            text = head.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "HEAD" in text[:40]:
            break
    else:
        text = head.decode("latin-1")
    in_gedc = False
    for raw in text.splitlines()[1:]:
        parts = raw.strip().split(None, 2)
        if not parts:
            continue
        if parts[0] == "0":
            break
        if parts[0] == "1":
            in_gedc = len(parts) > 1 and parts[1] == "GEDC"
        elif in_gedc and parts[0] == "2" and len(parts) > 2 and parts[1] == "VERS":
            return parts[2].strip()
    return ""


def keep_custom_place_types():
    """
    gramps-gedcom7 maps FORM words it does not know (Township, ...) to
    Unknown; keep them as custom place types, as the 5.5.1 import does.
    """
    import PRGedcom7Adapter

    PRGedcom7Adapter.patch_place_types(PRGedcomPlaces.place_type_from_form)


UNREAD_PREFIX = libgedcom.UNREAD_PREFIX  # "GEDCOM ", as for 5.5.1 files
_UNREAD = {"xrefs": {}, "structures": []}


def structure_lines(structure, level):
    """A GEDCOM 7 structure and everything under it, as GEDCOM lines."""
    payload = structure.pointer if structure.pointer else (structure.text or "")
    parts = str(payload).split("\n")
    out = [("%d %s %s" % (level, structure.tag, parts[0])).rstrip()]
    out += [("%d CONT %s" % (level + 1, part)).rstrip() for part in parts[1:]]
    for child in structure.children:
        out += structure_lines(child, level + 1)
    return out


def attach_unread(objects):
    """
    Keep each structure gramps-gedcom7 did not read as an attribute of the
    person, family, source or media object made from its record. The value
    is the GEDCOM lines: the lines leading to it from the record (without
    their other substructures), then the structure itself. Structures of
    other records (repositories, notes, the header) stay in the report only.
    """
    from gramps.gen.lib import Family, Media, Person, Source, SrcAttribute, Attribute

    by_handle = {
        obj.handle: obj
        for obj in objects
        if isinstance(obj, (Person, Family, Source, Media))
    }
    kept = 0
    for structure in _UNREAD["structures"]:
        chain = []
        node = structure
        while node.parent is not None:
            chain.append(node)
            node = node.parent
        record = node
        target = by_handle.get(_UNREAD["xrefs"].get(record.xref or ""))
        if target is None:
            continue
        chain.reverse()  # from the record's child down to the structure
        lines = []
        for level, step in enumerate(chain[:-1], start=1):
            payload = step.pointer if step.pointer else (step.text or "")
            lines.append(("%d %s %s" % (level, step.tag, str(payload).split("\n")[0])).rstrip())
        lines += structure_lines(structure, len(chain))
        attr = SrcAttribute() if isinstance(target, Source) else Attribute()
        attr.set_type(UNREAD_PREFIX + structure.tag)
        attr.set_value("\n".join(lines))
        target.add_attribute(attr)
        kept += 1
    LOG.debug("import: %d unread GEDCOM 7 structures kept as attributes", kept)


def medium_from_medi(database, before):
    """
    GEDCOM 5.5.1 puts a source's medium under the call number of its
    repository link (REPO.CALN.MEDI). Ancestry writes it on the source as
    _MEDI instead. Gramps keeps that as a _MEDI attribute, which stays so
    that a 5.5.1 export can give it back; here the medium is also set on
    the repository links that still have Gramps' default, Book, so that it
    is in the standard place too.
    """
    from gramps.gen.db import DbTxn
    from gramps.gen.lib import SourceMediaType

    changed = []
    for handle in set(database.get_source_handles()) - before.get("source", set()):
        source = database.get_source_from_handle(handle)
        medi = [a.get_value().strip() for a in source.get_attribute_list() if str(a.get_type()) == "_MEDI"]
        if not medi or not medi[0]:
            continue
        medium = SourceMediaType()
        medium.set_from_xml_str(medi[0].capitalize())
        refs = [r for r in source.get_reporef_list() if int(r.get_media_type()) == SourceMediaType.BOOK]
        if not refs or int(medium) == SourceMediaType.BOOK:
            continue
        for ref in refs:
            ref.set_media_type(medium)
        changed.append(source)
    if changed:
        with DbTxn(_("Source media from _MEDI"), database) as trans:
            for source in changed:
                # keep the file's change time, or none
                database.commit_source(source, trans, source.change or 0.5)
    LOG.debug("import: medium set from _MEDI on %d sources", len(changed))


def unique_ids(objects, db):
    """
    gramps-gedcom7 gives each record the ID of its cross-reference, such as
    I1, even when the tree has that ID already. Keep the file's ID where it
    is free, as the 5.5.1 import does, and give the next free ID otherwise.
    """
    taken = {}
    changed = 0
    for obj in objects:
        kind = type(obj).__name__.lower()
        gramps_id = getattr(obj, "gramps_id", None)
        if not gramps_id or kind == "tag":
            continue
        has = getattr(db, "has_%s_gramps_id" % kind, None)
        seen = taken.setdefault(kind, set())
        if gramps_id in seen or (has and has(gramps_id)):
            find_next = getattr(db, "find_next_%s_gramps_id" % kind)
            new_id = find_next()
            while new_id in seen:
                new_id = find_next()
            obj.gramps_id = new_id
            changed += 1
        seen.add(obj.gramps_id)
    LOG.debug("import: %d IDs already in the tree were replaced", changed)


def set_birth_death(objects):
    """
    gramps-gedcom7 does not mark which event is a person's birth and death,
    so Gramps showed no birth or death date, and exports left them out. Mark
    the first Birth and Death in which the person is primary, as Gramps'
    own set_birth_death_index does.
    """
    from gramps.gen.lib import Event, Person

    events = {obj.handle: obj for obj in objects if isinstance(obj, Event)}
    marked = 0
    for person in objects:
        if not isinstance(person, Person):
            continue
        birth = death = -1
        for index, ref in enumerate(person.get_event_ref_list()):
            event = events.get(ref.ref)
            if event is None or not ref.get_role().is_primary():
                continue
            if birth == -1 and event.get_type().is_birth():
                birth = index
            elif death == -1 and event.get_type().is_death():
                death = index
        if person.get_birth_ref() is None and birth != -1:
            person.birth_ref_index = birth
            marked += 1
        if person.get_death_ref() is None and death != -1:
            person.death_ref_index = death
    LOG.debug("import: birth and death marked for %d people", marked)


def keep_unread_as_attributes():
    """Patch gramps-gedcom7 in memory so that unread data becomes attributes."""
    import PRGedcom7Adapter

    def make_build(orig_build):
        def build_objects(gedcom_structures, db, xref_handle_map, *args, **kwargs):
            _UNREAD["xrefs"] = xref_handle_map
            _UNREAD["structures"] = []
            return orig_build(gedcom_structures, db, xref_handle_map, *args, **kwargs)

        return build_objects

    def make_summarize(orig_summarize):
        def summarize_unread(structures):
            _UNREAD["structures"] = list(structures)
            return orig_summarize(structures)

        return summarize_unread

    def make_add(orig_add):
        return lambda objects, db, *args, **kwargs: add_objects_to_database(
            orig_add, objects, db, *args, **kwargs
        )

    PRGedcom7Adapter.patch_import(make_build, make_summarize, make_add)


def add_objects_to_database(orig_add, objects, db, *args, **kwargs):
    """Fix up the objects gramps-gedcom7 built, then commit them."""
    try:
        attach_unread(objects)
    except Exception:  # never lose the import over this
        LOG.warning("could not keep unread GEDCOM 7 data", exc_info=True)
    try:
        unique_ids(objects, db)
    except Exception:
        LOG.warning("could not check IDs", exc_info=True)
    try:
        from PRGedcomUnread import standard_identifiers

        standard_identifiers(objects)
    except Exception:
        LOG.warning("could not keep FamilySearch IDs", exc_info=True)
    try:
        set_birth_death(objects)
    except Exception:
        LOG.warning("could not mark births and deaths", exc_info=True)
    return orig_add(objects, db, *args, **kwargs)


def import_gedcom7(database, filename, user, gedzip=False, record_lines=None):
    """Import a GEDCOM 7 file, or a GEDZIP archive, with gramps-gedcom7."""
    try:
        import gramps_gedcom7
    except ImportError as err:
        user.notify_error(
            _("GEDCOM 7 import is not available"),
            _("The gramps-gedcom7 library could not be loaded: %s") % err,
        )
        return None
    keep_custom_place_types()
    keep_unread_as_attributes()

    steps = {"started": False, "done": 0}

    def progress(done, total):
        if not steps["started"] and total:
            user.begin_progress(_("Import"), _("Reading GEDCOM 7 file"), total)
            steps["started"] = True
        while steps["started"] and steps["done"] < done:
            user.step_progress()
            steps["done"] += 1

    LOG.debug("import: GEDCOM 7 file %s", filename)
    before = snapshot(database)
    try:
        with change_times_from_file(database, before):
            if gedzip:
                report = gramps_gedcom7.import_gedzip(filename, database, progress=progress)
            else:
                report = gramps_gedcom7.import_gedcom(filename, database, progress=progress)
    except Exception as err:  # the library raises ValueError and its own errors
        LOG.warning("GEDCOM 7 import failed", exc_info=True)
        user.notify_error(_("Error reading GEDCOM file"), str(err))
        return None
    finally:
        if steps["started"]:
            user.end_progress()
    messages = report.messages() if report else []
    # a FamilySearch ID is kept now, as the _FSFTID attribute
    messages = [m for m in messages if not m.split(":")[0].endswith("> _FSFTID")]
    # Name the GEDCOM version in each line, as a line is often quoted alone
    file_version = gedcom_version(filename) if not gedzip else ""
    messages = ["GEDCOM %s %s" % (file_version or "7.0", m) for m in messages]
    try:
        tag_imported(database, before)  # gramps-gedcom7 does not
    except Exception:
        LOG.warning("could not tag the imported objects", exc_info=True)
    record_import(
        database,
        filename,
        before,
        IMPORTER,
        IMPORTER_DESCRIPTION,
        "GEDCOM 7 (GEDZIP)" if gedzip else "GEDCOM %s" % (file_version or "7.0"),
        messages,
        extra=record_lines,
    )
    if messages:
        show_report(
            user,
            _("GEDCOM import report: %s errors detected") % len(messages),
            messages,
            note=_("Imported from:") + " " + filename,
        )
    return ImportInfo({_("Results"): _("done")})


def gedzip_members(archive, mic):
    """{entry name: Member} for the media files of an open GEDZIP archive."""
    members = {}
    for info in archive.infolist():
        if info.is_dir() or info.filename == "gedcom.ged":
            continue
        if mic.safe_parts(info.filename) is None:
            LOG.warning("Skipping unsafe GEDZIP entry: %s", info.filename)
            continue
        try:
            mtime = time.mktime(info.date_time + (0, 0, -1))
        except (OverflowError, ValueError):
            mtime = 0
        members[info.filename] = mic.Member(
            info.filename,
            info.file_size,
            mtime,
            lambda name=info.filename: archive.open(name),
        )
    return members


def referenced_files(filename):
    """The archive entries that the GEDCOM data names in a FILE structure."""
    from gedcom7 import gedzip as g7gedzip

    names = set()
    with g7gedzip.GedzipReader(filename) as reader:
        stack = list(reader.records)
        while stack:
            structure = stack.pop()
            stack.extend(structure.children)
            if structure.tag == "FILE" and g7gedzip.is_local_file(structure.text or ""):
                try:
                    names.add(g7gedzip.entry_name(structure.text))
                except ValueError:
                    pass
    return names


def ask_gedzip_mode(database, filename, user, mic, linked, unlinked, folder):
    """The media choice dialog for a GEDZIP archive; None if cancelled."""
    base = media_path(database)
    matched = sum(1 for name in linked if mic.match_target(base, name, False))
    bookmark = _("The folder is added to the bookmarks of the file selector.")
    if database.get_number_of_media():
        base_note = _(
            "The catalog of media files is updated so Gramps can find the "
            "extracted files."
        )
    else:
        base_note = _(
            "This tree has no media yet, so its base media path will be set "
            "to the new folder."
        )
    unlinked_note = ""
    if unlinked:
        unlinked_note = "\n\n" + _(
            "%d files in the archive are not used by any media object. They "
            "go into an \"unlinked\" folder inside that folder."
        ) % len(unlinked)
    choices = (
        (
            mic.MODE_AS_PACKED,
            _("Tree Data and media, as packed"),
            _(
                "The media files are extracted into one new folder, and Gramps "
                "is set up to find them there."
            ),
            _("The media files will be extracted into this folder:")
            + "\n"
            + folder
            + "\n"
            + _("If an earlier import of this archive made it, it is used again: identical files are skipped.")
            + "\n\n"
            + _("The paths in the archive are kept: the folder becomes the base media path, so each media object keeps the path the archive gives it.")
            + "\n\n"
            + base_note
            + "\n"
            + bookmark
            + unlinked_note,
        ),
        (
            mic.MODE_MATCHING,
            _("Tree Data and media, into matching folders"),
            _(
                "For an archive made from a tree with the same base media path. "
                "Media files are extracted into the folders where they belong."
            ),
            _("%(matched)d of %(count)d files have a matching folder here.")
            % {"matched": matched, "count": len(linked)}
            + "\n\n"
            + _(
                "Identical files are skipped. If a different file with the same "
                "name is already there, you choose to keep it, overwrite it, or "
                "extract the new file with another name."
            )
            + "\n\n"
            + _("Files with no matching folder go into this folder:")
            + "\n"
            + folder
            + "\n"
            + bookmark
            + unlinked_note,
        ),
        (
            mic.MODE_DATA_ONLY,
            _("Tree Data only"),
            _("A last resort: import the records, but extract no media files."),
            _(
                "Use this if the media files are already on this computer, for "
                "example from an earlier import. The catalog of media files is "
                "kept, so each entry can be linked to a copy you already have."
            ),
        ),
    )
    count = len(linked) + len(unlinked)
    header = _trans.ngettext(
        "%(file)s contains %(count)d media file. How should it be imported?",
        "%(file)s contains %(count)d media files. How should they be imported?",
        count,
    ) % {"file": os.path.basename(filename), "count": count}
    return mic.ask_mode(
        user,
        _("Import GEDZIP archive"),
        header,
        choices,
        CONFIG.get("import.gedzip-media"),
    )


def importGedzip(database, filename, user):
    """
    Import a GEDZIP (.gdz) archive: a GEDCOM 7 file with its media files.

    gramps-gedcom7 reads the data; the media files are extracted here, as
    chosen in the media choices dialog: as packed (into one new
    folder), into matching folders, or not at all.
    """
    import PRGedcomMedia as mic  # the media import code, kept in this addon

    import zipfile

    try:
        archive = zipfile.ZipFile(filename)
        referenced = referenced_files(filename)
    except Exception as err:  # zipfile and gedcom7 raise their own errors
        user.notify_error(_("%s could not be opened") % filename, str(err))
        return None

    base = media_path(database)
    before = set(database.get_media_handles())
    # The same folder each time for the same archive, not "name (2)"; it may
    # be the base media path itself, which an earlier import set to it.
    folder_name = os.path.basename(filename) + ".media"
    if os.path.basename(os.path.normpath(base)) == folder_name:
        folder = base
    else:
        folder = os.path.join(base, folder_name)
    with archive:
        members = gedzip_members(archive, mic)
        # Sidecar files (such as photo.jpg.xmp) follow their media files
        media, sidecars = mic.split_sidecars(members)
        linked = {name: member for name, member in media.items() if name in referenced}
        unlinked = [name for name in media if name not in referenced]

        if getattr(user, "uistate", None) is not None and members:
            mode = ask_gedzip_mode(database, filename, user, mic, linked, unlinked, folder)
            if mode is None:
                return None
            CONFIG.set("import.gedzip-media", mode)
            save_config()
        else:
            mode = CONFIG.get("import.gedzip-media")
            if mode not in (mic.MODE_AS_PACKED, mic.MODE_MATCHING, mic.MODE_DATA_ONLY):
                mode = mic.MODE_AS_PACKED
        LOG.debug("import: GEDZIP media %s, %d files", mode, len(members))

        cli_action = CONFIG.get("import.conflict-action")
        question = _(
            "A different file with this name is already in the folder. "
            "Keep the file that is there, overwrite it with the file "
            "from the archive, or extract the file from the archive "
            "with a new name?"
        )
        source_label = _("In the archive")

        # Files that are the same (md5 checksum) as a media object already in
        # the tree are not extracted: the new links will use that object.
        reuse = {}
        if before:
            known = mic.media_by_checksum(database)
            for name, member in linked.items():
                handle = known.get(member.md5())
                if handle:
                    reuse[name] = handle
        to_extract = {name: member for name, member in linked.items() if name not in reuse}
        # Web links: the same address is the same media object
        web = {}
        for handle in before:
            path = database.get_media_from_handle(handle).get_path()
            if mic.is_url(path):
                web.setdefault(path, handle)

        actions = []
        lines = []
        leftovers = []
        if mode == mic.MODE_MATCHING:
            planned = mic.plan_matching(
                to_extract,
                base,
                user,
                cli_action,
                allow_absolute=False,
                source_label=source_label,
                question=question,
            )
            if planned is None:
                return None  # cancelled: nothing has been changed
            actions, counts, leftovers = planned
            lines = mic.count_lines(counts)
        elif mode == mic.MODE_AS_PACKED:
            leftovers = list(to_extract)
        if mode == mic.MODE_DATA_ONLY:
            unlinked = []
        used_folder = None
        if leftovers or unlinked:
            used_folder = folder
            # The folder of an earlier import of this archive is used again:
            # identical files are skipped, other files with the same name
            # get the Keep / Overwrite / Rename question.
            targets = {name: linked[name] for name in leftovers}
            targets.update({"unlinked/" + name: members[name] for name in unlinked})
            planned = mic.plan_into_folder(
                targets, folder, user, cli_action, source_label=source_label, question=question
            )
            if planned is None:
                return None
            more, counts = planned
            actions += more
            written = sum(
                1 for action in more if action[0] in linked and action[4] in ("write", "replace")
            )
            if written and mode == mic.MODE_MATCHING:
                lines.append(
                    _trans.ngettext(
                        "%(files)d file with no matching folder was extracted into:\n%(folder)s",
                        "%(files)d files with no matching folder were extracted into:\n%(folder)s",
                        written,
                    )
                    % {"files": written, "folder": folder}
                )
            elif written:
                lines.append(mic.extracted_line(written, folder))
            counts["new"] = 0  # said above
            lines += mic.count_lines(counts)
            if unlinked:
                lines.append(
                    _trans.ngettext(
                        "%d file that no media object uses is in the \"unlinked\" folder.",
                        "%d files that no media object uses are in the \"unlinked\" folder.",
                        len(unlinked),
                    )
                    % len(unlinked)
                )
        if sidecars and mode != mic.MODE_DATA_ONLY:
            moved = {"unlinked/" + name: name for name in unlinked}
            reused = {}
            for name, handle in reuse.items():
                path = database.get_media_from_handle(handle).get_path()
                reused[name] = (media_path_full(database, path), os.path.isabs(path))
            planned = mic.plan_sidecars(
                members,
                sidecars,
                [(moved.get(action[0], action[0]), *action[1:]) for action in actions],
                reused,
                user,
                cli_action,
                source_label,
            )
            if planned is None:
                return None
            actions += planned[0]
            lines += mic.sidecar_lines(planned[1])
        if reuse:
            lines.append(
                _trans.ngettext(
                    "%d file is the same as a media object already in the tree, which is used instead of a new one:",
                    "%d files are the same as media objects already in the tree, which are used instead of new ones:",
                    len(reuse),
                )
                % len(reuse)
            )
            for name, handle in sorted(reuse.items()):
                old = database.get_media_from_handle(handle)
                lines.append("  %s = %s %s" % (name, old.get_gramps_id(), old.get_path()))
        try:
            mic.extract(actions)
        except (zipfile.BadZipFile, OSError) as err:
            user.notify_error(_("Error extracting media files"), str(err))
            return None

    # The base media path: the new folder, when the tree has no media yet,
    # so each media object keeps the archive's path; else the one in use,
    # stored if it was only Gramps' fallback. Decided now, so that the
    # import record can say it.
    stored = database.get_mediapath()
    if used_folder and mode == mic.MODE_AS_PACKED and not before:
        new_base = used_folder
    elif not stored:
        new_base = base
    else:
        new_base = None
    record_lines = list(lines)
    if new_base:
        record_lines.append(
            _("The base media path was changed from %(old)s to %(new)s")
            % {
                "old": stored or _("none (Gramps used %s)") % base,
                "new": new_base,
            }
        )
    info = import_gedcom7(database, filename, user, gedzip=True, record_lines=record_lines)
    if info is None:
        return None

    base_set = None
    if new_base:
        database.set_mediapath(new_base)
        base_set = new_base
    mic.reuse_media(database, before, {**web, **reuse})
    lookup = {
        name: (dest, absolute)
        for name, _member, dest, absolute, _operation in actions
        if name in referenced
    }
    mic.point_media_at(database, before, lookup, media_path(database))
    lines = mic.finish_media_import(database, before, lines, used_folder, base_set)
    if lines:
        title = _("Tree Data imported") if mode == mic.MODE_DATA_ONLY else _("Media files extracted")
        show_report(user, title, lines)
    return info


def importData(database, filename, user):
    """
    Import a GEDCOM file: GEDCOM 7 through gramps-gedcom7, anything else
    through the 5.5.1 parser.

    Try to handle ANSEL encoded files that are not really ANSEL encoded
    """
    version = gedcom_version(filename)
    if version.startswith("7"):
        return import_gedcom7(database, filename, user)
    LOG.debug("import: GEDCOM %s file %s", version or "(no version)", filename)

    if DbMixin not in database.__class__.__bases__:
        database.__class__.__bases__ = (DbMixin,) + database.__class__.__bases__
    try:
        # Opening in utf-8 with universal newline to allow cr, lf, and crlf
        # If the file is really UTF16 or a varient, the next block code will not
        # find anything even if it is there, but this is ok since it won't be
        # ANSEL, or is inconsistent...
        with open(
            filename, "r", encoding="utf-8", errors="replace", newline=None
        ) as ifile:
            ansel = False
            gramps = False
            for index in range(50):
                # Treat the file as though it is UTF-8 since this is the more
                # modern option; and anyway it doesn't really matter as we are
                # only trying to detect a CHAR or SOUR line which is only
                # 7-bit ASCII anyway,  and we ignore anything that can't be
                # translated.
                line = ifile.readline()
                line = line.split()
                if len(line) == 0:
                    break
                if len(line) > 2 and line[1][0:4] == "CHAR" and line[2] == "ANSEL":
                    ansel = True
                if len(line) > 2 and line[1][0:4] == "SOUR" and line[2] == "GRAMPS":
                    gramps = True
    except IOError:
        return

    if not gramps and ansel and user.uistate:
        from gramps.gui.glade import Glade

        top = Glade()
        code = top.get_object("codeset")
        code.set_active(0)
        dialog = top.toplevel
        dialog.set_transient_for(user.uistate.window)
        dialog.run()
        enc = ["ANSEL", "ANSEL", "ANSI", "ASCII", "UTF-8"]
        code_set = enc[code.get_active()]
        dialog.destroy()
    else:
        code_set = ""

    assert isinstance(code_set, str)

    try:
        ifile = open(filename, "rb")
        stage_one = libgedcom.GedcomStageOne(ifile)
        stage_one.parse()

        if code_set:
            stage_one.set_encoding(code_set)
        ifile.seek(0)
        if database.get_feature("skip-import-additions"):  # don't add source or tags
            gedparse = libgedcom.GedcomParser(
                database, ifile, filename, user, stage_one, None, None
            )
        else:
            gedparse = libgedcom.GedcomParser(
                database,
                ifile,
                filename,
                user,
                stage_one,
                # No "Import from GEDCOM" source: with that preference on,
                # the import record's citation is used instead
                None,
                (
                    config.get("preferences.tag-on-import-format")
                    if config.get("preferences.tag-on-import")
                    else None
                ),
            )
    except IOError as msg:
        user.notify_error(_("%s could not be opened\n") % filename, str(msg))
        return
    except GedcomError as msg:
        user.notify_error(
            _("Invalid GEDCOM file"),
            _("%s could not be imported") % filename + "\n" + str(msg),
        )
        return

    try:
        gedparse.pr_version = version or "5.5.1"
        read_only = database.readonly
        database.readonly = False
        before = snapshot(database)
        with change_times_from_file(database, before):
            gedparse.parse_gedcom_file(False)
        try:
            medium_from_medi(database, before)
        except Exception:
            LOG.warning("could not set source media from _MEDI", exc_info=True)
        record_import(
            database,
            filename,
            before,
            IMPORTER,
            IMPORTER_DESCRIPTION,
            "GEDCOM %s" % (version or "5.5.1"),
            [error.rstrip("\n") for error in gedparse.errors if error.strip()],
        )
        database.readonly = read_only
        ifile.close()
    except IOError as msg:
        msg = _("%s could not be opened\n") % filename
        user.notify_error(msg, str(msg))
        return
    except DbError as msg:
        user.notify_db_error(str(msg.value))
        return
    except GedcomError as msg:
        user.notify_error(_("Error reading GEDCOM file"), str(msg))
        return
    ## a "GEDCOM import report" happens in GedcomParser so this is not needed:
    ## (but the imports_test.py unittest currently requires it, so here it is)
    return ImportInfo({_("Results"): _("done")})
