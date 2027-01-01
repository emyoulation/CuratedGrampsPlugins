# Addon Marketplace changelog
<!-- edit=False status=True browse=False undocked=True -->
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

All notable changes to the Addon Marketplace addon are listed here, newest first. Changes are compared with the Addon Manager of Gramps.

## 0.1.12 - 2027-01-01
Recommended Addons shows what is missing, and no longer asks before it installs the PDF library.

### Changed
- **No more question before the PDF library is installed.** It is only 4 MB. Recommended Addons shows it as **Missing**, with the same warning sign as in the updates window of Addon Marketplace. What is installed has the green check mark. The tooltip tells where it comes from and which folder it goes in.
- **Clearer wording in Recommended Addons.** When the manual is there and only the Python module is missing, the title is now **Install the library for the PDF viewer**, and not Install the PDF reader. That sounded like a separate PDF program, but it is a library for the viewer inside Gramps. The line with what the button installs says PDF library too.
- The manual of the addons no longer has a line with what the button installs when it is installed already.

## 0.1.11 - 2026-12-31
### Changed
- **Recommended Addons asks before it installs a Python module.** The offline manuals need the PDF reader `pypdfium2`. When it is not there yet, a window names it, its source and its folder, and asks for permission. This needs Offline Help 0.0.4.
- **Recommended Addons lists what each Install button installs**, with the size of each part. When only the PDF reader is missing, it says that, and not what the manual is good for.

## 0.1.10 - 2026-12-30
### Changed
- The text after an installation in Recommended Addons names the item of the Help menu by its new label, **Restore Wiki Help**. Offline Help 0.0.3 has the new labels.

## 0.1.9 - 2026-12-30
Has a new tab, Recommended Addons, and offers nine more addon projects in the Add projects dialog.

### Added
- **A new tab, Recommended Addons.** It has a button that gets the offline PDF manuals, so the Help buttons can open them inside Gramps. It shows the size of the download. Nothing is downloaded until you press the button.
- For addon developers: `show_optional_extras(dbstate, uistate)` in `gramps.gui.plug._windows` opens the window at that tab. The Offline Help addon uses it.
- **Nine more projects in the list of known addon collections:** Contextual Family Trees, CustomDetails and CustomGOVImport, Descendants Timeline, Expanded Ancestor Tree, FamilySearch Sync, GeneHelp, Import DNA Segments, PDF Thumbnailer, and Woodys Toolbox.
- Two samples at the end of that list, **Network Folder project** and **Local Addon Repo**, show how the address of a folder is written. After you add one, edit it to use the address of your own folder.

### Changed
- **The Wiki button of an addon opens its chapter in the PDF of the addons manual**, when the Offline Help addon (0.0.2 or later) is installed and its offline Help is on. An addon without a chapter still opens its web page in the browser. Without Offline Help, nothing changes.
- The list of known addon collections starts with the projects that offer the most addons. Before, it was mostly alphabetical. Projects by the same developer are together. ChatWithTree is listed with the one-addon projects, because the rest of its catalog repeats addons of the Gramps project.

### Fixed
- The link in the Add projects dialog opens the first post of the forum topic, which has the list of collections. Before, it opened a later post.

## 0.1.8 - 2026-12-28
Offers a failed update again, and has clearer tooltips.

### Fixed
- **An update that fails in the startup update window is offered again.** Before, every checked addon was recorded as installed before its download started, so an update that failed, or that was skipped with Cancel, might not be offered again until its next version. Now an addon is recorded only after its download succeeds.

