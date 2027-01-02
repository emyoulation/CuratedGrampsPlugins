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
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#
"""
F1 in the window of a report or a tool opens the help for that report or tool.

Gramps does nothing at F1 there. The windows are of the class ManagedWindow of
Gramps. Here each one gets a handler for F1 when it is made. It opens:
- for a report or a tool of Gramps: its section in the user manual;
- for an addon: its chapter in the manual of the addons. When there is none,
  its README.md if Markdown Utils is there to show it, or else its help_url;
- in the windows Report Selection and Tool Selection: the help for the one
  that is selected.
In a window of another kind F1 presses its Help button, if it has one.

The Wiki buttons of Report Selection, Tool Selection and the Addon Manager do
the same for the plugin they belong to. Gramps has one general address there
for all its reports, and one for all its tools.

install() is called by OfflineHelpKey.py. No file of Gramps is changed.
"""

import logging
import os
import sys
import weakref

from gi.repository import Gdk, Gtk

from gramps.gen.const import PLUGINS_DIR, URL_MANUAL_PAGE
from gramps.gen.plug import REPORT, TOOL, PluginRegister
from gramps.gui import display

import OfflineHelpFolders
import OfflineHelpPlaces

LOG = logging.getLogger(".OfflineHelp")

# Where the sections of the reports and the tools are. The main page of the
# reports has only a line or two for each, so it is the last to look in.
REPORTS = ["Reports_-_part_%d" % part for part in (4, 5, 6, 7, 3)] + ["Reports"]
TOOLS = ["Tools"]

