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
# You should have received a copy of the GNU General Public License along
# with this program; if not, see <https://www.gnu.org/licenses/>.
#

"""
The media import code of the importers whose files carry media files in an
archive: Gramps packages (.gpkg) in Package Import Options, as
PackageImportMedia.py, and GEDZIP archives (.gdz) in PR Gedcom, as
PRGedcomMedia.py.

The two files are the same code, kept in each addon so that the importers
install on their own: change one, then copy it over the other. If the
importers become part of Gramps, the copies can become one shared module.
The log messages go to a logger named for the importer registered in the
addon's folder, so each addon's --debug option shows them.

- the dialog that asks how the media files are handled (ask_mode);
- the question when a different file with the same name is already there
  (ask_conflict), asked for every conflict before anything is extracted;
- planning "into matching folders" (plan_matching) or into one folder,
  used again on a later import of the same archive (plan_into_folder),
  and extracting (extract);
- sidecar files, such as photo.jpg.xmp, which go where their media file
  goes and take its name there (split_sidecars, plan_sidecars);
- media objects already in the tree, found by md5 checksum, used instead
  of new ones (media_by_checksum, reuse_media);
- the after-import steps: pointing the catalog of media files at the
  extracted files, the base media path, checking that every entry finds
  its file, the file selector bookmark and the summary.

An archive member is a Member: a name, a size, a time and a way to open it,
so the same code serves tar and zip archives.
"""

import hashlib
import logging
import os
import shutil
import time
from collections import Counter

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.db import DbTxn
from gramps.gen.utils.file import create_checksum, media_path_full

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext
_core = glocale.translation.gettext  # strings Gramps core already translates

ARCHIVE_EXTENSIONS = ("gdz", "gpkg", "zip")


