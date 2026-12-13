# Virtual Keyboard ChangeLog
[ReadMe.md](README.md) ● [Change Log](ChangeLog.md) ● [Adding a custom Virtual Keyboard layout](CustomLayouts.md) ● [hacking](Hacking.md) 

A simple clipboarding gramplet for avoiding those hard-to-remember dead key combinations.
Available for docking in all views except: Relationships, Charts, and Geography

<img width="1100" height="404" alt="image" src="https://github.com/user-attachments/assets/d0d7bcee-8e60-45e0-b558-2d5f37af2442" />

<img width="754" height="404" alt="image" src="https://github.com/user-attachments/assets/659e9300-7c58-4e69-926d-122a1f4a66c8" />

1.0.0
- Virtual on-screen keyboard Gramplet for Gramps
- Standard QWERTY keyboard layout
- Basic editing controls (Backspace, Tab, Space, Newline, Clear)
- OS Clipboard copy support
- Dockable Gramplet with floating window support
- Compatible Categories: Dashboard and all except: Charts and Geography

1.1.0
- Add multi-language keyboard sets (FR, DE added to GB) 
- flag-based layout sets switching as "radio buttons"
- add Tab character key
- Introduce AltGr and Shift-AltGr layouts for supported layouts
- Improve layout switching UI using toggle buttons
- Expand Special character coverage for international text entry
- Internal reorganization of keyboard layout definitions
- GUI marked for Weblate Translation

1.1.2
- Suppress unintended Gramps tooltips over virtual keyboard controls
- Refactor keyboard layout definitions in preparation for external layout files
- Add Composed / Dead Keys layout for diacritics and extended characters
- Improve internal validation and error handling for layout definitions

1.2.0
- external CSV for addon Keyboard mapping and layout sets definitions
- Load addon keyboard layout definitions from external CSV files in a layouts/ directory​
- Allow CSV-defined layouts to supersede or extend built-in layout sets per language​
- Support referencing built-in row definitions from CSV via symbolic layout ids​
- Add configuration schema metadata and persistence for selected layout set and options​
- Auto-select default layout set from Gramps UI language, with English fallback​

1.3.0
- Right-click any flag button to view to switch language choosing buttons.
- CSV Layout Support: Automatically discovers and loads custom keyboard layouts from CSV files 
- Double-Click Symbol Insertion: Double-click any flag button to insert its symbol (flag emoji or text) 
- Settable Insert point, in addition to original appending
- add Polish and Dvorak sample CSVs

1.4.0
- Registers for Gramps 5.2 through 6.2 only; audience Everyone, status Beta
- Undockable Virtual Keyboard window that types straight into a chosen Gramps text field (needs the companion core helper `textinsertion.py`; without it, only this feature is turned off)
- Keyboard panel rebuilt as a reusable widget, shared by the gramplet and the undocked window
- Stricter checks on layout CSV files. Each problem is logged, and a summary appears in the Gramps status bar
- A layout file that fails to load shows in the language selector with a warning icon and its file name, instead of a blank button
- `Gtk3patches/` folder with the optional "Insert Symbols" core patch files and `Hacking.md` install guide (manual, and undone by Gramps updates)
- French sample layouts `fr.c2sv` and `fr(rev).cs2v` renamed so they no longer load by default
- New illustrated guides: `CustomLayouts.md`, `README.html`, `media/` screenshots

1.4.1
- Opening the undocked Virtual Keyboard from a second text field, while it is already open, now brings the open window to the front and types into the new field. Before, an error went to the terminal and the window kept typing into the first field.

1.4.2
- Fixed the gramplet loading empty in a language it has no translation for, such as French. Gramps raises an error when an addon has no translation for the session language; the 1.4.0 rewrite dropped the guard that falls back to Gramps' own translation, so the addon did not load at all. The guard is back, also in the `Gtk3patches/virtualkeyboard.py` copy.

Not Yet Implemented
- Mixed input : hardware Keyboard and virtual keyboard
- Toggle (using Shift/CapsLock) between Upper and Lower keymaps 


