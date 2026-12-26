# Tag Menu Colors
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

Gramps lets you give each tag a color, and the list views use that color for the text of every tagged row. Tag Menu Colors carries the same colors into the places where you choose tags, so the tag you want is easier to find at a glance.
![](media/screenshot.png)

## What changes
- **Edit > Tag menu** and the **Tag button menu** on the toolbar: each "Add tag" and "Remove tag" item gets a bar in the tag color at its left edge. The item text is drawn in the tag color too, when that color is readable against the menu.
- **Tag selection dialog** (opened from the Tags field of the editors): each tag name gets a small square of its color, and the name is drawn in the tag color when that color is readable.
- Tags that still have the default black color are left plain, so only the tags you colored stand out.
- The colors follow your changes right away. Add, rename, recolor or delete a tag and the menus update the next time they open.
![](media/TagSelection.png)

## Using the addon
There is nothing to set up. Install the addon and restart Gramps. To give a tag a color, use **Edit > Tag > Organize Tags...**, select the tag, click the edit button and choose a color.

## Readable colors
Some colors are hard to read on some themes, for example a dark blue tag on a dark theme. When a tag color would be hard to read, the addon shows only the color bar or the color square and leaves the text in the normal theme color. When you point at a menu item, the text also returns to the normal highlight colors of your theme.

## Working with other addons
- **Recent Tags** (by Kari Kujansuu) adds a Recent tags list to the Tag selection dialog. Tag Menu Colors colors that list too. Neither addon needs to be changed for this.
- Tag Menu Colors replaces the method that opens the toolbar Tag button menu. Another addon that also replaces that method could stop working, or stop this addon from working, depending on which one Gramps loads last.

## Troubleshooting
- **The toolbar Tag button menu has colors, but Edit > Tag does not.** Some desktops show the menu bar outside the Gramps window (a global menu). The addon cannot reach that menu bar.
- **No colors anywhere.** Check that the addon is not hidden in **Help > Plugin Manager**, and that your tags have a color other than black.
- **Something went wrong.** Start Gramps from a terminal and copy the Traceback block that appears, plus one line about what you did just before.

## How it works
GTK menus that Gramps builds from its menu model only accept plain text, so the colors cannot be written into the menu itself. Instead, the addon keeps a small set of GTK CSS rules, one for each colored tag, and gives each tag menu item a matching style class after GTK builds the menu. In the Tag selection dialog it adds a color square and a text color to each tag list. No Gramps files are changed. The addon patches Gramps in memory when Gramps starts.

## Assumptions I made
- A bar plus colored text is better than colored text alone, because the bar stays visible on every theme.
- Black means "no color chosen", so black tags are left plain.
- The highlighted (hovered) menu item should keep the theme colors so that it stays readable.
- No settings are needed yet. A choice of style (bar, text or both) could be added later.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
