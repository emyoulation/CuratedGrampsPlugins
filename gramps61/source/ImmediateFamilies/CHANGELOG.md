# Immediate Families Changelog
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

## 0.1.0
- First release, a bespoke gramplet requested by George Wilmes in the Gramps forum discussion [Navigation by families](https://gramps.discourse.group/t/navigation-by-families/10302). Two gramplets list the families around the Active Person (People view) and around the Active Family (Families view) in a sortable table: Degree, Connection, ID, Father, Mother, Relationship, Marriage and Children.
- Families are counted in degrees the same way as the "Families in the immediate families of \<anchor\>" rule of the Immediate Family Rules addon, up to 3 degrees, and each family is listed once at its closest degree.
- The Families view gramplet has a second list with the families of the Active Person, which follows the Active Person separately from the Active Family.
- Clicking a row makes that family the Active Family, after the double-click time so a double-click still opens the Edit Family dialog. Arrow keys make only the row they stop on active.
- In the Families view, a connection found through one partner names that partner ("Father: Siblings"); one found through both partners is shown plainly.
- Only the families near the starting person are read, each record once per refresh, so the gramplet does not slow down with the size of the family tree (19 families in about 0.01 seconds in the Example tree).
- The lists refresh when the Active Person or Active Family changes, and when people, families or events are added, changed or deleted. The chosen sort order is kept.

## Outstanding issues

### Planned / not yet implemented
- A screenshot for the README (media/screenshot.png).
- Settings to hide connections or degrees, as the checkboxes of the Immediate Family Rules filter rule do.
- Remember column widths, the sort order and the divider position of the Families view gramplet between sessions (a ConfigManager .ini file in the addon folder).

### Needs discussion
- Whether a single click should change the Active Family in the People view gramplet too, or only in the Families view.
- Whether the starting family (Families view) should be listed as a degree 0 row, like the "Include selected Gramps ID" option of the filter rule.
- A right-click menu (Edit, Make Active, copy to the Clipboard) and dragging a row to other gramplets.

### Beyond scope
- People lists. The "People in the immediate families of \<anchor\>" rule of Immediate Family Rules already covers people, and a people version would be a separate gramplet.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
