# Family Network Changelog
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

## 0.0.8
- Gramps keeps responding while a large graph is drawn. Before, the desktop could say that Gramps was not responding, above all near the limit of people and families.
- A progress bar takes the place of the counts when drawing takes more than half a second. The graph shown before stays until the new one is ready.
- When several changes follow one another, only the last one is drawn.
- When the graph is stopped at the limit, the tooltip of the counts says how many people and families within the chosen **Steps** are not shown.
- Large graphs are drawn a little faster.
- Translations of the new text in French, German, Spanish, Finnish and Danish.

## 0.0.7
- **Settings from earlier versions are not kept.** The settings file has a new version (2), and older files are not compatible. The old file is saved as `FamilyNetwork.ini.bak`, and the gramplet starts with the defaults. Colors, the limit, the steps and the height of Details have to be set again.
- The squares of the families are colored by family type: Married, Unmarried, Civil Union, Unknown and Custom. A family with a Divorce event has a color of its own, whatever its type. **View > Configure...** has a color for each.
- New default colors. Men have a color of their own, blue. Before, they had the border color of Preferences, which could be close to the color of the women.
- **Reset**, on the Configure page, sets the colors and the limit back to the defaults.
- **Use Preferences Colors**, on the Configure page, takes the background colors of Edit > Preferences > Colors, and follows them when they change.
- The Configure page no longer repeats the legend, which made the dialog taller than the screen. The **Legend** tab has it.
- The Legend tab starts with **Person Nodes**, the colors of the people, and **Family Nodes**, the colors of the family types.
- Translations of the new text in French, German, Spanish, Finnish and Danish.

## 0.0.6
- **View > Configure...** has a new setting, **Limit of people and families**, from 100 to 2000 (500 at first). Before, the limit could be changed only in `FamilyNetwork.ini`. Family Network 3D uses the same limit.
- When the graph is stopped at the limit, the tooltip of the counts shows their full text and says where to change the limit.
- Fixed: opening the Configure page could undo colors saved since from the page of Family Network 3D.
- Translations of the new text in French, German, Spanish, Finnish and Danish.

## 0.0.5
- In Details, the Active Person's dot is in the color of their sex, as in the graph. Before, it was always in the text color.
- The graph starts fitted to the gramplet's space, whatever size Gramps settles on while it starts. Until you zoom or drag, it is fitted again when that space changes.
- Undocking the gramplet, or docking it again, now centers the graph in its new window at the same zoom. Before, it was fitted to the window.
- The lines from a family to its people are at least 10 degrees apart, so none lie on top of one another. In a family of more than 36 people, they are evenly spaced.

## 0.0.4
- Right-click a person or a family square: **Edit...** opens Edit Person or Edit Family. Before, a family square had no right-click menu.
- The Details heading **Pointing at** is now **Indicated**, and the Legend's Ring row reads "Active Family, Active Person, indicated".
- Translations of the new text in French, German, Spanish, Finnish and Danish.

## 0.0.3
- A tree with a broken link (a person, family or event that refers to one not in the tree, as left by a crash while a family was being saved) no longer stops the gramplet with an error. It draws nothing, says "The family tree needs repair.", and names Tools > Family Tree Repair > Check and Repair Database.
- Locked mode: click the Active Family heading in Details to keep the graph on that family (heading **Locked Family**, with a padlock, which also takes the place of the family's square in the graph). The Active Family can still be changed by clicking a family square, and is ringed in the graph. Click the heading again to follow the Active Family again; if the Active Person is not in the locked family, their family becomes the Active Family. The lock is not kept when Gramps restarts or another tree is loaded.
- Clicks, drags and the mouse wheel wait, with a busy pointer, until Gramps has finished the work a change set off (the gramplet's rebuild, a closing editor, other views refreshing). A right click while a new family was still being finished could stop Gramps under G_DEBUG=fatal-criticals.
- An Active Person with no family is shown as a lone dot (the status line says so), so a family can be added for them with the right-click menu. Before, the graph was empty.
- People whose sex is Other get a color of their own, a vivid purple (#A020F0), and Unknown is now a light gray (#C8C8C8). The Legend tab shows Male, Female, Other and Unknown on one line.
- Below the graph, **Details** and **Legend** tabs. The Legend tab has the colors, lines and marks of the Configure page. In Details, each heading is at the right of its column and followed by the graph's mark for it (ringed square, ringed dot, and for Pointing at the ring around the square or dot pointed at, blank when none).
- Over the bar between the graph and the tabs, the pointer becomes the up-down resize arrow.
- Drag a person or family to move it by hand, with everything beyond it (spouses, descendants and their families). A partner of the Active Family stays halfway along the double line to their parents' family, whichever end is dragged. The places are kept while Steps change and dropped when the Active Family changes; right-click an empty spot, **Put moved dots back**, to drop them sooner.
- Right-click a person: **Add a family with parents and siblings...** or **Add a family with a spouse and children...** opens the family editor on a new family with that person in it; once saved, it becomes the Active Family.
- A child's own family follows a narrower clock, turned to the child's line: the child at 11:30 (father) or 12:30 (mother), and the spouse at the other half hour, halfway to the spouse's parents' family, on lines half as long as the Active Family's.
- Details always shows the Active Person row; an Active Family or Active Person that does not exist shows an italic *none*. Click the **Active Person** heading to make that person's family the Active Family (their first family as a partner, or else the family they are a child of).
- Undocking the gramplet, or docking it again, fits the graph to its new window.
- Fixed: a new family for a partner of the Active Family (a step-parent's family) got the double line of the partner's parents' family. Only the family the partner is a child of first gets it now.
- Fixed (Gramps core bug): saving a family editor could stop Gramps under G_DEBUG=fatal-criticals with "gtk_tree_view_scroll_to_point: assertion 'gtk_widget_get_realized (widget)' failed", when a list of the closing editor was gone before a scroll Gramps had put off for later. While this addon is loaded, that scroll is skipped for a list that is no longer shown (EmbeddedList.rebuild in embeddedlist.py).
- Translations of the new text in French, German, Spanish, Finnish and Danish.

## 0.0.2
- Fixed: loading another family tree, such as an empty one, raised "HandleError: Handle is empty" when the gramplet looked up the Active Person or Active Family of the tree before. A person or family that is not in the tree is now skipped.
- Translations: the line references in the .po files were updated; no wording changed.
