# Show tag colors in the Tag menus and the Tag selection dialog

## Summary
List views draw tagged rows in the tag color, but the places where tags are chosen show no color. This draws the tag color in the text of the Edit > Tag and toolbar Tag menu items, and of the tag names in the Tag selection dialog.

Where text cannot carry the color, a mark stands in: a bar on the hovered menu item, or a square on the selected dialog row (these keep the theme highlight colors). The same applies to colors that fail a contrast check (WCAG ratio 3) on the current theme. Tags left at the default black stay plain.

## Changes
- `gramps/gui/tagcolors.py` (new): color and contrast helpers, `TagMenuStyler` and `color_tag_view()`.
- `gramps/gui/views/tags.py`: builds the CSS rules with the menu, and styles the toolbar popup and the menubar.
- `gramps/gui/editors/edittaglist.py`: colors the tag list.

GTK 3 menus built from a GMenu model take plain-text labels only, so menu items are styled with one CSS class per colored tag, added to the `Gtk.MenuItem` widgets after GTK builds them. The menubar is restyled from its `insert` signal, so no change to `uimanager.py` is needed. `color_tag_view()` is public, so addons that add their own tag lists to the dialog (for example Recent Tags) can color them too.

## Field testing
The same behavior is available for Gramps 5.2 to 6.1 as the TagMenuColors addon (monkey patch).

## Known limits
Desktops that show the menu bar outside the window (global menus) are not styled.

## AI disclosure
Written by Claude AI (Anthropic) from wish coding by Brian McCullough.
