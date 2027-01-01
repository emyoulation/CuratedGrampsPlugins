# Strict PyGObject Compatibility changelog
<!-- edit=False status=True browse=False undocked=True -->
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

All notable changes to the Strict PyGObject Compatibility addon are listed here, newest first.

## 0.1.2 - 2027-01-01
Works together with other addons that also change how Gramps makes text labels.

- **Fixed: a "maximum recursion depth exceeded" error (RecursionError) when Gramps makes a text label.** It could happen when Gramps registered its addons a second time without a restart, and another addon had also changed the text labels. This addon then repaired the labels twice, and the two repairs kept calling each other. Now it sees that the repair is already there, and leaves it alone.

## 0.1.1 - 2026-11-17
Quiet in the terminal window, and better advice for Snap and Flatpak.

### Terminal messages
- **A normal start of Gramps no longer shows messages from this addon.** To see them, start Gramps with `gramps --debug=.StrictPyGObjectCompat`. A repair that could not be applied is still shown as an error.

### Snap and Flatpak
- **The addon no longer suggests the permanent fix when Gramps is installed as a Snap or Flatpak.** The program files cannot be changed there. The message now says that the fix will arrive with a Gramps update.

### Documentation
- The README explains how to check that the addon is working, now that it is quiet, and that the permanent fix is not for a Snap or Flatpak.

## 0.1.0 - 2026-11-02
First release, for Gramps 5.2 and 6.0.
