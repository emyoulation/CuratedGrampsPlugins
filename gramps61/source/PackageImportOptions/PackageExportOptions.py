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
The export side of Package Import Options: more options for the built-in
Gramps XML (.gramps) and Gramps XML Package (.gpkg) exporters.

- "Export only" Places, Repositories or Sources, with a "None" person filter;
- an Inventory text file at the top of a package;
- the sidecar files (such as photo.jpg.xmp) of the media in a package;
- a description and contact details for the Inventory and the file metadata:
  in the gzip header, inside the file, and in the file system (Linux).

The XML is written by the core exporter. The description and the contact
options never change it.
"""

import logging
import os
import shutil
import struct
import tarfile
import time
import zlib
from datetime import datetime, timezone
from email.utils import format_datetime
from io import BytesIO
from types import SimpleNamespace

from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.db.bookmarks import DbBookmarks
from gramps.gen.filters import GenericFilter
from gramps.gen.lib import Researcher
from gramps.gen.lib.styledtexttagtype import StyledTextTagType
from gramps.gen.proxy.proxybase import ProxyDbBase
from gramps.gen.utils.config import get_researcher
from gramps.gen.utils.file import media_path_full
from gramps.gui.plug.export import WriterOptionBox, WriterOptionBoxWithCompression
from gramps.plugins.export.exportxml import XmlWriter

from PackageImportMedia import SIDECAR_FULL_NAME, SIDECAR_STEM

try:
    _ = glocale.get_addon_translator(__file__).gettext
except ValueError:
    _ = glocale.translation.gettext

LOG = logging.getLogger(".PackageImportOptions")

CONFIG = None  # the settings of the addon, set by use_settings()


def use_settings(config):
    """Keep the export settings with the other settings of the addon."""
    global CONFIG  # pylint: disable=global-statement
    config.register("export.description", "")
    config.register("export.include_owner", False)
    config.register("export.include_researcher", True)
    CONFIG = config


CATEGORIES = ("Place", "Repository", "Source")
NEVER = ("Person", "Family", "Event")
OTHERS = ("Place", "Source", "Citation", "Repository", "Media", "Note", "Tag")


# ------------------------------------------------------------------------
#
# Database proxy
#
# ------------------------------------------------------------------------
class RecordsOnlyProxyDb(ProxyDbBase):
    """
    A database without people, families and events.

    With categories, only the records of those categories are left, plus
    everything they use: enclosing places, citations, sources,
    repositories, media, notes and tags. Without categories, all the
    other records are left. Links in notes to records that are not left
    become plain text.
    """

    def __init__(self, db, categories=()):
        super().__init__(db)
        self.keep = None
        if categories:
            self.keep = self._collect(categories)
        for name, class_name in (
            ("bookmarks", "Person"),
            ("family_bookmarks", "Family"),
            ("event_bookmarks", "Event"),
            ("place_bookmarks", "Place"),
            ("source_bookmarks", "Source"),
            ("citation_bookmarks", "Citation"),
            ("repo_bookmarks", "Repository"),
            ("media_bookmarks", "Media"),
            ("note_bookmarks", "Note"),
        ):
            handles = getattr(db, name).get()
            setattr(
                self,
                name,
                DbBookmarks([h for h in handles if self._kept(class_name, h)]),
            )
        self.name_formats = []  # only used for people

    def _collect(self, categories):
        """Return {class name: handles} for the categories and what they use."""
        getters = {
            name: getattr(self.db, "get_%s_from_handle" % name.lower())
            for name in OTHERS
        }
        handles = {
            "Place": self.db.iter_place_handles,
            "Repository": self.db.iter_repository_handles,
            "Source": self.db.iter_source_handles,
        }
        keep = {name: set() for name in OTHERS}
        queue = [(name, handle) for name in categories for handle in handles[name]()]
        while queue:
            class_name, handle = queue.pop()
            if class_name not in keep or handle in keep[class_name]:
                continue
            obj = getters[class_name](handle)
            if obj is None:  # removed by the privacy or note filter
                continue
            keep[class_name].add(handle)
            if class_name == "Note":
                # Not the links in the text: they lead to other subjects.
                queue.extend(obj.get_referenced_tag_handles())
            elif class_name != "Tag":
                queue.extend(obj.get_referenced_handles_recursively())
        return keep

    def _kept(self, class_name, handle):
        if class_name in NEVER:
            return False
        return self.keep is None or handle in self.keep.get(class_name, ())

    def include_person(self, handle):
        return False

    include_family = include_event = include_person

    def include_place(self, handle):
        return self._kept("Place", handle)

    def include_source(self, handle):
        return self._kept("Source", handle)

    def include_citation(self, handle):
        return self._kept("Citation", handle)

    def include_repository(self, handle):
        return self._kept("Repository", handle)

    def include_media(self, handle):
        return self._kept("Media", handle)

    def include_note(self, handle):
        return self._kept("Note", handle)

    def include_tag(self, handle):
        return self._kept("Tag", handle)

    def get_default_person(self):
        return None

    def get_default_handle(self):
        return None

    def get_name_group_keys(self):
        """Surname groups are about people."""
        return []

    def find_backlink_handles(self, handle, include_classes=None):
        for class_name, hndl in self.db.find_backlink_handles(handle, include_classes):
            if self._kept(class_name, hndl):
                yield class_name, hndl

    def _unlink(self, note):
        """Remove the links in a note to records that are not exported."""
        if note is None:
            return None
        tags = note.text.get_tags()
        good = [tag for tag in tags if not self._is_lost_link(tag)]
        if len(good) < len(tags):
            note.text.set_tags(good)
        return note

    def _is_lost_link(self, tag):
        if tag.name != StyledTextTagType.LINK or not str(tag.value).startswith(
            "gramps://"
        ):
            return False
        parts = tag.value[9:].split("/", 2)
        return (
            len(parts) == 3
            and parts[1] == "handle"
            and not self._kept(parts[0], parts[2])
        )

    def get_note_from_handle(self, handle):
        return self._unlink(super().get_note_from_handle(handle))

    def get_note_from_gramps_id(self, val):
        return self._unlink(super().get_note_from_gramps_id(val))

    def iter_notes(self):
        return map(self._unlink, super().iter_notes())


# ------------------------------------------------------------------------
#
# Export options
#
# ------------------------------------------------------------------------
NONE_ROW = 1  # just after "Include all selected people"


class NoPeopleFilter(GenericFilter):
    """The "None" entry of the person filter."""

    def __init__(self):
        super().__init__()
        self.set_name(_("None (no people, families or events)"))

    def is_empty(self):
        return False

    def apply(self, *args, **kwargs):
        return []


class ScopeOptionsMixin:
    """
    Adds the export categories, the "None" person filter and the contact
    options to a WriterOptionBox. Put it before WriterOptionBox in the
    list of base classes, and add make_scope_box() and make_contact_box()
    to the option box.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.no_people = False
        self.categories = ()
        self.category_checks = {}
        self.owner_check = None
        self.researcher_check = None
        self.owner = Researcher(self.dbstate.db.get_researcher())
        self.researcher = get_researcher()
        self._syncing = False
        self._previous_person = 0

    # The widgets

    def get_option_box(self):
        option_box = super().get_option_box()
        self.filter_obj.connect("changed", self._cb_person_filter)
        return option_box

    def make_scope_box(self):
        """Return the "Export only" check boxes."""
        from gi.repository import Gtk

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label = Gtk.Label(label=_("Export only:"))
        label.set_halign(Gtk.Align.START)
        box.pack_start(label, False, False, 0)
        for name, text in zip(
            CATEGORIES, (_("Places"), _("Repositories"), _("Sources"))
        ):
            check = Gtk.CheckButton(label=text)
            check.set_tooltip_text(
                _(
                    "Also exports the records these use, such as notes, media, "
                    "citations and tags. People, families and events are left out."
                )
            )
            check.connect("toggled", self._cb_category)
            self.category_checks[name] = check
            box.pack_start(check, False, False, 0)
        return box

    def make_contact_box(self, text):
        """Return the Researcher and Database owner check boxes."""
        from gi.repository import Gtk

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label = Gtk.Label(label=text)
        label.set_halign(Gtk.Align.START)
        box.pack_start(label, False, False, 0)
        self.researcher_check = self._contact_check(
            box,
            _("Researcher"),
            self.researcher,
            "export.include_researcher",
            _(
                "The researcher is blank. To fill it in, use Edit > Preferences "
                "> Researcher."
            ),
        )
        self.owner_check = self._contact_check(
            box,
            _("Database owner"),
            self.owner,
            "export.include_owner",
            _(
                "The database owner is blank. To fill it in, use Tools > Family "
                "Tree Processing > Edit Database Owner Information."
            ),
        )
        return box

    def _contact_check(self, box, text, contact, key, blank_tip):
        from gi.repository import Gtk

        check = Gtk.CheckButton(label=text)
        if contact.is_empty():
            check.set_sensitive(False)
            check.set_tooltip_text(blank_tip)
        else:
            check.set_active(CONFIG.get(key))
            check.set_tooltip_text("\n".join(x for x in contact.get() if x))
        box.pack_start(check, False, False, 0)
        return check

    # The "None" person filter

    def build_model(self, namespace):
        model = super().build_model(namespace)
        if namespace == "person":
            none_filter = NoPeopleFilter()
            model.insert(NONE_ROW, row=[none_filter.get_name(), none_filter])
        return model

    def _none_selected(self):
        if not self.filter_obj:
            return False
        node = self.filter_obj.get_active_iter()
        return bool(node) and isinstance(
            self.filter_obj.get_model()[node][1], NoPeopleFilter
        )

    # The person filter is saved as a row number, which is shared with the
    # other exporters. They do not have the "None" row, so it is not saved,
    # and the rows after it are counted without it.

    def get_proxy_value(self, proxy_name):
        value = super().get_proxy_value(proxy_name)
        if proxy_name == "person" and value >= NONE_ROW:
            value += 1
        return value

    def set_proxy_value(self, proxy_name, proxy_value):
        if proxy_name == "person":
            if proxy_value == NONE_ROW:
                return
            if proxy_value > NONE_ROW:
                proxy_value -= 1
        super().set_proxy_value(proxy_name, proxy_value)

    def _cb_category(self, _check):
        """Select "None" with the first category; go back after the last."""
        if self._syncing:
            return
        self._syncing = True
        wanted = any(check.get_active() for check in self.category_checks.values())
        if wanted and not self._none_selected():
            self._previous_person = max(self.filter_obj.get_active(), 0)
            self.filter_obj.set_active(NONE_ROW)
        elif not wanted and self._none_selected():
            self.filter_obj.set_active(self._previous_person)
        self._syncing = False
        self.mark_dirty()

    def _cb_person_filter(self, _combo):
        """Another person filter means that people are exported again."""
        none = self._none_selected()
        # Without people, these two would do nothing or remove everything.
        self.restrict_option.set_sensitive(not none)
        self.reference_filter.set_sensitive(not none)
        if not self._syncing and not none:
            self._syncing = True
            for check in self.category_checks.values():
                check.set_active(False)
            self._syncing = False
            self.mark_dirty()

    def reset_scope(self):
        """Clear the categories, and set the filters and their order back."""
        for check in self.category_checks.values():
            check.set_active(False)
        self.private_check.set_active(False)
        for combo in (
            self.filter_obj,
            self.restrict_option,
            self.filter_note,
            self.reference_filter,
        ):
            combo.set_active(0)
        order = [name for name, _value in self.config.get_default("export.proxy-order")]
        for target, name in enumerate(order):
            for row in range(self.get_proxy_names().index(name), target, -1):
                self.swap(SimpleNamespace(row=row - 1))
        self.mark_dirty()

    # The results

    def parse_options(self):
        super().parse_options()
        self.no_people = self._none_selected()
        self.categories = tuple(
            name for name, check in self.category_checks.items() if check.get_active()
        )

    def get_contacts(self):
        """
        Return (owner, researcher), each None if it is not to be exported,
        and remember the choice. A dimmed option keeps its saved choice.
        """
        result = []
        for check, contact, key in (
            (self.owner_check, self.owner, "export.include_owner"),
            (self.researcher_check, self.researcher, "export.include_researcher"),
        ):
            if check.get_sensitive():
                CONFIG.set(key, check.get_active())
            result.append(contact if check.get_active() else None)
        return tuple(result)

    def apply_proxy(self, proxy_name, dbase, progress=None):
        if self.no_people:
            if proxy_name == "person":
                return RecordsOnlyProxyDb(dbase)
            if proxy_name in ("living", "reference"):
                return dbase
        return super().apply_proxy(proxy_name, dbase, progress)

    def get_filtered_database(self, dbase, progress=None, preview=False):
        if self.preview_dbase:  # already complete
            return super().get_filtered_database(dbase, progress, preview)
        dbase = super().get_filtered_database(dbase, progress, preview)
        if self.no_people and self.categories:
            # Last, so that records used only by private ones are left out.
            dbase = RecordsOnlyProxyDb(dbase, self.categories)
        return dbase


