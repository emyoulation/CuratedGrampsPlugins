"""GTK controller for the Contextual Family Trees Gramplet.

Coordinates the Gramps selection, read-only scene construction, viewport
interaction, settings, details and export dialogs. Drawing and genealogical
computations live in separate modules.
"""
from gramps.gen.plug import Gramplet
from gramps.gen.errors import WindowActiveError
from gramps.gen.display.name import displayer as name_displayer
from datetime import date
import os
import re
import sys
from gi.repository import Gtk, GLib, Gdk
try:
    from gi.repository import Pango, PangoCairo
    _PANGO = (Pango, PangoCairo)
except (ImportError, ValueError):
    _PANGO = None
# Local plugin modules (Gramps may load the entry file outside a package).
_plugin_dir = os.path.dirname(__file__)
if _plugin_dir not in sys.path:
    sys.path.insert(0, _plugin_dir)
from cft_viewport import Viewport
from cft_preferences import PREFERENCES, MIN_GENERATIONS, MAX_GENERATIONS
from cft_preprocessing import compute, marriage_date_key
from cft_gramps_adapter import SNAPSHOTS
from cft_person_details import details, has_complete_couple
from cft_cairo_renderer import (paint, hit_person, layout_for, visual_options, DEFAULT_OPTIONS,
                                paint_legend, export_file, export_options, validate_export, ASPECT,
                                PAPER_PRESETS, SCREEN_PRESETS, DEFAULT_EXPORT, page_dimensions, max_dpi, MAX_SIDE,
                                PAPER_DOI_URL)



# Canvas interaction: independent state for each drawing area.
class ZoomControls:
    """One independent view per canvas. No effect on the exported scene."""

    def __init__(self, canvas, active=False, on_person=None, show_hints=True, on_root=None):
        self.canvas = canvas
        self.view = Viewport(aspect=ASPECT)
        self.active = active
        self.drag = None
        self.press_origin = None
        self.dragged = False
        self.hit_regions = []
        self.on_person = on_person
        self.on_root = on_root
        self._click_timer = None
        self._pending_click = None
        self._double_candidate = None
        self._double_pressed = False
        self.popover = None
        self.toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.toolbar.set_halign(Gtk.Align.END)
        self.minus = Gtk.Button(label="−")
        self.plus = Gtk.Button(label="+")
        self.percent = Gtk.Label(label="100%")
        self.percent.set_width_chars(5)
        self.fit_button = Gtk.Button(label="Fit to window")
        self.minus.set_tooltip_text("Zoom out")
        self.plus.set_tooltip_text("Zoom in")
        self.fit_button.set_tooltip_text("Show the entire CFT (100%)")
        for widget in (self.minus, self.percent, self.plus, self.fit_button):
            self.toolbar.pack_start(widget, False, False, 0)
        self.minus.connect("clicked", lambda *_: self.zoom_by(-1))
        self.plus.connect("clicked", lambda *_: self.zoom_by(1))
        self.fit_button.connect("clicked", lambda *_: self.reset())
        self.set_interaction_hints(show_hints)
        canvas.add_events(Gdk.EventMask.SCROLL_MASK | Gdk.EventMask.SMOOTH_SCROLL_MASK |
                          Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK |
                          Gdk.EventMask.POINTER_MOTION_MASK)
        canvas.connect("scroll-event", self.scroll)
        canvas.connect("button-press-event", self.press)
        canvas.connect("button-release-event", self.release)
        canvas.connect("motion-notify-event", self.motion)
        canvas.connect("grab-broken-event", self.cancel_drag)
        canvas.connect("unmap", self.cancel_interaction)
        canvas.connect("destroy", self.cancel_interaction)
        canvas.connect("size-allocate", self.resize)
        self.update_buttons()

    def set_interaction_hints(self, enabled):
        """Toggle only the canvas interaction hint, not control tooltips."""
        self.canvas.set_tooltip_text(
            "Click for details; double-click to change root; scroll to zoom; drag to pan."
            if enabled else None)
        self.canvas.set_has_tooltip(bool(enabled))

    def update_buttons(self):
        self.percent.set_text(f"{round(self.view.zoom * 100)}%")
        self.minus.set_sensitive(self.active and self.view.zoom > 1)
        self.plus.set_sensitive(self.active and self.view.zoom < self.view.MAX_ZOOM)
        self.fit_button.set_sensitive(self.active and self.view.zoom > 1)

    def redraw(self):
        self.update_buttons()
        self.canvas.queue_draw()

    def set_active(self, active):
        self.active = active
        if not active:
            self.reset()
        else:
            self.redraw()

    def reset(self):
        self.cancel_interaction()
        self.hit_regions = []
        self.view.fit()
        self.redraw()

    def resize(self, widget, allocation):
        if (allocation.width, allocation.height) != (self.view.width, self.view.height):
            self.view.resize(allocation.width, allocation.height)
            self.hit_regions = []
            self.cancel_interaction()

    def zoom_by(self, steps, x=None, y=None):
        if not self.active:
            return
        self.cancel_interaction()
        self.view.resize(self.canvas.get_allocated_width(), self.canvas.get_allocated_height())
        self.view.zoom_by(steps, x, y)
        self.redraw()

    def scroll(self, widget, event):
        if not self.active:
            return False
        if event.direction == Gdk.ScrollDirection.UP:
            steps = 1
        elif event.direction == Gdk.ScrollDirection.DOWN:
            steps = -1
        elif event.direction == Gdk.ScrollDirection.SMOOTH:
            valid, dx, dy = event.get_scroll_deltas()
            if not valid or not dy:
                return False
            steps = -dy
        else:
            return False
        self.zoom_by(steps, event.x, event.y)
        return True

    def close_popover(self):
        popover, self.popover = self.popover, None
        if popover is not None:
            popover.destroy()

    def _cancel_click(self):
        """Discard deferred details, including on scene changes and destruction."""
        if self._click_timer is not None:
            GLib.source_remove(self._click_timer)
            self._click_timer = None
        self._pending_click = None

    def _person_at(self, x, y):
        if self.active and 0 <= x < self.view.width and 0 <= y < self.view.height:
            return hit_person(self.hit_regions, *self.view.to_canvas(x, y))
        return None

    def _show_pending_click(self):
        self._click_timer = None
        pending, self._pending_click = self._pending_click, None
        if self.active and pending and self.on_person:
            self.on_person(self, *pending)
        return False

    def _defer_details(self, pid, x, y):
        self._cancel_click()
        self._pending_click = (pid, x, y)
        # GTK emits a regular press followed by a double-button press on the
        # second click. Wait the configured interval (plus a small margin).
        delay = self.canvas.get_settings().get_property('gtk-double-click-time')
        self._click_timer = GLib.timeout_add(int(delay) + 30, self._show_pending_click)

    def press(self, widget, event):
        if not self.active or event.button != 1:
            return False
        if event.type == Gdk.EventType.BUTTON_PRESS:
            self.close_popover()
            self._double_candidate = self._pending_click[0] if self._pending_click else None
            self._cancel_click()
            self._double_pressed = False
            self.drag = self.press_origin = (event.x, event.y)
            self.dragged = False
            return True
        double_type = getattr(Gdk.EventType, 'DOUBLE_BUTTON_PRESS', None)
        if double_type is None:
            double_type = Gdk.EventType._2BUTTON_PRESS
        if event.type == double_type and self.drag is not None:
            self._double_pressed = bool(self._double_candidate and
                                        self._double_candidate == self._person_at(event.x, event.y))
            return True
        return False

    def _move(self, x, y):
        if self.drag is None:
            return
        ox, oy = self.press_origin
        if not self.dragged and (x - ox) ** 2 + (y - oy) ** 2 >= 25:
            self.dragged = True
            self._double_pressed = False
            self._double_candidate = None
            self._cancel_click()
        if self.dragged:
            px, py = self.drag
            self.view.pan(x - px, y - py)
            self.drag = (x, y)
            self.canvas.queue_draw()

    def motion(self, widget, event):
        if self.drag is None:
            return False
        if not event.state & Gdk.ModifierType.BUTTON1_MASK:
            self.cancel_drag()
            return False
        self._move(event.x, event.y)
        return True

    def release(self, widget, event):
        if event.button != 1 or self.drag is None:
            return False
        self._move(event.x, event.y)
        clicked = not self.dragged
        double_pid = self._double_candidate if self._double_pressed else None
        self.cancel_drag()
        if clicked:
            pid = self._person_at(event.x, event.y)
            if pid:
                if pid == double_pid and self.on_root:
                    self.on_root(self, pid)
                elif self.on_person:
                    self._defer_details(pid, event.x, event.y)
        return True

    def cancel_drag(self, *_):
        self.drag = self.press_origin = None
        self.dragged = False
        self._double_candidate = None
        self._double_pressed = False
        return False

    def cancel_interaction(self, *_):
        self.cancel_drag()
        self._cancel_click()
        self.close_popover()
        return False

    def paint(self, cr, scene, visual):
        w = self.canvas.get_allocated_width()
        h = self.canvas.get_allocated_height()
        self.view.resize(w, h)
        cr.save()
        try:
            cr.rectangle(0, 0, w, h)
            cr.clip()
            self.view.apply(cr)
            # Cairo transforms the drawing commands, not an intermediate bitmap.
            regions = []
            self.hit_regions = []
            paint(cr, w, h, scene, _PANGO, visual, hit_regions=regions)
            self.hit_regions = regions
        finally:
            cr.restore()


