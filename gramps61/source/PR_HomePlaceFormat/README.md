# PR Home Place Format

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

A monkey-patch addon that adds "relative" place formats to Gramps. A relative format has a home place, and it leaves out the part of each place name that the home place already says, the way a relative media path leaves out the base folder. It changes no Gramps files: the changes are made in memory when Gramps starts, and stop when the addon is turned off.

![the Place Format Editor with a new format marked Relative to home place, ready for a home place to be selected](media/screenshot.png)

## Feature request addressed

| Issue | Title | What this addon does |
|---|---|---|
| [0013159](https://gramps-project.org/bugs/view.php?id=13159) | Add a "Home Place" preference for simplified Place Titles | Relative place formats, each with its own home place, set in the Place Format Editor and kept with the family tree. Both forms the request describes are offered: with the shared places as ⌂ and a tooltip, or ending at the shared place. |

Related: [0012938](https://gramps-project.org/bugs/view.php?id=12938) (Gedcom export option to only output place without "part of" hierarchy) was answered by pointing out that GEDCOM export writes place names in the place format chosen in Preferences. For relative formats, this addon makes exports write full place names: see [Exports](#exports) below.

## Why

Most researchers have a region where much of their research is focused, often their home township, county and state. A detailed place hierarchy makes long place names: with every place enclosed in township, county, state, country and continent (the feature request continues on to planet, solar system, spiral arm and galaxy), most names repeat the same tail again and again, and the long names crowd dialogs and list columns.

A relative format leaves out the part that overlaps the home place. The hierarchy can then be as detailed as you like without making the names on screen longer.

## What a relative format shows

Each place name stops at the first place it shares with the home place, and that shared place is kept. With the home place "2859 State Road (PA 388), Hickory township, Lawrence county, Pennsylvania, USA, North America":

| Full place name | Shown |
|---|---|
| Laurel School District, Hickory township, Lawrence county, Pennsylvania, USA, North America | Laurel School District, Hickory township |
| New Castle, Lawrence county, Pennsylvania, USA, North America | New Castle, Lawrence county |
| Mercer county, Pennsylvania, USA, North America | Mercer county, Pennsylvania |
| Ohio, USA, North America | Ohio, USA |
| Düsseldorf, North Rhine-Westphalia, Germany, Europe | Düsseldorf, North Rhine-Westphalia, Germany, Europe |

- Places are compared as places, not by their names, so two different places with the same name are never mixed up.
- A place with nothing in common with the home place is shown in full.
- The other settings of the format (levels, street format and reverse order) are applied to the shorter name.
- When the place hierarchy changes over time, the date of the event is used, as in Gramps itself.

## The home symbol

A relative format can also show the shared places as a home symbol, ⌂, as the feature request suggests. Point at a place name with ⌂ to see what it stands for:

| Shown | Tooltip |
|---|---|
| Neshannock Presbyterian Cemetery, Wilmington township ⌂ | ⌂ = Lawrence county, Pennsylvania, USA, North America |
| Laurel School District ⌂ | ⌂ = Hickory township, Lawrence county, Pennsylvania, USA, North America |

A place that is itself part of the home place, such as "Lawrence county", shows its own name, so those places can still be told apart. When a name could stand for more than one set of places (for example, a state that belonged to a colony in earlier years), the tooltip lists each of them.

The tooltip appears in list views, such as Events and People, and on labels that show a place name, such as the Relationships view.

The feature request asked which of these two forms is better, for a home place in Hickory township:

| Form | Shown |
|---|---|
| Relative, ending at the shared place | Neshannock Presbyterian Cemetery, Wilmington township, Lawrence county |
| Relative, with ⌂ | Neshannock Presbyterian Cemetery, Wilmington township ⌂ |

Both are offered: check or uncheck **Show ⌂ for the shared places**. The third form it mentions, keeping the shared place and adding ⌂ ("… Lawrence county ⌂"), is not offered.

## Setting up a relative format

1. Open **Edit > Preferences**.
2. Click **Edit…** beside **Place format**.
3. Click **Add** to make a new format, and give it a name.
4. Check **Relative to home place**.
5. Beside **Home place**, click the **Select an existing place** button and choose the home place. Point at the place name to see its full hierarchy. The **Remove place** button beside it clears the home place.
6. To use the home symbol, also check **Show ⌂ for the shared places**.
7. Close the editor and choose the new format as the **Place format**.

Relative formats work only when **Automate Place format** is checked in Preferences, so that place names are built from the place hierarchy. The built-in **Full** format cannot be made relative.

## Several home places

Each relative format has its own home place. You can keep, for example, one format with a home place in Pennsylvania and another with a home place in Ohio, and switch between them in Preferences while working on different branches of the family.

## Kept with the family tree

Home places belong to a family tree, so the addon keeps these settings in the tree itself, the way Gramps keeps the media base path:

- the tree's relative formats, with their settings and home places;
- the place format chosen in Preferences.

When a tree is opened, any of its relative formats that are missing are added, and the place format chosen for that tree is chosen again. A tree that has no saved settings shows relative formats in full.

These settings stay with the tree folder and with copies of it. They are not part of a Gramps XML (.gramps) export.

## Exports

GEDCOM, CSV, GeneWeb and vCalendar exports write place names in the place format chosen in Preferences, as noted in [0012938](https://gramps-project.org/bugs/view.php?id=12938). The program reading the file cannot know your home place, so while any export runs, this addon makes relative formats write full place names, without the home symbol. The other settings of the format, such as levels and reverse order, still apply. You do not need to change the place format before exporting.

| | Place name |
|---|---|
| On screen | Neshannock Presbyterian Cemetery, Wilmington township ⌂ |
| In the export | Neshannock Presbyterian Cemetery, Wilmington township, Lawrence county, Pennsylvania, USA, North America |

This covers exports from the Export Assistant, from the Family Trees manager and from the command line. Gramps XML (.gramps) exports keep the whole place hierarchy in any case.

## Limits

- Reports that offer a place format choice also offer relative formats. A reader does not know your home place, so choose a full format for reports. The home symbol has no tooltip on paper.
- Searching a list view column for a part of a place name that is left out (for example "USA") does not find the shortened places.
- Relative formats are found by name. After renaming a relative format, a tree that saved the old name adds a format with the old name back when it is opened.
- If Gramps saves the place formats while this addon is turned off, the relative settings of your formats are lost.

## Settings

The symbol can be changed in the file `PR HomePlaceFormat.ini` in the addon folder, with `symbol` in the `[display]` section. Close Gramps before editing the file.

## Related addon

[PR Format Editor Choice](../PR_FormatEditorChoice) makes the Place Format Editor open on the format chosen in Preferences, and makes Preferences choose the format selected last when the editor closes. The two addons work well together.

## Reporting problems

Start Gramps from a terminal with:

`gramps --debug=.HomePlaceFormat`

Each second in which place names are made, the terminal shows how many were made, how long they took and how many were relative. It also shows when the views are asked to refresh their place names, and when a tree's settings are applied. Please include those lines in a problem report.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
