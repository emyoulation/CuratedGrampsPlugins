# Immediate Families
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md) ● [Forum discussion](https://gramps.discourse.group/t/navigation-by-families/10302)

Welcome. When you research one person, the records you need are often in the families around them: the family the person grew up in, the families they formed, and the families of their parents, brothers and sisters, husbands and wives, and children. Immediate Families lists those families in a sortable table, so you can see them at a glance and move from one family to the next with a click.

This is a bespoke gramplet, made at the request of George Wilmes in the Gramps forum discussion [Navigation by families](https://gramps.discourse.group/t/navigation-by-families/10302).

![The Immediate Families gramplet in the Families view](media/screenshot.png)

## Two gramplets
| Gramplet | Where to add it | What it lists |
|---|---|---|
| Immediate Families | People view sidebar or bottombar | The families around the Active Person |
| Immediate Families (family) | Families view sidebar or bottombar | Two lists: the families around the Active Family, and below them the families around the Active Person |

![The Immediate Families gramplet in the People view](media/ImmediateFamilies.png)

To add a gramplet, click the small down arrow at the top right of the sidebar or bottombar, choose **Add a gramplet**, and pick it from the list. The table has many columns, so it is easiest to read in the bottombar, or undocked in its own window.

## Reading the table
| Column | Shows |
|---|---|
| Degree | How many steps the family is from the starting person (1, 2 or 3) |
| Connection | How the family is connected, for example **Parents** or **Siblings-in-law** |
| ID | The Gramps ID of the family |
| Father, Mother | The partners of the family |
| Relationship | The relationship type, for example Married or Unknown |
| Marriage | The date of the marriage, or of an Engagement or Alternate Marriage event when there is no marriage event |
| Children | The number of children in the family |

Families 1 degree away are shown in bold. Click a column heading to sort by that column, and click it again to reverse the order. Names sort alphabetically and dates sort by date. The table keeps the order you chose when it refreshes.

## How families are counted
Two families are one step apart when one person belongs to both, as a parent or as a child. Each family appears only once, at its closest distance.

| Degree | Connection | Families listed |
|---|---|---|
| 1 | As child | The families the person was born into |
| 1 | As parent | The families the person formed |
| 2 | Parents | All other families of the parents: the families they grew up in, and other marriages |
| 2 | Siblings | All other families of the brothers and sisters, such as the families they formed |
| 2 | Spouses | Other marriages of the husbands, wives and partners |
| 2 | Parents-in-law | The families the husbands, wives and partners grew up in |
| 2 | Children | All other families of the children, such as the families they formed |
| 3 | Siblings-in-law | The families of the brothers and sisters of each spouse, and of the spouses of each brother and sister |
| 3 | Children-in-law | All other families of the husbands and wives of the children, such as the families they grew up in |

These are the same families that the "Families in the immediate families of \<anchor\>" filter rule of the Immediate Family Rules addon finds. Use the rule when you want the families in a filter, and the gramplet when you want to browse them.

## The Families view
In the Families view, the upper list starts from both partners of the Active Family. The Active Family itself is not listed. When a family is connected through only one partner, the Connection column names that partner, for example **Father: Siblings**. When it is connected through both partners, for example the families of their children, only the connection is shown.

The lower list, under the heading **Families of** and the name of the Active Person, is the same list the People view gramplet shows. It follows the Active Person, who is not always a partner in the Active Family.

## Moving between families
- **Click a row** to make that family the Active Family. In the Families view, the upper list then moves to that family, so you can walk outward through the tree one family at a time. Using the up and down arrow keys works the same way: the family on the row you stop on becomes the Active Family.
- **Double-click a row** to open the family in the Edit Family dialog.

The lists update by themselves when you change the Active Person or the Active Family, and when people, families or events are added, changed or deleted.

## Installing
Immediate Families is part of the Emyoulation addons collection, which you add to Gramps as an addon project.

1. In Gramps, open **Edit → Preferences** and find the addon projects (in the Addon Manager, or in the Addon Marketplace if that addon is installed).
2. Add a project with the URL for your version of Gramps:
    - Gramps 5.2: `https://raw.githubusercontent.com/emyoulation/CuratedGrampsPlugins/master/gramps52`
    - Gramps 6.0: `https://raw.githubusercontent.com/emyoulation/CuratedGrampsPlugins/master/gramps60`
    - Gramps 6.1: `https://raw.githubusercontent.com/emyoulation/CuratedGrampsPlugins/master/gramps61`
3. Open the Addon Manager (or the Addon Marketplace) and set the Status filter to **All statuses**. Immediate Families is experimental, so the default filter hides it.
4. Find **Immediate Families**, install it, and restart Gramps.

## Good to know
- Only the families near the starting person are read, so the gramplet stays quick even in a family tree with tens of thousands of people.
- Your family tree data is never changed. The gramplet only reads it.
- A family with an unknown father or mother shows an empty cell for that partner.

## Assumptions made in this draft
- A single click changes the Active Family after a short pause, so that a double-click can open the editor without the list moving first.
- All nine connections are always listed. There is no setting yet to hide some of them.
- The Marriage column uses the marriage event, or an Engagement or Alternate Marriage event when there is no marriage event.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
