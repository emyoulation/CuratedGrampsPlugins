# Offline Help changelog
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

All notable changes to the Offline Help addon are listed here. The newest version comes first. Within a version, the changes are grouped by topic, with the most important topic first.

## 0.0.6 - 2027-01-01
The keys work as soon as the manual window opens, a Mac gets a macOS (Command Question Mark) Help keybinding, and help can open your PDF program at the right page.

### F1 and the keys
- **Page Up, Page Down, Home, End and the arrow keys work at once.** Before, they worked only after a click on the page.
- **The left arrow goes back to the last view.** When the page is wider than the window, it scrolls to the left instead. **Alt+Left** always goes back.
- **On a Mac, Command+? opens the same help as F1.** On most Macs, F1 alone dims the screen. The Help menu shows the new key next to User Manual, and F1 still works.
- **F1 in the manual window goes back to the section that Help opened.** When the window is there already, F1 opens the guide to Offline Help, as before. When Help opens the wiki or your PDF program, F1 closes the window and opens the help there.
- Fixed: **Page Up and Page Down on the number pad** did nothing in the manual window.

### Choosing where help opens
- **Help opens your PDF program at the page of the section**, and no longer at the start of the manual. This is for programs that can be told the page, such as Okular, Papers, Evince and Acrobat. Other programs, and all programs on a Mac, still open the manual at its start. The Open button and a right click open the page that you are looking at.
- **Okular stays in one window.** Before, each Help button could open one more.
- **The menu names your programs**, for example User Manual in Okular and Wiki User Manual in Firefox. It looks them up each time it opens.
- **Help opens, in the menu at the top left, can be chosen itself.** It opens the help right away, in the place that is marked below it. F1 does the same.

### The manual window
- **The window has the standard title bar of your system**, with the name of the document that is open. On a Mac, the title bar was twice as high as in other windows.
- **The controls at the top are in one row, the same on every system.** Back is next to the menu at the top left, and the document menu is in the middle.
- **The documents are also in the menu at the top left**, above the languages. Please tell us which of the two places you like better.
- **More ways to use the scroll bar.** A left click goes straight to that place, as in the other lists of Gramps. Ctrl and a left click scrolls by the page. A right click scrolls smoothly for as long as you hold it. The tooltip lists them.
- **Clearer tooltips** for the menu at the top left, Back and the document menu.

### Searching
- **A term from the Gramps Glossary is at the top of the search results**, when it matches what you type.
- Fixed: a Glossary term could be in the results more than once.

### The guide
- **The guide to Offline Help covers the changes above**, in all six languages. New in it: the keys of the manual window, and the help keys on a Mac.
- **The translated guides are in the `locale` folder**, each with its language. Help finds them there. An update can leave the old copies in the addon folder and in `media`. They are not used anymore.

## 0.0.5 - 2027-01-01
F1 helps in more places, the manual window opens large and remembers its size, and there are more ways to choose between the wiki and the PDF.

### F1 and Ctrl+F1
- **F1 in the Dashboard helps a beginner to begin.** Without an open Family Tree, or with one that has no people yet, it opens the section Choosing a Family Tree. With people in the tree, it opens the section about the Dashboard, as before.
- **F1 in the manual window opens the guide to Offline Help**, at the section about that window. Press F1 again to go back to your place in the manual.
- **Ctrl+F1 opens the same help as F1, and clears your settings.** The manual opens as it did the first time: at its first size, scrolling, the page as wide as the window, and in the language of Gramps. Help opens the manual again when you had chosen the wiki. In the manual window, Ctrl+F1 goes back to the first size and view, at the same place.

### Choosing the wiki or the PDF
- **More ways to choose between the wiki and the PDF**, to find out which one people like best. They all set the same thing:
    - Wiki and PDF at the bottom, and the item in the Help menu, as before.
    - **Help opens** in the menu at the top left. It can also open the manual in the PDF program of your computer. That opens it at its start, and not at the section.
    - A right click on a page opens that section on the wiki, or the manual in your PDF program. This changes no setting.
- **The switch in the Help menu is there only when there is a choice.** While the PDF library or the manual is missing, Help can only open the wiki, so the item is not shown. **Recommended Addons** stays, to install what is missing. The setting is kept: Help opens the manual again when everything is back.