# ------------------------------------------------------------------------
#
# Contact details and Inventory
#
# ------------------------------------------------------------------------
def contact_items(contact):
    """Return [(label, value)] for the filled in fields."""
    names = (
        _("Name"),
        _("Address"),
        _("Locality"),
        _("City"),
        _("State/County"),
        _("Country"),
        _("ZIP/Postal Code"),
        _("Phone"),
        _("Email"),
    )
    return [(label, value) for label, value in zip(names, contact.get()) if value]


def report_text(db, details, compact=False):
    """
    Return the export report: the description, the number of records, and
    the contact details, with the most important part first.

    :param details: (description, owner, researcher)
    :param compact: for a comment, which has little room: leave out the
                    rulers, the indents and the records with none exported
    """
    description, owner, researcher = details
    indent = "" if compact else "    "
    counts = [
        (text, count())
        for text, count in (
            (_("Number of individuals: %d"), db.get_number_of_people),
            (_("Number of families: %d"), db.get_number_of_families),
            (_("Number of events: %d"), db.get_number_of_events),
            (_("Number of places: %d"), db.get_number_of_places),
            (_("Number of sources: %d"), db.get_number_of_sources),
            (_("Number of citations: %d"), db.get_number_of_citations),
            (_("Number of repositories: %d"), db.get_number_of_repositories),
            (_("Number of unique media objects: %d"), db.get_number_of_media),
            (_("Number of notes: %d"), db.get_number_of_notes),
        )
    ]
    sections = [
        (_("Description"), description.strip().splitlines()),
        (
            _("Summary"),
            [indent + text % count for text, count in counts if count or not compact],
        ),
    ]
    for title, contact in (
        (_("Researcher"), researcher),
        (_("Database owner"), owner),
    ):
        if contact:
            items = ["%s: %s" % item for item in contact_items(contact)]
            sections.append((title, [indent + item for item in items]))

    lines = [
        _("Gramps Genealogical Database Export Report"),
        format_datetime(datetime.now(timezone.utc), usegmt=True),
    ]
    for title, items in sections:
        if not items:
            continue
        if len(lines) > 2:
            lines.append("")
        lines += [title, *([] if compact else ["=" * 29]), *items]
    return "\n".join(lines) + "\n"


