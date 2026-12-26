#
# Gramps - a GTK+/GNOME based genealogy program
#
# Copyright (C) 2021       Serge Noiraud (Gramps PR 1297)
# Copyright (C) 2026       Claude AI (wish coding by Brian McCullough)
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
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#
"""
PR1297 First Tree (draft).

Field-test port of Gramps PR 1297 by Serge Noiraud, "Make an easy way to
start gramps for novices":
https://github.com/gramps-project/gramps/pull/1297

Adds a "First Time" button to the Family Trees manager. It is available only
when there is no Family Tree yet, or one tree with nobody in it. It opens a
"Novice Selection" dialog that either imports a GEDCOM or Gramps file the user
picks, or, when no file is picked, fills the tree with a small starter family
(Me, my parents, a brother, a wife and a child, plus a few places). The tree
then loads, so the Pedigree and other chart views have a person to start from.

Changes from the PR, as a monkey patch for Gramps 5.2 to 6.1:
- no edits to dbman.py or dbman.glade; the button is added at runtime
- the file the user picked is never deleted (only our own temporary file)
- the tree is loaded after the import, instead of staying in the list
- one tree with nobody in it is filled, instead of the "Remove the database
  and retry" dead end
- the "Number of people" check also works in translated Gramps
- the starter family is a .gramps file in the media folder, not code, with
  translated copies chosen by language like Markdown Utils documents
- dialog margins and spacing
"""

import logging
import os

from gi.repository import Gtk

from gramps.gen.config import config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gen.const import USER_HOME
from gramps.gen.db.utils import make_database
from gramps.gen.plug import BasePluginManager
from gramps.gui.dialog import ErrorDialog

try:
    _trans = glocale.get_addon_translator(__file__)
except ValueError:
    _trans = glocale.translation
_ = _trans.gettext
_core = glocale.translation.gettext  # strings Gramps core already translates

# The "what is wrong" messages are the same texts the What's Next gramplet
# shows for the same situations, so its translations are used when What's
# Next is installed next to this addon. Otherwise this addon's own
# translation (same msgid) applies.
try:
    _wn_trans = glocale.get_addon_translator(
        os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "WhatsNext",
            "WhatsNext.py",
        )
    )
except Exception:  # not installed, or no translation for this language
    _wn_trans = None


def _wn(msgid):
    """Translate with What's Next's catalog, else with this addon's."""
    if _wn_trans is not None:
        text = _wn_trans.gettext(msgid)
        if text != msgid:
            return text
    return _(msgid)

LOG = logging.getLogger(".PR1297_FirstTree")

PATCHED_FLAG = "_pr1297_first_time_patched"

# The starter family from PR 1297, as a Gramps XML file. It is imported with
# the standard Gramps XML importer. To change it, import it into an empty
# tree, edit it in Gramps and export it again as Gramps XML.
STARTER_FILE = os.path.join(os.path.dirname(__file__), "media", "FirstTree.gramps")

# ------------------------------------------------------------
#
# Helpers
#
# ------------------------------------------------------------
def locale_codes():
    """
    Language codes to try, most specific first, for example
    ["fr_CA", "fr"]. Same rule as Markdown Utils: glocale.lang without the
    codeset, then the first Gramps translation language.
    """
    lang_full = (glocale.lang or "en_US").split(".")[0].split("@")[0]
    if not lang_full or lang_full == "C":
        lang_full = "en_US"
    lang_short = (glocale.language or ["en"])[0] or "en"
    codes = [lang_full]
    if lang_short != lang_full:
        codes.append(lang_short)
    return codes


def resolve_starter_file():
    """
    Pick the starter family file for the session language, Markdown Utils
    style. For a fr_FR session the first existing file wins:

    1. media/locale/fr_FR/FirstTree_fr_FR.gramps, FirstTree-fr_FR.gramps,
       FirstTree.gramps
    2. media/locale/fr/FirstTree_fr.gramps, FirstTree-fr.gramps,
       FirstTree.gramps
    3. media/FirstTree_fr_FR.gramps, media/FirstTree-fr_FR.gramps
    4. media/FirstTree_fr.gramps, media/FirstTree-fr.gramps
    5. media/FirstTree.gramps (English)
    """
    media = os.path.dirname(STARTER_FILE)
    stem, ext = os.path.splitext(os.path.basename(STARTER_FILE))
    codes = locale_codes()
    candidates = []
    for code in codes:
        folder = os.path.join(media, "locale", code)
        for name in (f"{stem}_{code}{ext}", f"{stem}-{code}{ext}", stem + ext):
            candidates.append(os.path.join(folder, name))
    for code in codes:
        for name in (f"{stem}_{code}{ext}", f"{stem}-{code}{ext}"):
            candidates.append(os.path.join(media, name))
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return STARTER_FILE


def find_importer(filename):
    """Return the import function for the file extension, or None."""
    ext = os.path.splitext(filename)[1][1:].lower()
    for plugin in BasePluginManager.get_instance().get_import_plugins():
        if plugin.get_extension() == ext:
            return plugin.get_import_function()
    return None


