# PR Format Editor Choice

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

A monkey-patch addon for the Name format and Place format editors in Preferences. It changes no Gramps files: the change is made in memory when Gramps starts, and stops when the addon is turned off. It is a way to try out a fix before it is proposed for Gramps itself.

![the Place Format Editor opened on the format chosen in Preferences](media/screenshot.png)

## The problem

When you click **Edit…** beside a format in Preferences, you expect the editor to open on the format you are using, and you expect Preferences to use the format you were working on when you close the editor. In Gramps 6.0 neither happens:

- The Place Format Editor always opens on the first format, **Full**. When it closes, Preferences goes back to **Full**, so the place format you had chosen is lost without warning.
- The Display Name Editor opens without selecting the name format chosen in Preferences, and the format you select in it does not change the choice in Preferences.

## What this addon does

- **Opening an editor:** the format chosen in Preferences is selected, so you can change it right away.
- **Closing an editor:** Preferences chooses the format that was selected last in the editor. The choice is saved, and the views show names in that format at once.

This works the same way for both editors:

1. Open **Edit > Preferences**.
2. Click **Edit…** beside **Name format** or **Place format**. The editor opens on the format chosen in Preferences.
3. Change that format, or select another one and change it.
4. Click **Close**. Preferences now shows the format that was selected in the editor.

To edit a format without choosing it, select the format you want to keep using before you click **Close**.

## Related addon

[PR Home Place Format](../PR_HomePlaceFormat) adds relative place formats, each with its own home place, set in the Place Format Editor, for feature request [0013159](https://gramps-project.org/bugs/view.php?id=13159) (Add a "Home Place" preference for simplified Place Titles). The two addons work well together.

## Reporting problems

If an editor does not open on the chosen format, start Gramps from a terminal with:

`gramps --debug=.FormatEditorChoice`

Any problem the addon runs into is shown in the terminal. Please include those lines in a problem report.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
