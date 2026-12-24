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
Navigator Tweaks: a monkey patch for gramps.gui.navigator.Navigator.

1+2. The sidebar type selector (a Gtk.ComboBoxText, as wide as its longest
   entry, so it set the minimum width of the Navigator) is hidden. A
   right-click in empty Navigator space opens a menu instead: the sidebar
   types as radio items, then "Hide Navigator" with its Ctrl+M hint.
3. Drag-over guardrail: during a drag and drop, a category button only
   switches the category after the pointer has rested on it for a short
   time (dwell_ms in "PR NavigatorTweaks.ini"). Passing over it does nothing.
4. A tooltip that only repeats a visible button label is removed.
5. The chosen sidebar type is remembered between sessions.
6. While the Navigator is hidden, the View menu lists every category and
   its views (Mantis 0011686), so views can still be reached by menu.
7. A view switch made while the previous view is still loading is
   finished afterwards instead of being dropped (Mantis 0011985).
8. Ctrl+Alt+keypad 1..9 switches views, like Ctrl+Alt+1..9.
9. A Navigator click made while a view is loading is held until the load
   is done, and a settle check afterwards puts the view, the Navigator and
   its buttons back in step (exactly one button highlighted).
10. A tree list view that is still loading stops when a newer Navigator
    click is held, so Gramps goes to the wanted view sooner.
