# Offline Help changelog
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

All notable changes to the Offline Help addon are listed here, newest first.

## 0.0.4 - 2026-12-31
Gramps asks before it installs the Python module that shows the manual.

### Changed
- **A question before a Python module is installed.** The PDF reader is the module `pypdfium2`, which is not part of Gramps. Before, it was downloaded together with the first manual, and nothing named it. Now a window gives its name and version, where it comes from, its size, and the folder it goes in. Cancel installs nothing. There is no question when the module is there already.
- The description of the addon and the guide name the module too.
- **Recommended Addons lists what each Install button installs**, with the size of each part. When only the PDF reader is missing, it says that, and not what the manual is good for.

## 0.0.3 - 2026-12-30
Installing a manual always sets up offline Help, and the Help menu says more clearly what a click does.

### Changed
- **New labels in the Help menu.** Use offline Help is now **Enable offline Help**, and Use Wiki Help is now **Restore Wiki Help**. The old ones could be read as the current setting.
- **Installing a manual sets everything first, and then opens it.** Offline Help is turned on, and a manual in another language becomes the one that Help uses, also when the PDF reader has a problem at that moment. Until the reader works, Help opens the wiki.
- **Offline Help turns on by itself** when the PDF reader and a manual are already on the computer, as after installing the addon again, and after a download in the manual window. It does not when the wiki was chosen. Version 0.0.2 did not keep a record of that choice, so whoever uses the wiki now is changed to the manual once.

### Fixed
- **Open the manual in Recommended Addons works right after Gramps starts.** Before, it could show the error "'NoneType' object has no attribute 'PdfDocument'".

## 0.0.2 - 2026-12-30
The manual opens right after the first download, and a flag shows when it is in another language.

### Added
- **A flag for the language of the manual.** It appears at the left of the title when the manual is not in the language of Gramps, as after installing the manual in another language. A click goes back to the language of Gramps, or to English, at the same section. The tooltip names both languages.
- **F1 works in every window of Gramps that has a Help button**, such as Family Trees and Preferences. It does the same as that button. Before, F1 did nothing there.
- **F1 opens the help for the view that is shown.** With a view of Gramps, the manual opens at its section, for example Pedigree View. With the view of an addon, F1 opens the help of that addon. Before, F1 opened the start of the user manual there. Help > User Manual still does.
- **The table of contents shows where you are.** When it opens, the section that is shown in the window is marked, and its chapter is unfolded.

### Fixed
- **Help buttons open the manual that was chosen, also when it is in another language than Gramps.** Before, with Gramps in English and the German manual chosen, they opened the wiki. Now the German manual opens at the same section.
- **The manual opens after the first installation from Recommended Addons.** Before, on a computer where Gramps had no added Python modules yet, an error said that there was no module named pypdfium2, although it had just been installed. The message went away when the window was opened again.

### Changed
- The guide describes the flag, F1 in views and other windows, and the Wiki buttons that open the manual.

## 0.0.1 - 2026-12-30
The first release.
