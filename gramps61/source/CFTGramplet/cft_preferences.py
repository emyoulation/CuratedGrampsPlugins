"""One persistent preference set shared by all CFT Gramplet instances.

Navigation history, selected root and viewport transforms deliberately remain
with the individual controller. Gramps owns the settings file and lifecycle.
"""
from copy import deepcopy
import json
import math
import os
from weakref import WeakSet

from gramps.gen.config import config as configman
from cft_cairo_renderer import visual_options, export_options

MIN_GENERATIONS = 1
MAX_GENERATIONS = 6
DEFAULT_GENERATIONS = 2
VISUAL_SCHEMA = 3


def normalize(raw):
    """Validate loaded or newly committed settings and supply safe defaults."""
    raw = raw if isinstance(raw, dict) else {}
    try:
        generations = max(MIN_GENERATIONS, min(MAX_GENERATIONS,
                                               int(raw.get('generations', DEFAULT_GENERATIONS))))
    except (ValueError, TypeError, OverflowError):
        generations = DEFAULT_GENERATIONS
    folder = raw.get('last_export_dir', '')
    visual = raw.get('visual')
    # Migrate each reference-size change independently, once per schema.
    try:
        schema = int(raw.get('visual_schema', 1))
    except (ValueError, TypeError, OverflowError):
        schema = 1
    if schema < VISUAL_SCHEMA and isinstance(visual, dict):
        visual = visual.copy()
        if schema < 2 and 'missing_dot_factor' in visual:
            try:
                old_factor = float(visual['missing_dot_factor'])
                if math.isfinite(old_factor):
                    visual['missing_dot_factor'] = max(.5, min(4., old_factor)) / 2
            except (ValueError, TypeError, OverflowError):
                pass
        if schema < 3 and 'arrowhead_factor' in visual:
            try:
                old_factor = float(visual['arrowhead_factor'])
                if math.isfinite(old_factor):
                    # Upgrade the former default, preserving other chosen sizes.
                    # A legacy 1.0 cannot be distinguished from an explicit 1.0.
                    visual['arrowhead_factor'] = (1.0 if old_factor == 1.0 else
                                                   max(.5, min(3., old_factor)) / 1.5)
            except (ValueError, TypeError, OverflowError):
                pass
    return dict(generations=generations, visual_schema=VISUAL_SCHEMA,
                visual=visual_options(visual),
                last_export_dir=folder if isinstance(folder, str) and os.path.isdir(folder) else '',
                export_settings=export_options(raw.get('export_settings')))


class SharedPreferences:
    """Store a validated snapshot and notify live controllers on GTK's main thread."""

    KEY = 'preferences.settings'

    def __init__(self, manager):
        self.manager = manager
        self.instances = WeakSet()
        manager.register(self.KEY, '{}')
        manager.load()
        try:
            raw = json.loads(manager.get(self.KEY))
        except (ValueError, TypeError):
            raw = {}
        self.values = normalize(raw)

    def snapshot(self):
        return deepcopy(self.values)

    def subscribe(self, instance):
        self.instances.add(instance)

    def unsubscribe(self, instance):
        self.instances.discard(instance)

    def change(self, **updates):
        values = normalize({**self.values, **updates})
        if values == self.values:
            return
        self.values = values
        # Each subscriber receives its own copy, not shared mutable dictionaries.
        for instance in list(self.instances):
            instance.preferences_changed(self.snapshot())
        self.save()

    def save(self):
        self.manager.set(self.KEY, json.dumps(self.values))
        self.manager.save()


# Use Gramps' user config directory so replacing the plugin does not remove settings.
PREFERENCES = SharedPreferences(configman.register_manager('cft-gramplet', use_config_path=True))