def add_bytes(archive, name, data):
    """Add a file with this content to an open tar archive."""
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = int(time.time())
    archive.addfile(info, BytesIO(data))


def add_inventory(archive, db, details):
    """Add Inventory_yyyymmdd.txt to the archive. Call this first."""
    text = report_text(db, details)
    add_bytes(archive, time.strftime("Inventory_%Y%m%d.txt"), text.encode("utf-8"))


class GzipCommentFile:
    """
    Writes a gzip file with a comment in its header (RFC 1952), which can
    be read without decompressing. The gzip module of Python cannot write
    that field, and skips it when reading.
    """

    # Programs written in Go refuse a file with a longer header field.
    MAX_FIELD = 500

    def __init__(self, filename, comment=""):
        name = self._field(os.path.basename(filename))
        comment = self._field(comment)
        flags = (8 if name else 0) | (16 if comment else 0)
        self._crc = self._size = 0
        self._deflate = zlib.compressobj(9, zlib.DEFLATED, -zlib.MAX_WBITS)
        self._file = open(filename, "wb")
        self._file.write(
            struct.pack("<4BL2B", 0x1F, 0x8B, 8, flags, int(time.time()), 2, 255)
        )
        for field in (name, comment):
            if field:
                self._file.write(field + b"\0")

    def _field(self, text):
        """Return Latin-1 as in the standard, or UTF-8 for other alphabets."""
        text = text.replace("\0", "")
        try:
            text.encode("latin-1")
            encoding = "latin-1"
        except UnicodeEncodeError:
            encoding = "utf-8"
        data = text.encode(encoding)
        if len(data) > self.MAX_FIELD:
            data = data[: self.MAX_FIELD - 3].decode(encoding, "ignore")
            data = data.encode(encoding) + b"..."
        return data

    def write(self, data):
        self._crc = zlib.crc32(data, self._crc)
        self._size += len(data)
        self._file.write(self._deflate.compress(data))
        return len(data)

    def tell(self):
        return self._size

    def close(self):
        if self._file.closed:
            return
        with self._file:
            self._file.write(self._deflate.flush())
            self._file.write(struct.pack("<2L", self._crc, self._size & 0xFFFFFFFF))

    def __enter__(self):
        return self

    def __exit__(self, *_exc_info):
        self.close()


