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
Package Import Options (DRAFT)

Monkey patch for the core Gramps XML Package importer (plugin id
"im_gpkg"). Before importing, the user picks how media is handled:

  as-packed  - the standard core import (unpack into "<file>.gpkg.media");
               the default. Afterward, if the tree had no media, the base
               media path is set to that folder; otherwise the catalog paths
               are made relative to the existing base path
  matching   - extract each media file into its matching folder on this
               computer (base media path first, then the stripped absolute
               path); md5-identical files are skipped, conflicts ask
               Overwrite / Keep / Rename; unmatched files go to a tidy folder
  tidy       - for packages from another computer or OS: unpack into a
               new "<package name>" folder in the base media path, removing
               folder levels that hold no files (the leftovers of absolute
               paths such as home/<user>/Pictures), and rewrite the Media
               object paths to match; base media path as for as-packed
  data-only  - last resort: import the tree data, unpack no media files;
               the Media objects are kept with their paths as stored in the
               package

Every extraction folder is added to the GTK file chooser bookmarks, and
each imported Media object is checked to find its file.

The last choice is remembered in PackageImportOptions.ini next to this
module and is used without asking on the command line.

It also gives the two Gramps XML formats the same explicit names in the
Export assistant ("Choose the output format") and in the Import dialog's
"Select file type" list, which shows the extension of every format.

