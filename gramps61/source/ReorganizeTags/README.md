# Reorganize Tags
Reorganize Tags takes the place of the **Organize Tags** window of Gramps, and adds tools for tidying the tags of a family tree. Gramps has no way to merge tags, so a tree that took in several imports often holds tags that mean the same thing, such as "ToDo", "todo" and "To Do", or tags that no object uses any more.

In one window you can add tags, rename them in the list, color them by dragging a color onto them, put them in priority order, see which objects carry them, merge them, remove them, and add or remove a tag on the objects a filter finds. The separate **Edit Tag** window is not needed for any of this.

![The Reorganize Tags window](media/screenshot.png)

## Opening the window
Choose **Edit > Tag > Organize Tags...**, or click the arrow of the tag button on the toolbar and choose **Organize Tags...**. The window also opens from **Tools > Utilities > Reorganize Tags**. Its title is "Reorganize Tags", so you can tell it from the built-in window.

To get the built-in Organize Tags window back, open **Help > Plugin Manager**, hide or disable **Reorganize Tags: replace Organize Tags**, and restart Gramps. The **Tools > Utilities** entry still opens Reorganize Tags.

## The tag list
The list on the left shows every tag in the tree, with its **Color**, its name, its **Priority** and the number of objects that carry it (**References**). Click a column heading to sort by it. **Color** sorts the grays first, from black to white, then the colors around the color wheel: red, yellow, green, blue, purple.

Tags whose names differ only in capitals, spaces, hyphens or underscores are shown in bold and sorted next to each other. These are the usual candidates for a merge. Names that differ in spelling, such as "Todo" and "To-dos", are not matched.

To find a tag, click in the list and start typing its name: the selection jumps to the first tag that matches.

Select one tag, or hold down Ctrl or Shift to select several. The list on the right then shows every object that carries the selected tags. Double-click an object to open its editor.

## Adding a tag
Click the **+** button under the tag list. A tag named "New Tag" is added at the lowest priority, with its name ready to type over. Press Enter when done.

A new tag gets a color of its own instead of black. This also applies to **Edit > Tag > New Tag...**. Tags that importers add (such as the "Imported" tag) stay black, as before.