# The sections in the English manual, by the id of the report or the tool.
# The name that Gramps shows is translated, and few manuals are.
SECTIONS = {
    "ancestor_chart": "Ancestor_Tree", "calendar": "Calendar",
    "descend_chart": "Descendant_Tree", "family_descend_chart": "Family_Descendant_Tree",
    "fan_chart": "Fan_Chart", "statistics_chart": "Statistics_Charts",
    "timeline": "Timeline_Chart", "familylines_graph": "Family_Lines_Graph",
    "hourglass_graph": "Hourglass_Graph", "rel_graph": "Relationship_Graph",
    "ancestor_report": "Ahnentafel_Report",
    "birthday_report": "Birthday_and_Anniversary_Report", "custom_text": "Custom_Text",
    "descend_report": "Descendant_Report", "det_ancestor_report": "Detailed_Ancestral_Report",
    "det_descendant_report": "Detailed_Descendant_Report",
    "endofline_report": "End_of_Line_Report", "family_group": "Family_Group_Report",
    "indiv_complete": "Complete_Individual_Report", "kinship_report": "Kinship_Report",
    "tag_report": "Tag_Report", "number_of_ancestors": "Number_of_Ancestors_Report",
    "place_report": "Place_Report", "simple_book_title": "Title_Page",
    "summary": "Database_Summary_Report", "table_of_contents": "Table_Of_Contents",
    "alphabetical_index": "Alphabetical_Index", "records": "Records_Report",
    "notelinkreport": "Note_Link_Report", "navwebpage": "Narrated_Web_Site",
    "WebCal": "Web_Calendar",
    "chname": "Fix_Capitalization_of_Family_Names", "chtype": "Rename_Event_Types",
    "check": "Check_and_Repair_Database", "eventcmp": "Compare_Individual_Events",
    "evname": "Extract_Event_Description", "dupfind": "Find_Possible_Duplicate_People",
    "mediaman": "Media_Manager", "not_related": "Not_Related",
    "editowner": "Edit_Database_Owner_Information",
    "patchnames": "Extract_Information_from_Names", "rebuild": "Rebuild_Secondary_Indexes",
    "rebuild_refmap": "Rebuild_Reference_Maps",
    "rebuild_genstats": "Rebuild_Gender_Statistics", "relcalc": "Relationship_Calculator",
    "remove_unused": "Remove_Unused_Objects", "reorder_ids": "Reorder_Gramps_ID",
    "sortevents": "Sort_Events", "verify": "Verify_the_Data",
    "mergecitations": "Merge_citations", "loop": "Find_database_loop",
    "removespaces": "Clean_input_data",
    "test_for_date_parser_and_displayer": "Check_Localized_Date_Displayer_and_Parser",
    "dgenstats": "Dump_Gender_Statistics",
    "testcasegenerator": "Generate_Testcases_for_Persons_and_Families",
    "populatesources": "Populate_Sources_and_Citations",
}
# The headings in the German manual that are not what a German Gramps calls the
# report or the tool. It has no section about the Ancestor Tree or the
# Relationship Calculator.
GERMAN = {
    "Descendant_Tree": "Nachkommenbaum", "Family_Descendant_Tree": "Familienachkommenbaum",
    "Fan_Chart": "Fächergrafik", "Timeline_Chart": "Zeitliniengrafik",
    "Family_Lines_Graph": "Familienliniengrafik", "Hourglass_Graph": "Stundenglasdiagramm",
    "Relationship_Graph": "Beziehungengrafik",
    "Birthday_and_Anniversary_Report": "Geburtstags-_und_Jahrestage-Bericht",
    "Detailed_Ancestral_Report": "Ausführlicher_Ahnenbericht",
    "Detailed_Descendant_Report": "Ausführlicher_Nachkommenbericht",
    "End_of_Line_Report": "Sackgassenbericht", "Family_Group_Report": "Familienblockbericht",
    "Complete_Individual_Report": "Alle_Daten_einer_Person",
    "Kinship_Report": "Verwandtschaftsliste",
    "Number_of_Ancestors_Report": "Anzahl_der_Vorfahren", "Place_Report": "Ortebericht",
    "Database_Summary_Report": "Datenbankübersichtbericht",
    "Note_Link_Report": "Notizverknüpfungenbericht",
    "Rebuild_Secondary_Indexes": "Neuaufbau_sekundäre_Indexe",
    "Rebuild_Reference_Maps": "Interne_Referenzen_neu_erstellen",
    "Rebuild_Gender_Statistics": "Geschlechtsstatistik_neu_erstellen",
    "Remove_Unused_Objects": "Unbenutzte_Objekte_entfernen",
    "Sort_Events": "Sortiert_Ereignisse", "Merge_citations": "Fundstellen_zusammenfassen",
    "Dump_Gender_Statistics": "Geschlechtsstatistik_verwerfen",
    "Event_Comparison_Results_dialog": "Dialogfeld_Ergebnisse_des_Ereignisvergleichs",
    "Report_Selection_dialog": "Berichtauswahldialog",
    "Tool_Selection_dialog": "Werkzeugauswahl_Dialog",
}
# The views of Gramps: their section in the chapter Categories, by id, and the
# one of their category, for a manual without the first
VIEWS = {
    "dashboardview": ("Dashboard_Category",) * 2,
    "personview": ("Tree_View_-_Grouped_People", "People_Category"),
    "personlistview": ("People_List_View", "People_Category"),
    "relview": ("Relationships_Category_view", "Relationships_Category"),
    "familyview": ("Families_Category",) * 2,
    "pedigreeview": ("Pedigree_View", "Charts_Category"),
    "fanchartview": ("Fan_Chart_View", "Charts_Category"),
    "fanchartdescview": ("Descendant_Fan_View", "Charts_Category"),
    "fanchart2wayview": ("2-Way_Fan_View", "Charts_Category"),
    "eventview": ("Events_View", "Events_Category"),
    "placetreeview": ("Place_Tree_View", "Places_Category"),
    "placelistview": ("Places_List_View", "Places_Category"),
    "geo1": ("All_known_places_for_one_Person", "Geography_Category"),
    "geo2": ("All_known_places_for_one_Family", "Geography_Category"),
    "geo3": ("The_different_views", "Geography_Category"),  # it has no section
    "geo4": ("Have_these_two_families_been_able_to_meet_?", "Geography_Category"),
    "geo5": ("Have_they_been_able_to_meet_?", "Geography_Category"),
    "geo6": ("All_known_places", "Geography_Category"),
    "geo7": ("All_places_related_to_Events", "Geography_Category"),
    "citationtreeview": ("Citation_Tree_View", "Sources_Category"),
    "sourceview": ("Sources_List_View", "Sources_Category"),
    "citationlistview": ("Citations_List_View", "Citations_Category"),
    "repoview": ("Repository_List_View", "Repositories_Category"),
    "mediaview": ("Media_List_View", "Media_Category"),
    "noteview": ("Notes_List_View", "Notes_Category"),
}
GERMAN.update({
    # The German chapter is shorter: this is the section at the same place
    "Choosing_a_Family_Tree": "Gramps_starten",
    "Dashboard_Category": "Übersichtkategorie", "People_Category": "Personenkategorie",
    "Tree_View_-_Grouped_People": "Baumansicht_-_Gruppierte_Personen",
    "Relationships_Category": "Beziehungenkategorie", "Families_Category": "Familienkategorie",
    "Charts_Category": "Diagrammekategorie", "Pedigree_View": "Ahnentafelansicht",
    "Fan_Chart_View": "Fächergrafikansicht",
    "Descendant_Fan_View": "Nachkommenfächergrafikansicht",
    "2-Way_Fan_View": "2-Wege-Fächeransicht", "Events_Category": "Ereignissekategorie",
    "Places_Category": "Ortekategorie", "Place_Tree_View": "Ortebaumansicht",
    "Places_List_View": "Ortelistenansicht", "Geography_Category": "Geografiekategorie",
    "All_known_places": "Alle_bekannten_Orte", "Sources_Category": "Quellenkategorie",
    "Citations_Category": "Fundstellenkategorie",
    "Citations_List_View": "Fundstellenlistenansicht",
    "Repositories_Category": "Aufbewahrungsortekategorie",
    "Media_Category": "Medienkategorie", "Notes_Category": "Notizenkategorie",
})
# Windows that have a section of their own, by module and class
RESULTS = {
    ("eventcmp", "EventComparisonResults"): "Event_Comparison_Results_dialog",
    ("verify", "VerifyResults"): "Data_Verification_Results_window",
    ("finddupes", "DuplicatePeopleToolMatches"): "Potential_Merges",
    ("check", "CheckReport"): "Integrity_Check_Results_dialog",
}
BOOKS = "gramps.gui.plug.report._bookdialog"
DIALOGS = "gramps.gui.plug._dialogs"
OTHERS = {  # (pages, section, the constant with its translation)
    (BOOKS, "BookSelector"): (["Reports_-_part_3"], "Books", "WIKI_HELP_SEC"),
    (BOOKS, "BookDialog"): (["Reports_-_part_3"], "Generate_Book_dialog",
                            "GENERATE_WIKI_HELP_SEC"),
    (DIALOGS, "ReportPluginDialog"): (["Reports"], "Report_Selection_dialog", ""),
    (DIALOGS, "ToolPluginDialog"): (TOOLS, "Tool_Selection_dialog", ""),
}