def set_file_comment(filename, text):
    """
    Put the report in the file metadata of the operating system: the extended attribute user.xdg.comment, on Linux.
    It replaces the comment of an earlier export to the same file.
    """
    if not hasattr(os, "setxattr"):  # only Linux
        return
    name = "user.xdg.comment"
    try:
        os.setxattr(filename, name, text.encode("utf-8"))
    except OSError as msg:  # such as a USB stick without extended attributes
        LOG.warning("No comment in the metadata of %s: %s", filename, msg)


# ------------------------------------------------------------------------
#
# Options page
#
# ------------------------------------------------------------------------
class DetailsOptionBox(ScopeOptionsMixin):
    """Adds the scope, contact and description options below the filters."""

    details_label = ""

    def get_option_box(self):
        from gi.repository import Gtk

        option_box = super().get_option_box()
        row = Gtk.Box(spacing=24)
        row.set_border_width(6)
        row.pack_start(self.make_scope_box(), False, False, 0)
        row.pack_start(self.make_contact_box(self.details_label), False, False, 0)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        label = Gtk.Label(label=_("Description:"))
        label.set_halign(Gtk.Align.START)
        box.pack_start(label, False, False, 0)
        self.description = Gtk.TextView()
        self.description.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.description.set_accepts_tab(False)
        self.description.get_buffer().set_text(CONFIG.get("export.description"))
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_shadow_type(Gtk.ShadowType.IN)
        scrolled.set_size_request(300, 90)
        scrolled.add(self.description)
        box.pack_start(scrolled, True, True, 0)
        row.pack_start(box, True, True, 0)
        option_box.pack_start(row, False, True, 0)

        # The same button as in the Filter gramplet
        content = Gtk.Box(spacing=4)
        image = Gtk.Image()
        image.set_from_icon_name("edit-undo", Gtk.IconSize.BUTTON)
        content.pack_start(image, False, False, 0)
        content.pack_start(Gtk.Label(label=_("Reset")), False, True, 0)
        self.reset_button = Gtk.Button()
        self.reset_button.add(content)
        self.reset_button.set_halign(Gtk.Align.END)
        self.reset_button.set_tooltip_text(
            _("Set all the options on this page to their defaults")
        )
        self.reset_button.connect("clicked", self._cb_reset)
        option_box.pack_start(self.reset_button, False, False, 0)
        return option_box

    def _cb_reset(self, _button):
        """Set all the options on the page to their defaults."""
        self.reset_scope()
        for check, key in (
            (self.researcher_check, "export.include_researcher"),
            (self.owner_check, "export.include_owner"),
        ):
            if check.get_sensitive():
                check.set_active(CONFIG.get_default(key))
        self.description.get_buffer().set_text(CONFIG.get_default("export.description"))
        compression = getattr(self, "use_compression_check", None)
        if compression and compression.get_sensitive():
            compression.set_active(True)

    def get_description(self):
        buf = self.description.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)