def count_people(dbman, path, name):
    """
    Number of people in the tree at path. Uses the open tree when it is the
    one loaded in this Gramps session (a locked tree cannot be summarized).
    Returns None when the count is unavailable.
    """
    dbstate = dbman.dbstate
    if dbstate.is_open() and dbstate.db.get_save_path() == path:
        return dbstate.db.get_number_of_people()
    cache = dbman.__dict__.setdefault("_pr1297_counts", {})
    if path not in cache:
        summary = dbman.get_dbdir_summary(path, name)
        cache[path] = summary.get(_core("Number of people"))
    return cache[path]


def first_time_state(dbman):
    """
    Returns (allowed, message, tree) where tree is (name, path) of the single
    empty tree to fill, or None when a new tree will be created.
    """
    names = dbman.current_names
    if not names:
        return (
            True,
            _wn("\n ⛔ A local Genealogical Tree database has not yet been loaded.\n\n"),
            None,
        )
    if len(names) > 1:
        return False, "", None
    name, path = names[0][0], names[0][1]
    people = count_people(dbman, path, name)
    if people == 0:
        return (
            True,
            _wn("\n ⛔ The current Tree database contains no people.\n"),
            (name, path),
        )
    return False, "", None


# ------------------------------------------------------------
#
# Novice Selection dialog
#
# ------------------------------------------------------------
class NoviceSelection(Gtk.Dialog):
    """
    The PR's "Novice Selection" dialog: tree name, plus an optional
    GEDCOM/Gramps file to load. With no file, the starter family is used.
    """

    def __init__(self, parent, message, tree):
        Gtk.Dialog.__init__(self, title=_("Novice Selection"), transient_for=parent)
        self.set_modal(True)
        self.set_default_size(600, 300)
        self.add_button(_core("_Cancel"), Gtk.ResponseType.CANCEL)
        self.add_button(_core("_OK"), Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)

        box = self.get_content_area()
        box.set_spacing(6)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, "set_margin_" + side)(18)

        def add_label(text, margin_bottom=0, selectable=False):
            label = Gtk.Label(label=text)
            label.set_halign(Gtk.Align.START)
            label.set_line_wrap(True)
            label.set_xalign(0)
            label.set_selectable(selectable)
            label.set_margin_bottom(margin_bottom)
            box.pack_start(label, False, True, 0)
            return label

        add_label(message.strip(), 12)
        add_label(_("Your databases will be stored in the following databases directory:"))
        target = add_label(config.get("database.path"), 12, selectable=True)
        target.set_tooltip_text(_("Family Tree Database path"))
        add_label(
            _(
                "You can change the database directory above using:\n"
                "Edit -> Preferences -> Family Tree\n"
                "with the 'Database path' field."
            ),
            12,
        )

        self.name_entry = Gtk.Entry()
        self.name_entry.set_tooltip_text(_("The name of your database"))
        if tree:
            add_label(_("You can't change the database name here."))
            self.name_entry.set_text(tree[0])
            self.name_entry.set_sensitive(False)
        else:
            add_label(_("Your database name. You can change it:"))
            self.name_entry.set_text(_("My database"))
        self.name_entry.set_margin_bottom(12)
        box.pack_start(self.name_entry, False, True, 0)

        load_btn = Gtk.Button(label=_("Load a gedcom/gramps file?"))
        load_btn.set_tooltip_text(_("Click here if you want to load a gedcom/gramps file."))
        load_btn.set_halign(Gtk.Align.START)
        load_btn.connect("clicked", self.cb_choose_file)
        box.pack_start(load_btn, False, True, 0)

        self.file_entry = Gtk.Entry()
        self.file_entry.set_tooltip_text(
            _("If you want to load a gedcom/gramps file, select it here.")
        )
        box.pack_start(self.file_entry, False, True, 0)
        add_label(
            _("Leave the file empty to start with a small example family around you."),
        )
        self.show_all()

    def cb_choose_file(self, *_args):
        """Select the GEDCOM or Gramps file to load."""
        filtering = Gtk.FileFilter()
        for pattern in ("*.ged", "*.GED", "*.gramps", "*.gpkg"):
            filtering.add_pattern(pattern)
        fcd = Gtk.FileChooserDialog(
            title=_("Select your database gedcom/gramps file"), transient_for=self
        )
        fcd.add_buttons(
            _core("_Cancel"),
            Gtk.ResponseType.CANCEL,
            _("_Load"),
            Gtk.ResponseType.OK,
        )
        fcd.set_filter(filtering)
        fcd.set_current_folder(USER_HOME)
        if fcd.run() == Gtk.ResponseType.OK:
            path = fcd.get_filename()
            if path:
                self.file_entry.set_text(path)
        fcd.destroy()