def install(kind=None):
    """Give each window of Gramps that is made from now on a handler for F1."""
    if kind is None:
        from gramps.gui.managedwindow import ManagedWindow as kind
    # When the addon is loaded again, replace the old one, not wrap it
    original = getattr(kind, "manual_pdf_set_window", kind.set_window)

    def set_window(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            # Not self: the handler would keep a closed window in memory
            self.window.connect("key-press-event", cb_key, weakref.ref(self))
        except Exception:  # pylint: disable=broad-except
            LOG.debug("No F1 in this window", exc_info=True)
        return result
    kind.manual_pdf_set_window, kind.set_window = original, set_window


def install_buttons(selection=None, row=None):
    """The Wiki buttons. selection: the class of the windows Report Selection
    and Tool Selection. row: the one for an addon in the Addon Manager."""
    if selection is None:
        from gramps.gui.plug._dialogs import PluginDialog as selection
        from gramps.gui.plug._windows import AddonRow as row
    original_help = getattr(selection, "manual_pdf_help", selection.on_help_clicked)

    def on_help_clicked(self, obj):
        try:
            show_help(self)
        except Exception:  # pylint: disable=broad-except
            LOG.warning("Cannot show the help of the report or tool", exc_info=True)
            original_help(self, obj)
    selection.manual_pdf_help, selection.on_help_clicked = original_help, on_help_clicked

    name = "_AddonRow__on_wiki_clicked"
    original_wiki = getattr(row, "manual_pdf_wiki", getattr(row, name))

    def on_wiki_clicked(self, button, url):
        import OfflineHelpButtons

        address = OfflineHelpButtons.plugin_url(self.addon)
        if address:
            display.display_url(address)
        else:
            original_wiki(self, button, url)
    row.manual_pdf_wiki = original_wiki
    setattr(row, name, on_wiki_clicked)


def is_mac_help_key(event):
    """Whether it is Command+?, the Help key of a Mac. F1 is for the brightness
    of the screen there, unless Fn is held too."""
    if sys.platform != "darwin":
        return False
    kind = Gdk.ModifierType
    return (event.keyval in (Gdk.KEY_question, Gdk.KEY_slash)
            # GTK has two names for Command
            and bool(event.state & (kind.MOD2_MASK | kind.META_MASK))
            and not event.state & (kind.CONTROL_MASK | kind.MOD1_MASK)
            and bool(event.keyval == Gdk.KEY_question or event.state & kind.SHIFT_MASK))


def defaults_for(event):
    """False for F1, and True for Ctrl+F1, which opens the same help but
    clears the saved settings first. None for any other key."""
    if is_mac_help_key(event):
        return False
    held = event.state & Gtk.accelerator_get_default_mod_mask()
    if event.keyval != Gdk.KEY_F1 or held not in (0, Gdk.ModifierType.CONTROL_MASK):
        return None
    return bool(held)


def cb_key(_window, event, managed):
    """A key in a window. managed() is the ManagedWindow."""
    defaults = defaults_for(event)
    if defaults is None:
        return False
    try:
        import OfflineHelpButtons

        window = managed()
        with OfflineHelpButtons.settings_for(defaults):
            return show_help(window) or press_help(getattr(window, "window", None))
    except Exception:  # pylint: disable=broad-except
        LOG.warning("Cannot show the help of the report or tool", exc_info=True)
        return False


def show_help(managed):
    """Open the help for a window. Returns False when it is not the window of
    a report or a tool."""
    names = [(kind.__module__, kind.__name__) for kind in type(managed).__mro__]
    other = next((name for name in names if name in OTHERS), None)
    chosen = getattr(managed, "item", None) if other and other[0] == DIALOGS else None
    if other and not chosen:
        pages, section, constant = OTHERS[other]
        own = getattr(sys.modules.get(other[0]), constant, None) if constant else None
        open_section(pages, [own, section])
        return True
    pdata = chosen or plugin_of(managed)
    if pdata is None:
        return False
    if is_built_in(pdata):
        pages, sections = sections_for(pdata)
        results = None if chosen else next((RESULTS[name] for name in names if name in RESULTS), None)
        open_section(pages, [results] + sections)
    else:
        show_addon(pdata, managed)
    return True


def show_view_help(view):
    """Open the help for a view of the main window: its section in the user
    manual, or for an addon the same as for the report of an addon. Returns
    False when it is not known."""
    if not is_built_in(view.pdata):
        show_addon(view.pdata, view)
        return True
    names = VIEWS.get(view.pdata.id)
    if names is None:
        return False
    if view.pdata.id == "dashboardview" and not has_people(view.dbstate):
        # The first thing to do, and not what the Dashboard is
        open_section(["Getting_started"], ["Choosing_a_Family_Tree"])
        return True
    address = in_user_manual(["Categories"], names)
    if address:
        display.display_help(address)
    else:  # the wiki
        open_section(["Categories"], names[:1])
    return True


def has_people(dbstate):
    """Whether a Family Tree is open that has at least one person."""
    return dbstate.is_open() and dbstate.db.get_number_of_people() > 0


def press_help(window):
    """Press the Help button of a window. Returns False when it has none."""
    of_gramps = display.glocale.translation.gettext  # this word is in Gramps itself
    names = "_Help", of_gramps("_Help"), "gtk-help"

    def look(widget):
        if isinstance(widget, Gtk.Button) and widget.get_label() in names:
            return widget
        if isinstance(widget, Gtk.Container):
            found = []
            # Also the buttons that GTK itself adds, as in the row of a dialog
            widget.forall(lambda child: found.append(child))
            return next(filter(None, map(look, found)), None)
        return None
    button = look(window)
    if button is None or not (button.get_visible() and button.is_sensitive()):
        return False
    button.clicked()
    return True


def is_built_in(pdata):
    """Whether a plugin is one of Gramps itself."""
    return os.path.abspath(pdata.fpath).startswith(os.path.join(os.path.abspath(PLUGINS_DIR), ""))


def sections_for(pdata):
    """(pages, [name of the section, name in English]) of a report or a tool
    of Gramps itself."""
    # The name in the language of Gramps, as its own Help button has it
    own = pdata.name if pdata.ptype == REPORT else getattr(
        sys.modules.get(pdata.mod_name), "WIKI_HELP_SEC", pdata.name)
    return (REPORTS if pdata.ptype == REPORT else TOOLS,
            [own, SECTIONS.get(pdata.id.partition(",")[0])])  # "fan_chart,BKI": in a book


def plugin_of(managed):
    """The registration of the report or the tool that a window is of, or None."""
    register = PluginRegister.get_instance()
    name = getattr(managed, "raw_name", None)  # of a ReportDialog
    found = register.get_plugin(name) if isinstance(name, str) else None
    if found and found.ptype in (REPORT, TOOL):
        return found
    known = register.type_plugins(REPORT) + register.type_plugins(TOOL)
    for kind in type(managed).__mro__:
        module = sys.modules.get(kind.__module__)
        path = getattr(module, "__file__", None)
        if not path or kind.__module__.startswith("gramps."):
            continue
        folder = os.path.realpath(os.path.dirname(path))
        near = [pdata for pdata in known
                if pdata.fpath and os.path.realpath(pdata.fpath) == folder]
        same = [pdata for pdata in near if pdata.mod_name == kind.__module__]
        if same:  # one file can have more than one tool
            name = getattr(managed, "name", None)
            return next((pdata for pdata in same if pdata.id == name), same[0])
        # A window in another file of an addon with one report or tool
        if len(near) == 1:
            return near[0]
    return None


def in_manual(address, kind, exact=False):
    """Whether a wiki address opens in a PDF manual. exact: under that very
    name, and not as the same place in the manual of another language."""
    import OfflineHelpButtons

    return OfflineHelpButtons.is_on() and OfflineHelpButtons.find_place(
        address, kind, others=not exact, translate=False)[1] is not None


def in_user_manual(pages, names):
    """The address of the first section that the user manual on this computer
    has, or None."""
    names = [name.replace(" ", "_") for name in names if name]
    names = [known for name in names for known in (name, GERMAN.get(name)) if known]
    for exact in True, False:
        for name in names:
            for page in pages:
                address = "%s_-_%s#%s" % (URL_MANUAL_PAGE, page, name)
                if in_manual(display_address(address), "user", exact):
                    return address
    return None


def open_section(pages, names):
    """Open the first section that the manual has. names: in the order of
    preference; the last one is in English."""
    address = in_user_manual(pages, names)
    if address:
        display.display_help(address)
        return
    # The wiki: the page that has it in English, and the name of the section
    # in the language of that wiki
    english = names[-1]
    names = [name.replace(" ", "_") for name in names if name]
    page = next((page for page in pages if english and english in sections_of(page)), pages[-1])
    name = english or names[-1]
    if display.EXTENSION == "/de" and name in GERMAN:
        name = GERMAN[name]
    elif display.EXTENSION and len(names) > 1:
        name = names[-2]
    display.display_help("%s_-_%s#%s" % (URL_MANUAL_PAGE, page, name))


def display_address(address):
    """The address with its section written as display_help() does it."""
    page, _hash, section = address.partition("#")
    return page + "#" + display.quote(section.replace(" ", "_")).replace("%", ".")


def sections_of(page):
    """The sections of a chapter of the English manual."""
    key = OfflineHelpPlaces.CHAPTERS[page] + "-"
    return {anchor[len(key):] for anchor in OfflineHelpFolders.english_anchors()
            if anchor.startswith(key)}


def in_addons_manual(url, names):
    """The address of the chapter of an addon in the manual on this computer,
    or None. Its own address comes first. names: an addon may have a chapter
    that it does not tell; then the title has to be just that name."""
    import OfflineHelpButtons

    if url and OfflineHelpPlaces.split_addon(url)[0] and in_manual(url, "addons"):
        return url
    if not OfflineHelpButtons.is_on():
        return None
    manual = OfflineHelpButtons.find_place("Addon:", "addons")[0]
    if manual is None:
        return None
    titles = {OfflineHelpPlaces.plain(chapter[0]): chapter[0]
              for chapter in OfflineHelpButtons.anchors_of(manual)[1]}
    for name in names:
        if name and OfflineHelpPlaces.plain(name) in titles:
            return "Addon:" + name.replace(" ", "_")
    return None


def show_addon(pdata, managed):
    """Open the help for the report or the tool of an addon."""
    url = pdata.help_url or getattr(getattr(managed, "options", None), "help_url", None)
    address = in_addons_manual(url, names_of(pdata))
    if address:
        open_address(address)
        return
    utils = sys.modules.get("MarkdownUtils")  # it is loaded when Gramps starts
    if utils and utils.find_local_readme(pdata) and utils.resolve_markdown_dash_opener():
        utils.cb_show_help(None, managed.uistate, pdata)
        return
    import OfflineHelpButtons

    open_address(url or OfflineHelpButtons.WIKI_ADDONS)  # or the list of addons


def names_of(pdata):
    return [pdata.name, pdata.id, os.path.basename(os.path.normpath(pdata.fpath or ""))]


def plugin_url(pdata):
    """See OfflineHelpButtons.plugin_url()."""
    if isinstance(pdata, dict):  # the entry of an addon in a list of addons
        address = in_addons_manual(pdata.get("h"), [pdata.get("n"), pdata.get("i")])
    elif not is_built_in(pdata):
        address = in_addons_manual(pdata.help_url, names_of(pdata))
    elif pdata.ptype in (REPORT, TOOL):
        address = in_user_manual(*sections_for(pdata))
    else:
        import OfflineHelpKey

        address = pdata.help_url
        if address == OfflineHelpKey.LIST:  # a gramplet
            address = OfflineHelpKey.own_section(address, pdata.id)
        if address and not in_manual(display_address(address), "user"):
            address = None
    if address is None or address.startswith(("http://", "https://")):
        return address
    page, _hash, _section = address.partition("#")
    link = display.URL_WIKISTRING + display.quote(page, safe="/:") + display.EXTENSION
    return link + display_address(address)[len(page):].rstrip("#")


def open_address(address):
    if address.startswith(("http://", "https://")):
        display.display_url(address)
    else:
        display.display_help(address)