### The manual window
- **The manual window opens large, in the middle of the screen.** It takes 95% of the screen with the mouse pointer. The page is as wide as the window, and scrolls. When you change the size or maximize the window, it opens that way the next time.
- Fixed: **The manual window fits on a small screen.** Before, it could be taller than the screen, and its title bar with the document menu was out of sight.
- Fixed: **On Linux with Wayland, the manual window opens on the screen with the mouse pointer** each time, and does not stay in front of Gramps. Before, that was so only the first time.
- Fixed: **The manual window is in the Windows menu of Gramps** while it is open. So is the window Recommended Addons. Choose one there to bring it to the front.
- **On a Mac, the buttons of the manual window are at the left**, in red, yellow and green, as in other Mac windows. The title bar keeps its other controls.

### Installing a manual
- **No more question before the PDF library is installed.** It is only 4 MB. Recommended Addons shows it as **Missing**, with the same warning sign as in the updates window of Addon Marketplace. What is installed has the green check mark. The tooltip tells where it comes from and which folder it goes in.
- **Clearer wording in Recommended Addons.** When the manual is there and only the Python module is missing, the title is now **Install the library for the PDF viewer**, and not Install the PDF reader. That sounded like a separate PDF program, but it is a library for the viewer inside Gramps. The line with what the button installs says PDF library too.
- The manual of the addons no longer has a line with what the button installs when it is installed already.

### The guide
- The guide starts with what F1 does, and describes the new keys, the ways to choose between the wiki and the PDF, and the installation without a question. This is in all six languages.

## 0.0.4 - 2026-12-31
Gramps asks before it installs the Python module that shows the manual.

### Installing a manual
- **A question before a Python module is installed.** The PDF reader is the module `pypdfium2`, which is not part of Gramps. Before, it was downloaded together with the first manual, and nothing named it. Now a window gives its name and version, where it comes from, its size, and the folder it goes in. Cancel installs nothing. There is no question when the module is there already.
- **Recommended Addons lists what each Install button installs**, with the size of each part. When only the PDF reader is missing, it says that, and not what the manual is good for.

### The guide
- The description of the addon and the guide name the module too.

## 0.0.3 - 2026-12-30
Installing a manual always sets up offline Help, and the Help menu says more clearly what a click does.

### Installing a manual
- **Installing a manual sets everything first, and then opens it.** Offline Help is turned on, and a manual in another language becomes the one that Help uses, also when the PDF reader has a problem at that moment. Until the reader works, Help opens the wiki.
- **Offline Help turns on by itself** when the PDF reader and a manual are already on the computer, as after installing the addon again, and after a download in the manual window. It does not when the wiki was chosen. Version 0.0.2 did not keep a record of that choice, so whoever uses the wiki now is changed to the manual once.
- Fixed: **Open the manual in Recommended Addons works right after Gramps starts.** Before, it could show the error "'NoneType' object has no attribute 'PdfDocument'".

### The Help menu
- **New labels in the Help menu.** Use offline Help is now **Enable offline Help**, and Use Wiki Help is now **Restore Wiki Help**. The old ones could be read as the current setting.

## 0.0.2 - 2026-12-30
The manual opens right after the first download, and a flag shows when it is in another language.

### F1
- **F1 opens the help for the view that is shown.** With a view of Gramps, the manual opens at its section, for example Pedigree View. With the view of an addon, F1 opens the help of that addon. Before, F1 opened the start of the user manual there. Help -> User Manual still does.
- **F1 works in every window of Gramps that has a Help button**, such as Family Trees and Preferences. It does the same as that button. Before, F1 did nothing there.

### Installing a manual
- Fixed: **The manual opens after the first installation from Recommended Addons.** Before, on a computer where Gramps had no added Python modules yet, an error said that there was no module named pypdfium2, although it had just been installed. The message went away when the window was opened again.

### The language of the manual
- Fixed: **Help buttons open the manual that was chosen, also when it is in another language than Gramps.** Before, with Gramps in English and the German manual chosen, they opened the wiki. Now the German manual opens at the same section.
- **A flag for the language of the manual.** It appears at the left of the title when the manual is not in the language of Gramps, as after installing the manual in another language. A click goes back to the language of Gramps, or to English, at the same section. The tooltip names both languages.

### The manual window
- **The table of contents shows where you are.** When it opens, the section that is shown in the window is marked, and its chapter is unfolded.

### The guide
- The guide describes the flag, F1 in views and other windows, and the Wiki buttons that open the manual.

## 0.0.1 - 2026-12-30
The first release.
