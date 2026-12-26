# Changelog — Tag Menu Colors
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

All notable changes to this addon. Newest first.

## 0.1.0
First release.

### Added
- The Edit > Tag menu and the toolbar Tag button menu draw the text of each "Add tag" and "Remove tag" item in the tag color.
- The Tag selection dialog draws each tag name in the tag color. Tag lists added to the dialog by other addons, such as the Recent tags list of the Recent Tags addon, are colored as well.
- Where the text cannot show the color, a color mark stands in: a bar at the left edge of the hovered menu item, and a color square before the selected row in the dialog (for example the only row of a one-tag list, which is selected at once). Hovered items and selected rows keep the theme highlight colors so they stay readable.
- A contrast check (WCAG ratio of 3 or more against the estimated menu background) decides whether text is colored. Colors that fail it show the bar or square on every item instead.
- Tags left at the default black color are not styled.
- Colors are rebuilt whenever a tag is added, edited or deleted, and whenever Gramps rebuilds its menus.
- Works by patching Gramps at startup (`load_on_reg`), without changing any Gramps files: `Tags.update_tag_menu`, `Tags.cb_tag_button`, `EditTagList._create_dialog` and the menu update of the main window. A guard stops the patch from being applied twice when Gramps loads the module again.

## Outstanding issues

### Planned / not yet implemented
- Test on Gramps 5.2, 6.0 and 6.1, with both light and dark themes.
- Check compatibility with the RecentItemsMerged addon, especially if it changes the toolbar Tag button menu.
- Add screenshots (`screenshots/1.png`).

### Needs discussion
- Whether to offer a setting for the style: bar only, text only, or both.
- Whether the contrast check should read the real menu background color instead of estimating it from the theme text color.

### Beyond scope
- Desktops that show the menu bar outside the Gramps window (global menus): the Edit > Tag menu cannot be styled there.
- Colored text written into the menu model itself. GTK 3 menu models do not accept markup, so this would need a change to Gramps core and GTK.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