class XmlOptionBox(DetailsOptionBox, WriterOptionBoxWithCompression):
    """Options for the .gramps file."""

    details_label = _("Include in the file metadata:")


class PackageOptionBox(DetailsOptionBox, WriterOptionBox):
    """Options for the .gpkg file."""

    details_label = _("Include in the Inventory and file metadata:")


# ------------------------------------------------------------------------
#
# Writers
#
# ------------------------------------------------------------------------
def whole_mtime(tarinfo):
    """The tar format has no fractions of a second."""
    tarinfo.mtime = int(tarinfo.mtime)
    return tarinfo


def find_sidecars(media_file, listings):
    """
    Return the names of the sidecar files beside media_file.

    :param listings: {folder: file names}, filled in here, so that each
                     folder is read only once in an export
    """
    folder, name = os.path.split(media_file)
    if folder not in listings:
        try:
            with os.scandir(folder or ".") as entries:
                listings[folder] = sorted(
                    entry.name
                    for entry in entries
                    if entry.is_file(follow_symlinks=False)
                )
        except OSError:
            listings[folder] = []
    stem = os.path.splitext(name)[0]
    wanted = {(name + ext).lower() for ext in SIDECAR_FULL_NAME}
    wanted |= {(stem + ext).lower() for ext in SIDECAR_STEM}
    return [x for x in listings[folder] if x != name and x.lower() in wanted]