"""

import logging
import os
import traceback
from time import perf_counter
from html import escape

from gi.repository import Gdk, GLib, Gtk

from gramps.gen.config import config as gramps_config
from gramps.gen.const import GRAMPS_LOCALE as glocale
from gramps.gui import navigator as navmod
from gramps.gui.pluginmanager import GuiPluginManager
from gramps.gui.uimanager import ActionGroup

_ = glocale.translation.gettext
LOG = logging.getLogger(".NavigatorTweaks")

_PATCH_FLAG = "_navigator_tweaks_patched"
_DWELL_FLAG = "_navigator_tweaks_dwell"
_CLICK_FLAG = "_navigator_tweaks_click"

# -------------------------------------------------------------------------
# Settings ("PR NavigatorTweaks.ini" in this folder)
# -------------------------------------------------------------------------
CONFIG = gramps_config.register_manager(
    "PR NavigatorTweaks", __file__, use_plugins_path=False
)
CONFIG.register("meta.plugin_id", "PR NavigatorTweaks")
CONFIG.register("meta.schema_version", 1)
# Milliseconds the pointer must rest on a category button during a drag.
# 0 restores the core behavior (switch at once).
CONFIG.register("behavior.dwell_ms", 150)
# Plugin id of the last sidebar type chosen (Mantis 0007894). Stored as the
# id, not the menu label, so it survives a change of interface language.
CONFIG.register("state.last_sidebar", "")
CONFIG.load()
CONFIG.save()


# -------------------------------------------------------------------------
# Names for the debug log
# -------------------------------------------------------------------------
def view_label(vm, cat_num, view_num=None):
    """'People' or 'People > Grouped People' for the log."""
    try:
        cat_views = vm.get_views()[cat_num]
        label = cat_views[0][0].category[1]
        if view_num is not None:
            label += " > " + cat_views[view_num][0].name
        return label
    except Exception:
        return "category %s view %s" % (cat_num, view_num)


def call_chain(depth=10):
    """
    Who let GTK handle this click: the Python calls below the click
    handler, newest first, as 'function (file:line)'. The first ones are
    the loop that pumps GTK events; further down is the load it is in.
    """
    frames = traceback.extract_stack()[:-2]  # drop call_chain and handler
    parts = [
        "%s (%s:%d)" % (f.name, os.path.basename(f.filename), f.lineno)
        for f in reversed(frames[-depth:])
    ]
    return " <- ".join(parts)


def page_label(vm, page_num):
    """The view shown on a notebook page, for the log."""
    for key, num in getattr(vm, "page_lookup", {}).items():
        if num == page_num:
            return view_label(vm, *key)
    return "page %s" % page_num


def loading_label(vm):
    """The view that is loading now, for the log."""
    if _BUILDING:
        view = _BUILDING[-1]
        return getattr(view, "title", None) or type(view).__name__
    if vm is not None:
        return page_label(vm, vm.notebook.get_current_page())
    return "?"


# -------------------------------------------------------------------------
# 1 + 2: selector replaced by a right-click menu
# -------------------------------------------------------------------------
class SelectorMenu:
    """
    Right-click menu in the Navigator that drives the hidden core
    ComboBoxText: one radio item per sidebar type, then "Hide Navigator"
    with its Ctrl+M hint, as in the View menu.
    """

    def __init__(self, nav):
        self.nav = nav
        self.combo = nav.select_button
        self.updating = False
        self.items = {}
        self.ready = False  # True once startup restore is done
        self.label_to_id = {}

        # Keep the core combo (its property binding drives the stack) but
        # never show it, so its width is not counted.
        self.combo.set_no_show_all(True)
        self.combo.hide()

        self.menu = Gtk.Menu()
        self.combo.connect("changed", self.cb_combo_changed)

        ebox = getattr(nav.viewmanager, "ebox", None)
        if ebox is not None:
            # Attached, so Wayland knows the menu's parent window.
            self.menu.attach_to_widget(ebox, None)
            ebox.connect("button-press-event", self.cb_button_press)

    def titles(self):
        """Sidebar titles in combo order."""
        return [row[1] for row in self.combo.get_model()]

    def rebuild(self):
        """Rebuild the menu after a sidebar page was added."""
        for child in self.menu.get_children():
            self.menu.remove(child)
        self.items = {}
        group = None
        for title in self.titles():
            item = Gtk.RadioMenuItem.new_with_label_from_widget(group, title)
            group = item
            item.connect("toggled", self.cb_item_toggled, title)
            self.menu.append(item)
            self.items[title] = item
        if self.items:
            self.menu.append(Gtk.SeparatorMenuItem())
        self.menu.append(self.make_hide_item())
        self.menu.show_all()
        self.cb_combo_changed(self.combo)

    def make_hide_item(self):
        """'Hide Navigator' with the faded shortcut hint of win.Navigator."""
        item = Gtk.MenuItem.new_with_label(_("Hide Navigator"))
        app = self.nav.viewmanager.uimanager.app
        accels = app.get_accels_for_action("win.Navigator") if app else []
        if accels:
            key, mods = Gtk.accelerator_parse(accels[0])
            label = item.get_child()
            if isinstance(label, Gtk.AccelLabel) and key:
                label.set_accel(key, mods)
        item.connect("activate", self.cb_hide_navigator)
        return item

    def cb_hide_navigator(self, _item):
        # Same action as View > Navigator, so the menu check and the saved
        # setting stay in step.
        window = getattr(self.nav.viewmanager, "window", None)
        action = window.lookup_action("Navigator") if window else None
        if action is not None:
            action.change_state(GLib.Variant.new_boolean(False))

    def cb_item_toggled(self, item, title):
        if self.updating or not item.get_active():
            return
        self.combo.set_active_id(title)

    def restore(self):
        """Select the sidebar type saved last time, then start saving."""
        plugman = GuiPluginManager.get_instance()
        self.label_to_id = {
            pdata.menu_label: pdata.id for pdata in plugman.get_reg_sidebars()
        }
        saved = CONFIG.get("state.last_sidebar")
        for title, pid in self.label_to_id.items():
            if pid == saved and title in self.titles():
                self.combo.set_active_id(title)
                break
        self.ready = True

    def cb_combo_changed(self, combo):
        title = combo.get_active_id() or ""
        if self.ready and title in self.label_to_id:
            pid = self.label_to_id[title]
            if CONFIG.get("state.last_sidebar") != pid:
                CONFIG.set("state.last_sidebar", pid)
                CONFIG.save()
        item = self.items.get(title)
        if item is not None and not item.get_active():
            self.updating = True
            item.set_active(True)
            self.updating = False

    def cb_button_press(self, _widget, event):
        if event.type == Gdk.EventType.BUTTON_PRESS and event.triggers_context_menu():
            self.menu.popup_at_pointer(event)
            return True
        return False


# -------------------------------------------------------------------------
# 4: no tooltip that repeats the visible label (Mantis 0012065)
# -------------------------------------------------------------------------
def child_widgets(widget):
    """Children, including internal ones such as an Expander label."""
    kids = []
    if isinstance(widget, Gtk.Container):
        widget.forall(kids.append)
    get_label = getattr(widget, "get_label_widget", None)
    if get_label is not None:
        label = get_label()
        if label is not None and label not in kids:
            kids.append(label)
    return kids


def label_texts(widget):
    """Texts of all Gtk.Label widgets inside widget."""
    texts = set()
    stack = [widget]
    while stack:
        item = stack.pop()
        if isinstance(item, Gtk.Label):
            texts.add(item.get_text().replace("_", ""))
        stack.extend(child_widgets(item))
    return texts


def drop_redundant_tooltips(top):
    """
    Remove a tooltip that only repeats a label shown inside the same widget.
    With "Show text label beside Navigator buttons" off there is no label,
    so the tooltip stays: it is then the only place the name appears.
    """
    stack = [top]
    while stack:
        widget = stack.pop()
        tip = widget.get_tooltip_text()
        if tip and tip.replace("_", "") in label_texts(widget):
            widget.set_tooltip_text(None)
        stack.extend(child_widgets(widget))


# -------------------------------------------------------------------------
# 6: full category menu in View while the Navigator is hidden (0011686)
# -------------------------------------------------------------------------
ITEM = """
        <item>
          <attribute name="action">win.ViewInCategory</attribute>
          <attribute name="label">%s</attribute>
          <attribute name="target">%d %d</attribute>
        </item>"""


def full_view_menu_xml(nav):
    """View-menu section with every category: a submenu per category that
    has several views, a plain item for a category with one view."""
    parts = []
    for cat_num, cat_views in enumerate(nav.viewmanager.get_views()):
        if not cat_views:
            continue
        cat_name = escape(cat_views[0][0].category[1])
        if len(cat_views) == 1:
            parts.append(ITEM % (cat_name, cat_num, 0))
            continue
        items = "".join(
            ITEM % (escape(page[0].name), cat_num, view_num)
            for view_num, page in enumerate(cat_views)
        )
        parts.append(
            "<submenu><attribute name=\"label\">%s</attribute>"
            "<section>%s</section></submenu>" % (cat_name, items)
        )
    return '<section id="ViewsInCategory">%s</section>' % "".join(parts)


def expand_view_menu(nav):
    """After the core view_changed: if the Navigator is hidden, replace the
    View-menu views section with the full category menu."""
    if nav.active_cat is None or nav.active_view is None:
        return
    vm = nav.viewmanager
    if getattr(vm, "show_navigator", True):
        return
    uimanager = vm.uimanager
    if nav.active_cat not in nav.ui_category:
        # Core only adds the action for categories with several views.
        action = (
            "ViewInCategory",
            nav.cb_view_clicked,
            "",
            "%d %d" % (nav.active_cat, nav.active_view),
        )
        nav.cat_view_group = ActionGroup("viewmenu", [action])
        uimanager.insert_action_group(nav.cat_view_group)
    merge = uimanager.add_ui_from_string([full_view_menu_xml(nav)])
    nav.merge_ids.append(merge)


def cb_navigator_toggled(_ebox, nav):
    """Navigator shown or hidden: rebuild the views section of View."""
    def refresh():
        if nav.active_cat is not None and nav.active_view is not None:
            nav.view_changed(nav.active_cat, nav.active_view)
            nav.viewmanager.uimanager.update_menu()
        return False

    # Deferred: viewmanager sets show_navigator after ebox.show()/hide().
    GLib.idle_add(refresh)


# -------------------------------------------------------------------------
# 8: Ctrl+Alt+keypad digit switches views like Ctrl+Alt+digit
# -------------------------------------------------------------------------
def add_keypad_accels(nav):
    """
    Core binds <Primary><Alt>1..9 to the views of a category. The keypad
    digits are different keys, so Ctrl+Alt+keypad 1 fell through to the
    focused list, which opened its type-ahead search popup instead.
    """
    app = nav.viewmanager.uimanager.app
    if app is None:
        return
    for action in app.list_action_descriptions():
        if not action.startswith("win.ViewInCategory("):
            continue
        accels = list(app.get_accels_for_action(action))
        added = False
        for accel in list(accels):
            # "<Primary><Alt>1" -> "<Primary><Alt>KP_1"
            if accel[-1:] in "123456789" and accel[-2:-1] == ">":
                keypad = accel[:-1] + "KP_" + accel[-1]
                if keypad not in accels:
                    accels.append(keypad)
                    added = True
        if added:
            app.set_accels_for_action(action, accels)


def install_on_navigator(nav):
    """Add the per-instance parts (selector button, toggle signals)."""
    if getattr(nav, "_nt_selector", None) is not None:
        return
    nav._nt_selector = SelectorMenu(nav)
    ebox = getattr(nav.viewmanager, "ebox", None)
    if ebox is not None:
        ebox.connect("show", cb_navigator_toggled, nav)
        ebox.connect("hide", cb_navigator_toggled, nav)


def patch_navigator():
    nav_class = navmod.Navigator
    if getattr(nav_class, _PATCH_FLAG, False):
        return
    orig_init = nav_class.__init__
    orig_add = nav_class.add
    orig_load = nav_class.load_plugins
    orig_view_changed = nav_class.view_changed

    def __init__(self, *args, **kwargs):
        orig_init(self, *args, **kwargs)
        install_on_navigator(self)

    def view_changed(self, cat_num, view_num):
        orig_view_changed(self, cat_num, view_num)
        expand_view_menu(self)
        schedule_settle(self)

    def add(self, title, sidebar, order):
        orig_add(self, title, sidebar, order)
        drop_redundant_tooltips(sidebar.get_top())
        selector = getattr(self, "_nt_selector", None)
        if selector is not None:
            selector.combo.hide()
            selector.rebuild()

    def load_plugins(self, dbstate, uistate):
        patch_sidebar_classes()
        orig_load(self, dbstate, uistate)
        add_keypad_accels(self)
        selector = getattr(self, "_nt_selector", None)
        if selector is not None:
            selector.restore()

    nav_class.__init__ = __init__
    nav_class.add = add
    nav_class.load_plugins = load_plugins
    nav_class.view_changed = view_changed
    setattr(nav_class, _PATCH_FLAG, True)


# -------------------------------------------------------------------------
# 3: drag-over dwell guardrail
# -------------------------------------------------------------------------
def make_dwell_handler(orig):
    """
    Wrap a sidebar's cb_switch_page_on_dnd(widget, context, x, y, time,
    page_no) so it runs only after the pointer rests on the button.
    """

    def handler(self, widget, context, xpos, ypos, time, page_no):
        delay = CONFIG.get("behavior.dwell_ms")
        if not delay or delay <= 0:
            return orig(self, widget, context, xpos, ypos, time, page_no)

        state = self.__dict__.setdefault(
            "_nt_dwell", {"widget": None, "source": 0, "hooked": set()}
        )
        if widget not in state["hooked"]:
            widget.connect("drag-leave", cb_drag_leave, state)
            widget.connect("drag-drop", cb_drag_drop)
            state["hooked"].add(widget)

        # Not a drop target: show "no drop" while over the button.
        Gdk.drag_status(context, 0, time)

        if state["widget"] is widget and state["source"]:
            return True  # timer already running for this button
        cancel_dwell(state)
        vm = getattr(self, "viewmanager", None)
        state["label"] = view_label(vm, page_no)
        LOG.debug("dwell: start on %s (%d ms)", state["label"], delay)

        def fire():
            state["source"] = 0
            state["widget"] = None
            LOG.debug("dwell: switch to %s", view_label(vm, page_no))
            switch_category(self, orig, widget, context, xpos, ypos, time, page_no)
            return False

        state["widget"] = widget
        state["source"] = GLib.timeout_add(delay, fire)
        # True makes GTK send drag-leave when the pointer moves off.
        return True

    setattr(handler, _DWELL_FLAG, True)
    return handler


def switch_category(sidebar, orig, widget, context, xpos, ypos, time, cat_num):
    """
    Core calls notebook.set_current_page(cat_num), but notebook pages are
    created on first use, so a category number is only the right page
    number by chance. Go to the category the way a click does instead.
    """
    viewmanager = getattr(sidebar, "viewmanager", None)
    views = viewmanager.get_views() if viewmanager else []
    if 0 <= cat_num < len(views):
        viewmanager.goto_page(cat_num, None)
    else:
        orig(sidebar, widget, context, xpos, ypos, time, cat_num)


def cancel_dwell(state):
    if state["source"]:
        LOG.debug("dwell: cancelled on %s", state.get("label", "?"))
        GLib.source_remove(state["source"])
    state["source"] = 0
    state["widget"] = None


def cb_drag_leave(widget, _context, _time, state):
    if state["widget"] is widget:
        cancel_dwell(state)


def cb_drag_drop(_widget, context, _x, _y, time):
    # The category buttons accept nothing; end the drop cleanly.
    Gtk.drag_finish(context, False, False, time)
    return True


def patch_sidebar_classes():
    """Wrap the drag handler of every registered sidebar that has one."""
    plugman = GuiPluginManager.get_instance()
    for pdata in plugman.get_reg_sidebars():
        try:
            module = plugman.load_plugin(pdata)
            cls = getattr(module, pdata.sidebarclass, None) if module else None
        except Exception:  # a broken sidebar addon must not stop Gramps
            LOG.warning("NavigatorTweaks: could not inspect %s", pdata.id)
            continue
        if cls is None:
            continue
        orig = getattr(cls, "cb_switch_page_on_dnd", None)
        if orig is not None and not getattr(orig, _DWELL_FLAG, False):
            cls.cb_switch_page_on_dnd = make_dwell_handler(orig)
            LOG.debug("NavigatorTweaks: dwell guard on %s", pdata.id)
        # Private click handlers, name-mangled by Python.
        for name in ("__category_clicked", "__view_clicked"):
            attr = "_%s%s" % (cls.__name__, name)
            orig = cls.__dict__.get(attr)
            if orig is not None and not getattr(orig, _CLICK_FLAG, False):
                setattr(cls, attr, make_click_guard(orig))


# -------------------------------------------------------------------------
# 9: clicks while a view is loading, and a settle check afterwards
# -------------------------------------------------------------------------
_RELIGHTING = [False]  # set while the click guard changes a button itself


def make_click_guard(orig):
    """
    A Navigator click that arrives while a view is still loading (Gramps
    handles pending clicks in the middle of a view change) is held and
    done once the view change is finished. Only the last held click is done,
    and only its button is lit while it waits.
    """

    def handler(self, button, *args):
        if _RELIGHTING[0]:
            return None  # our own set_active below, not a user click
        vm = getattr(self, "viewmanager", None)
        if vm is None or not getattr(vm, "view_changing", False):
            return orig(self, button, *args)
        LOG.debug(
            "held: click for %s while %s loads; clicks handled from: %s",
            view_label(vm, *args[:2]) if args else "?",
            loading_label(vm),
            call_chain(),
        )
        first = getattr(vm, "_nt_held_click", None) is None
        vm._nt_held_click = (self, button, args)
        # Light only the button of the newest held click, the one that will
        # be done. A click may have toggled its own button off.
        _RELIGHTING[0] = True
        try:
            for other in toggle_buttons(self.get_top()):
                if other is not button and other.get_active():
                    other.set_active(False)
            if isinstance(button, Gtk.ToggleButton):
                button.set_active(True)
        finally:
            _RELIGHTING[0] = False

        def retry():
            if vm.view_changing:
                return True  # still busy, look again shortly
            held = vm._nt_held_click
            vm._nt_held_click = None
            if held is not None:
                orig(held[0], held[1], *held[2])
            return False

        if first:
            GLib.timeout_add(50, retry)
        return None

    setattr(handler, _CLICK_FLAG, True)
    return handler


def schedule_settle(nav):
    """Run settle_check once, after the view change has fully finished."""
    if getattr(nav, "_nt_settle", 0):
        return
    nav._nt_settle = GLib.timeout_add(150, settle_check, nav)


def settle_check(nav):
    """
    After the dust settles: the view shown, the Navigator and its buttons
    must agree. If they do not, redo the view change for the view shown,
    and reset the buttons so exactly one is highlighted.
    """
    vm = nav.viewmanager
    if vm.view_changing or getattr(vm, "_nt_held_click", None):
        return True  # still busy, look again shortly
    nav._nt_settle = 0
    notebook = vm.notebook
    current = notebook.get_current_page()
    if current < 0:
        return False
    want = getattr(vm, "page_lookup", {}).get((nav.active_cat, nav.active_view))
    pages = getattr(vm, "pages", [])
    active_ok = current < len(pages) and vm.active_page is pages[current]
    if want != current or not active_ok:
        redo = getattr(nav, "_nt_redo", 0)
        if redo < 2:  # never loop: give up after two tries in a row
            nav._nt_redo = redo + 1
            LOG.debug(
                "settle: shown %s, Navigator on %s: redo for %s",
                page_label(vm, current),
                view_label(vm, nav.active_cat, nav.active_view),
                page_label(vm, current),
            )
            vm.view_changed(notebook, notebook.get_nth_page(current), current)
            return False  # the redo schedules a new check
        LOG.warning("NavigatorTweaks: view and Navigator still out of step")
    nav._nt_redo = 0

    sidebar = nav.pages.get(nav.stack.get_visible_child_name())
    if sidebar is None or nav.active_cat is None:
        return False
    lit = count_active_toggles(sidebar.get_top())
    if lit != 1:
        LOG.debug(
            "settle: %d buttons lit: reset to %s",
            lit,
            view_label(vm, nav.active_cat, nav.active_view),
        )
        sidebar.view_changed(nav.active_cat, nav.active_view)
    return False


def toggle_buttons(top):
    """Toggle buttons in a sidebar; drop-down menu buttons left out."""
    found = []
    stack = [top]
    while stack:
        widget = stack.pop()
        if isinstance(widget, Gtk.ToggleButton) and not isinstance(
            widget, Gtk.MenuButton
        ):
            found.append(widget)
        stack.extend(child_widgets(widget))
    return found


def count_active_toggles(top):
    """Number of lit toggle buttons in a sidebar."""
    return sum(1 for button in toggle_buttons(top) if button.get_active())


# -------------------------------------------------------------------------
# 7: view switch dropped while a view is still loading (Mantis 0011985)
# -------------------------------------------------------------------------
def install_page_guard(vm):
    """
    ViewManager.view_changed ignores a notebook page switch that arrives
    while it is still busy with the previous one (it pumps GTK events while
    busy, so a quick second click lands there). The notebook then shows the
    new view while the Navigator, toolbar and menus stay on the old one.
    This wrapper notices the mismatch afterwards and finishes the switch.
    """
    if getattr(vm, "_nt_page_guard", False):
        return
    notebook = vm.notebook
    orig = vm.view_changed  # bound method, as core connected it
    try:
        notebook.disconnect_by_func(orig)
    except TypeError:  # core handler not found: leave core alone
        LOG.warning("NavigatorTweaks: view switch guard not installed")
        return

    # GtkNotebook emits switch-page before it updates its current page, so
    # the check must wait until the switch is done (an idle callback).
    vm._nt_handled_page = None
    vm._nt_check = 0

    def check():
        if vm.view_changing:
            return True  # still busy, look again shortly
        vm._nt_check = 0
        current = notebook.get_current_page()
        if current >= 0 and current != vm._nt_handled_page:
            LOG.debug(
                "finishing a dropped view switch: to %s (Gramps last handled %s)",
                page_label(vm, current),
                page_label(vm, vm._nt_handled_page),
            )
            handler(notebook, notebook.get_nth_page(current), current)
        return False

    def handler(nbook, page, page_num):
        dropped = vm.view_changing  # core ignores a switch while busy
        orig(nbook, page, page_num)
        if not dropped:
            vm._nt_handled_page = page_num
        if not vm._nt_check:
            vm._nt_check = GLib.timeout_add(100, check)

    notebook.connect("switch-page", handler)
    vm._nt_page_guard = True


# -------------------------------------------------------------------------
# 10: stop loading a list view when a newer Navigator click is held
# -------------------------------------------------------------------------
class ViewLoadInterrupted(Exception):
    """Raised inside a list view load when a newer click is waiting."""


_BUILDING = []  # list views whose build_tree is running


def interrupt_wanted():
    """True while a list view loads and a newer Navigator click waits."""
    if not _BUILDING:
        return False
    vm = getattr(_BUILDING[-1].uistate, "viewmanager", None)
    return getattr(vm, "_nt_held_click", None) is not None


def interrupt_text():
    """'stopped loading X for a click on Y' for the log."""
    vm = getattr(_BUILDING[-1].uistate, "viewmanager", None) if _BUILDING else None
    held = getattr(vm, "_nt_held_click", None)
    target = view_label(vm, *held[2][:2]) if held and held[2] else "?"
    return "stopped loading %s for a click on %s" % (loading_label(vm), target)


def view_load_interrupt_check():
    """
    For other addons whose views have their own slow loading loops (for
    example Fuzzy Grouping): call this now and then while loading. It
    raises ViewLoadInterrupted when the load should stop; let it pass up.
    Found as ViewManager.view_load_interrupt_check, so nothing needs to be
    imported and the addon still works without Navigator Tweaks.
    """
    if interrupt_wanted():
        LOG.debug("interrupt: %s (addon loop)", interrupt_text())
        raise ViewLoadInterrupted()


def patch_view_interrupt():
    """
    Tree list views (People, Places and others with a tree) load their rows
    in a loop that reports progress through LongOpStatus.heartbeat, and that
    progress report also lets GTK handle clicks. When such a click is held
    by the click guard, the next heartbeat stops the load. The half-loaded
    view is left empty and marked dirty, so it loads in full the next time
    it is shown. Flat list views have no progress loop and are not stopped.
    """
    from gramps.gui.views.listview import ListView
    from gramps.gui.widgets import progressdialog

    status_class = progressdialog.LongOpStatus
    if getattr(status_class, _PATCH_FLAG, False):
        return
    orig_heartbeat = status_class.heartbeat
    orig_build = ListView.build_tree
    orig_set_active = ListView.set_active
    orig_goto_handle = ListView.goto_handle

    def heartbeat(self):
        orig_heartbeat(self)
        if interrupt_wanted():
            LOG.debug("interrupt: %s", interrupt_text())
            if self._running:
                self.end()  # hides the progress bar
            raise ViewLoadInterrupted()

    def build_tree(self, *args, **kwargs):
        title = getattr(self, "title", None) or type(self).__name__
        _BUILDING.append(self)
        start = perf_counter()
        try:
            if self.active and interrupt_wanted():
                # A newer click already waits: do not start this load.
                LOG.debug("interrupt: %s, before it began", interrupt_text())
                raise ViewLoadInterrupted()
            if self.active:
                LOG.debug("load: %s started", title)
            result = orig_build(self, *args, **kwargs)
            if self.active:
                LOG.debug("load: %s done in %.1f s", title, perf_counter() - start)
            return result
        except ViewLoadInterrupted:
            LOG.debug("load: %s stopped after %.1f s", title, perf_counter() - start)
            try:
                self.list.set_model(None)
            except Exception:
                pass
            model, self.model = self.model, None
            if model is not None:
                try:
                    model.destroy()
                except Exception:
                    pass
            self.dirty = True
            self._nt_interrupted = True
            return None
        finally:
            _BUILDING.pop()

    def set_active(self):
        try:
            return orig_set_active(self)
        except AttributeError:
            # ListView.set_active reads self.model after the load; after an
            # interrupted load there is none. Finish the rest of its work.
            if self.model is not None or not self.__dict__.pop(
                "_nt_interrupted", False
            ):
                raise
            self.uistate.viewmanager.tags.tag_enable(update_menu=False)
            return None

    def goto_handle(self, handle):
        if self.model is None:  # load was stopped: nothing to select
            return None
        return orig_goto_handle(self, handle)

    def make_bounded_pump(orig_pump):
        def _process_events(self):
            # Core runs every pending event here, and a gramplet working in
            # idle time keeps events pending for many seconds. Stop as soon
            # as a newer Navigator click is held, so the load can stop.
            if not _BUILDING:
                return orig_pump(self)
            while Gtk.events_pending():
                Gtk.main_iteration()
                if interrupt_wanted():
                    LOG.debug("pump: left the progress event loop for a held click")
                    break
            return None

        return _process_events

    for pump_class in (progressdialog.StatusProgress, progressdialog.GtkProgressDialog):
        orig_pump = pump_class.__dict__.get("_process_events")
        if orig_pump is not None:
            pump_class._process_events = make_bounded_pump(orig_pump)

    status_class.heartbeat = heartbeat
    ListView.goto_handle = goto_handle
    ListView.build_tree = build_tree
    ListView.set_active = set_active
    setattr(status_class, _PATCH_FLAG, True)


def load_on_reg(_dbstate, uistate, _plugin):
    """
    Runs at plugin registration. The ViewManager and Navigator already
    exist by then, but the sidebars and views are not loaded yet.
    """
    patch_navigator()
    patch_view_interrupt()
    vm = getattr(uistate, "viewmanager", None) if uistate else None
    if vm is not None:
        nav = getattr(vm, "navigator", None)
        if nav is not None:
            install_on_navigator(nav)
        if hasattr(vm, "notebook") and hasattr(vm, "view_changing"):
            install_page_guard(vm)
        vm.view_load_interrupt_check = view_load_interrupt_check
    return []