The export options for both formats are in PackageExportOptions.py.
"""

import gzip
from contextlib import contextmanager
import logging
import os
import re
import shutil
import tarfile
import tempfile
from collections import Counter

from gramps.gen.config import config as configman
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.const import XMLFILE
from gramps.gen.db import DbTxn
from gramps.gen.lib import Tag
from gramps.gen.plug import BasePluginManager
from gramps.gen.utils.file import media_path, media_path_full
from gramps.version import VERSION_TUPLE

# The media import code (dialogs, conflicts, extraction, summary), kept in
# this addon; PR Gedcom has a copy for GEDZIP archives
from PackageImportMedia import (
    CONFLICT_KEEP,
    MODE_AS_PACKED,
    MODE_DATA_ONLY,
    MODE_MATCHING,
    MODE_TIDY,
    Member,
    ask_mode as ask_media_mode,
    count_lines,
    extract,
    extracted_line,
    finish_media_import,
    make_base_explicit,
    match_target,
    media_by_checksum,
    new_media,
    plan_into_folder,
    plan_matching,
    plan_sidecars,
    point_media_at,
    reuse_media,
    safe_parts,
    sidecar_lines,
    split_sidecars,
)

# The export options, kept in this addon
from PackageExportOptions import patch_exporters, use_settings

# The import record and import change times, kept in this addon; PR Gedcom
# has the same file
from PackageImportRecord import change_times_from_file, record_import, snapshot

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext

LOG = logging.getLogger(".PackageImportOptions")

# The text file that the package exporter of this addon puts first in a package
INVENTORY = re.compile(r"Inventory_\d{8}\.txt")

PLUGIN_ID = "PackageImportOptions"
CORE_PLUGIN_ID = "im_gpkg"
CORE_XML_ID = "im_gramps"
IMPORTER = "Package Import Options"
IMPORTER_DESCRIPTION = _("Gramps XML and Gramps package importer")

MODES = (MODE_AS_PACKED, MODE_MATCHING, MODE_TIDY, MODE_DATA_ONLY)

CONFIG = configman.register_manager(PLUGIN_ID, __file__, use_plugins_path=False)
CONFIG.register("meta.plugin_id", PLUGIN_ID)
CONFIG.register("meta.schema_version", "1")
CONFIG.register("import.media_mode", MODE_AS_PACKED)
CONFIG.register("import.conflict_action", CONFLICT_KEEP)  # command line only
use_settings(CONFIG)
CONFIG.load()

# The core import functions, once patched; kept when Gramps reloads its plugins
_CORE_IMPDATA = globals().get("_CORE_IMPDATA")  # of im_gpkg
_CORE_XMLDATA = globals().get("_CORE_XMLDATA")  # of im_gramps


# ------------------------------------------------------------
#
# Archive helpers (no Gramps database involved)
#
# ------------------------------------------------------------
def media_members(archive):
    """
    Return {member name: Member} for the media files in a package:
    regular files with safe names, excluding the XML data file and the
    Inventory that the package exporter of this addon adds.
    """
    members = {}
    for info in archive.getmembers():
        if not info.isfile() or info.name == XMLFILE:
            continue
        if INVENTORY.fullmatch(info.name):
            continue
        if safe_parts(info.name) is None:
            LOG.warning("Skipping unsafe package member: %s", info.name)
            continue
        members[info.name] = Member(
            info.name,
            info.size,
            info.mtime,
            lambda info=info: archive.extractfile(info),
        )
    return members


def tidy_paths(names):
    """
    Map member names to new relative paths with empty folder levels removed.

    A folder that holds no files and exactly one sub-folder is replaced by
    that sub-folder, so "home/brian/Pictures/a/x.jpg" and
    "home/brian/Pictures/b/y.jpg" become "Pictures/a/x.jpg" and
    "Pictures/b/y.jpg". The deepest folder of each chain keeps its name.
    At the top, file-less folders are dropped even when they branch.
    A level is not removed if that would clash (case-insensitively) with
    a name beside it.

    :param names: archive member names
    :returns: {member name: new relative path using "/"}
    """
    root = {"dirs": {}, "files": {}}
    for name in names:
        parts = safe_parts(name)
        node = root
        for part in parts[:-1]:
            node = node["dirs"].setdefault(part, {"dirs": {}, "files": {}})
        node["files"][parts[-1]] = name

    def chain_end(name, child):
        while not child["files"] and len(child["dirs"]) == 1:
            name, child = next(iter(child["dirs"].items()))
        return name, child

    def collapse(node):
        ends = {name: chain_end(name, child) for name, child in node["dirs"].items()}
        counts = Counter(end[0].casefold() for end in ends.values())
        counts.update(name.casefold() for name in node["files"])
        pairs = []
        for name, child in node["dirs"].items():
            end_name, end_node = ends[name]
            if end_name != name and counts[end_name.casefold()] > 1:
                end_name, end_node = name, child  # would clash: keep as is
            pairs.append((end_name, end_node))
        final = [pair[0].casefold() for pair in pairs]
        final += [name.casefold() for name in node["files"]]
        if len(set(final)) < len(final):
            pairs = list(node["dirs"].items())  # rare knock-on clash: keep all
        new_dirs = dict(pairs)
        node["dirs"] = new_dirs
        for child in new_dirs.values():
            collapse(child)

    # The package folder already groups everything, so at the top drop
    # file-less folders even when they branch (home/a/..., home/b/...).
    while not root["files"] and len(root["dirs"]) == 1:
        only = next(iter(root["dirs"].values()))
        if only["files"]:
            break
        root = only
    collapse(root)

    mapping = {}

    def walk(node, prefix):
        for filename, original in node["files"].items():
            mapping[original] = prefix + filename
        for dirname, child in node["dirs"].items():
            walk(child, prefix + dirname + "/")

    walk(root, "")
    return mapping


def package_stem(filename):
    """Return the package file name without folders and .gpkg extension."""
    stem = os.path.basename(filename)
    if stem.lower().endswith(".gpkg"):
        stem = stem[:-5]
    return stem or "package"


def norm_media_path(path):
    """Normalize a Media object path the way the package writer stores it."""
    path = path.replace("\\", "/")
    if len(path) > 1 and path[1] == ":":
        path = path[2:]
    return path.lstrip("/")


# ------------------------------------------------------------
#
# Import helpers
#
# ------------------------------------------------------------
def import_xml_member(database, archive, user, drop_mediapath=False):
    """
    Import the data.gramps member of an open package with the core XML
    importer, without unpacking anything else.

    :param drop_mediapath: remove the package's <mediapath> so the importer
        neither adopts it nor warns that it conflicts with the tree's
    :returns: the ImportInfo of the core importer, or None
    """
    # pylint: disable=import-outside-toplevel
    from gramps.plugins.importer.importxml import importData

    importData = _CORE_XMLDATA or importData  # the core one, not the patch
    try:
        info = archive.getmember(XMLFILE)
    except KeyError:
        user.notify_error(_("No %s found in the package") % XMLFILE)
        return None
    tmpdir = tempfile.mkdtemp(prefix="gpkg-")
    try:
        xml_path = os.path.join(tmpdir, XMLFILE)
        with archive.extractfile(info) as src, open(xml_path, "wb") as dst:
            if drop_mediapath:
                data = src.read()
                if data[:2] == b"\x1f\x8b":
                    data = gzip.decompress(data)
                data = re.sub(
                    rb"\s*<mediapath>.*?</mediapath>", b"", data, count=1, flags=re.S
                )
                dst.write(data)
            else:
                shutil.copyfileobj(src, dst)
        os.utime(xml_path, (info.mtime, info.mtime))
        return importData(database, xml_path, user)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def import_data_only(database, filename, user):
    """
    Import the tree data and keep the Media objects, unpacking no files.

    Media paths stay as stored in the package (relative to the base media
    path). On Linux and macOS, a path whose file is missing there but
    exists when read as absolute (the package writer strips the leading
    "/") is restored to that absolute path.
    """
    before = set(database.get_media_handles())
    try:
        with tarfile.open(filename) as archive:
            info = import_xml_member(database, archive, user)
    except (tarfile.TarError, OSError) as msg:
        user.notify_error(_("Error reading %s") % filename, str(msg))
        return None

    if os.sep == "/":
        base = media_path(database)
        fixes = []
        for media in new_media(database, before):
            path = media.get_path()
            if not path or os.path.isabs(path):
                continue
            if os.path.exists(os.path.join(base, path)):
                continue
            if os.path.isfile("/" + path):
                media.set_path("/" + path)
                fixes.append(media)
        if fixes:
            with DbTxn(_("Restore absolute media paths"), database) as trans:
                for media in fixes:
                    # keep the package's change time: a path fix is not an edit
                    database.commit_media(media, trans, media.change or 0.5)
    base_set = make_base_explicit(database, media_path(database))
    lines = finish_media_import(database, before, [], None, base_set)
    if lines:
        user.info(_("Tree Data imported"), "\n".join(lines))
    return info


def run_media_import(database, filename, user, planner):
    """
    Shared engine for the modes that extract media themselves.

    :param planner: planner(archive, members, base) returns a dict, or None
        to cancel:

        - actions: list of (member name, Member, destination, absolute,
          operation). absolute keeps the catalog path absolute; otherwise
          it is made relative to the base media path. operation is "write"
          (new file), "replace" (overwrite) or "none".
        - lines: summary lines
        - folder: the new folder the files go into, or None
        - may_set_base: the folder may become the base media path when the
          tree had no media before
    :returns: the ImportInfo of the core importer, or None
    """
    base = media_path(database)
    old_mediapath = database.get_mediapath()
    before = set(database.get_media_handles())

    try:
        archive = tarfile.open(filename)
    except (tarfile.TarError, OSError) as msg:
        user.notify_error(_("Error reading %s") % filename, str(msg))
        return None

    with archive:
        members = media_members(archive)
        # Files that are the same (md5 checksum) as a media object already
        # in the tree are not extracted: the new links use that object.
        reuse = {}
        if before:
            known = media_by_checksum(database)
            for name, member in members.items():
                handle = known.get(member.md5())
                if handle:
                    reuse[name] = handle
        # Sidecar files are planned after the media files, which they follow.
        media, sidecars = split_sidecars(members)
        media = {name: m for name, m in media.items() if name not in reuse}
        plan = planner(archive, media, base) if media else {
            "actions": [], "lines": [], "folder": None, "may_set_base": False
        }
        if plan is None:
            return None
        if sidecars:
            reused = {}
            for name, handle in reuse.items():
                path = database.get_media_from_handle(handle).get_path()
                reused[name] = (media_path_full(database, path), os.path.isabs(path))
            planned = plan_sidecars(
                members,
                sidecars,
                plan["actions"],
                reused,
                user,
                CONFIG.get("import.conflict_action"),
            )
            if planned is None:
                return None
            plan["actions"] = plan["actions"] + planned[0]
            plan["lines"] += sidecar_lines(planned[1])
        if reuse:
            plan["lines"].append(
                _trans.ngettext(
                    "%d file is the same as a media object already in the tree, which is used instead of a new one:",
                    "%d files are the same as media objects already in the tree, which are used instead of new ones:",
                    len(reuse),
                )
                % len(reuse)
            )
            for name, handle in sorted(reuse.items()):
                old = database.get_media_from_handle(handle)
                plan["lines"].append("  %s = %s %s" % (name, old.get_gramps_id(), old.get_path()))
        try:
            extract(plan["actions"])
        except (tarfile.TarError, OSError) as msg:
            user.notify_error(_("Error extracting media files"), str(msg))
            return None

        # The package media path is meaningless for extracted files.
        info = import_xml_member(database, archive, user, drop_mediapath=True)

    base_set = None
    if plan["folder"] and plan["may_set_base"] and not before:
        base_set = plan["folder"]
        database.set_mediapath(base_set)
    elif database.get_mediapath() != old_mediapath:
        database.set_mediapath(old_mediapath)
    if base_set is None:
        base_set = make_base_explicit(database, base)
    base_now = media_path(database)

    reuse_media(
        database,
        before,
        {norm_media_path(name): handle for name, handle in reuse.items()},
        key=norm_media_path,
    )
    lookup = {
        norm_media_path(name): (dest, absolute)
        for name, _member, dest, absolute, _operation in plan["actions"]
    }
    point_media_at(database, before, lookup, base_now, key=norm_media_path)

    lines = finish_media_import(
        database, before, plan["lines"], plan["folder"], base_set
    )
    user.info(_("Media files extracted"), "\n".join(lines))
    return info


def package_folder(base, name):
    """
    The folder for a package's files: the same one on every import of the
    package, not "name (2)". It may be the base media path itself, which an
    earlier import set to it.
    """
    if os.path.basename(os.path.normpath(base)) == name:
        return base
    return os.path.join(base, name)


def tidy_actions(names, members, base, filename, user):
    """
    Plan extracting members into the package's folder with empty levels
    removed. A folder there from an earlier import is used again:
    identical files are skipped, and a different file with the same name
    gets the Keep / Overwrite / Rename question.

    :returns: (actions, counts, destination folder), or None if cancelled
    """
    folder = package_folder(base, package_stem(filename))
    planned = plan_into_folder(
        {name: members[name] for name in names},
        folder,
        user,
        CONFIG.get("import.conflict_action"),
        paths=tidy_paths(names),
    )
    if planned is None:
        return None
    actions, counts = planned
    return actions, counts, folder


def written(actions):
    """How many files the actions extract."""
    return sum(1 for action in actions if action[4] in ("write", "replace"))


def import_as_packed(database, filename, user):
    """
    Import the tree data, and extract the media files with their package
    paths into the "<file>.gpkg.media" folder. If the tree had no media
    before, that folder becomes the base media path, so every catalog path
    stays as packed; otherwise the paths are made relative to the base
    media path in use. A folder there from an earlier import of the same
    package is used again: identical files are skipped, and a different
    file with the same name gets the Keep / Overwrite / Rename question.
    """

    def planner(archive, members, base):
        # pylint: disable=unused-argument
        folder = package_folder(base, os.path.basename(filename) + ".media")
        planned = plan_into_folder(
            members, folder, user, CONFIG.get("import.conflict_action")
        )
        if planned is None:
            return None
        actions, counts = planned
        lines = [extracted_line(written(actions), folder)] if written(actions) else []
        counts["new"] = 0  # said above
        return {
            "actions": actions,
            "lines": lines + count_lines(counts),
            "folder": folder,
            "may_set_base": True,
        }

    return run_media_import(database, filename, user, planner)


def import_tidy(database, filename, user):
    """
    Import the tree data, extract the media files into a new folder in the
    base media path with empty folder levels removed, and point the
    catalog of media files at the extracted files.
    """

    def planner(archive, members, base):
        # pylint: disable=unused-argument
        planned = tidy_actions(list(members), members, base, filename, user)
        if planned is None:
            return None
        actions, counts, folder = planned
        lines = [extracted_line(written(actions), folder)] if written(actions) else []
        counts["new"] = 0  # said above
        return {
            "actions": actions,
            "lines": lines + count_lines(counts),
            "folder": folder,
            "may_set_base": True,
        }

    return run_media_import(database, filename, user, planner)


def import_matching(database, filename, user):
    """
    Import the tree data and extract each media file into its matching folder
    on this computer, like copying a folder onto another folder. Identical
    files (same md5 checksum) are skipped; for a different file with the
    same name the user chooses Overwrite, Keep or Rename. Files with no
    matching folder are extracted into a new tidy folder. The base media
    path is never changed here, because the matched files depend on it.
    """
    def planner(archive, members, base):
        # pylint: disable=unused-argument
        planned = plan_matching(
            members, base, user, CONFIG.get("import.conflict_action")
        )
        if planned is None:
            return None  # cancelled: nothing has been changed
        actions, counts, unmatched = planned
        lines = count_lines(counts)
        folder = None
        if unmatched:
            planned = tidy_actions(unmatched, members, base, filename, user)
            if planned is None:
                return None
            extra, more_counts, folder = planned
            actions.extend(extra)
            more_counts["new"] = 0
            lines += count_lines(more_counts)
            lines.append(
                _trans.ngettext(
                    "%(files)d file with no matching folder was extracted into:\n"
                    "%(folder)s",
                    "%(files)d files with no matching folder were extracted into:\n"
                    "%(folder)s",
                    written(extra),
                )
                % {"files": written(extra), "folder": folder}
            )
        return {
            "actions": actions,
            "lines": lines,
            "folder": folder,
            "may_set_base": False,
        }

    return run_media_import(database, filename, user, planner)


# ------------------------------------------------------------
#
# Mode chooser
#
# ------------------------------------------------------------
def preview_info(database, filename):
    """
    Collect what the chooser dialog shows about this package.

    :returns: dict with count, matched, base, tidy_folder, packed_folder,
        first (a member name) and tidy_example (member, new path) or None
    """
    base = media_path(database)
    info = {
        "count": 0,
        "matched": 0,
        "base": base,
        "tidy_folder": package_folder(base, package_stem(filename)),
        "packed_folder": os.path.join(base, os.path.basename(filename) + ".media"),
        "first": "",
        "tidy_example": None,
    }
    try:
        with tarfile.open(filename) as archive:
            names = sorted(split_sidecars(media_members(archive))[0])
    except (tarfile.TarError, OSError):
        return info
    if not names:
        return info
    mapping = tidy_paths(names)
    changed = [name for name in names if mapping[name] != name]
    info["count"] = len(names)
    info["matched"] = sum(1 for name in names if match_target(base, name))
    info["first"] = changed[0] if changed else names[0]
    if changed:
        info["tidy_example"] = (changed[0], mapping[changed[0]])
    return info


def ask_mode(database, filename, user):
    """
    Show the media choice dialog: a short line under each choice, with the
    details and examples for THIS package in a tooltip.

    :returns: one of MODES, or None if cancelled
    """
    pre = preview_info(database, filename)
    arrow = "  →  "

    packed_tip = (
        _("The media files will be extracted into this placeholder folder:")
        + "\n"
        + pre["packed_folder"]
    )
    if pre["first"]:
        packed_tip += "\n\n" + _("For example: %s") % (
            pre["first"]
            + arrow
            + os.path.join(os.path.basename(pre["packed_folder"]), pre["first"])
        )
    if database.get_number_of_media():
        base_note = _(
            "The catalog of media files is updated so Gramps can find the "
            "extracted files."
        )
    else:
        base_note = _(
            "This tree has no media yet, so its base media path will be set "
            "to the folder."
        )
    bookmark_note = _("The folder is added to the bookmarks of the file selector.")
    again_note = _(
        "If an earlier import of this package made the folder, it is used "
        "again: identical files are skipped. Files that are the same as media "
        "already in the tree are not extracted, and those media objects are "
        "used instead of new ones."
    )
    packed_tip += "\n\n" + base_note + "\n" + bookmark_note + "\n\n" + again_note

    matching_tip = (
        _("%(matched)d of %(count)d files have a matching folder here.")
        % {"matched": pre["matched"], "count": pre["count"]}
        + "\n\n"
        + _(
            "Identical files are skipped. If a different file with the same "
            "name is already there, you choose to keep it, overwrite it, or "
            "extract the new file with another name."
        )
        + "\n\n"
        + _("Files with no matching folder go into this folder:")
        + "\n"
        + pre["tidy_folder"]
        + "\n"
        + bookmark_note
        + "\n\n"
        + again_note
    )

    tidy_tip = (
        _("The media files will be extracted into this folder:")
        + "\n"
        + pre["tidy_folder"]
        + "\n\n"
        + _(
            "The chains of empty folders from the original computer (such as "
            "home/name/Pictures) are left out."
        )
        + "\n\n"
        + base_note
        + "\n"
        + bookmark_note
        + "\n\n"
        + again_note
    )
    if pre["tidy_example"]:
        old, new = pre["tidy_example"]
        tidy_tip += "\n\n" + _("For example: %s") % (
            old + arrow + os.path.join(os.path.basename(pre["tidy_folder"]), new)
        )

    data_tip = _(
        "Use this if the media files are already on this computer, for "
        "example from an earlier import, or if importing the media did not "
        "go well. The catalog of media files is kept, so each entry can be "
        "linked to a copy you already have."
    )

    choices = (
        (
            MODE_AS_PACKED,
            _("Tree Data and media, as packed"),
            _(
                "The standard Gramps import with media. The media files are "
                "extracted with their package paths into one folder, and "
                "Gramps is set up to find them there."
            ),
            packed_tip,
        ),
        (
            MODE_MATCHING,
            _("Tree Data and media, into matching folders"),
            _(
                "For a package made on this computer. Media files are extracted "
                "into the folders where they belong."
            ),
            matching_tip,
        ),
        (
            MODE_TIDY,
            _("Tree Data and media, tidy folders"),
            _(
                "For a package from another computer. Media files are extracted "
                "into one folder, without the empty folder levels."
            ),
            tidy_tip,
        ),
        (
            MODE_DATA_ONLY,
            _("Tree Data only"),
            _("A last resort: import the records, but extract no media files."),
            data_tip,
        ),
    )

    header = _trans.ngettext(
        "%(file)s contains %(count)d media file. How should it be imported?",
        "%(file)s contains %(count)d media files. How should they be " "imported?",
        pre["count"],
    ) % {"file": os.path.basename(filename), "count": pre["count"]}
    return ask_media_mode(
        user,
        _("Import Gramps package"),
        header,
        choices,
        CONFIG.get("import.media_mode"),
    )


# ------------------------------------------------------------
#
# The patched import function
#
# ------------------------------------------------------------
class CaptureUser:
    """Passes everything to the import User, keeping the summary lines."""

    def __init__(self, user):
        self._user = user
        self.lines = []

    def __getattr__(self, name):
        return getattr(self._user, name)

    def info(self, msg1, infotext, *args, **kwargs):
        """Keep the summary for the import record, then show it."""
        if isinstance(infotext, str):
            self.lines += infotext.split("\n")
        return self._user.info(msg1, infotext, *args, **kwargs)


def xml_parsers():
    """
    The GrampsParser classes of the core XML importer. Gramps loads the
    importer of .gramps files as the plugin module "importxml", and the
    package importer uses gramps.plugins.importer.importxml: the same file,
    loaded twice, so there are two classes to patch.
    """
    # pylint: disable=import-outside-toplevel
    from gramps.plugins.importer.importxml import GrampsParser

    parsers = [GrampsParser]
    plugin_parser = getattr(_CORE_XMLDATA, "__globals__", {}).get("GrampsParser")
    if plugin_parser is not None and plugin_parser is not GrampsParser:
        parsers.append(plugin_parser)
    return parsers


@contextmanager
def patched_parsers(patch):
    """
    Call patch(parser class) for {method name: replacement} on each XML
    parser class, and put the core methods back afterward.
    """
    core = []
    try:
        for parser in xml_parsers():
            for name, method in patch(parser).items():
                core.append((parser, name, getattr(parser, name)))
                setattr(parser, name, method)
        yield
    finally:
        for parser, name, method in reversed(core):
            setattr(parser, name, method)


def no_file_time():
    """
    The core XML importer gives an object with no change attribute the
    time the file was saved, and commits some objects with that time in
    place of their own. While this is in effect it uses none (0) instead,
    so change_times_from_file keeps each object's own change time.
    """


    def patch(parser):
        core_init = parser.__init__

        def init(self, database, user, change, *args, **kwargs):
            core_init(self, database, user, 0, *args, **kwargs)

        return {"__init__": init}

    return patched_parsers(patch)


def existing_tags_kept(database):
    """
    Gramps has no merge for tags. The core XML importer gives a tag whose
    handle is already in the tree a new handle, and adds a tag whose name
    the tree has already as a second tag of that name. While this is in
    effect, a tag of the file whose handle or name the tree has already
    uses the tree's tag, unchanged: its name, color and priority stay as
    they are, and the imported objects that carry the tag point at it.
    The handle is matched first, then the name. Gramps writes the tags at
    the top of its XML, before anything that uses them.
    """
    existing = set(database.get_tag_handles())
    by_name = {}
    for tag_handle in existing:
        by_name.setdefault(database.get_tag_from_handle(tag_handle).get_name(), tag_handle)

    def patch(parser):
        core_inaugurate = parser.inaugurate
        core_start_tag = parser.start_tag
        core_stop_tag = parser.stop_tag

        def inaugurate(self, handle, target, prim_obj):
            if target == "tag":
                key = str(handle.replace("_", ""))
                if key in existing and key not in self.import_handles:
                    self.import_handles[key] = {"tag": [key, True]}
                    LOG.debug("tag %s is in the tree already; it is used as it is", key)
            return core_inaugurate(self, handle, target, prim_obj)

        def start_tag(self, attrs):
            if self.note is None:
                key = str(attrs["handle"].replace("_", ""))
                name = attrs.get("name")
                if key not in existing and key not in self.import_handles and name in by_name:
                    self.import_handles[key] = {"tag": [by_name[name], True]}
                    LOG.debug("tag %r is in the tree already; it is used as it is", name)
                    key = by_name[name]
                if key in existing:
                    inaugurate(self, attrs["handle"], "tag", Tag)  # map the handle only
                    self.tag = None
                    self.pio_existing_tag = True
                    return None
            return core_start_tag(self, attrs)

        def stop_tag(self, *tag):
            if self.note is None and getattr(self, "pio_existing_tag", False):
                self.pio_existing_tag = False
                return
            core_stop_tag(self, *tag)

        return {
            "inaugurate": inaugurate,
            "start_tag": start_tag,
            "stop_tag": stop_tag,
        }

    return patched_parsers(patch)


def recorded(database, filename, user, version, run):
    """
    Run an import with the file's own change times, then add the import
    record: the citation of "Package Import Options importer" and its note.
    """
    before = snapshot(database)
    capture = CaptureUser(user)
    with change_times_from_file(database, before), no_file_time(), existing_tags_kept(database):
        info = run(capture)
    if info is not None:
        record_import(
            database,
            filename,
            before,
            IMPORTER,
            IMPORTER_DESCRIPTION,
            version,
            [],
            extra=capture.lines,
        )
    return info


def xml_imp_data(database, filename, user):
    """Replacement for the core im_gramps (.gramps) import function."""
    return recorded(
        database,
        filename,
        user,
        _("Gramps XML"),
        lambda capture: _CORE_XMLDATA(database, filename, capture),
    )


xml_imp_data.package_import_options = True


def imp_data(database, filename, user):
    """Replacement for the core im_gpkg import function."""
    if getattr(user, "uistate", None) is not None:
        mode = ask_mode(database, filename, user)
        if mode is None:
            return None
        CONFIG.set("import.media_mode", mode)
        CONFIG.save()
    else:
        mode = CONFIG.get("import.media_mode")
        if mode not in MODES:
            mode = MODE_AS_PACKED
        LOG.info("Package media mode (from settings): %s", mode)

    run = {
        MODE_DATA_ONLY: import_data_only,
        MODE_TIDY: import_tidy,
        MODE_MATCHING: import_matching,
    }.get(mode, import_as_packed)
    return recorded(
        database,
        filename,
        user,
        _("Gramps package (media: %s)") % mode,
        lambda capture: run(database, filename, capture),
    )


imp_data.package_import_options = True


# ------------------------------------------------------------
#
# Names of the Gramps XML formats in the Export and Import dialogs
#
# ------------------------------------------------------------
# The same names for export and import. The export names mark the access
# keys that Gramps uses for these two.
EXPORT_NAMES = {
    "ex_gramps": _("Gramps _XML (.gramps) family tree records"),
    "ex_gpkg": _("Gra_mps XML Package (.gpkg) family tree records and media"),
}
IMPORT_NAMES = {
    CORE_XML_ID: EXPORT_NAMES["ex_gramps"].replace("_", ""),
    CORE_PLUGIN_ID: EXPORT_NAMES["ex_gpkg"].replace("_", ""),
}


def patch_export_names():
    """
    Use the explicit names on the "Choose the output format" page of the
    Export assistant.
    """
    # pylint: disable=protected-access
    pmgr = BasePluginManager.get_instance()
    for plugin_id, name in EXPORT_NAMES.items():
        pdata = pmgr.get_plugin(plugin_id)
        if pdata is None:
            LOG.warning("Core plugin %s not found; its name is unchanged", plugin_id)
            continue
        old_name, pdata.name_accell = pdata.name_accell, name
        # If the export plugin list was already built, rename that copy too.
        for exp in getattr(pmgr, "_BasePluginManager__export_plugins", []):
            if exp.get_name() == old_name and exp.get_extension() == pdata.extension:
                exp._Plugin__name = name


def patch_format_selector():
    """
    Make the Import dialog's "Select file type" list use the explicit names
    for the Gramps XML formats, and show the others as "Name (.ext)", the
    same way the dialog's file filter list does.
    """
    # pylint: disable=import-outside-toplevel
    from gramps.gui.dbloader import GrampsFormatWidget

    core_set = GrampsFormatWidget.set
    if getattr(core_set, "package_import_options", False):
        return

    def set_with_extensions(self, format_list):
        pmgr = BasePluginManager.get_instance()
        names = {}
        for plugin_id, name in IMPORT_NAMES.items():
            pdata = pmgr.get_plugin(plugin_id)
            if pdata is not None:
                names[(pdata.extension, pdata.name)] = name

        def label_of(fmt, label):
            if fmt == "auto":
                return label
            return names.get((fmt, label)) or "%s (.%s)" % (label, fmt)

        core_set(self, [(fmt, label_of(fmt, label)) for fmt, label in format_list])

    set_with_extensions.package_import_options = True
    GrampsFormatWidget.set = set_with_extensions


def patch_core(plugin_id, replacement):
    """
    Put replacement in place of a core importer's import function.

    :returns: the core function, or None if the plugin is not there
    """
    # pylint: disable=protected-access
    pmgr = BasePluginManager.get_instance()
    pdata = pmgr.get_plugin(plugin_id)
    if pdata is None:
        LOG.warning("Core plugin %s not found; nothing patched", plugin_id)
        return None
    module = pmgr.load_plugin(pdata)
    if module is None:
        return None
    current = getattr(module, pdata.import_function)
    if getattr(current, "package_import_options", False):
        return None  # already patched
    setattr(module, pdata.import_function, replacement)
    # If the import plugin list was already built, patch that copy too.
    for imp in getattr(pmgr, "_BasePluginManager__import_plugins", []):
        if imp.get_import_function() is current:
            imp._ImportPlugin__import_func = replacement
    return current


def load_on_reg(dbstate, uistate, plugin):
    """Patch the core .gpkg and .gramps importers when this addon is registered."""
    # pylint: disable=unused-argument,global-statement
    global _CORE_IMPDATA, _CORE_XMLDATA
    if uistate is not None:
        patch_format_selector()
        patch_export_names()
    if VERSION_TUPLE >= (6, 0, 0):  # not tested with earlier versions
        patch_exporters(BasePluginManager.get_instance())
    core_xml = patch_core(CORE_XML_ID, xml_imp_data)
    if core_xml is not None:
        _CORE_XMLDATA = core_xml
    pmgr = BasePluginManager.get_instance()
    pdata = pmgr.get_plugin(CORE_PLUGIN_ID)
    if pdata is None:
        LOG.warning("Core plugin %s not found; nothing patched", CORE_PLUGIN_ID)
        return []
    module = pmgr.load_plugin(pdata)
    if module is None:
        return []
    current = getattr(module, pdata.import_function)
    if getattr(current, "package_import_options", False):
        return []  # already patched
    _CORE_IMPDATA = current
    setattr(module, pdata.import_function, imp_data)

    # If the import plugin list was already built, patch that copy too.
    for imp in getattr(pmgr, "_BasePluginManager__import_plugins", []):
        if imp.get_import_function() is current:
            imp._ImportPlugin__import_func = imp_data
    return []
