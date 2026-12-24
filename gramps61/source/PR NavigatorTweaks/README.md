# PR Navigator Tweaks

A monkey-patch addon for the Navigator, the sidebar of category buttons at the left of the Gramps main window. It changes no Gramps files: the changes are made in memory when Gramps starts, and stop when the addon is turned off. It is a way to try out fixes for several Navigator issues before they are proposed for Gramps itself.

![the Navigator right-click menu, with the Navigator modes and Hide Navigator](media/screenshot.png)

## Issues and feature requests addressed

| Issue | Title | What this addon does |
|---|---|---|
| [0007894](https://gramps-project.org/bugs/view.php?id=7894) | For the [navigator mode] remember the category selection | The chosen Navigator mode (such as Category, Drop-Down or Expander) is remembered between sessions. |
| [0011686](https://gramps-project.org/bugs/view.php?id=11686) | GUI View selection hidden when Navigator splitscreen hidden | With the Navigator hidden, the View menu lists every category and its views. |
| [0011985](https://gramps-project.org/bugs/view.php?id=11985) | Switching between People & Relationship Views fails | A view switch made while another view is still loading is no longer dropped, and a slow view load can be interrupted. |
| [0012065](https://gramps-project.org/bugs/view.php?id=12065) | Navigator views's tooltips | A Navigator button that shows its text label no longer has a tooltip that only repeats that label. |

## Choosing the Navigator mode

In Gramps, the Navigator mode is chosen with a selector at the bottom of the Navigator, which can make the Navigator wider than it needs to be. This addon removes that selector and puts the choice in a right-click menu instead:

1. Right-click the Navigator.
2. Choose a mode: **Category**, **Drop-Down** or **Expander**. Modes added by other addons, such as **Simple**, are listed too.

The same menu has **Hide Navigator** at the bottom, with its keyboard shortcut (Ctrl+M) shown beside it, as in the View menu. The chosen mode is used again the next time Gramps starts.

## Dragging across the Navigator

In Gramps, dragging an object over a category button switches to that category at once. Moving the pointer across the Navigator on the way to another window, such as a docked gramplet on a second screen, can change the category by accident.

With this addon, the category changes only after the pointer rests on a button for a moment (150 milliseconds). Passing over a button does nothing.

## Using the View menu with the Navigator hidden

When the Navigator is hidden (View menu, or Ctrl+M), the View menu normally lists only the views of the current category. This addon adds every category to the View menu, each with a submenu of its views, so any view can be reached without showing the Navigator again. When the Navigator is shown again, the View menu goes back to normal.

## Switching views quickly

Switching views while a large view is still loading could leave Gramps out of step: the wrong view shown, several Navigator buttons highlighted at once, or a blank view. With this addon:

- While a view loads, only the last click on another Navigator button is kept, and only that button is highlighted.
- The loading view stops early, and the view that was clicked last is shown.
- If the Navigator, the view and the menus still end up out of step, they are put back in step.

Views that show a progress bar, such as the person and family lists, can be interrupted this way. Other addons can offer the same: the Fuzzy Grouping view checks for an interruption while it builds its list.

## Keyboard shortcuts

Ctrl+Alt with a number on the numeric keypad now switches views the same way as Ctrl+Alt with a number on the main keyboard.

## Settings

The settings are kept in the file `PR NavigatorTweaks.ini` in the addon folder. The pause before a drag switches categories can be changed there, with `dwell_ms` (in milliseconds) in the `[behavior]` section. Close Gramps before editing the file.

## Reporting problems

To see what the addon does while switching views, start Gramps from a terminal with:

`gramps --debug=.NavigatorTweaks`

The terminal then shows each held click, each interrupted view load with its time, and each time the addon put the views back in step. Please include those lines in a problem report.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