# Gramps lifecycle, scene management and application dialogs.
class CFTGramplet(Gramplet):
    HEADER = "Contextual Family Trees — v0.9.0"

    MIN_GENERATIONS = MIN_GENERATIONS
    MAX_GENERATIONS = MAX_GENERATIONS

    def init(self):
        """Initialize preferences, navigation state and the GTK panel."""
        self._read_preferences(PREFERENCES.snapshot())
        self.cft_results = {}
        self._building = False
        self._disposed = False
        self._timer = None
        self._scene = None
        self._previous_view = None
        self._pending_back = None
        self._pending_record_view = None
        self._open_windows = {}  # window -> (zoom controller, Save button, status label)
        self._refresh_idle = None
        self._empty_message = "Select a person with a complete root couple."
        self.root_combo = Gtk.ComboBoxText()
        self.root_combo.connect("changed", self.root_changed)
        self.draw_button = Gtk.Button(label="Open window")
        self.draw_button.connect("clicked", self.draw_cft)
        self.draw_button.set_sensitive(False)
        self.save_button = Gtk.Button(label="Save As…")
        self.save_button.set_sensitive(False)
        self.save_button.connect("clicked", self.save_file)
        self.generation_spin = Gtk.SpinButton.new_with_range(self.MIN_GENERATIONS, self.MAX_GENERATIONS, 1)
        self.generation_spin.set_value(self.generations)
        self.generation_spin.connect("value-changed", self.generations_changed)
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        controls.pack_start(Gtk.Label(label="Ancestor generations"), False, False, 0)
        controls.pack_start(self.generation_spin, False, False, 0)
        controls.pack_start(self.draw_button, False, False, 0)
        self.back_button = Gtk.Button(label="Back")
        self.back_button.set_tooltip_text("Return to the previous CFT, including the sidebar zoom and position")
        self.back_button.set_sensitive(False)
        self.back_button.connect("clicked", self.go_back)
        controls.pack_start(self.back_button, False, False, 0)
        extra_controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        settings_button = Gtk.Button(label="Settings")
        settings_button.connect("clicked", self.show_visual_settings)
        legend_button = Gtk.Button(label="Legend")
        legend_button.connect("clicked", self.show_legend)
        extra_controls.pack_start(settings_button, True, True, 0)
        extra_controls.pack_start(legend_button, True, True, 0)
        extra_controls.pack_start(self.save_button, True, True, 0)
        help_button = Gtk.Button(label="Help")
        help_button.connect("clicked", self.show_help)
        extra_controls.pack_start(help_button, True, True, 0)
        self.preview_status = Gtk.Label(label="Select a person with a partner.")
        self.preview_status.set_no_show_all(True)
        self.preview_status.set_line_wrap(True)
        self.preview_status.set_xalign(0)
        self.preview = Gtk.DrawingArea()
        self.preview.set_size_request(120, 260)
        self.preview.set_hexpand(True)
        self.preview.set_vexpand(True)
        self.preview.connect("draw", self.paint_preview)
        self.preview_zoom = ZoomControls(self.preview, on_person=lambda zoom, pid, x, y: self.show_person(zoom, self._scene, pid, x, y),
                                         show_hints=self.visual['show_interaction_hints'],
                                         on_root=self.navigate_glyph)
        preview_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        preview_box.pack_start(self.preview_status, False, False, 0)
        preview_box.pack_start(self.preview_zoom.toolbar, False, False, 0)
        preview_box.pack_start(self.preview, True, True, 0)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        panel.pack_start(self.root_combo, False, False, 0)
        panel.pack_start(controls, False, False, 0)
        panel.pack_start(extra_controls, False, False, 0)
        container = self.gui.get_container_widget()
        container.remove(self.gui.textview)
        panel.pack_start(preview_box, True, True, 0)
        panel.pack_start(self._paper_footer(), False, False, 0)
        container.add_with_viewport(panel)
        self.gui.WIDGET = panel
        panel.connect("destroy", self._destroyed)
        panel.show_all()
        self._show_preview_status("No family tree open.")
        PREFERENCES.subscribe(self)
        self._no_database_signal = self.dbstate.connect("no-database", self._clear_snapshot)

    @staticmethod
    def _paper_footer():
        """Provide a compact, clickable citation outside the drawing area."""
        label = Gtk.Label()
        label.set_markup(
            f'<small>CFT design: <a href="{PAPER_DOI_URL}">Borges (2019)</a>'
            ' — <i>Information Visualization</i></small>'
        )
        label.set_halign(Gtk.Align.CENTER)
        label.set_xalign(0.5)
        label.set_justify(Gtk.Justification.CENTER)
        label.set_line_wrap(True)
        label.set_margin_start(8)
        label.set_margin_end(8)
        label.set_margin_bottom(6)
        label.set_tooltip_text("A contextual family tree visualization design (DOI)")
        return label

    def _show_preview_status(self, message):
        self.preview_status.set_text(message)
        self.preview_status.show()
        for _, _, status in self._open_windows.values():
            status.set_text(message)
            status.show()

    def _read_preferences(self, values):
        """Copy the shared settings without sharing mutable widget state."""
        self.generations = values['generations']
        self.visual = values['visual']
        self.last_export_dir = values['last_export_dir']
        self.export_settings = values['export_settings']

    def _sync_interaction_hints(self):
        """Apply the shared hint preference to all existing canvases."""
        enabled = self.visual['show_interaction_hints']
        self.preview_zoom.set_interaction_hints(enabled)
        for zoom, _, _ in self._open_windows.values():
            zoom.set_interaction_hints(enabled)

    def on_load(self):
        """Use the common settings, not the legacy per-view Gramps data."""
        self._read_preferences(PREFERENCES.snapshot())
        self._sync_spin()
        self._sync_interaction_hints()
        self.preview.queue_draw()

    def preferences_changed(self, values):
        """Apply a committed preference change from any CFT instance."""
        if self._disposed:
            return
        # The lifespan threshold changes the estimated dates and child glyphs,
        # not just the drawing style. Rebuild scenes rather than only repaint.
        rebuild = (self.generations != values['generations']
                   or self.visual['max_age'] != values['visual']['max_age'])
        redraw = any(value != values['visual'][key]
                     for key, value in self.visual.items() if key != 'show_interaction_hints')
        hints_changed = self.visual['show_interaction_hints'] != values['visual']['show_interaction_hints']
        self._read_preferences(values)
        self._sync_spin()
        if hints_changed:
            self._sync_interaction_hints()
        if hasattr(self, 'generation_option'):
            self.generation_option.set_value(self.generations)
        if rebuild:
            self._pending_record_view = None
            self._invalidate_preview()
            self._request_refresh()
        elif redraw:
            self.preview_zoom.hit_regions = []
            self.preview_zoom.cancel_interaction()
            self.preview.queue_draw()
            for zoom, _, _ in self._open_windows.values():
                zoom.hit_regions = []
                zoom.cancel_interaction()
                zoom.redraw()

    def _sync_spin(self):
        """Synchronize the generation control without triggering a scene rebuild."""
        previous = self._building
        self._building = True
        try:
            self.generation_spin.set_value(self.generations)
        finally:
            self._building = previous

    def generations_changed(self, widget):
        if self._building:
            return
        PREFERENCES.change(generations=widget.get_value_as_int())

    def root_changed(self, widget):
        self.draw_button.set_sensitive(bool(widget.get_active_id()))
        if not self._building:
            self._pending_record_view = None
            self.schedule_preview()

    def _destroyed(self, *_):
        self._disposed = True
        PREFERENCES.unsubscribe(self)
        self.dbstate.disconnect(self._no_database_signal)
        if not PREFERENCES.instances:
            SNAPSHOTS.clear()
        self._cancel_refresh_idle()
        self.preview_zoom.cancel_interaction()
        for window in list(self._open_windows):
            window.destroy()
        self._invalidate_preview()

    def _invalidate_preview(self):
        """Cancel pending drawing work and invalidate stale click targets."""
        if self._timer is not None:
            GLib.source_remove(self._timer)
            self._timer = None
        self._scene = None
        if not self._disposed:
            self.save_button.set_sensitive(False)
            self.preview_zoom.set_active(False)
            self.preview.queue_draw()
            self._sync_open_windows()

    def paint_preview(self, widget, cr):
        if self._scene is not None:
            try:
                self.preview_zoom.paint(cr, self._scene, self.visual)
            except Exception as exc:
                self._show_preview_status(f"CFT drawing failed: {type(exc).__name__}: {exc}")
                self.save_button.set_sensitive(False)
        return False

    def _paint_scene(self, widget, cr, scene, options=None):
        paint(cr, widget.get_allocated_width(), widget.get_allocated_height(),
              scene, _PANGO, self.visual if options is None else options)
        return False

    def schedule_preview(self):
        """Schedule a fresh scene preview after selection changes settle."""
        if self._disposed:
            return
        self._invalidate_preview()
        fid = self.root_combo.get_active_id()
        if not self.cft_results.get(fid):
            self._pending_record_view = None
            self._show_preview_status(self._empty_message)
            return
        self._show_preview_status(f"Preparing {fid}…")
        self._timer = GLib.timeout_add(120, self._start_preview)

    def _start_preview(self):
        """Activate the selected scene and restore a pending navigation or record view."""
        self._timer = None
        if self._disposed:
            return False
        fid = self.root_combo.get_active_id()
        scene = self.cft_results.get(fid)
        if scene is None:
            return False
        try:
            layout_for(scene['couples'], scene['visible_generations'], self.visual)
        except Exception as exc:
            self._show_preview_status(f"CFT drawing failed: {exc}")
            return False
        self._scene = scene
        self.preview_status.hide()
        self.save_button.set_sensitive(True)
        self.preview_zoom.set_active(True)
        pending = self._pending_back or self._pending_record_view
        self._pending_back = self._pending_record_view = None
        if pending is not None:
            if (pending['db'] is self.dbstate.db and pending['handle'] == self.get_active("Person")
                    and pending['fid'] == fid):
                self.preview_zoom.view.resize(self.preview.get_allocated_width(), self.preview.get_allocated_height())
                self.preview_zoom.view.restore(pending['view'])
                self.preview_zoom.redraw()
        self.preview.queue_draw()
        self._sync_open_windows()
        return False

    def _sync_open_windows(self):
        """Refresh detached views from the current scene; never keep old hit targets."""
        fid = self.root_combo.get_active_id() if self._scene is not None else None
        for window, (zoom, save, status) in list(self._open_windows.items()):
            zoom.cancel_interaction()
            zoom.hit_regions = []
            # Unlike the sidebar, preserve each detached viewport's own zoom/pan.
            zoom.active = self._scene is not None
            save.set_sensitive(zoom.active)
            window.set_title(f"Contextual Family Tree — {fid}" if fid else "Contextual Family Tree")
            if zoom.active:
                status.hide()
            else:
                status.set_text(self.preview_status.get_text())
                status.show()
            zoom.redraw()

    def draw_cft(self, *_):
        """Open a live view of this instance, with independent zoom and pan."""
        if self._scene is None:
            return
        window = Gtk.Window(title="Contextual Family Tree")
        window.set_default_size(1100, 720)
        canvas = Gtk.DrawingArea()
        zoom = ZoomControls(canvas, on_person=lambda controller, pid, x, y:
                            self.show_person(controller, self._scene, pid, x, y),
                            show_hints=self.visual['show_interaction_hints'],
                            on_root=self.navigate_glyph)
        def draw(widget, cr):
            if self._scene is not None:
                try:
                    zoom.paint(cr, self._scene, self.visual)
                except Exception as exc:
                    cr.set_source_rgb(.2, .2, .2)
                    cr.move_to(12, 24)
                    cr.show_text(str(exc)[:160])
            return False
        canvas.connect("draw", draw)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        save = Gtk.Button(label="Save As…")
        def save_current(*_):
            if self._scene is not None:
                self._save_scene_file(self._scene, self.visual.copy(),
                                      self.root_combo.get_active_id(), window)
        save.connect("clicked", save_current)
        status = Gtk.Label()
        status.set_no_show_all(True)
        status.set_line_wrap(True)
        panel.pack_start(save, False, False, 0)
        panel.pack_start(status, False, False, 0)
        panel.pack_start(zoom.toolbar, False, False, 0)
        panel.pack_start(canvas, True, True, 0)
        panel.pack_start(self._paper_footer(), False, False, 0)
        window.add(panel)
        self._open_windows[window] = (zoom, save, status)
        window.connect("destroy", lambda win: self._open_windows.pop(win, None))
        window.show_all()
        self._sync_open_windows()

    # Contextual detail and one-step navigation.
    def show_person(self, zoom, scene, pid, x, y):
        """Inspect a glyph without changing the active person or the viewport."""
        if not scene or scene.get('database') is not self.dbstate.db:
            return
        db = self.dbstate.db
        handle = scene.get('person_handles', {}).get(pid)
        if not handle or not db.is_open():
            return
        try:
            info = details(db, handle)
        except Exception as exc:
            self._export_message(zoom.canvas.get_toplevel(), f"Unable to read person details: {exc}", Gtk.MessageType.ERROR)
            return
        if info is None:
            return
        zoom.close_popover()
        popover = Gtk.Popover.new(zoom.canvas)
        zoom.popover = popover
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        popover.set_pointing_to(rect)
        popover.set_position(Gtk.PositionType.RIGHT)
        popover.set_modal(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7, margin=12)
        def label(text, bold=False):
            widget = Gtk.Label()
            if bold:
                widget.set_markup('<b>' + GLib.markup_escape_text(text) + '</b>')
            else:
                widget.set_text(text)
            widget.set_xalign(0)
            widget.set_line_wrap(True)
            widget.set_max_width_chars(75)
            widget.set_selectable(False)
            box.pack_start(widget, False, False, 0)
        def event_section(title, values):
            known = [v for v in values if v]
            if known:
                label(title, True)
                label('\n'.join(known))
            return bool(known)
        label(info['name'], True)
        label(info['id'])
        birth_shown = event_section('Birth', info['birth'])
        if info['marriages']:
            label('Marriage', True)
            for partner, event_date, place in info['marriages']:
                label('\n'.join(v for v in (partner, event_date, place) if v))
        death_shown = event_section('Death', info['death'])
        if not (birth_shown or death_shown or info['marriages']):
            label('No life events recorded.')
        # Give names and places room; long histories remain scrollable.
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_width(540)
        scroll.set_max_content_height(460)
        scroll.set_size_request(540, -1)
        scroll.set_propagate_natural_height(True)
        scroll.add_with_viewport(box)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=8)
        outer.pack_start(scroll, True, True, 0)
        edit = Gtk.Button(label="Edit person")
        edit.set_tooltip_text("Open the Gramps person editor without changing the CFT root")
        edit.set_sensitive(not getattr(db, 'readonly', False))
        def edit_selected(*_):
            parent = zoom.canvas.get_toplevel()
            zoom.close_popover()
            self.edit_person(db, handle, parent)
        edit.connect('clicked', edit_selected)
        outer.pack_start(edit, False, False, 0)
        if has_complete_couple(db, handle) and handle != self.get_active("Person"):
            button = Gtk.Button(label="Set as CFT root")
            button.set_tooltip_text("Show the CFT for this person and select them in Gramps")
            def activate(*_):
                zoom.close_popover()
                self.navigate_person(db, handle)
            button.connect('clicked', activate)
            outer.pack_start(button, False, False, 0)
        popover.add(outer)
        def closed(widget):
            if zoom.popover is widget:
                zoom.popover = None
                widget.destroy()
        popover.connect('closed', closed)
        popover.show_all()
        popover.popup()

    def edit_person(self, db, handle, parent):
        """Delegate editing to Gramps; do not change the active person or Back."""
        if (self._disposed or db is not self.dbstate.db or not db.is_open()
                or getattr(db, 'readonly', False) or not db.has_person_handle(handle)):
            return
        try:
            from gramps.gui.editors import EditPerson
            EditPerson(self.dbstate, self.uistate, [], db.get_person_from_handle(handle))
        except WindowActiveError:
            # Gramps already manages an open editor for this record.
            pass
        except Exception as exc:
            self._export_message(parent if isinstance(parent, Gtk.Window) else None,
                                 f"Unable to edit person: {exc}", Gtk.MessageType.ERROR)

    def navigate_glyph(self, zoom, pid):
        """Double-click navigation uses the same eligibility and Back as the button."""
        scene = self._scene
        db = self.dbstate.db
        if self._disposed or not scene or scene.get('database') is not db or not db.is_open():
            return
        handle = scene.get('person_handles', {}).get(pid)
        if handle and db.has_person_handle(handle):
            self.navigate_person(db, handle)

    def navigate_person(self, db, handle):
        """One-step history, only for navigation initiated from a CFT glyph."""
        if (db is not self.dbstate.db or not db.is_open()
                or handle == self.get_active("Person") or not has_complete_couple(db, handle)):
            return
        origin = self.get_active("Person")
        fid = self.root_combo.get_active_id()
        if origin and fid and self.cft_results.get(fid):
            self._previous_view = dict(db=db, handle=origin, fid=fid,
                view=self.preview_zoom.view.capture())
        else:
            self._previous_view = None
        self._pending_back = self._pending_record_view = None
        self.back_button.set_sensitive(self._previous_view is not None)
        self.set_active("Person", handle)

    def go_back(self, *_):
        """Restore the one saved CFT navigation state, if it is still valid."""
        previous = self._previous_view
        self._previous_view = None
        self.back_button.set_sensitive(False)
        if previous is None:
            return
        db = self.dbstate.db
        if previous['db'] is not db or not db.is_open() or not db.has_person_handle(previous['handle']):
            return
        self._pending_record_view = None
        self._pending_back = previous
        # Navigation history must not roll back the shared preferences.
        # The normal active-person callback rebuilds the CFT. Explicitly update
        # as well for the case where Gramps already has this person selected.
        if self.get_active("Person") == previous['handle']:
            self._request_refresh()
        else:
            self.set_active("Person", previous['handle'])

    # File export, independent of the active viewport.
    def save_file(self, *_):
        if self._scene is None:
            return
        parent = self.preview.get_toplevel()
        self._save_scene_file(self._scene, self.visual.copy(),
                             self.root_combo.get_active_id(), parent)

    def _save_scene_file(self, scene, visual, fid, parent):
        """Save the selected scene, including its current visual settings."""
        if not isinstance(parent, Gtk.Window):
            parent = None
        row = scene['couples'][0]
        def safe(value):
            value = re.sub(r'[^\w-]+', '_', str(value or ''), flags=re.UNICODE).strip('_')
            return value[:55] or 'unknown'
        # G counts visible generations (root included), matching standalone CFT.
        stem = f"{safe(fid)}_{safe(row.get('nome_h'))}_{safe(row.get('nome_m'))}_G{scene['visible_generations']}"
        choice = self._choose_export_settings(parent, stem)
        if choice is None:
            return
        settings, filename = choice
        kind = settings['file_type']
        dlg = Gtk.FileChooserDialog(title=f"Save CFT as {kind.upper()}", transient_for=parent,
                                    action=Gtk.FileChooserAction.SAVE)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button("Save", Gtk.ResponseType.ACCEPT)
        dlg.set_default_response(Gtk.ResponseType.ACCEPT)
        dlg.set_do_overwrite_confirmation(True)
        dlg.set_local_only(True)
        suffixes = ('.jpg', '.jpeg') if kind == 'jpg' else('.' + kind,)
        file_filter = Gtk.FileFilter()
        file_filter.set_name(f"{kind.upper()} files ({', '.join('*'+ext for ext in suffixes)})")
        for ext in suffixes:
            file_filter.add_pattern('*' + ext)
            file_filter.add_pattern('*' + ext.upper())
        dlg.add_filter(file_filter)
        if self.last_export_dir and os.path.isdir(self.last_export_dir):
            dlg.set_current_folder(self.last_export_dir)
        dlg.set_current_name(filename)
        try:
            while dlg.run() == Gtk.ResponseType.ACCEPT:
                path = dlg.get_filename()
                if not path:
                    continue
                # Require the suffix so Gtk's overwrite confirmation applies
                # to the exact destination rather than an auto-appended name.
                if not path.lower().endswith(suffixes):
                    self._export_message(dlg, f"Use a filename ending in {' or '.join(suffixes)}", Gtk.MessageType.WARNING)
                    continue
                try:
                    export_file(path, scene, _PANGO, visual, settings)
                except Exception as exc:
                    self._export_message(dlg, f"{kind.upper()} export failed: {type(exc).__name__}: {exc}", Gtk.MessageType.ERROR)
                    continue
                PREFERENCES.change(last_export_dir=os.path.dirname(path), export_settings=settings)
                break
        finally:
            dlg.destroy()

    @ staticmethod
    def _export_filename(name, kind):
        """Keep the chosen base name and synchronize the file extension."""
        name = name.strip()
        stem = re.sub(r'\.(png|pdf|jpe?g)$', '', name, flags=re.IGNORECASE)
        return stem + '.' + kind if stem else ''

    def _choose_export_settings(self, parent, stem):
        """Independent paper, screen and custom export profiles."""
        dlg = Gtk.Dialog(title="CFT — Export options", transient_for=parent, modal=True)
        dlg.add_button("Restore defaults", 1)
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dlg.add_button("Continue", Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=16, row_spacing=8, margin=16)
        dlg.get_content_area().pack_start(grid, True, True, 0)
        filename = Gtk.Entry()
        filename.set_hexpand(True)
        filename.set_width_chars(44)
        filename.set_text(self._export_filename(stem, self.export_settings['file_type']))
        def combo(items):
            widget = Gtk.ComboBoxText()
            for key, label in items:
                widget.append(key, label)
            return widget
        def spin(lo, hi, step, digits=0):
            widget = Gtk.SpinButton.new_with_range(lo, hi, step)
            widget.set_numeric(True)
            widget.set_digits(digits)
            return widget
        file_type = combo([('png', 'PNG image'), ('pdf', 'PDF (vector)'), ('jpg', 'JPEG image')])
        mode = combo([('paper', 'Paper (print)'), ('screen', 'Screen (16:9)'), ('custom', 'Custom')])
        paper = combo([(key, key) for key in PAPER_PRESETS])
        orientation = combo([('landscape', 'Landscape'), ('portrait', 'Portrait')])
        screen = combo([(key, key) for key in SCREEN_PRESETS] + [('custom', 'Custom')])
        screen_width = spin(178, MAX_SIDE, 1)
        screen_height = Gtk.Label()
        screen_height.set_xalign(0)
        unit = combo([('mm', 'Millimetres (mm)'), ('px', 'Pixels (px)')])
        width = spin(1, MAX_SIDE, 1, 1)
        height = spin(1, MAX_SIDE, 1, 1)
        dpi = spin(72, 1200, 1)
        dpi.set_increments(1, 25)
        quality = spin(1, 100, 1)
        font = spin(.5, 2., .1, 1)
        rows = {}
        for i, (key, label, widget) in enumerate([
            ('name', 'File name', filename), ('type', 'File format', file_type),
            ('mode', 'Export for', mode), ('paper', 'Paper size', paper),
            ('orientation', 'Orientation', orientation), ('screen', 'Image resolution', screen),
            ('screen_width', 'Width (px)', screen_width), ('screen_height', 'Height (px)', screen_height),
            ('unit', 'Units', unit), ('width', 'Width', width), ('height', 'Height', height),
            ('dpi', 'Resolution (DPI)', dpi), ('quality', 'JPEG quality', quality),
            ('font', 'Export font size factor', font)]):
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            grid.attach(text, 0, i, 1, 1)
            grid.attach(widget, 1, i, 1, 1)
            rows[key] = (text, widget)
        preview = Gtk.Label()
        preview.set_xalign(0)
        preview.set_line_wrap(True)
        preview.set_max_width_chars(58)
        grid.attach(preview, 0, len(rows), 2, 1)
        note = Gtk.Label(label='Export settings do not change the Gramplet preview. Colours are shared with Settings.')
        note.set_xalign(0)
        note.set_line_wrap(True)
        note.set_max_width_chars(58)
        grid.attach(note, 0, len(rows) + 1, 2, 1)
        busy = [False]
        previous_unit = [None]
        previous_type = [None]
        def parsed(widget, integer=False):
            # Read pending edits, including before focus changes. Gtk uses locale-aware numbers.
            import locale
            value = locale.atof(widget.get_text().strip())
            if integer:
                if not value.is_integer():
                    raise ValueError('Enter whole numbers for pixels, DPI and JPEG quality.')
                return int(value)
            return value
        def values():
            is_custom = mode.get_active_id() == 'custom'
            pixels = unit.get_active_id() == 'px'
            physical = mode.get_active_id() == 'paper' or (is_custom and not pixels)
            raster = file_type.get_active_id() != 'pdf'
            return {'mode': mode.get_active_id(), 'paper': paper.get_active_id(),
                    'orientation': orientation.get_active_id(), 'screen': screen.get_active_id(),
                    'screen_width': (parsed(screen_width, True) if mode.get_active_id() == 'screen' and screen.get_active_id() == 'custom' else SCREEN_PRESETS.get(screen.get_active_id(), (screen_width.get_value_as_int(), 0))[0]),
                    'unit': unit.get_active_id(),
                    'width': parsed(width, pixels) if is_custom else width.get_value(),
                    'height': parsed(height, pixels) if is_custom else height.get_value(),
                    'dpi': parsed(dpi, True) if physical and raster else dpi.get_value_as_int(),
                    'file_type': file_type.get_active_id(),
                    'jpeg_quality': parsed(quality, True) if file_type.get_active_id() == 'jpg' else quality.get_value_as_int(),
                    'font_factor': parsed(font)}
        def refresh(*_):
            if busy[0]:
                return
            try:
                data = values()
                w, h, u = page_dimensions(data)
                dims = validate_export(data)
                if data['mode'] == 'screen':
                    screen_height.set_text(f'{h:,} (16:9)')
                if data['file_type'] == 'pdf':
                    message = f'Vector PDF | {dims[0]*25.4/72:.1f} × {dims[1]*25.4/72:.1f} mm'
                    if u == 'px':
                        message += '\nPage size uses 96 px/in; vector output has no fixed resolution.'
                    else:
                        message += '\nVector output has no fixed resolution.'
                else:
                    x, y, d = dims
                    message = f'Output: {x:,} × {y:,} px ({x*y/1e6:.1f} MP)'
                    if u == 'mm':
                        message += f' | {d} DPI\nPrint: {w:g} × {h:g} mm | Max. DPI: {max_dpi(w,h)}'
                    else:
                        message += '\nExact pixel dimensions; DPI does not affect the image.'
                preview.set_text(message)
                dlg.set_response_sensitive(Gtk.ResponseType.OK, True)
            except (ValueError, TypeError, OverflowError, KeyError) as exc:
                preview.set_text(str(exc))
                dlg.set_response_sensitive(Gtk.ResponseType.OK, False)
        def show_row(key, visible):
            for widget in rows[key]:
                widget.set_visible(visible)
        def sync(*_):
            if busy[0]:
                return
            busy[0] = True
            try:
                selected = mode.get_active_id()
                units = unit.get_active_id()
                kind = file_type.get_active_id()
                if kind != previous_type[0]:
                    filename.set_text(self._export_filename(filename.get_text(), kind))
                    previous_type[0] = kind
                if units != previous_unit[0]:
                    old = previous_unit[0]
                    w, h = width.get_value(), height.get_value()
                    if old is not None:
                        scale = dpi.get_value() / 25.4
                        w, h = (w * scale, h * scale) if units == 'px' else(w / scale, h / scale)
                    for widget, value in ((width, w), (height, h)):
                        widget.set_digits(0 if units == 'px' else 1)
                        widget.set_value(round(value) if units == 'px' else value)
                    previous_unit[0] = units
                for key in ('paper', 'orientation'):
                    show_row(key, selected == 'paper')
                show_row('screen', selected == 'screen')
                for key in ('screen_width', 'screen_height'):
                    show_row(key, selected == 'screen' and screen.get_active_id() == 'custom')
                for key in ('unit', 'width', 'height'):
                    show_row(key, selected == 'custom')
                physical = selected == 'paper' or (selected == 'custom' and units == 'mm')
                show_row('dpi', physical and kind != 'pdf')
                show_row('quality', kind == 'jpg')
                rows['width'][0].set_text(f'Width ({units})')
                rows['height'][0].set_text(f'Height ({units})')
            finally:
                busy[0] = False
            refresh()
        def load(data):
            busy[0] = True
            try:
                for key, widget in [('file_type', file_type), ('mode', mode), ('paper', paper), ('orientation', orientation), ('screen', screen), ('unit', unit)]:
                    widget.set_active_id(data[key])
                previous_unit[0] = data['unit']
                for widget in (width, height):
                    widget.set_digits(0 if data['unit'] == 'px' else 1)
                for key, widget in [('width', width), ('height', height), ('dpi', dpi), ('jpeg_quality', quality), ('font_factor', font), ('screen_width', screen_width)]:
                    widget.set_value(data[key])
            finally:
                busy[0] = False
            sync()
        def screen_preset_changed(*_):
            if busy[0]:
                return
            busy[0] = True
            try:
                key = screen.get_active_id()
                if key in SCREEN_PRESETS:
                    screen_width.set_value(SCREEN_PRESETS[key][0])
            finally:
                busy[0] = False
            sync()
        def screen_width_changed(*_):
            # Custom remains selected even when the entered width matches a preset.
            if not busy[0]:
                refresh()
        screen.connect('changed', screen_preset_changed)
        screen_width.connect('changed', screen_width_changed)
        screen_width.connect('value-changed', screen_width_changed)
        for widget in (mode, paper, orientation, unit, file_type):
            widget.connect('changed', sync)
        for widget in (width, height, dpi, quality, font):
            widget.connect('value-changed', refresh)
            widget.connect('changed', refresh)
        dlg.show_all()
        load(self.export_settings)
        filename.grab_focus()
        filename.select_region(0, len(filename.get_text().rsplit('.', 1)[0]))
        try:
            while True:
                response = dlg.run()
                if response == 1:
                    load(DEFAULT_EXPORT)
                    continue
                if response != Gtk.ResponseType.OK:
                    return None
                try:
                    candidate = values()
                    validate_export(candidate)
                except (ValueError, TypeError, OverflowError, KeyError) as exc:
                    self._export_message(dlg, str(exc), Gtk.MessageType.WARNING)
                    continue
                name = self._export_filename(filename.get_text(), candidate['file_type'])
                base = name.rsplit('.', 1)[0] if name else ''
                if (not base.strip(' .') or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
                        or re.fullmatch(r'(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])', base.split('.')[0])):
                    self._export_message(dlg, 'Enter a valid file name, without a folder path.', Gtk.MessageType.WARNING)
                    continue
                return candidate, name
        finally:
            dlg.destroy()

    @ staticmethod
    def _export_message(parent, message, kind):
        dialog = Gtk.MessageDialog(transient_for=parent, modal=True,
                                   message_type=kind, buttons=Gtk.ButtonsType.OK,
                                   text=message)
        try:
            dialog.run()
        finally:
            dialog.destroy()

    def _dialog(self, title):
        parent = self.preview.get_toplevel()
        if not isinstance(parent, Gtk.Window):
            parent = None
        return Gtk.Dialog(title=title, transient_for=parent, modal=True)

    # Shared visual preferences, legend and help.
    def show_visual_settings(self, *_):
        """Edit shared visual preferences without modifying genealogy records."""
        dlg = self._dialog("CFT — Visual settings")
        dlg.add_button("Restore defaults", 1).set_tooltip_text(
            'Reset all visual settings to their reference values. Select OK to apply.')
        dlg.add_button("Cancel", Gtk.ResponseType.CANCEL).set_tooltip_text('Close without applying changes.')
        dlg.add_button("OK", Gtk.ResponseType.OK).set_tooltip_text('Apply and save these settings for all CFT views.')
        dlg.set_default_response(Gtk.ResponseType.OK)
        # Inset only the Settings action buttons, not the other dialogs.
        actions = dlg.get_action_area()
        actions.set_margin_bottom(8)
        actions.set_margin_end(8)
        notebook = Gtk.Notebook()
        notebook.set_margin_start(10)
        notebook.set_margin_end(10)
        notebook.set_margin_top(8)
        notebook.set_margin_bottom(8)
        dlg.get_content_area().pack_start(notebook, True, True, 0)

        def page(label):
            grid = Gtk.Grid(column_spacing=18, row_spacing=8, margin=14)
            notebook.append_page(grid, Gtk.Label(label=label))
            return grid

        display_grid = page('Display')
        geometry_grid = page('Geometry & dates')
        colour_grid = page('Colours')
        annotation_grid = page('Annotation')
        annotation_label = Gtk.Label(label='Plot annotation (optional)')
        annotation_label.set_xalign(0)
        annotation_grid.attach(annotation_label, 0, 0, 2, 1)
        annotation = Gtk.TextView()
        annotation.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        annotation.get_buffer().set_text(self.visual['annotation'])
        annotation.set_tooltip_text('Optional text displayed at the selected anchor point. Use Enter to add a line; long lines wrap automatically. Leave empty to hide.')
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(220)
        scroll.set_min_content_width(420)
        scroll.set_hexpand(True)
        scroll.set_vexpand(True)
        scroll.add(annotation)
        annotation_grid.attach(scroll, 0, 1, 2, 1)
        anchor_controls = {}
        for row, (key, label, tip) in enumerate((
                ('annotation_anchor_x', 'Anchor X (% from left)',
                 'Preferred horizontal position of the top-left corner; adjusted if needed to fit the plot.'),
                ('annotation_anchor_y', 'Anchor Y (% from top)',
                 'Preferred vertical position of the top-left corner. Text moves up if needed to fit.')),
                start=2):
            anchor_label = Gtk.Label(label=label)
            anchor_label.set_xalign(0)
            spin = Gtk.SpinButton.new_with_range(0., 100., .5)
            spin.set_digits(1)
            spin.set_numeric(True)
            spin.set_value(self.visual[key])
            anchor_label.set_tooltip_text(tip)
            spin.set_tooltip_text(tip)
            annotation_grid.attach(anchor_label, 0, row, 1, 1)
            annotation_grid.attach(spin, 1, row, 1, 1)
            anchor_controls[key] = spin
        size_label = Gtk.Label(label='Annotation font size factor')
        size_label.set_xalign(0)
        annotation_size = Gtk.SpinButton.new_with_range(.5, 2., .1)
        annotation_size.set_digits(1)
        annotation_size.set_numeric(True)
        annotation_size.set_value(self.visual['annotation_font_factor'])
        size_tip = ('Adjust the annotation font size in the preview and exports. '
                    '1.0 is the reference size. Text wraps without automatic font reduction.')
        size_label.set_tooltip_text(size_tip)
        annotation_size.set_tooltip_text(size_tip)
        annotation_grid.attach(size_label, 0, 4, 1, 1)
        annotation_grid.attach(annotation_size, 1, 4, 1, 1)
        width_label = Gtk.Label(label='Annotation width (% of plot)')
        width_label.set_xalign(0)
        annotation_width = Gtk.SpinButton.new_with_range(10, 50, 1)
        annotation_width.set_digits(0)
        annotation_width.set_numeric(True)
        annotation_width.set_value(self.visual['annotation_width'])
        width_tip = ('Set the width of the left-aligned text block as a percentage of the plot. '
                     'Text wraps at the selected width or the available space, without changing its font size.')
        width_label.set_tooltip_text(width_tip)
        annotation_width.set_tooltip_text(width_tip)
        annotation_grid.attach(width_label, 0, 5, 1, 1)
        annotation_grid.attach(annotation_width, 1, 5, 1, 1)
        controls = {**anchor_controls, 'annotation_font_factor': annotation_size, 'annotation_width': annotation_width}
        tips = {
            'font_factor': 'Adjust the size of individual names, dates and ages in the on-screen tree. The title and export labels have separate size settings.',
            'title_font_factor': 'Adjust the automatic CFT title size in the preview and exports, independently of individual labels.',
            'name_length': ('Longer words are abbreviated to four characters followed by a dot. '
                            'In generations 0 and 1, full words may be retained when space permits.'),
            'line_factor': 'Adjust the thickness of box outlines, date lines and arrow shafts. 1.0 is the default; known date lines retain a minimum visible thickness.',
            'arrow_curvature': 'Adjust the curvature of short connecting arrows. 1.0 is the new reference curvature (equivalent to the former 1.4). Larger values generally produce more curved connectors.',
            'long_arrow_curvature': 'Adjust the curvature of long connecting arrows (horizontal span at least 18% of the normalized tree width), including many pedigree-collapse links. 1.0 is the new reference curvature (equivalent to the former 1.4).',
            'arrow_return_clearance': ('Controls the lateral clearance of arrows that curve back to reach the target box. '
                                       'Increase to give the return curve more room. Normal arrows are unchanged.'),
            'arrowhead_factor': 'Adjust the size of arrowheads independently of the arrow shafts. 1.0 is the reference size; smaller values reduce it and larger values increase it.',
            'ring_alpha': 'Adjust the opacity of the filled marriage and divorce rings. 0 is transparent and 1 is opaque; outlines remain visible.',
            'missing_dot_factor': 'Adjust the size of dots marking missing or estimated dates. 1.0 is the reference size.',
            'max_age': ('Without a recorded death event, ages above this threshold are represented as deceased with an estimated, dotted endpoint. '
                        'Children without a recorded death are presumed alive up to this age; beyond it, use the last dated evidence of life.'),
            'couple_time_span': ('Controls the vertical time scale of the representation. Auto determines the scale from the data. '
                                 'Increasing the number of years reduces the height of individual boxes and helps prevent overlaps between generations.'),
            'show_title': 'Show the automatic title naming the root couple in the preview and exports. Hide it to give the tree more vertical space.',
            'show_footer': 'Show the source family tree name and the date the visualization was generated.',
            'show_dates': 'Show the birth and death years inside the individual boxes when available.',
            'show_ages': 'Show individual ages when the available dates permit their calculation.',
            'multiple_marriages': 'Show one tick on the outer edge of the individual box for each previous or subsequent marriage.',
            'show_interaction_hints': 'Show the click, zoom and pan hint when hovering over a CFT canvas.',
            'male_color': 'Choose the fill colour for male individuals and their child symbols.',
            'female_color': 'Choose the fill colour for female individuals and their child symbols.',
            'unknown_color': 'Choose the fill colour for individuals and children whose sex is unknown.',
            'background_color': 'Choose the background colour of the tree and legend, including exports.',
        }
        for index, (key, label, low, high, step, digits) in enumerate((
            ('font_factor', 'Individual labels font size factor', .5, 2., .1, 1),
            ('title_font_factor', 'Title font size factor', .5, 2., .1, 1),
            ('name_length', 'Abbreviate words longer than (characters)', 4, 30, 1, 0),
            ('line_factor', 'Line width factor', .5, 3., .1, 1),
            ('arrow_curvature', 'Short arrow curvature', 0., 2.5, .1, 1),
            ('long_arrow_curvature', 'Long arrow curvature', 0., 2.5, .1, 1),
            ('arrow_return_clearance', 'Arrow return clearance factor', .5, 2.5, .1, 1),
            ('arrowhead_factor', 'Arrowhead size factor', .3, 2., .1, 2),
            ('ring_alpha', 'Ring opacity', 0., 1., .05, 2),
            ('missing_dot_factor', 'Missing value dot size factor', .25, 2., .05, 2),
            ('max_age', 'Maximum assumed lifespan (years)', 65, 130, 1, 0),
        )):
            grid, row = (display_grid, index) if index < 3 else (geometry_grid, index - 3)
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            spin = Gtk.SpinButton.new_with_range(low, high, step)
            spin.set_digits(digits)
            spin.set_value(self.visual[key])
            spin.set_numeric(True)
            text.set_tooltip_text(tips[key])
            spin.set_tooltip_text(tips[key])
            grid.attach(text, 0, row, 1, 1)
            grid.attach(spin, 1, row, 1, 1)
            controls[key] = spin
        # One selector for the time scale; keep the existing persisted keys
        # so previously saved manual values and automatic mode remain valid.
        span_label = Gtk.Label(label='Years per generation box')
        span_label.set_xalign(0)
        span = Gtk.ComboBoxText()
        span.append('auto', 'Auto')
        # Include a previously saved off-step integer, if any.
        years = sorted(set(range(100, 251, 5)) | {self.visual['couple_time_span']})
        for value in years:
            span.append(str(value), str(value))
        span.set_active_id('auto' if self.visual['auto_couple_span']
                           else str(self.visual['couple_time_span']))
        for widget in (span_label, span):
            widget.set_tooltip_text(tips['couple_time_span'])
        geometry_grid.attach(span_label, 0, 8, 1, 1)
        geometry_grid.attach(span, 1, 8, 1, 1)

        grid = display_grid
        for row, (key, label) in enumerate((('show_title', 'Show title'), ('show_footer', 'Show tree name and generation date'),
            ('show_dates', 'Show birth and death dates'), ('show_ages', 'Show ages'),
            ('multiple_marriages', 'Show previous and subsequent marriages'),
            ('show_interaction_hints', 'Show interaction hints')), 3):
            check = Gtk.CheckButton(label=label)
            check.set_active(self.visual[key])
            check.set_tooltip_text(tips[key])
            grid.attach(check, 0, row, 2, 1)
            controls[key] = check
        grid = colour_grid
        colour_row = -1
        def set_colour(widget, value):
            rgba = Gdk.RGBA()
            rgba.parse(value)
            widget.set_rgba(rgba)
        def get_colour(widget):
            rgba = widget.get_rgba()
            return '#%02x%02x%02x' % tuple(round(v * 255) for v in (rgba.red, rgba.green, rgba.blue))
        colour_keys = ('male_color', 'female_color', 'unknown_color', 'background_color')
        for row, (key, label) in enumerate(zip(colour_keys, ('Male colour', 'Female colour', 'Unknown sex colour', 'Background colour')), colour_row + 1):
            text = Gtk.Label(label=label)
            text.set_xalign(0)
            button = Gtk.ColorButton()
            button.set_use_alpha(False)
            set_colour(button, self.visual[key])
            text.set_tooltip_text(tips[key])
            button.set_tooltip_text(tips[key])
            grid.attach(text, 0, row, 1, 1)
            grid.attach(button, 1, row, 1, 1)
            controls[key] = button
        restore_colours = Gtk.Button(label='Restore default colours')
        restore_colours.set_tooltip_text('Reset only the four colours. Select OK to apply.')
        restore_colours.connect('clicked', lambda *_: [set_colour(controls[key], DEFAULT_OPTIONS[key]) for key in colour_keys])
        grid.attach(restore_colours, 0, colour_row + 5, 2, 1)
        colour_note = Gtk.Label(label='Choose light colours for contrast with dark labels and lines.')
        colour_note.set_xalign(0)
        colour_note.set_line_wrap(True)
        grid.attach(colour_note, 0, colour_row + 6, 2, 1)
        dlg.show_all()
        try:
            while True:
                response = dlg.run()
                if response == 1:
                    for key, widget in controls.items():
                        if isinstance(widget, Gtk.CheckButton):
                            widget.set_active(DEFAULT_OPTIONS[key])
                        elif key in colour_keys:
                            set_colour(widget, DEFAULT_OPTIONS[key])
                        else:
                            widget.set_value(DEFAULT_OPTIONS[key])
                    span.set_active_id('auto')
                    annotation.get_buffer().set_text(DEFAULT_OPTIONS['annotation'])
                    continue
                if response == Gtk.ResponseType.OK:
                    for widget in controls.values():
                        if isinstance(widget, Gtk.SpinButton):
                            widget.update()
                    chosen_span = span.get_active_id()
                    values = {**self.visual, **{key: widget.get_active() if isinstance(widget, Gtk.CheckButton)
                        else get_colour(widget) if key in colour_keys else widget.get_value() for key, widget in controls.items()}}
                    values['auto_couple_span'] = chosen_span == 'auto'
                    values['couple_time_span'] = (DEFAULT_OPTIONS['couple_time_span'] if chosen_span == 'auto'
                                                  else int(chosen_span))
                    buffer = annotation.get_buffer()
                    values['annotation'] = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
                    PREFERENCES.change(visual=visual_options(values))
                break
        finally:
            dlg.destroy()

    def show_legend(self, *_):
        """Open the standalone legend with the current colour preferences."""
        dlg = self._dialog("CFT — Legend")
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        dlg.set_default_size(660, 760)
        canvas = Gtk.DrawingArea()
        canvas.set_size_request(360, 415)
        canvas.set_hexpand(True)
        canvas.set_vexpand(True)
        def draw(widget, cr):
            paint_legend(cr, widget.get_allocated_width(), widget.get_allocated_height(), _PANGO, self.visual)
            return False
        canvas.connect("draw", draw)
        dlg.get_content_area().pack_start(canvas, True, True, 0)
        dlg.show_all()
        try:
            dlg.run()
        finally:
            dlg.destroy()

    def show_help(self, *_):
        """Display usage guidance and links to the published CFT resources."""
        dlg = self._dialog("CFT — Help")
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        dlg.set_default_size(680, 580)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=16)
        def paragraph(markup):
            label = Gtk.Label()
            label.set_markup(markup)
            label.set_xalign(0)
            label.set_line_wrap(True)
            label.set_selectable(True)
            label.set_max_width_chars(75)
            panel.pack_start(label, False, False, 0)
        def link(title, url):
            button = Gtk.LinkButton.new_with_label(url, title)
            button.set_halign(Gtk.Align.START)
            panel.pack_start(button, False, False, 0)
        paragraph('<span size="large" weight="bold">Contextual Family Tree (CFT)</span>')
        paragraph('<b>About the visualization</b>')
        paragraph('The Contextual Family Tree (CFT) is a family tree visualization design introduced in a research paper published in the journal <i>Information Visualization</i> (Borges, 2019), which provides enhanced information about the family context of each ancestor.')
        paragraph('Unlike conventional ancestor charts, the CFT supports the visual analysis of:\n'
                  '• Individual longevity and lifespan comparison between spouses\n'
                  '• Family size and birth order\n'
                  '• Infant and childhood mortality\n'
                  '• Marriage, divorce and multiple marriages\n'
                  '• Individuals appearing more than once in the family tree (pedigree collapse)\n'
                  '• Missing genealogical information')
        paragraph('The visualization can also assist genealogists in identifying potential inconsistencies in their data.')
        paragraph('<b>Getting started</b>\n'
                  '• In People, Relationships or Charts, select a person in Gramps and choose a complete root couple from the drop-down list. Couples and marriage details are ordered by recorded marriage date; undated entries appear last, in Gramps record order.\n'
                  '• Set Ancestor generations using the number control: generation 0 is the root couple, and 2 ancestor generations are shown by default (3 levels including the root). Up to 6 ancestor generations are available; up to 4 (5 including the root) are recommended for legibility. Lines become thinner at greater depths.\n'
                  '• Open window opens a larger, live view of the same CFT. It follows the selected root, generation count and visual settings of the owning Gramplet. Each canvas has its own zoom and pan. Closing the window does not change the sidebar.')
        paragraph('<b>Exploring the tree</b>\n'
                  '• Scroll over the tree to zoom around the pointer, or use +/− to zoom. Drag with the left mouse button to pan when zoomed in. Fit to window restores the full view (100%). The canvas hover hint can be disabled using Show interaction hints in Settings.\n'
                  '• Single-click an individual or a child symbol to see their details (after the double-click interval). Double-click to navigate directly to their CFT if a complete root couple exists. If not, the root stays unchanged. This works in both the sidebar and the independent window.\n'
                  '• Edit person opens the native Gramps editor for the selected person without changing the CFT root. Saving refreshes the CFT, including any open detached view. If the root remains available, the sidebar zoom and pan are retained.\n'
                  '• Set as CFT root selects the corresponding person and displays their CFT if they have a complete root couple. Back returns to the previous CFT (one step), restoring the sidebar zoom and position without undoing shared settings. The navigation history is independent in each Gramplet instance.')
        paragraph('<b>Settings and legend</b>\n'
                  '• Settings is organized into Display, Geometry &amp; dates, Colours, and Annotation tabs. It controls individual label size (independently of the title), name abbreviation, line width, separate short and long arrow curvature, return clearance and arrowhead size (reference factor 1.0), ring opacity, missing value dot size (reference factor 1.0), colours, title, dates, ages and previous and subsequent marriage marks. Annotation accepts optional multiline text, including exports, with an independent font size factor (1.0 by default). Anchor X and Y locate the top-left of the text block as percentages from the left and top of the plot (defaults 1.5% and 75%). The left-aligned block grows downwards, with a configurable width (10–50% of plot width, 30% by default). Long lines wrap automatically without reducing the chosen font size. The block is fitted to the plot boundaries and above the footer without changing its font size. If the note is too long to fit, an ellipsis marks omitted text. Choose the position and text length to avoid overlap with the tree. Leave it empty to hide it. Hover over any setting for an explanation. Long arrows span at least 18% of the normalized tree width horizontally, independently of zoom. Return clearance changes only reverse-side arrow arrivals. Restore defaults resets the visual settings; Restore default colours resets only the colours.\n'
                  '• Years per generation box: Auto by default (at least 100 years). Select a numerical value to set a manual scale. Increasing the time span reduces lifespan box heights proportionally across the entire CFT, which can help prevent overlap in unusual couples. This does not change the assumed lifespan, estimated dates or children’s status symbols.\n'
                  '• Maximum assumed lifespan (years): 95 by default. When no death event is recorded and the known or estimated age exceeds this threshold, the person is drawn as deceased with an estimated, dotted lifespan endpoint. It never changes genealogical records.\n'
                  '• Children without a recorded death, partner or descendants are presumed alive up to the maximum assumed lifespan. Beyond that age, or if death is recorded without a date, the latest dated personal life event (e.g. confirmation, residence or occupation) determines the minimum known age. Without birth year or sufficient evidence, the missing-news triangle is used. A full bar represents a child presumed alive, last known alive or deceased in adulthood, regardless of age when last known alive. Reduced bars are reserved for recorded deaths in infancy (under 5 years) or as a minor (5–17 years). Partner, descendant and direct-ancestor symbols retain their priority. Posthumous events are excluded.\n'
                  '• The generation count, visual settings and export preferences are shared across People, Relationships and Charts and saved between sessions. Root selection, Back history and zoom/pan are not shared between these views.\n'
                  '• Use Legend to understand the graphical elements. Rings indicate a recorded marriage; crossed rings indicate a recorded divorce. A solid horizontal line indicates a known marriage date; a dashed horizontal line indicates a known divorce date. A tick on the outer edge of a person box above the wedding level indicates a previous marriage; a tick below indicates a subsequent marriage. Each tick represents one additional marriage. The same date ordering is used for these marks; for undated marriages, relative placement is a convention, not proof of chronology.')
        paragraph('<b>Exporting the visualization</b>\n'
                  '• Save As exports the complete current CFT, regardless of zoom and pan, as PNG, vector PDF or JPG. It is also available in the independent window.\n'
                  '• Choose Paper for printing (physical dimensions and DPI), Screen for 16:9 presets or custom pixel dimensions, or Custom. Export font size is independent of the on-screen preview; title size and colours are shared with Settings. The title is the same automatic title as in the preview; use Show title in Settings to include or hide it; hiding the title gives the tree more vertical space. Show tree name and generation date independently includes a lower-right footer with the source family tree and the date the figure is generated (YYYY-MM-DD). The export uses the actual export date. The article citation is centred below the preview only and is not included in exported figures.')
        paragraph('<b>Further reading and examples</b>')
        paragraph('<b>Contextual Family Tree Visualization Design</b>\nA description of the visualization design and examples based on real and hypothetical genealogical data.')
        link('University of Porto – CFT website', 'https://pages.up.pt/~up211706/cft/contextual-family-tree.html')
        paragraph('<b>Charles II of Spain – Case Study</b>\nA practical example illustrating how a Contextual Family Tree can be used to explore and interpret complex family relationships.')
        link('Revealing Information – Blog post', 'https://revealinginformation.blogspot.com/2023/11/charles-ii-of-spain-analysis-of-his.html')
        paragraph('<b>Scientific reference</b>\nBorges, J. (2019). A contextual family tree visualization design. <i>Information Visualization</i>, 18(4), 439–454.')
        link('Read the scientific paper (DOI)', PAPER_DOI_URL)
        scroll.add_with_viewport(panel)
        dlg.get_content_area().pack_start(scroll, True, True, 0)
        dlg.show_all()
        try:
            dlg.run()
        finally:
            dlg.destroy()

    # Gramps preferences and database lifecycle.
    def build_options(self):
        from gramps.gen.plug.menu import NumberOption
        self.generation_option = NumberOption(
            "Ancestor generations", self.generations,
            self.MIN_GENERATIONS, self.MAX_GENERATIONS,
        )
        self.add_option(self.generation_option)

    def save_options(self):
        PREFERENCES.change(generations=self.generation_option.get_value())

    def on_save(self):
        """Persist the common preferences; no instance can overwrite them with stale data."""
        PREFERENCES.save()

    def db_changed(self):
        """Reset database-scoped navigation and listen for relevant record changes."""
        db = self.dbstate.db
        SNAPSHOTS.select(db)
        self._previous_view = self._pending_back = self._pending_record_view = None
        self._cancel_refresh_idle()
        self.back_button.set_sensitive(False)
        for window in list(self._open_windows):
            window.destroy()
        for entity in ("person", "family", "event", "place"):
            for action in ("add", "update", "delete", "rebuild"):
                self.connect(db, f"{entity}-{action}", self._records_changed)

    def _clear_snapshot(self, *_):
        """Release shared data when Gramps closes the database."""
        SNAPSHOTS.clear()

    def active_changed(self, handle):
        pending = self._pending_record_view
        if pending is not None and pending['handle'] != handle:
            self._pending_record_view = None
        self._request_refresh()

    def _records_changed(self, *_):
        """Preserve the sidebar viewport on record changes to the same root.

        Several signals can follow a single commit. Keep the first capture
        until the refreshed scene is activated; detached views retain their
        own transforms through the existing synchronization mechanism.
        """
        if self._disposed:
            return
        SNAPSHOTS.invalidate(self.dbstate.db)
        if self._scene is not None and self._pending_back is None and self._pending_record_view is None:
            fid = self.root_combo.get_active_id()
            handle = self.get_active("Person")
            if fid and handle and self._scene is self.cft_results.get(fid):
                self._pending_record_view = dict(db=self.dbstate.db, handle=handle,
                    fid=fid, view=self.preview_zoom.view.capture())
        self._request_refresh(defer=True)

    def _cancel_refresh_idle(self):
        if self._refresh_idle is not None:
            GLib.source_remove(self._refresh_idle)
            self._refresh_idle = None

    def _request_refresh(self, *_, defer=False):
        """Request updates, coalescing record signals before reading the database."""
        if self._disposed:
            return
        if self._open_windows:
            self._invalidate_preview()
        if self._open_windows or defer:
            if self._refresh_idle is None:
                self._refresh_idle = GLib.idle_add(self._refresh_queued)
        else:
            self.update()

    def _refresh_queued(self):
        self._refresh_idle = None
        if not self._disposed:
            if self._open_windows:
                self.main()
            else:
                self.update()
        return False

    @ staticmethod
    def person_label(person):
        return f"{name_displayer.display(person)} [{person.get_gramps_id()}]"

    def _build_scenes(self, db, person):
        """Build one CFT scene per complete root couple of the active person."""
        people, families, _warnings = SNAPSHOTS.get(db)
        tree_name = db.get_dbname() or ''
        roots = [families[fh] for fh in person.get_family_handle_list() if fh in families]
        for f in sorted(roots, key=lambda item: marriage_date_key(item['date'])):
            h, m = f['father'], f['mother']
            if h not in people or m not in people:
                continue
            couples, others = compute(people, h, m, self.generations + 2,
                                      max_age=self.visual['max_age'])
            # UI counts ancestors from zero; internal rows count the root as one.
            visible = self.generations + 1
            # Store only the identifiers needed by this scene. Handles are
            # database-scoped and remain stable when Gramps IDs are edited.
            ids = {pid for row in couples[:2 ** visible - 1]
                   for pid in (row.get('id_h'), row.get('id_m'), *row.get('child_ids', [])) if pid}
            self.cft_results[f['id']] = {'couples': couples, 'other_marriages': others,
                'visible_generations': visible, 'reference_year': date.today().year,
                'database': db, 'tree_name': tree_name, 'person_handles': {pid: people[pid]['handle'] for pid in ids if pid in people}}
            self.root_combo.append(f['id'], f"{f['id']} | {people[h]['name']} / {people[m]['name']}")

    def main(self):
        """Rebuild the root choices and schedule the selected preview."""
        if self._disposed:
            return
        self._cancel_refresh_idle()
        self._building = True
        try:
            self._refresh_data()
        finally:
            self._building = False
            self.draw_button.set_sensitive(bool(self.root_combo.get_active_id()))
            self.schedule_preview()

    def _refresh_data(self):
        """Resolve the current Gramps selection into available CFT scenes."""
        selected = self.root_combo.get_active_id()
        self.cft_results = {}
        self.root_combo.remove_all()
        self._empty_message = "Select a person with a complete root couple."
        db = self.dbstate.db
        if not db.is_open():
            self._empty_message = "No family tree open."
            return
        handle = self.get_active("Person")
        if self._pending_back is not None:
            pending = self._pending_back
            if pending['db'] is db and pending['handle'] == handle:
                selected = pending['fid']
            else:
                self._pending_back = None
        if not handle or not db.has_person_handle(handle):
            self._empty_message = "No active person. Select a person in Gramps."
            return
        try:
            self._build_scenes(db, db.get_person_from_handle(handle))
        except Exception as exc:
            self._empty_message = f"CFT preprocessing error: {type(exc).__name__}: {exc}"
        if self.cft_results:
            if not selected or not self.root_combo.set_active_id(selected):
                self._pending_back = None
                self.root_combo.set_active(0)
        else:
            self._pending_back = None