def _logger():
    """
    The logger of the importer registered in this file's folder, such as
    ".PR GedzipImport" or ".PackageImportOptions": an import plugin for an
    archive first, then any other import plugin, then any general plugin
    (an addon that patches a built-in importer). Without a registry, as in
    a test, the folder name.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    name = None
    try:
        from gramps.gen.plug._pluginreg import GENERAL, IMPORT, PluginRegister

        register = PluginRegister.get_instance()

        def in_folder(ptype):
            return [
                pdata
                for pdata in register.type_plugins(ptype)
                if pdata.fpath and os.path.abspath(pdata.fpath) == here
            ]

        found = sorted(
            in_folder(IMPORT),
            key=lambda pdata: (getattr(pdata, "extension", "") or "") not in ARCHIVE_EXTENSIONS,
        ) or in_folder(GENERAL)
        if found:
            name = found[0].id
    except Exception:  # the registry is not there, or has changed
        name = None
    return logging.getLogger("." + (name or os.path.basename(here)))


LOG = _logger()

MODE_DATA_ONLY = "data-only"
MODE_AS_PACKED = "as-packed"
MODE_MATCHING = "matching"
MODE_TIDY = "tidy"

CONFLICT_KEEP = "keep"
CONFLICT_OVERWRITE = "overwrite"
CONFLICT_RENAME = "rename"


# ------------------------------------------------------------
#
# Archive members and paths
#
# ------------------------------------------------------------
class Member:
    """One file in an archive: its name, size, time, and how to open it."""

    def __init__(self, name, size, mtime, opener):
        self.name = name
        self.size = size
        self.mtime = mtime
        self._opener = opener
        self._md5 = None

    def open(self):
        """Return a binary file object for reading the member."""
        return self._opener()

    def md5(self):
        """Return the md5 hex digest of the member (read once)."""
        if self._md5 is None:
            md5 = hashlib.md5()
            with self.open() as src:
                for block in iter(lambda: src.read(65536), b""):
                    md5.update(block)
            self._md5 = md5.hexdigest()
        return self._md5


def safe_parts(name):
    """
    Split an archive member name into path parts, or return None if the
    name could escape the destination folder.
    """
    name = name.replace("\\", "/")
    if name.startswith("/") or (len(name) > 1 and name[1] == ":"):
        return None
    parts = [part for part in name.split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        return None
    return parts


def unique_folder(base, name):
    """
    Return a folder name under base that does not exist yet:
    name, "name (2)", "name (3)", ...
    """
    candidate = name
    count = 2
    while os.path.exists(os.path.join(base, candidate)):
        candidate = "%s (%d)" % (name, count)
        count += 1
    return candidate


def unique_file(path, taken=()):
    """
    Return path, or "name (2).ext", "name (3).ext" ... if it exists on
    disk or is in taken (paths already planned in this import).
    """
    stem, ext = os.path.splitext(path)
    candidate = path
    count = 2
    while os.path.lexists(candidate) or candidate in taken:
        candidate = "%s (%d)%s" % (stem, count, ext)
        count += 1
    return candidate


def match_target(base, name, allow_absolute=True):
    """
    Find where an archive member belongs on this computer.

    The member path is tried relative to the base media path first, then
    (Linux and macOS, if allow_absolute) as an absolute path, since the
    Gramps package writer strips the leading "/". A match needs the file's
    folder to exist already.

    :returns: (full destination path, catalog path) or None
    """
    parts = safe_parts(name)
    if parts is None:
        return None
    rel_dir = os.path.join(base, *parts[:-1])
    if os.path.isdir(rel_dir):
        return os.path.join(rel_dir, parts[-1]), "/".join(parts)
    if allow_absolute and os.sep == "/" and len(parts) > 1:
        abs_path = "/" + "/".join(parts)
        if os.path.isdir(os.path.dirname(abs_path)):
            return abs_path, abs_path
    return None


def is_url(path):
    """A web link or other URL, which is not a file on this computer."""
    return "://" in (path or "")


# ------------------------------------------------------------
#
# Dialogs
#
# ------------------------------------------------------------
def ask_mode(user, title, header, choices, saved, header_tip=None):
    """
    Show the media choice dialog: a radio button and a short line for each
    choice, with the details in a tooltip.

    :param choices: (mode, label, short text, tooltip) for each choice, in
        the order shown
    :param saved: the mode chosen last time, selected at the start
    :returns: the chosen mode, or None if cancelled
    """
    # pylint: disable=import-outside-toplevel
    from gi.repository import Gtk

    dialog = Gtk.Dialog(
        title=title,
        transient_for=getattr(user, "parent", None),
        modal=True,
    )
    dialog.add_button(_core("Cancel"), Gtk.ResponseType.CANCEL)
    dialog.add_button(_core("Import"), Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)

    def wrapped_label(text, **kwargs):
        # A fixed line length keeps wrapped labels from growing tall
        label = Gtk.Label(label=text, xalign=0, **kwargs)
        label.set_line_wrap(True)
        label.set_max_width_chars(70)
        label.set_width_chars(50)
        return label

    box = dialog.get_content_area()
    box.set_spacing(4)
    box.set_border_width(12)
    head = wrapped_label(header)
    head.set_tooltip_text(
        header_tip or _("Media files are pictures, documents and other attachments.")
    )
    box.pack_start(head, False, False, 6)

    group = None
    buttons = {}
    for mode, label, short, tip in choices:
        radio = Gtk.RadioButton.new_with_label_from_widget(group, label)
        radio.set_tooltip_text(tip)
        group = group or radio
        buttons[mode] = radio
        box.pack_start(radio, False, False, 0)
        text = wrapped_label(short, margin_start=24, margin_bottom=4)
        text.set_tooltip_text(tip)
        box.pack_start(text, False, False, 0)
    buttons.get(saved, buttons[choices[0][0]]).set_active(True)

    dialog.show_all()
    response = dialog.run()
    chosen = None
    if response == Gtk.ResponseType.OK:
        chosen = next(mode for mode, radio in buttons.items() if radio.get_active())
    dialog.destroy()
    return chosen


def ask_conflict(
    user, dest, member, remaining, source_label=None, question=None, can_rename=True
):
    """
    Ask what to do when a different file with the same name already exists.

    :param source_label: the row label for the incoming file, such as
        "In the package" or "In the archive"
    :param question: the question text, naming where the file comes from
    :param can_rename: offer Rename (not for a sidecar file, which has to
        keep the name of its media file)
    :returns: (CONFLICT_* choice, apply to the remaining conflicts) or None
        if the import is cancelled
    """
    # pylint: disable=import-outside-toplevel
    from gi.repository import GLib, Gtk

    dialog = Gtk.Dialog(
        title=_("A different file has the same name"),
        transient_for=getattr(user, "parent", None),
        modal=True,
    )
    dialog.add_button(_core("Cancel"), Gtk.ResponseType.CANCEL)
    if can_rename:
        dialog.add_button(_("Rename"), 2)
    dialog.add_button(_core("_Overwrite").replace("_", ""), 3)
    dialog.add_button(_core("Keep"), 1)
    dialog.set_default_response(1)

    box = dialog.get_content_area()
    box.set_spacing(6)
    box.set_border_width(12)
    text = Gtk.Label(xalign=0)
    text.set_line_wrap(True)
    text.set_text(
        (
            question
            or _(
                "A different file with this name is already in the folder. Keep "
                "the file that is there, overwrite it with the file from the "
                "package, or extract the file from the package with a new name?"
            )
        )
        + "\n\n"
        + dest
    )
    box.pack_start(text, False, False, 0)

    stat = os.stat(dest)
    grid = Gtk.Grid(column_spacing=18, row_spacing=4, margin_top=6)
    rows = (
        ("", _core("Size"), _core("Last Changed")),
        (_("On this computer"), stat.st_size, stat.st_mtime),
        (source_label or _("In the package"), member.size, member.mtime),
    )
    for row, (label, size, mtime) in enumerate(rows):
        if row:
            size = GLib.format_size(size)
            mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
        for column, value in enumerate((label, size, mtime)):
            cell = Gtk.Label(label=value, xalign=0)
            grid.attach(cell, column, row, 1, 1)
    box.pack_start(grid, False, False, 0)

    for_all = None
    if remaining:
        for_all = Gtk.CheckButton(
            label=_trans.ngettext(
                "Do the same for the next conflict",
                "Do the same for the other %d conflicts",
                remaining,
            )
            % remaining
        )
        box.pack_start(for_all, False, False, 6)

    dialog.show_all()
    response = dialog.run()
    apply_all = bool(for_all and for_all.get_active())
    dialog.destroy()
    choice = {1: CONFLICT_KEEP, 2: CONFLICT_RENAME, 3: CONFLICT_OVERWRITE}.get(response)
    if choice is None:
        return None
    return choice, apply_all


# ------------------------------------------------------------
#
# Planning and extracting
#
# ------------------------------------------------------------
# An action is (member name, Member, destination, absolute, operation).
# absolute keeps the catalog path absolute; otherwise it is made relative to
# the base media path. operation is "write" (new file), "replace"
# (overwrite) or "none".


def plan_matching(
    members,
    base,
    user,
    cli_action,
    allow_absolute=True,
    source_label=None,
    question=None,
):
    """
    Plan extracting each member into its matching folder on this computer.
    Identical files (same md5 checksum) are skipped; for a different file
    with the same name the user chooses Keep, Overwrite or Rename (on the
    command line: cli_action). All questions come before any extraction.

    :param members: {name: Member}
    :returns: (actions, counts, unmatched names), or None if cancelled
    """
    targets = []
    unmatched = []
    for name, member in members.items():
        target = match_target(base, name, allow_absolute)
        if target is None:
            unmatched.append(name)
            continue
        dest, catalog = target
        targets.append((name, member, dest, os.path.isabs(catalog)))
    planned = _plan_targets(targets, user, cli_action, source_label, question)
    if planned is None:
        return None
    actions, counts = planned
    return actions, counts, unmatched


def plan_into_folder(
    members, folder, user, cli_action, source_label=None, question=None, paths=None
):
    """
    Plan extracting each member into folder, with the path it has in the
    archive. The folder may be there already, from an earlier import of
    the same archive: identical files are then skipped, and for a
    different file with the same name the user chooses, as for matching
    folders, so no "folder (2)" is made.

    :param members: {name: Member}
    :param paths: {name: path inside the folder}, when not the archive path
    :returns: (actions, counts), or None if cancelled
    """
    targets = []
    for name, member in members.items():
        parts = safe_parts((paths or {}).get(name, name))
        if parts:
            targets.append((name, member, os.path.join(folder, *parts), False))
    return _plan_targets(targets, user, cli_action, source_label, question)


def _plan_targets(targets, user, cli_action, source_label, question):
    """Plan (name, member, dest, absolute) targets; None if cancelled."""
    gui = getattr(user, "uistate", None) is not None
    actions = []
    conflicts = []
    counts = Counter()
    for name, member, dest, absolute in targets:
        if not os.path.lexists(dest):
            actions.append((name, member, dest, absolute, "write"))
            counts["new"] += 1
        elif os.path.isfile(dest) and create_checksum(dest) == member.md5():
            actions.append((name, member, dest, absolute, "none"))
            counts["same"] += 1
        else:
            conflicts.append((name, member, dest, absolute))

    choice_for_all = None
    for index, (name, member, dest, absolute) in enumerate(conflicts):
        choice = choice_for_all
        if choice is None:
            if gui:
                answer = ask_conflict(
                    user,
                    dest,
                    member,
                    len(conflicts) - index - 1,
                    source_label,
                    question,
                )
                if answer is None:
                    return None  # cancelled: nothing has been changed
                choice, for_all = answer
                if for_all:
                    choice_for_all = choice
            else:
                choice = cli_action
        if choice == CONFLICT_OVERWRITE and os.path.isfile(dest):
            actions.append((name, member, dest, absolute, "replace"))
            counts["overwritten"] += 1
        elif choice == CONFLICT_KEEP and os.path.isfile(dest):
            actions.append((name, member, dest, absolute, "none"))
            counts["kept"] += 1
        else:
            taken = {action[2] for action in actions}
            actions.append((name, member, unique_file(dest, taken), absolute, "write"))
            counts["renamed"] += 1
    return actions, counts


# The same rules as when a package is exported. ".json" only counts after the
# full name, since "family.json" may be unrelated to "family.jpg".
SIDECAR_FULL_NAME = (
    ".xmp", ".pp3", ".dop", ".mie", ".json", ".supplemental-metadata.json"
)
SIDECAR_STEM = (".xmp", ".aae", ".mie", ".thm")
SIDECAR_EXTENSIONS = {
    os.path.splitext("x" + ext)[1] for ext in SIDECAR_FULL_NAME + SIDECAR_STEM
}


def split_sidecars(members):
    """
    Separate the sidecar files from the media files they belong to. A
    sidecar file without its media file in the same folder of the archive
    counts as a media file.

    :param members: {name: Member}
    :returns: (media members, {sidecar name: {media name: the part of the
        media file name that the sidecar name starts with}})
    """
    owners = {}  # lower case sidecar name -> {media name: shared part}
    for name in members:
        folder, slash, file = name.rpartition("/")
        stem, extension = os.path.splitext(file)
        if extension.lower() in SIDECAR_EXTENSIONS:
            continue
        for shared, extensions in ((file, SIDECAR_FULL_NAME), (stem, SIDECAR_STEM)):
            for ext in extensions:
                key = folder + slash + (shared + ext).lower()
                owners.setdefault(key, {}).setdefault(name, shared)
    media, sidecars = {}, {}
    for name, member in members.items():
        folder, slash, file = name.rpartition("/")
        found = None
        if os.path.splitext(file)[1].lower() in SIDECAR_EXTENSIONS:
            found = owners.get(folder + slash + file.lower())
        if found:
            sidecars[name] = found
        else:
            media[name] = member
    return media, sidecars


def plan_sidecars(
    members, sidecars, actions, reused, user, cli_action, source_label=None
):
    """
    Plan each sidecar file beside its media file, wherever that goes, and
    with its new name if it gets one:

    - media file extracted, or the same file is already there: the sidecar
      goes beside it. If a different sidecar is there, the user chooses
      Keep or Overwrite.
    - media file overwritten: its sidecar is overwritten too.
    - media file not extracted because a different file was kept: neither
      is the sidecar, which would describe the wrong file.

    :param sidecars: from split_sidecars
    :param actions: the planned actions of the media files
    :param reused: {media name: (path of the same file in the tree,
        absolute)}, for media files that are not extracted
    :param source_label: as for ask_conflict
    :returns: (actions, counts), or None if cancelled
    """
    places = {name: (dest, absolute, "same") for name, (dest, absolute) in reused.items()}
    for name, member, dest, absolute, operation in actions:
        if operation == "none" and create_checksum(dest) != member.md5():
            operation = "kept"
        places[name] = (dest, absolute, operation)

    planned = {}  # destination -> action
    conflicts = []
    counts = Counter()
    for name, owners in sidecars.items():
        member = members[name]
        file = name.rpartition("/")[2]
        for owner, shared in owners.items():
            if owner not in places:
                continue
            media_dest, absolute, operation = places[owner]
            if operation == "kept":
                counts["left"] += 1
                continue
            folder, media_file = os.path.split(media_dest)
            owner_file = owner.rpartition("/")[2]
            new_name = file
            if media_file != owner_file:  # renamed: so is the sidecar
                if shared != owner_file:
                    media_file = os.path.splitext(media_file)[0]
                new_name = media_file + file[len(shared) :]
            dest = os.path.join(folder, new_name)
            if dest in planned:
                if planned[dest][1].md5() != member.md5():
                    LOG.warning("Sidecar %s not extracted: %s is taken", name, dest)
                continue
            if not os.path.lexists(dest):
                what = "write"
                if owner in reused and not os.access(folder, os.W_OK):
                    # such as photos on a read-only drive: not worth
                    # stopping the import for
                    LOG.warning("Sidecar %s not extracted: cannot write %s", name, dest)
                    counts["left"] += 1
                    continue
            elif os.path.isfile(dest) and create_checksum(dest) == member.md5():
                what = "none"
            elif operation == "replace" and os.path.isfile(dest):
                what = "replace"
            else:
                what = "none"
                if os.path.isfile(dest):
                    conflicts.append(dest)
            planned[dest] = (name, member, dest, absolute, what)

    gui = getattr(user, "uistate", None) is not None
    choice_for_all = None
    for index, dest in enumerate(conflicts):
        choice = choice_for_all or cli_action
        if gui and not choice_for_all:
            answer = ask_conflict(
                user,
                dest,
                planned[dest][1],
                len(conflicts) - index - 1,
                source_label,
                question=_(
                    "A different sidecar file, with details about the same "
                    "media file, is already in the folder. Keep the file that "
                    "is there, or overwrite it with the new one?"
                ),
                can_rename=False,
            )
            if answer is None:
                return None  # cancelled: nothing has been changed
            choice, for_all = answer
            if for_all:
                choice_for_all = choice
        if choice == CONFLICT_OVERWRITE:
            planned[dest] = planned[dest][:4] + ("replace",)
        else:
            counts["kept"] += 1
    actions = list(planned.values())
    counts["written"] = sum(1 for action in actions if action[4] != "none")
    return actions, counts


def sidecar_lines(counts):
    """Summary lines for the counts plan_sidecars returns."""
    texts = (
        (
            "written",
            "%d sidecar file was extracted beside its media file.",
            "%d sidecar files were extracted beside their media files.",
        ),
        (
            "kept",
            "%d different sidecar file already there was kept.",
            "%d different sidecar files already there were kept.",
        ),
        (
            "left",
            "%d sidecar file was not extracted, because its media file was not.",
            "%d sidecar files were not extracted, because their media files were not.",
        ),
    )
    return [
        _trans.ngettext(singular, plural, counts[key]) % counts[key]
        for key, singular, plural in texts
        if counts[key]
    ]


def media_by_checksum(database):
    """
    {md5 checksum: handle} of the media objects in the tree whose file is
    there, from the checksums Gramps keeps on them.
    """
    found = {}
    for media in database.iter_media():
        checksum = media.get_checksum()
        if checksum and checksum not in found:
            path = media.get_path()
            if not is_url(path) and os.path.isfile(media_path_full(database, path)):
                found[checksum] = media.get_handle()
    return found


def reuse_media(database, before, reuse, key=lambda path: path):
    """
    For each new media object whose file is one already in the tree, point
    its links at the media object already there, and remove the new one,
    so that no duplicate is made. The objects that held the links keep
    their change times; the media object already there is not changed.

    :param reuse: {catalog path from the archive: handle of the media object
                  already there}
    :returns: [(path, Gramps ID of the media object already there)]
    """
    from gramps.gen.db import DbTxn

    done = []
    pending = [m for m in new_media(database, before) if key(m.get_path()) in reuse]
    if not pending:
        return done
    with DbTxn(_("Use media already in the tree"), database) as trans:
        for media in pending:
            old = reuse[key(media.get_path())]
            for class_name, handle in list(database.find_backlink_handles(media.get_handle())):
                obj = database.method("get_%s_from_handle", class_name)(handle)
                if obj is None or not hasattr(obj, "replace_media_references"):
                    continue
                obj.replace_media_references(media.get_handle(), old)
                database.method("commit_%s", class_name)(obj, trans, obj.change or 0.5)
            database.remove_media(media.get_handle(), trans)
            done.append((media.get_path(), database.get_media_from_handle(old).get_gramps_id()))
    return done


def count_lines(counts):
    """Summary lines for the counts plan_matching returns."""
    texts = (
        (
            "new",
            "%d media file was extracted into its matching folder.",
            "%d media files were extracted into their matching folders.",
        ),
        (
            "same",
            "%d identical file was already there.",
            "%d identical files were already there.",
        ),
        (
            "overwritten",
            "%d existing file was overwritten.",
            "%d existing files were overwritten.",
        ),
        ("kept", "%d existing file was kept.", "%d existing files were kept."),
        (
            "renamed",
            "%d file was extracted with a new name.",
            "%d files were extracted with a new name.",
        ),
    )
    lines = []
    for key, singular, plural in texts:
        if counts[key]:
            lines.append(_trans.ngettext(singular, plural, counts[key]) % counts[key])
    return lines


def extracted_line(count, folder):
    """'N media files were extracted into: folder'."""
    return _trans.ngettext(
        "%(files)d media file was extracted into:\n%(folder)s",
        "%(files)d media files were extracted into:\n%(folder)s",
        count,
    ) % {"files": count, "folder": folder}


def extract(actions):
    """
    Write the planned files. A replaced file is written beside the old one
    first and then moved over it, so a failure never leaves half a file.

    :raises OSError: with the destination in the message
    """
    for _name, member, dest, _absolute, operation in actions:
        if operation == "none":
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        target = dest
        if operation == "replace":
            target = unique_file(dest + ".part")
        try:
            with member.open() as src, open(target, "xb") as dst:
                shutil.copyfileobj(src, dst)
            if member.mtime:
                os.utime(target, (member.mtime, member.mtime))
            if operation == "replace":
                os.replace(target, dest)
        except OSError as msg:
            raise OSError("%s: %s" % (dest, msg)) from msg


# ------------------------------------------------------------
#
# After the import
#
# ------------------------------------------------------------
def new_media(database, before):
    """Return the Media objects whose handles are not in before."""
    return [
        database.get_media_from_handle(handle)
        for handle in database.get_media_handles()
        if handle not in before
    ]


def point_media_at(database, before, lookup, base_now, key=lambda path: path):
    """
    Point the new Media objects at their extracted files.

    :param lookup: {key(catalog path as imported): (destination, absolute)}
    :param key: normalizes a Media path to a lookup key
    :returns: the number of Media objects changed
    """
    changed = []
    for media in new_media(database, before):
        found = lookup.get(key(media.get_path()))
        if found is None:
            continue
        dest, absolute = found
        if absolute:
            media.set_path(dest)
        else:
            media.set_path(os.path.relpath(dest, base_now).replace(os.sep, "/"))
        if os.path.isfile(dest):
            media.set_checksum(create_checksum(dest))
        changed.append(media)
    if changed:
        with DbTxn(_("Update extracted media paths"), database) as trans:
            for media in changed:
                # Keep the change time the import gave it (from the file, or
                # none): fixing a path is not a change to the record, and a
                # new time would make it look fresher in a sync. Gramps
                # stamps the present time when given 0, so 0.5 is given,
                # which int() turns into 0.
                database.commit_media(media, trans, media.change or 0.5)
    return len(changed)


def add_file_chooser_bookmark(folder):
    """
    Add folder to the GTK file chooser bookmarks (the places list in Gramps
    file selectors) unless it is already there.

    :returns: True if a bookmark was added
    """
    # pylint: disable=import-outside-toplevel
    from gi.repository import Gio, GLib

    path = os.path.join(GLib.get_user_config_dir(), "gtk-3.0", "bookmarks")
    uri = Gio.File.new_for_path(folder).get_uri()
    try:
        lines = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as bookmarks:
                lines = bookmarks.read().splitlines()
        if any(line.split(" ", 1)[0] == uri for line in lines):
            return False
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines.append(uri)
        with open(path, "w", encoding="utf-8") as bookmarks:
            bookmarks.write("\n".join(lines) + "\n")
    except OSError as msg:
        LOG.warning("Could not add file chooser bookmark %s: %s", uri, msg)
        return False
    return True


def make_base_explicit(database, base):
    """
    If the tree has no base media path set, Gramps silently uses the
    Pictures folder (or, for an empty string, the tree folder) and
    Preferences shows an empty box. Store the base that was actually used,
    so relative catalog paths do not depend on that hidden fallback.

    :returns: the path stored, or None if the tree already had one
    """
    if database.get_mediapath():
        return None
    database.set_mediapath(base)
    return base


def finish_media_import(database, before, lines, folder, base_set, bookmark=True):
    """
    Check that every imported catalog entry finds its file, bookmark the
    extraction folder, and return the summary lines. Web links are not
    files on this computer and are not checked.
    """
    missing = 0
    for media in new_media(database, before):
        path = media.get_path()
        if not path or is_url(path):
            continue
        if not os.path.isfile(media_path_full(database, path)):
            missing += 1
            LOG.warning("Media file not found after import: %s", path)
    if base_set:
        lines.append(_("The base media path of this tree was set to:\n%s") % base_set)
    if bookmark and folder and os.path.isdir(folder) and add_file_chooser_bookmark(folder):
        lines.append(_("The folder was added to the bookmarks of the file selector."))
    if missing:
        lines.append(
            _trans.ngettext(
                "%d entry in the catalog of media files does not find its file.",
                "%d entries in the catalog of media files do not find their files.",
                missing,
            )
            % missing
        )
    return lines
