# Changelog: Plugin Manager plus
## 2.1.12 - 2026-12-30
### Added
- When help opens in the PDF of the addons manual, the Help line in the Details pane names the manual and the page. The web address is on the line below it, and opens the browser.
- **The reports, tools and gramplets of Gramps itself also open in the PDF manual**, each at its own section, when the Offline Help addon (0.0.2 or later) is installed and its offline Help is on. The Help column shows the PDF icon for them, and the Details pane names the manual and the page. Before, only addons did.
- An addon whose help link goes elsewhere opens its chapter in the PDF of the addons manual, if there is one with its name.

### Changed
- A click on the heading of the Help column sorts plugins with help in the PDF first, then those with help on a web page, then those without help.

## 2.1.11 - 2026-12-28
### Added
- When the Offline Help addon is installed and has a page for a plugin, the help link of that plugin opens in the PDF of the addons manual. A PDF icon and a tooltip in the Help column show this. Without the Offline Help addon, help opens as before.

### Changed
- The "Directory Path" line in the Details pane is now named "Location".

## 2.1.10 - 2026-12-26
### Added
- A help link, which opens the addon folder on GitHub.

## 2.1.9 - 2026-12-09
### Fixed
- Opening **Help → Plugin Manager** while Plugin Manager plus is already open now brings the open window to the front. Before, the "window is already active" signal was treated as a failure: an error went to the terminal and Gramps' own Plugin Manager opened as a second window.
- The hidden, unused window that a second opening created is now removed.

## 2.1.8 - 2026-12-08
### Added
- Bundled the Gramps wiki's `Template:Addons6.0` table and its 103 addon images (in `media/wiki_cache`), so Preview thumbnails show without network access. The wiki now refuses script downloads, so the on-demand image fetch was failing.

### Fixed
- The 103 addon images now ship in the released addon. The MarkdownBased MANIFEST listed only `PluginMgrPlus/media/*`, which does not include files in the `wiki_cache` subfolder, so the 6.0 table was released without its images.

### Changed
- Gramps 6.0 and later read `Template_Addons6.0.txt`; Gramps 5.2 still reads `Template_Addons5.2.txt`. Each table has its own parsed catalog, `addons_wiki_catalog<series>.json`.

## 2.1.3 - 2026-10-08
### Changed
- The plugin list view is detached while its rows are filled, so it does not redraw for each of several hundred rows.
- On open, the selected row is centered directly. The old workaround (sort by Name descending, then ascending) can be restored by setting `_CENTER_ON_OPEN_VIA_SORT_TOGGLE = True` near the top of `PluginManagerPlus.py`.
- The modules `difflib`, `urllib.request`, `urllib.parse` and `http.client` are imported only inside the functions that use them.
- Button icons use the same icon resolver as every other icon in the dialog (MarkdownUtils when it is installed).
- Two helpers now build the list columns: `_add_text_column` (Status, Name, Description) and `_add_indicator_column` (README and help). Column order, widths, saved widths and the live text wrapping of Description are unchanged.

### Fixed
- Without MarkdownUtils, moving the mouse over the information pane raised a `NameError` on every movement.

### Removed
- A second import of `gi` and `Gio` inside `_launch_uri`.

## 2.1.2 - 2026-10-08
### Added
- When a plugin registers its own icon (`stock_icon` for a View, otherwise the first entry of `icons`), the Preview pane shows that icon at 128 px on the same line as the thumbnail. The thumbnail is narrowed so both fit. When there is no thumbnail, the icon is shown beside the placeholder icon.

### Changed
- The placeholder icon in the Preview pane is centered, the same as thumbnails, so the pane does not jump left and right while scrolling.
- When MarkdownUtils is installed, it is the only code that resolves icons, in every pane. This needs the MarkdownUtils fix from 2026-10-08.
- The registration file uses a temporary `help_url` that points to the plugin folder on GitHub, for systems without MarkdownUtils.

### Fixed
- Wiki thumbnails with spaces in the file name (for example, "SQLite Export addon 51.png") failed with a traceback in the console. File names are now URL-encoded, with spaces as underscores, and HTTP errors are caught.
- While scrolling, the same wiki image could be downloaded again and again. An image that is downloading, or that failed in this Gramps session, is not requested again.

### Removed
- The **Category:** line in the Details pane. The **Interface:** line shows the same submenu or view category under exactly the same conditions.

## 2.1.1 - 2026-10-08
### Changed
- Icons and composite icon strips in the list are loaded once per Gramps session and then reused.
- The wiki catalog match for each plugin is computed once and reused for later selections.
- The search text for each row is built once and reused until the list is filled again.
- Built-in plugins are detected with `PLUGINS_DIR` from Gramps (a path prefix test on real paths) instead of a search for the text "gramps/plugins".
- Four small helpers replace repeated code: `_is_builtin_path`, `_readme_path`, `_status_text` and `_view_category_label`.

### Removed
- Unused code: `UPDATE_RES`, `IGNORE_RES`, `static.panel`, five unused attributes of `PluginStatus`, `_MdInfoPane._tags`, and `restart_needed` (it was set but never read).

## 2.1.0 - 2026-10-08
### Changed
- `PluginManagerPlusLoad.py` no longer imports the dialog when Gramps starts. The module, MarkdownUtils and the settings file are loaded the first time **Help → Plugin Manager** is opened.

### Fixed
- **Update** downloaded the listing of every enabled repository once for each enabled repository, and wrote every entry that many times to `new_addons.txt`. Each repository is now downloaded once, with `get_addons()` from Gramps. The list no longer applies the Gramps update-type and "previously seen" filters, and this dialog no longer sets the date of the last update check.
- Opening the dialog could stall until some unrelated event arrived (for example, a mouse movement), while the dialog waited for its final window size.
- When `media/Template_Addons5.2.txt` was missing and the computer was offline, every open could freeze for up to 10 seconds. The table is now downloaded in the background, at most once per Gramps session.

## 2.0.4 - 2026-10-08
### Added
- The Preview pane uses `screenshots/1.png` (or `screenshots/1.webp`) in the plugin folder, in preference to `media/screenshot.png` and `media/screenshot.webp`.
- An image larger than 5 MB is not loaded in the Preview pane. A warning with the file size is shown instead.
- An **Interface:** line under **Type:** in the Details pane shows where the plugin appears in Gramps. Examples: "Tools ▶ Isotammi tools ▼ SuperTool...", "Reports ▶ Text Reports ▼ Double Cousins...", "Charts ▶ Quilt Chart", or the list of views for a Gramplet.

### Fixed
- The search box did not search all registration fields. It now also matches status (for example, EXPERIMENTAL), version, target Gramps version, audience, type, category, file name, folder and help link.
- Search fields are kept separate, so a search with several words cannot match across the boundary of two fields.
- A plugin with no folder was searched for a screenshot relative to the current working folder.

## To do
- Thumbnails for the built-in (core) Gramplets, Tools and Reports. They are not in the wiki's addon table, so the Preview pane shows only a placeholder icon for them. Possible source: the screenshots in the PDF of the Gramps 6.0 user manual. Do this together with the next item, since both need the same cross-reference from plugin to manual section.
- Re-map `help_url` targets on gramps-project.org wiki pages to the matching sections of the user manual PDF.