def prepare(database, filename, option_box):
    """
    Back up an existing file, and return the filtered database and the
    (description, owner, researcher) to export.
    """
    if os.path.isfile(filename):
        try:
            shutil.copy2(filename, filename + ".bak")
        except OSError as msg:
            LOG.warning("No backup made of %s: %s", filename, msg)

    if not option_box:  # exported from the command line
        researcher = get_researcher()
        return database, ("", None, None if researcher.is_empty() else researcher)

    option_box.parse_options()
    details = (option_box.get_description(), *option_box.get_contacts())
    CONFIG.set("export.description", details[0])
    CONFIG.save()
    return option_box.get_filtered_database(database), details


def export_xml(database, filename, user, option_box=None):
    """Write a .gramps file."""
    database, details = prepare(database, filename, option_box)
    comment = report_text(database, details, compact=True).strip()
    compress = option_box.get_use_compression() if option_box else True
    if compress:
        try:
            with GzipCommentFile(filename, comment) as file:
                XmlWriter(database, user, 0, 0).write_handle(file)
        except OSError as msg:
            LOG.warning(str(msg))
            user.notify_error(_("Failure writing %s") % filename, str(msg))
            return False
    elif not XmlWriter(database, user, 0, 0).write(filename):
        return False  # the writer has shown the error
    set_file_comment(filename, comment)
    return True


def export_package(database, filename, user, option_box=None):
    """Write a .gpkg file: the Inventory, the media with sidecars, and the XML."""
    database, details = prepare(database, filename, option_box)
    comment = report_text(database, details, compact=True).strip()
    try:
        with (
            GzipCommentFile(filename, comment) as file,
            tarfile.open(fileobj=file, mode="w") as archive,
        ):
            add_inventory(archive, database, details)
            handles = database.get_media_handles(sort_handles=True)
            added = set()  # a sidecar can belong to two files, or be in the catalog
            listings = {}
            for index, handle in enumerate(handles):
                user.callback(index * 100 / len(handles))
                path = database.get_media_from_handle(handle).get_path()
                full_path = media_path_full(database, path)
                if not os.path.isfile(full_path):
                    continue
                files = [(full_path, str(path))] + [
                    (
                        os.path.join(os.path.dirname(full_path), name),
                        os.path.join(os.path.dirname(path), name),
                    )
                    for name in find_sidecars(full_path, listings)
                ]
                for source, name in files:
                    if name not in added and os.access(source, os.R_OK):
                        archive.add(source, name, filter=whole_mtime)
                        added.add(name)
            data = BytesIO()
            XmlWriter(database, user, 2).write_handle(data)
            add_bytes(archive, "data.gramps", data.getvalue())
    except OSError as msg:
        LOG.warning(str(msg))
        user.notify_error(_("Failure writing %s") % filename, str(msg))
        return False
    set_file_comment(filename, comment)
    return True


# built-in plugin id -> (export function, options page)
REPLACEMENTS = {
    "ex_gramps": (export_xml, XmlOptionBox),
    "ex_gpkg": (export_package, PackageOptionBox),
}


def patch_exporters(pmgr):
    """Put these functions in place of the built-in ones."""
    for plugin_id, (function, option_box) in REPLACEMENTS.items():
        pdata = pmgr.get_plugin(plugin_id)
        module = pmgr.load_plugin(pdata) if pdata else None
        if module is None:
            LOG.warning("Core plugin %s not found; nothing patched", plugin_id)
            continue
        # The two plugins are in different modules, so nothing clashes. The
        # quick backup of Gramps uses other parts and is not changed.
        setattr(module, pdata.export_function, function)
        pdata.export_options = "PackageImportOptionsBox"
        setattr(module, pdata.export_options, option_box)
    # A list built before is built again on the next use.
    pmgr._BasePluginManager__export_plugins = []  # pylint: disable=protected-access
