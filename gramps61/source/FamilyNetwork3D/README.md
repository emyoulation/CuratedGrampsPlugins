# Family Network 3D
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md) ● [Family Network](../FamilyNetwork/README.md)

A gramplet that adds time to the [Family Network](../FamilyNetwork/README.md) graph as a third dimension. Each person is a line that rises from birth to death. Turn the graph to see who lived at the same time, how generations overlap, and where the gaps are.
![The graph tilted: life lines rise from the distant past at the bottom, with the decades at the left](media/screenshot.png)

This is an experimental addon. Comments and ideas are welcome.

## What you need
Family Network 3D is built on the **Family Network** addon, version 0.0.5 or later. The colors by family type and the buttons on the Configure page need version 0.0.7, and the progress bar and the count of what is not shown need version 0.0.8. Install both addons from the Addon Manager, then restart Gramps.

## Getting started
1. Open the Families view.
2. Right-click the sidebar or bottombar, and choose **Add a gramplet** > **Family Network 3D**.
3. Undock the gramplet, or make its panel wide. The graph needs space.
4. The graph starts seen from above, and looks like Family Network.
5. Point at a person, hold **Ctrl**, and move the mouse up. The graph tilts, and the life lines rise.
6. Press **Top** at any time to return to the view from above.

![The same family from above](media/top.png)

## Moving around
| Do this | What happens |
|---|---|
| **Top**, **Tilted**, **Side** | Shows the graph from above, partly from above, or from the side as a timeline |
| **Fit** | Shows the whole graph again, from the current angle |
| **Ctrl** and move the mouse | Turns and tilts the graph around the dot under the pointer |
| **Ctrl** and drag on a row of Details | Turns the graph around the person or family of that row |
| **Ctrl** and mouse wheel | Rolls the graph, as a steering wheel turns |
| Drag an empty spot | Moves the graph |
| Drag a dot or a square, seen from above | Moves that person or family by hand, with everything beyond it |
| Mouse wheel | Zooms around the pointer |
| Arrow keys | Turn and tilt the graph, after a click in it |
| Point at a dot or a line | Shows the name and years, and fades everyone outside the close family |
| Click | Makes the person or the family active |
| Right-click | Opens the menu to edit the person or family, or to add a family |

- Rest the pointer on an empty spot of the graph to see a reminder of the main controls.
- The dot that the graph turns around stays in its place on the screen. With the pointer on an empty spot, the graph turns around the last dot you pointed at, or else around the Active Family.
- From above, moving the mouse up keeps the distant past at the bottom. Moving it down tips the graph the other way, with the past at the top.
- **Moving dots and squares by hand** works only from above. Press **Top**, then drag a person or a family to untangle a crowded graph. The new places are kept when you tilt the graph again, until another family becomes the Active Family. To undo the moves sooner, right-click an empty spot in the view from above and choose **Put moved dots back**.

![Pointing at a person shows their name and fades everyone outside the close family](media/indicated.png)

## Reading the graph
- **Decades** are level lines behind the graph, with the years at the left. The distant past is at the bottom.
- **People** are upright lines in the color of their sex. The dot is the birth. A short bar at the end is the death, and an open ring means that the person is probably still living.
- **A thick line** covers the years known from the tree. **A thin line** covers estimated years. The line of the Active Person, or of the person you point at, is heavier and has a ring.
- **Families** are squares at the year of the marriage, in the color of their family type, or of Divorced. Lines join each square to the partners in that year, and to each child at the birth.
- The double, dashed, dotted and bold lines mean the same as in Family Network. The **Legend** tab explains all of them, and has the colors of the people and of the family types.

![The Legend tab: the colors of the person nodes and family nodes, then the lines and marks](media/legend.png)

![From the side, the graph is a timeline](media/side.png)

## Estimated years
Many people have no recorded birth or death date. The gramplet places them with a simple estimate, only for the drawing. It never changes the tree.

- A missing birth is estimated from the closest relatives in the graph with dates: brothers and sisters, then partners, children, marriages and parents.
- A missing death is drawn 60 years after the birth, or later when a child or a marriage shows that the person lived longer.
- A missing marriage is placed one year before the first child, or else 25 years after the birth of the younger partner.
- A baptism or a burial, for example, stands in for a missing birth or death, as elsewhere in Gramps.

When nobody in the graph has a date, the decades are not shown.

## Settings
**Steps** sets how many families away the graph reaches: 1, 2 or 3. It starts at 1, because a larger graph is harder to read in three dimensions. The number is kept in `FamilyNetwork3D.ini` in the folder of this addon.

The graph stops adding families at a limit of 500 people and families together, and says so beside the counts. Rest the pointer on the counts to see how many people and families within the chosen steps are not shown. To change it, choose **View > Configure...** in the Families view, open the page of this gramplet, set **Limit of people and families** and press **Save**. A larger graph takes longer to draw: a progress bar takes the place of the counts meanwhile, and you can keep working in Gramps.

The colors of the people and of the family types are on the same page. **Reset** sets the colors and the limit back to the defaults, and **Use Preferences Colors** takes the background colors of Edit > Preferences > Colors.

![The Family Network 3D page of View > Configure: the colors, the limit and the buttons](media/configure.png)

The colors, the limit and the height of Details are shared with Family Network. A change in one gramplet is also used by the other, the next time it draws its graph.

## Privacy
The graph shows living people, with their names and years. Keep this in mind when you share a picture of it.

## Credits
- **Brian McCullough**, for the idea of a graph with the decades as an axis and each person as a line, and for the design of the controls.
- **Renée Schmidt ([RenTheRoot](https://github.com/rentheroot))**, for the look of the original network graph. See the credits of [Family Network](../FamilyNetwork/README.md).

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
