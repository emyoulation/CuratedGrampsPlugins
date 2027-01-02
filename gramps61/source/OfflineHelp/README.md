# Offline Help
Press **F1** or a **Help** button in Gramps, and the manual opens at the section about what you are doing. The whole Gramps manual is on the computer itself, in one window, with a search that covers every page.

## Why use an offline manual?
Without it, the Help buttons of Gramps open pages of the wiki, on the website `gramps-project.org`. That works moderately well, as long as the computer is online and the website is too. Every click waits for the website, and leaves one more tab in the browser.

The offline manual has the same help in a form that is easier to use:
- **F1 knows where you are.** In Gramps, F1 normally opens the first page of the manual, and leaves you to find the right section among 500 pages. Here it looks at what is active on the screen: a view, a gramplet, a report, a tool or another window. Then it opens the manual at the section about that. The **Help** buttons do the same.
- **No waiting.** At times, the website is overloaded. Its pages then open slowly, or not at all. A manual on the computer itself is always there.
- **One window, not a row of browser tabs.** The manual comes to the front when help is needed. Press **Esc** to return to the same spot in Gramps.
- **A search that stays on the subject.** The wiki has thousands of pages, in many languages and for many versions of Gramps, and a search there can find any of them. The offline search covers one book, in one language, for one version. Results appear during typing, and **Tab** goes from one to the next.
- **It works anywhere.** Use it in an archive, on a train, or wherever the connection is poor.

Getting it takes one button, once. The wiki stays available too: a topic that is not in the manual still opens there, and the wiki has the most recent revisions and more languages. One choice in the Help menu switches all help back to the wiki, at any time.

## Install the manual
This part needs the internet.

1. Choose **Help -> Recommended Addons**.
2. Press the first **Install** button. It gets the manual and a small PDF library together: 29 MB in English, or 34 MB in German. The library is the free Python module `pypdfium2`, from `pypi.org`. Offline Help needs it to show the manual inside Gramps. When it is not there yet, the list says **Missing: pypdfium2**. Hold the mouse over that line to see where it comes from, and the folder it goes in.
![The window Recommended Addons, with two Install buttons](media/recommended.png)
3. Wait until the download ends. Gramps can be used in the meantime, and this window can even be closed. **Cancel** stops the download.
![The first download is running, with a Cancel button and a progress bar](media/installing.png)
4. The manual opens by itself, at the section about the Help menu. Offline Help is on from now on. Gramps does not need a restart.
5. For help with addons, press the second **Install** button too. It gets the manual of the addons (18 MB). This button works after the first one is installed.

The manual comes in the language chosen for Gramps, if it has been translated. If not, the English manual is offered, and the list says so before the download. Manuals in other languages are at the end of the list, once the first one is installed.

**Open the manual**, beside a manual that is installed, opens it again. The **Help** button, at the lower left of the window, opens this guide.

## If it does not install
The reason is shown in the color for errors, below the text beside the **Install** button.

![An error message: Gramps could not reach the internet](media/error.png)

- **Gramps could not reach the internet**: check the internet connection, and press **Install** again.
- **The website took too long to answer**, or **has a problem**: the website is busy or closed for repairs. Try again later.
- **The website sent a web page, not the PDF**: some networks, such as in a hotel or a library, ask for a sign-in first. Open any web page in the browser, sign in, and press **Install** again.
- **Gramps could not make a secure connection**: check the date and time of the computer.
- **There is not enough space on the disk**: make some room, and try again.

Nothing is broken when an install fails. Help then opens the wiki, as before.

## Switch between the manual and the wiki
**Help -> Enable offline Help** turns offline Help on. The same item then says **Restore Wiki Help**, and turns it off again. It is in the menu only when the PDF library and a manual are installed. Until then, help opens the wiki.

When offline Help is on:

- **User Manual**, **FAQ**, **Key Bindings** and the Help buttons open the manual at the section for that topic.
- Help for an addon opens its chapter in the manual of the addons, if that manual is installed and has a chapter about the addon.
- A topic that is not in a manual opens on the wiki.
- A Help button that shows an addon's own README does not change.

The manual window has more ways to choose:

![The menu of the hamburger, with Help opens as its last part](media/helpMenu.png)

- **Wiki** and **PDF**, at the bottom of the window, are the same switch.
- **Help opens**, in the menu of the **hamburger** (the button with three lines), has three choices: **User Manual in Gramps**, **User Manual in** your PDF program, and **Wiki User Manual in** your web browser. The menu shows the names of your programs, for example Okular and Firefox. A PDF program opens at the page of the section if it can be told the page, as Okular can. Others, and all programs on a Mac, open the manual at its start.
- **Help opens** itself can be chosen too. It opens the help at once, in the place that is marked below it. **F1** does the same.
- **A right click on a page** can open this section on the wiki, or this manual in the PDF program, just once. The Help buttons do not change.

**Ctrl+F1** makes help open the manual in Gramps again. It also clears the saved settings: see "Press F1 for help".

Some of these ways do the same thing. They are all here to find out which ones people like best. Opinions are welcome on the [Gramps forum](https://gramps.discourse.group/t/3773/26).

## The manual window
The window opens at 95% of the screen the first time. After that, it remembers its size. Press **F1** in this window to go back to the section that Help opened. When the window is there already, **F1** opens this guide at this section. Press **F1** again to go back.

![The manual window, with a number for each control](media/GUI-numbered.png)

1. **Hamburger**: the button with three lines. It chooses the document, its language, and the page view: Scrolling, One page or Half a page. Half a page shows larger letters: first the top half of the page, then the bottom half. **Help opens** chooses what the Help buttons open: see "Switch between the manual and the wiki".
2. **Back**: returns to the last view, before the last jump. It is beside the hamburger.
3. **Page number**: type a number and press Enter to go to that page.
4. **Page arrows**: go to the previous or the next page.
5. **Document menu**: chooses the manual of Gramps, the manual of the addons, or this guide. It is in the middle of the row below the title bar.
6. **Title bar**: shows the name of the document. It is the standard title bar of the computer.
7. **Zoom out**: makes the page smaller.
8. **Zoom in**: makes the page larger.
9. **Close**: closes the window. **Esc** does the same, but it first ends a search.
10. **Fit the width**: makes the page as wide as the window.
11. **Current match**: shown in green. The other matches are yellow.
12. **Table of contents**: the narrow button with a triangle, at the left edge. The table of contents slides over the page. Choose a heading to go there.
13. **Page**: hold the mouse over a link to see where it leads. A link to a web page opens in the browser. To copy text, drag over it, or double-click a word, and press Ctrl+C. For a long part, click at its start, then hold Shift and click at its end. A right click can also open this section on the wiki, or this manual in the PDF program.
14. **Scrollbar**: drag it to move through the pages. The mouse wheel does the same. A **left click** goes straight to that place. **Ctrl** and a left click scrolls by the page. A **right click** scrolls smoothly. Hold the button to keep scrolling.
15. **Open**: opens the manual in the PDF program of the computer, for example to print pages. It opens at the page that is shown, if the program can be told the page. When the switch is on Wiki, it opens the wiki page. For this guide, that is the discussion on the Gramps forum.
16. **Wiki and PDF**: switches all Help buttons between the wiki and the manual.
17. **Search field**: shows the text to search for. Typing anywhere in the window starts a search.
18. **Clear button**: empties the search field and ends the search.
19. **Match count**: tells which match is shown, and how many there are.
20. **Match arrows**: go to the previous or the next match. **Shift+Tab** and **Tab** do the same.
21. **Results list**: brings back the list of the places found.

**The keys** work as soon as the window opens: **Page Up**, **Page Down**, **Home**, **End**, and the **up** and **down** arrows move through the pages. The **left arrow** goes back to the last view. When the page is wider than the window, it moves the page instead. **Alt+Left** always goes back.

## Choose the document and language
The **document menu**, in the middle of the row below the title bar, has the documents:
- **Gramps Reference Manual**: the manual of Gramps, in English or German.
- **Gramps Addon Reference Manual**: the manual of the addons, in English.
- **Offline Help**: this guide. It is in the menu once it has been opened in this window.

The **hamburger**, the button with three lines, has the same documents, and the languages of the chosen document. English is always one of the choices. The window stays at the same section when the language changes.

When the document is in another language than the one chosen for Gramps, a flag for its language appears at the left of the title. A click on the flag goes back to the language of Gramps, or to English, at the same section.

A document marked "(not downloaded)" can be chosen too. The window then shows a button to download it.

## Press F1 for help
**In a gramplet**: click in a gramplet and press **F1**. The help page registered for that gramplet opens. It works on the Dashboard, in a sidebar or bottom bar, and in a gramplet with a window of its own.

If the gramplet has a README, and the addon Markdown Utils is installed, F1 shows that README.

**In a report or a tool**: press **F1** in its window. The manual opens at the section about that report or tool. For an addon, it opens the chapter in the manual of the addons. If there is no such chapter, the README or the help page of the addon opens. In the windows Report Selection and Tool Selection, F1 is about the one that is selected.

**The Wiki buttons**: in Report Selection, Tool Selection, the Addon Manager and the Addon Marketplace, the button **Wiki** opens the manual in the same way, at the section or chapter about the selected item. An addon without a chapter opens its README or its web page.

**In any other window with a Help button**, such as Family Trees: **F1** does the same as that button.

**In a view**, such as Grouped People or Pedigree: when no gramplet is active, **F1** opens the manual at the section about that view. For the view of an addon, it opens the help of that addon. **Help -> User Manual** opens the manual itself, as before.

**On the Dashboard**, without a Family Tree or with an empty one: when no gramplet is active, **F1** opens the section about choosing a Family Tree.

**In the manual window**: **F1** goes back to the section that Help opened. When the window is there already, **F1** opens this guide, and **F1** again goes back. When help opens the wiki or a PDF program, **F1** closes the window and opens the help there.

**When help opens the wiki**: **F1** looks at the screen in the same way, and opens the wiki page about that.

**Ctrl+F1** opens the same help as F1, but clears the saved settings first: the size of the window, the page view, the language, and the choice between the manual and the wiki. Use it to start afresh.

**On a Mac**, **Command+?** does the same as F1. The F1 key itself often changes the brightness of the screen. Hold **Fn** (the globe key) and press **F1**, or turn on "Use F1, F2, etc. keys as standard function keys" in System Settings -> Keyboard -> Keyboard Shortcuts -> Function Keys.

## Search the manual
Simply type to begin searching. The text appears in the field **Search the manual**, and the matches are listed at once, headings first. Capitals and accents do not matter.

- **Several words**: first the places where they are together, then the pages that have all of them.
- **A term from the Gramps Glossary**: its explanation is at the top of the list.
- **A phrase in quotes**: only that exact phrase. `"family tree"` also finds "family trees". With a space at the end, `"family tree "` does not.
- **Click a place** to go there. The **results list** button brings the list back.
- **Tab** goes to the next match, and **Shift+Tab** to the previous one. **Esc** ends the search.
- **The address of a manual page on the wiki**: paste it, and press Enter. It opens that page in the manual.

## Keep the manual in the Gramps window
Add the gramplet **Offline Help** to a sidebar, a bottom bar or the Dashboard. It has the same controls as the manual window, without the title bar and **Close**.

## Newer manuals
An update of this addon can have a list with newer manuals. Nothing is downloaded until a button is pressed. A download that does not exactly match the file in the list is refused.

What is new in each version is in the [changelog](CHANGELOG.md).

This file was written by Claude (Anthropic).