### Changed
- The puzzle piece button on the toolbar now has the tooltip "Open Addon Marketplace". Before, it still said "Open Addon Manager", although it opened the Addon Marketplace.
- The tooltip of the index card button on the Projects tab is now "Add an existing addon catalog", with the number that are not in your list yet, in the style of the other Gramps buttons with that icon. Before, it named the file that the list comes from.
- The README links to the [beta testing thread](https://gramps.discourse.group/t/beta-testing-addon-marketplace-addon-manager-plus/10194) for reporting problems and ideas.
- The README tells how to remove an addon. Before, it said to use the Addon Manager, which cannot remove addons.

## 0.1.7 - 2026-12-26
Says clearly when the problem is the internet connection, instead of sending you to the project addresses.

### Fixed
- **Without an internet connection, the window now says so.** When no project on the web can be reached, the Addons tab shows "No internet connection" (or "Cannot connect to the addon projects" when the computer has a network) with what to do and a **Refresh** button. Before, it said "No addon catalogs could be loaded" and advised checking the project addresses. That advice now shows only when at least one project on the web answers, which proves that the connection works.
- **The light bulb of the warning bar opens the Gramps Warnings dialog again.** Before, a click on it gave an error ("'NoneType' object has no attribute 'hide'").
- **Check for updated addons now** says when there is no connection. Before, it said "There are no available addons of this type", although nothing was checked. A check without a connection also no longer counts as done, so the scheduled check at startup is not put off.

### Added
- On the **Projects tab**, a red name marks each project that could not be read, and the tooltip gives the reason. Without an internet connection, every Web URL project is marked.
- **Refresh** also checks the folder of every local or network project, whether the project is on or off, and marks it the same way. The tooltip says what is wrong: the folder is not found, does not answer, may not be read, or has no `listings` folder or catalog file, or the address names a server (`file://server/...`) instead of a connected folder. The check runs in the background, so a network folder that is gone does not stop the window.
- A failed **Test Location** in the project dialog, such as "No listings found", marks the project with a red name too. When a new test passes, the mark goes away and a project that is turned on is read again.
- The icon of each project shows where it is: a manila folder with a download arrow for a Web URL, a green folder on a network cable for a folder on another computer, or the plain folder for a folder on this computer. The "Add projects" dialog has the same icons.
- **Refresh** answers on the Settings and Projects tabs too. The addon count shows "Loading..." during the download, and without a connection a warning bar above the bottom buttons gives the message, with the time of the check.
- When the catalogs of all enabled projects were read but are empty, the message is "The enabled projects list no addons."

### Changed
- `AddonMarketplace.ini` now starts with its plugin ID and settings version as comment lines, instead of a `[meta]` section. A file in the older form is still read, keeps its settings, and is rewritten in the new form at the first start. A file that is not compatible is copied to `AddonMarketplace.ini.bak` before the default settings are used; before, it was overwritten.
- The README shows the window and the project dialog without an internet connection.

## 0.1.6 - 2026-12-10
### Fixed
- **No more "Not responding" during a slow Install or Update.** The addon is downloaded and unpacked in the background, and while its code loads (some addons install Python modules with pip at that moment, which can take a minute), the window keeps answering. When a step takes more than a moment, a busy bar at the bottom of the window, in place of the addon count, names the step: "Downloading …" or "Loading …". The window is disabled, and cannot be closed, until the install ends. On Windows, the loading step still runs as before.
- **Install and Update failures now say why.** The error dialog shows the address tried and the reason: for example, that the project lists the addon but its file is not on the server (HTTP 404), that the connection failed, or Gramps' own report (such as an addon made for another Gramps version). Before, Install only said that it failed.

## 0.1.5 - 2026-12-09
### Fixed
- Opening **Help → Addon Manager** while the Addon Marketplace is already open now brings the open window to the front. Before, the "window is already active" signal was treated as a failure: an error went to the terminal and Gramps' own Addon Manager opened as a second window.

## 0.1.2 - 2026-11-06
Shows what is missing in the list of new and updated addons, copes with changes in the catalogs of projects, and stops update offers that came back at every start of Gramps.

### Fixed
- A catalog with changes the Addon Marketplace does not expect no longer breaks it. Each addon in a catalog is checked when the catalog loads: missing values get defaults, values of the wrong kind are corrected, new keys are kept, and an addon of a type, audience or status that this Gramps does not know (for example from a newer Gramps) shows as "Unknown". Only an entry without an addon ID or download file is skipped, and the terminal says how many. Before, one unusable entry lost every addon of that project, and one unknown type stopped the Addons tab with an error.
- The same new and updated addons are no longer offered at every start of Gramps, even after you install them. Gramps offered again, as "New", every installed addon that it cannot use because a module or program it requires is missing, and offered again every addon whose download contains another version than its catalog says, or that is installed twice in two folders. The check at startup now skips these offers until the project publishes a new version, and writes the reason to the log at info level.
- Gramps no longer stops responding while the Install button installs the Python modules an addon requires. A small window shows which module is being installed, and its **Cancel** button stops the installation. Large modules, such as the `litellm` module of the Chat With Tree addons, can take several minutes. On Gramps 6.1 without pip, the installation cannot be stopped, so Cancel is dimmed.
- An addon that was installed once before, and that Gramps could not use then (for example because a module it requires was missing), now works at once when you install it again after its requirements are installed. Before, Gramps did not look at its folder again until it was restarted.
- When Gramps cannot use a downloaded addon because something it requires is missing, the message names what is missing, instead of saying that the addon was probably made for another Gramps version.
- The Help button now comes from MarkdownUtils, which shows a color icon also on themes without one (such as current Adwaita), and names the addon in its tooltip. The warning about a missing help icon is no longer written to the terminal. Without MarkdownUtils, the Help button is a plain text button that opens the web page of this addon.
- The description of the addon in the Plugin Manager names the **Downgrade** button, instead of a "Revert" button that does not exist.

### Added
- The list of new and updated addons (at startup, and from **Check for updated addons now** on the Settings tab) has a **Requires** column. A warning icon and the missing Python modules, GObject libraries or programs show there, and a tooltip on the row explains what to do. The warning icon comes from the icon theme when it has a color one, otherwise from the new `media/warning.png`.
- **Check for updated addons now** also lists installed addons that Gramps cannot use, so you can see what they miss. Every addon in the list has a check box, and **Select All** checks every addon.
- A green check mark (the new `media/installed.svg`) before the addon name shows that the addon is already installed.
- A click on the warning icon of an addon in that list, or on the **Requires** button of an addon on the Addons tab, opens a checklist of what the addon needs: each missing Python module, GObject library or program, whether Gramps can install it, and commands to copy. On Fedora and Debian or Ubuntu, the commands find the system package that has each missing item.
- A catalog may also list each addon with the field names of its `.gpr.py` registration (`name`, `version`, `authors`, `maintainers` and every other field), next to or instead of the short keys of today; a field name wins over its short key. The search box finds addons by the names and e-mail addresses of their authors and maintainers when a catalog lists them. This prepares the Addon Marketplace for a fuller catalog that lists every field of each addon.
- When **Allow Gramps to install required Python modules** is on, the list of new and updated addons installs the missing Python modules of the checked addons before it downloads them, in the same small window as the Install button. Before, it only downloaded the addons, which then stayed inactive. Modules that are published only as source code get their ready-made "binary" version, such as `psycopg2-binary` for `psycopg2`.

### Changed
- The list of known addon collections now ships as `media/addons-projects.ini` instead of `media/gramps.ini`. A `gramps.ini` file put in the `media` folder (your own from your Gramps user folder, or one shared by another user) is used instead, without editing, and an update of the addon no longer overwrites it. The tooltip of the index card button names the file in use.

## 0.1.1 - 2026-11-03
Fixes the project check boxes, and brings the documentation up to date.

### Fixed
- Turning a project or "Include English" on or off no longer downloads the catalogs of every project again, resets the Project filter, moves the selection to another addon, or rebuilds every addon in the list. Catalogs are now downloaded once when the window opens and kept until it closes, so a change only downloads catalogs that are not kept yet, and several quick clicks give one update of the list. **Refresh** still downloads every catalog again.
- Changing a filter keeps the selected addon selected and in view, and only recolors the lozenges, instead of rebuilding every addon in the list.

### Changed
- Projects added from the "Add projects" dialog are turned on. The on/off flags in `media/gramps.ini` are ignored; only the main `gramps.ini` of Gramps decides which projects are on.
- `media/gramps.ini` is read each time the Projects tab opens and each time the index card button is clicked, so a changed list of addon collections shows at once. Before, it was read once when the window opened.
- The README describes every feature of the addon, with screenshots of the Addons tab, the Settings tab, the Add projects dialog and the Edit Project dialog, and this changelog lists the changes of each release.

## 0.1.0 - 2026-11-03
First field-test release. The addon replaces the Addon Manager window of Gramps 5.2, 6.0 and 6.1 when Gramps starts, without replacing any Gramps files.

### Added
- The Addon Marketplace window opens from the menu item of the Addon Manager, which is renamed "Addon Marketplace...". Only one window opens at a time: the menu item brings an open window to the front. Hiding the addon in the Plugin Manager and restarting Gramps brings back the Addon Manager.
- The Project, Type, Audience and Status lozenges of each addon are buttons: a click filters the list by that value and turns the lozenge gold; a second click clears that filter. A new first lozenge shows the installed state filter, and a click sets it back to "All addons".
- A "New or Updated" installed state filter, which shows the addons you do not have yet and the addons with a different version available. It is the filter when the window opens.
- The installed version lozenge shows whether the version offered is newer (dark gold, with an **Update** button) or older (red, with a **Downgrade** button). Before, every different version showed an Update button, and "1.0" and "1.0.0" counted as different versions. A dark gold or red installed version lozenge filters the list to addons with a different version available.
- A warning bar above the addon list names each enabled project that gave no addons, with its address and the reason (catalog not found, file not found, a GitHub web page instead of a catalog, a web page, invalid JSON, certificate, connection or server errors). It has a light bulb button that opens the Gramps Warnings dialog, a **Certificate help** button for certificate problems, and an **Open Projects tab** button. For a GitHub web page address, the bar shows the address to use instead.
- When no addons show, the list explains why and what to do: no projects turned on, no catalogs loaded (with an **Open Projects tab** button), or none of the listed addons match the filters (with a **Clear all filters** button that sets every filter to "All" and empties the search box). Before, the list only said "No matching addons found."
- An "Add projects" dialog, opened with a new index card button on the Projects tab, lists the known curated addon collections from the `media/gramps.ini` file of the addon that are not in your project list yet. A link opens the published list of known curated addon collections on the Gramps Discourse forum.
- A language code for each project, set in the project dialog. The catalog in that language is read first, for loading the addons and for "Check for updated addons now". The codes are kept in `AddonMarketplace.ini` next to the addon.
- An "Include English" check box on the Projects tab, shown when Gramps or a project uses another language than English. It also loads the English catalog of each such project, listed as the project "<name> + en", with its own Project filter entry.
- A new project dialog, with a choice of Web URL or Local/Network Folder, a folder Browse button, a large address box for long addresses, and a **Test Location** button that checks the catalog and shows the address that will be saved. Addresses, folders and file names in its Validation Status box are links. Certificate problems get a warning with advice, and the project can still be saved. OK saves without a test, so projects can be added offline.
- The project dialog converts GitHub web page addresses (file pages, folder pages, download links and repository front pages) to raw.githubusercontent.com addresses, removes a pasted `listings/addons-xx.json` ending and a trailing slash, and converts typed or pasted folder paths, including Windows paths, to `file:///` addresses.
- Each project on the Projects tab, and in the Add projects dialog, has a folder icon: a double-click opens the GitHub repository of the project, or the folder one level above the project folder. A double-click on the name or the rest of the row edits the project. The project addresses are no longer shown in the list.
- A count of the addons shown, such as "149 of 209 addons", at the left of the Refresh button.
- The Help button, at the lower left, opens the README of this addon in Markdown Dash when it is installed and active, otherwise the web page of this addon. Before, it opened the Gramps manual.
- When Gramps cannot use a downloaded addon, almost always one made for another Gramps version, a message offers to keep its files (to adapt its `.gpr.py` file) or to remove them.
- The search box also searches the help address, and the names and e-mail addresses of authors and maintainers when a catalog lists them.
- On Gramps 5.2 and 6.0, the Install button uses the improvements of Gramps 6.1: addons that an addon depends on are installed first, and a message names an addon that failed to install. On Gramps 6.1, its own PyPI installer is used for modules, as in the Addon Manager.
- A failed Update or Downgrade shows a message with the address that was tried.
- A style sheet of its own (`media/lozenges.css`) for the lozenges and addon rows, limited to this window so that other windows and addons keep their look.

### Changed
- The addon list is sorted by addon ID, then by name.
- Project addresses are saved without a trailing slash, and download addresses no longer get a double slash, which gave a 404 error on some servers.
- On Linux and macOS, Python modules are installed with the pip of the Python that runs Gramps, so a pip that belongs to another Python is not used by mistake.
- Test Location checks certificates with the certificate store of the system first, as Gramps does, and only then with the `certifi` bundle when it is installed.

### Fixed
- Turning several projects on or off quickly no longer shows the same addons more than once.
- Update no longer stops with an error when the new version of an addon cannot be registered.
- A project name that contains `&` or `<` is shown correctly on the Projects tab.

## Outstanding issues
### Planned or not yet implemented
- Translations of the new texts of the addon.
- The color Help button needs the next release of [MarkdownUtils](https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/MarkdownBased). With MarkdownUtils 0.2.2 or older, the Help button is the plain text button.

### Needs discussion
- Whether the menu item should keep the name "Addon Manager...".
- Whether projects that were saved earlier with a GitHub web page address should be converted automatically when the catalogs load, instead of being reported in the warning bar.
- Whether the window should remember its own size instead of sharing it with the Addon Manager.
- After installing the addon in a running Gramps, the menu item keeps its old name until Gramps rebuilds its menus (for example, on a change of view).

### Beyond scope
- The reason a project failed is found by reading its English catalog a second time, because `get_addons()` in Gramps only writes errors to the terminal. A change in Gramps itself to return the error would remove the second request.
- A catalog that lists another version than its download contains (in November 2026, the PostgreSQL addon of the Gramps project lists 1.0.23, but its download contains 1.0.22) must be fixed by that project. The Addon Marketplace only stops offering the same version again.
- The catalogs published today list no authors or maintainers, so searching for a person finds nothing until the catalog generator of Gramps adds them.
- Installing Python modules without pip (all-in-one Windows installer, Flatpak) on Gramps 5.2 and 6.0: the PyPI installer exists only in Gramps 6.1 and newer.

### Wishlist
Ideas for making shopping for addons more pleasant, and for helping people follow through on what they installed. Roughly in the suggested order of work.
- **A receipt of each install session.** After installing or updating, keep a list in `AddonMarketplace.ini` of each addon: name, type, old version and new version (or "new"), date, and whether Gramps can use it. People remember to try one to three new addons, but lose track of more than that.
- **Where to find each addon** in the receipt, from its type: a gramplet is added from the right-click menu of a gramplet bar or the Dashboard, a view appears in its category after a restart of Gramps, a tool or report in its menu and category, a filter rule in the filter editor, a quick view in the right-click menu of its object type.
- **Links in the receipt**, shown only when they exist: the local README (through Markdown Dash), the local CHANGELOG for updates (opened at the heading of the new version), and the web help (`help_url`).
- **"Explored" check boxes** in the receipt, with a count of the addons still to explore on a lozenge or tab, and in the menu item ("Addon Marketplace (4 new)") after Gramps restarts, instead of a popup.
- **A changelog excerpt for updates:** only the part of the CHANGELOG between the old and the new version headings, to show what is different from what you had.
- **"New since your last visit":** keep a snapshot of the catalog ids and versions when the window closes, and offer a lozenge that shows only the addons that are new or changed since then. The catalogs have no dates, so this is the only way to see what is recent.
- **A duplicate-id warning:** before installing, warn when another installed folder already registers the same plugin id (as with the Themes and Themes2 folders), and offer to replace that folder instead of adding a second copy.
- **The cost before buying:** show the requirements of an addon in its row before it is installed, with a "Works now" badge or the warning icon and checklist, and a note for very large modules (such as `litellm`).
- **A wish list:** a star on an addon puts it on an "Install later" list, for example while a system package that it needs is installed first.
- **A project trust badge:** mark the addons of the Gramps project differently from those of other collections, and always show the project name.
- **A catalog and download mismatch report:** when Gramps registers another version than the catalog promised (as with the PostgreSQL addon, 1.0.23 in the catalog and 1.0.22 in its download), say so, and offer to open the issue page of the project with the details filled in.
- **Preview before installing:** download the `.tgz` of an addon to a cache without installing it, and show its README and screenshots in Markdown Dash.
- **Undo an update:** keep the previous folder of an addon as a backup before an update replaces it, and offer **Undo update** in the receipt. The Downgrade button only works while the project still offers the older version.