### How the color of a new tag is chosen
The colors come from a palette of 15 medium colors that read well on light and dark themes, taken from Gramps [pull request 2164](https://github.com/gramps-project/gramps/pull/2164). They are used in this order:

1. Blue `#3584e4`
2. Orange-red `#c64600`
3. Green `#26a269`
4. Brown-yellow `#986803`
5. Purple `#813d9c`
6. Bright blue `#1c71d8`
7. Orange `#e66100`
8. Teal-green `#2ec27e`
9. Red `#a51d2d`
10. Dark blue `#1a5fb4`
11. Pink-magenta `#c2185b`
12. Deep blue `#0d52bf`
13. Bright orange `#ff7800`
14. Light green `#33d17a`
15. Purple `#9141ac`

The place to start in the list is the number of tags already in the tree: a tree with no tags starts at 1 (blue), a tree with 3 tags starts at 4 (brown-yellow), and after 15 the list starts over at 1. If another tag already has that color, the next color in the list that no tag has is used instead, going round to the top of the list when needed. When every palette color is in use, the color at the starting place is used.

You can change the color afterward in any of the ways below.

## Renaming a tag
Click the name of a selected tag, or select it and press F2, then type the new name and press Enter. Press Esc to leave the name as it was.

If you type the name of another tag, you are asked whether to merge the tag into that one.

## Coloring tags
Double-click the color swatch of a tag to open the color picker for that tag. Choose a color and click **Select**.

The color picker does not block the tag window: you can move it to one side, and scroll and select in the tag list while it is open. Only one color picker is open at a time.

### Coloring several tags by dragging from the color picker
The color picker can stay open beside the tag list while you drag colors from it onto tags:

1. Double-click the color swatch of any tag to open the color picker, and move the picker to one side.
2. To color one tag, drag a color square from the picker onto that tag in the list.
3. To color several tags at once, select them in the list (hold down Ctrl or Shift), then drag a color square onto one of the selected tags. All the selected tags get that color.
4. Click **Cancel** to close the picker when you are done. The colors you dropped are kept.

![Dragging a color from the color picker onto a tag](media/ColorDrag.png)

The tag under the pointer is highlighted while you drag. Each drop is one step in **Edit > Undo**. The **Custom** colors of the picker can be dragged too, as can a color from the color button of any other Gramps window.

### Dragging from the color button
The color button at the lower right of the tag list holds one color to drag:

1. Click the button, pick a color and click **Select**. The button shows the color.
2. Drag the color from the button onto a tag in the list, or onto one of several selected tags to color them all.

## Priority order
The priority decides which tag color a row shows in the Gramps views when an object carries more than one tag: the tag nearest the top (priority 0) wins.

Select one tag and click the up or down arrow under the list to move it. The list switches to priority order so you can see the move, and the priorities are numbered again from 0 at the top, as Organize Tags does.

## Merging tags
1. Select the tags to merge.
2. In the list after **into:**, next to the **Merge** button, choose the tag to keep. When you select a tag, the tag with the most references among the similar names is chosen for you.
3. Click **Merge**, at the left end of the row, and confirm.

Every object that carries one of the selected tags gets the tag to keep instead, and the selected tags are deleted. The tag to keep keeps its own name, color and priority. An object that already carried the tag to keep gets it only once. No message is shown afterward; the question before the merge is enough.

## Removing tags
Select the tags and click **Remove**, at the right end of the row, away from **Merge**. After you confirm, the tags are removed from every object and deleted, with no message afterward.

To find tags that no object uses, click **Select unused**, then click **Remove**.

## Adding or removing a tag with a filter
The second row of buttons works like the Add/Remove Tag Tool by Matthias Kemmer.

1. Select one tag in the list.
2. Choose **Add the selected tag to** or **Remove the selected tag from**.
3. Choose the kind of object (People, Families, Events and so on).
4. Choose a filter: **All** of that kind, or one of your custom filters.
5. Click **Apply**.

A message then tells you how many objects were changed, since that number is not shown anywhere else.

## Undo
Every change in this window (a new tag, a name, a color, a priority move, a merge, a removal or a filter change) is saved at once, as one step in **Edit > Undo**. The built-in Organize Tags window saved the priority order only when it closed.

## Change dates
Merging and removing tags keep the **Last Changed** date of every object that carried them: tidying the tags is not an edit of the objects, and a sync should not see it as one.

Adding or removing a tag with a filter is an edit you ask for, so those objects get the time of the change as their **Last Changed** date.

## Another tree
The window stays open when you open another family tree, and shows the tags of that tree. While no tree is open, the window is grayed out and its title says so. It also shows tags added or changed elsewhere, for example by **Edit > Tag > New Tag...** or by an import.

## Using it alongside other tools
- **Edit > Tag > New Tag...** still opens the Edit Tag window of Gramps, because it also tags the objects selected in the view.
- Reorganize Tags includes what the Add/Remove Tag Tool does (see "Adding or removing a tag with a filter"), so that tool is not needed. If it is installed, both work.
- Custom types (event types, attribute names and the like) are cleaned up with the Type Cleanup tool.

## Gramps pull requests in this addon
Reorganize Tags includes these proposed changes to Gramps, so they can be tried before they are part of Gramps:

- [Pull request 2164](https://github.com/gramps-project/gramps/pull/2164), "Better default Tag colors" by Doug Blank: new tags get a palette color instead of black. Reorganize Tags uses the same palette and the same way of choosing a color no other tag has. It differs in one way: tags made by importers stay black (see below).
- [Pull request 2427](https://github.com/gramps-project/gramps/pull/2427), "Bind Organize Tags dialog's type-ahead search to the Name column" by eduralph ([Mantis 12018](https://gramps-project.org/bugs/view.php?id=12018)): typing in the tag list jumps to a tag by name.

### Tag colors in the Pedigree view
[Pull request 1426](https://github.com/gramps-project/gramps/pull/1426) by Serge Noiraud, now part of Gramps, lets the Pedigree view read tag colors written as names ("green") as well as `#rrggbb` and `#rrrrggggbbbb`. Reorganize Tags writes every color as `#rrggbb`, so the Pedigree view reads all of them, including the palette colors.

The Pedigree view fills the box of a tagged person with the tag color, and draws the text in black or white, whichever reads better. It leaves black tags out, which is why tags made by importers stay black here: otherwise every imported person would get a colored box in place of the usual male and female colors. Black chosen in the color picker is also left out, as before.

The Pedigree view uses the color of the last colored tag of a person, not the tag with the highest priority as the list views do. That is how Gramps works now; Reorganize Tags does not change it.

## Requirements
Reorganize Tags is made for Gramps 5.2 to 6.1, and was tested with Gramps 6.0.8 on Fedora Linux. When the MarkdownUtils library addon is installed, the **Help** button at the lower left opens this README inside Gramps; otherwise it opens the addon page on GitHub.

## For developers
The addon replaces `OrganizeTagsDialog` and `Tag` in `gramps.gui.views.tags` when it is registered (`load_on_reg` of the **Reorganize Tags: replace Organize Tags** entry). Nothing else in Gramps is changed. The unit tests run without a display, from the addon folder:

`python3 -m unittest discover -s test -p "*_test.py"`

## Credits
Reorganize Tags was modeled on the [Type Cleanup](https://github.com/gramps-project/addons-source/tree/maintenance/gramps61/TypeCleanup) tool by Sam Manzi and Paul Culley. The filter part is a fork of the [Add/Remove Tag Tool](https://github.com/gramps-project/addons-source/tree/maintenance/gramps61/RemoveTagTool) by Matthias Kemmer.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