# ------------------------------------------------------------
#
# The First Time action
#
# ------------------------------------------------------------
def cb_first_time(dbman):
    """Return the click handler for the First Time button of this manager."""

    def callback(*_args):
        allowed, message, tree = first_time_state(dbman)
        if not allowed:
            update_button(dbman)
            return
        dialog = NoviceSelection(dbman.top, message, tree)
        response = dialog.run()
        name = dialog.name_entry.get_text().strip()
        chosen = dialog.file_entry.get_text().strip()
        dialog.destroy()
        if response != Gtk.ResponseType.OK:
            return
        try:
            start(dbman, tree, name, chosen)
        except Exception as err:  # show it, never leave the manager broken
            LOG.error("First Time failed", exc_info=True)
            ErrorDialog(_("Novice Selection"), str(err), parent=dbman.top)

    return callback


def start(dbman, tree, name, chosen):
    """
    Create the tree (or use the single empty one), import the chosen file or
    the starter family, then load the tree.
    """
    if chosen and not os.path.isfile(chosen):
        ErrorDialog(
            _("Novice Selection"),
            _("The file does not exist: %s") % chosen,
            parent=dbman.top,
        )
        return
    if chosen:
        file_to_load = chosen
    else:
        # A file in the session language if there is one, else English.
        file_to_load = resolve_starter_file()
    LOG.debug("First Time imports %s", file_to_load)
    importer = find_importer(file_to_load)
    if importer is None:
        ErrorDialog(
            _("Novice Selection"),
            _core("Could not import file: %s") % file_to_load,
            parent=dbman.top,
        )
        return

    dbid = config.get("database.backend")
    if tree:
        new_path = tree[1]
        select_path(dbman, new_path)
    else:
        new_path, name = dbman._create_new_db(
            title=name or None, dbid=dbid, edit_entry=False
        )

    dbstate = dbman.dbstate
    if dbstate.is_open() and dbstate.db.get_save_path() == new_path:
        # The empty tree is loaded in this session: import into it.
        importer(dbstate.db, file_to_load, dbman.user)
    else:
        database = make_database(dbid)
        database.load(new_path, dbman.user.callback)
        try:
            importer(database, file_to_load, dbman.user)
        finally:
            database.close()

    dbman.__dict__.pop("_pr1297_counts", None)
    update_button(dbman)
    # Same as clicking "Load Family Tree": the manager returns the selected
    # tree and Gramps opens it, with the Home Person ("Me") as Active Person.
    dbman.top.response(Gtk.ResponseType.OK)


def select_path(dbman, path):
    """Select the row of the tree stored at path."""
    model = dbman.model
    node = model.get_iter_first()
    while node:
        if model.get_value(node, 1) == path:  # PATH_COL
            dbman.selection.select_iter(node)
            return
        node = model.iter_next(node)


def update_button(dbman):
    """The button works only with no tree, or one tree with nobody in it."""
    button = getattr(dbman, "_pr1297_button", None)
    if button is None:
        return
    allowed, _message, _tree = first_time_state(dbman)
    button.set_sensitive(allowed)


# ------------------------------------------------------------
#
# Patching DbManager
#
# ------------------------------------------------------------
def add_button(dbman):
    """Put a "First Time" button under "New" in the manager's button column."""
    new_btn = dbman.new_btn
    box = new_btn.get_parent()
    button = Gtk.Button.new_with_mnemonic(_("_First Time"))
    button.set_tooltip_text(
        _("Start a first Family Tree, from a file or from a small example family")
    )
    button.connect("clicked", cb_first_time(dbman))
    box.pack_start(button, False, False, 0)
    position = [child for child in box.get_children()].index(new_btn) + 1
    box.reorder_child(button, position)
    button.show()
    dbman._pr1297_button = button


def patch():
    from gramps.gui.dbman import DbManager

    if getattr(DbManager, PATCHED_FLAG, False):
        return

    original_init = DbManager.__init__

    def patched_init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        try:
            add_button(self)
        except Exception:  # never break the Family Trees manager
            LOG.error("PR1297 could not add the First Time button", exc_info=True)

    DbManager.__init__ = patched_init

    # Name-mangled private method; runs on every selection change and when
    # the manager is shown, after trees are added, renamed or removed.
    original_update = getattr(DbManager, "_DbManager__update_buttons", None)
    if original_update:

        def patched_update(self, *args, **kwargs):
            result = original_update(self, *args, **kwargs)
            try:
                update_button(self)
            except Exception:
                LOG.debug("PR1297 button update failed", exc_info=True)
            return result

        DbManager._DbManager__update_buttons = patched_update

    setattr(DbManager, PATCHED_FLAG, True)


# ------------------------------------------------------------
#
# Entry point
#
# ------------------------------------------------------------
def load_on_reg(dbstate, uistate, plugin):
    """Patch once per Gramps session; skip on the command line."""
    if uistate is None:
        return
    # On hold since 14 Dec 2026: a deliberate reminder, once per startup,
    # so this unfinished draft is not forgotten. Remove when work resumes.
    LOG.warning(
        "PR1297_FirstTree is an unfinished draft, on hold. The First Time "
        "button must move out of Manage Family Trees. See Outstanding issues "
        "in %s",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "README.md"),
    )
    try:
        patch()
    except Exception:  # never stop Gramps from starting
        LOG.error("PR1297_FirstTree could not install", exc_info=True)
