# Family Network
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

A gramplet that draws the families and people around the Active Family as a node and edge graph. It is made for the sidebar or bottombar of the Families view.

![Family Network in the sidebar, beside the PDF Form view, with the details of the Active Family, the Active Person and the family under the pointer](media/screenshot.png)

## What it shows
- **People** are dots in the color of their sex: women a clear red (#D7263D), men and unknown in the living border colors of Edit > Preferences > Colors, for everyone, since many color schemes make every dead person black. `colors.male`, `colors.female` and `colors.unknown` in `FamilyNetwork.ini` set them; an empty one uses the Preferences color.
- **Families** are neon green squares, about one and a half times the size of a person dot, with a thin dark outline.
- **Styled lines** tie the Active Family to its related families. They are thicker, in their own color and dash pattern:
  - double orange: to a partner's parents' family;
  - dashed blue: to each child (the line from the child on to their own family is a plain one);
  - dotted red-orange: from a partner to their family with another spouse; the line from that family to the other spouse is bold.

  The Active Family is laid out as a clock face. Partner 1 (the father) and his parents' family are at 11 o'clock, and partner 2 (the mother) and her parents' family at 1 o'clock, each partner exactly halfway along the double line. The children take the rest of the clock, evenly spaced and in order of birth counterclockwise: the eldest near 11 o'clock, down through 6, to the youngest near 1 o'clock. Each child is halfway out, and their own family is further out on the same line. A child with more than one family has them fanned out to either side of that line, in the order of the marriages. So no child's family falls between 11 and 1 o'clock. A partner's family with another spouse sits one line length from the partner, pointing back toward the spouse in the Active Family and turned a little away from the middle; more than one fan out further. Everything else settles around these fixed places. The clock applies to the Active Family only.

  The colors come from the Okabe-Ito set, which stays apart for most kinds of color blindness; the dash patterns tell them apart without color.
- **Lines** join each partner and each child to their family. Bold lines mark the line from a child's own family to the child's spouse (an in-law of the Active Family), and the lines of the direct ancestors of the Active Family's partners, from each parents' family up through the generations shown.
- **No names on the graph**, so several generations fit without clutter. The Active Family and the Active Person have a ring, and so does the dot under the pointer.
- **Details below the graph**, a quarter of the height at first; drag the bar between them to change it, and the new share is kept: the Active Family (couple, ID, marriage, number of children), the Active Person (name, ID, birth, death) and the dot you point at.
- The layout is force directed, as in network tools such as Gephi: the lines act as springs and nearby dots push apart, so each family gathers its people around it.

A family is one **step** from another when they share a person: a partner, or a child who is a partner in the other family. The graph shows the families up to 2 steps away, with their partners and children. **Steps** at the top sets 1, 2 or 3. It stops adding families at 500 people and families, and says so.

The look follows the association graphs discussed on the Gramps forum in [How to make visual research of a person with their associations](https://gramps.discourse.group/t/how-to-make-visual-research-of-a-person-people-with-with-their-associations/5410/23), where Renee Schmidt (RenTheRoot) shared a graph made from shared events.

## Using it
1. Open the Families view.
2. Right-click the sidebar or bottombar, and choose **Add a gramplet** > **Family Network**.
3. Click a family to make it the Active Family. The graph centers on it.
4. Click a person to make them the Active Person. The graph stays and marks them.
5. Drag to move the graph. Use the mouse wheel to zoom around the pointer. **Fit** shows the whole graph again.
6. Point at a dot to see its details below the graph.

## Settings
**View > Configure...** in the Families view has a **Family Network** page, while the gramplet is in its sidebar or bottombar. Choose the colors of the Male, Female and Unknown or other sex dots and of the Families squares there, then press **Save**. Unknown or other is for a person whose sex in the tree is Unknown or Other. Below the colors, the page has the legend: a drawn sample of each kind of line and of the ring, with what it means. A person color set to the same color as Edit > Preferences > Colors follows Preferences from then on.

![The Family Network page of View > Configure: the four colors and the legend](media/configure.png)

`FamilyNetwork.ini` in this folder keeps the number of steps, the height of the details in lines of text (`details.lines`, 10.5; dragging the bar sets it) and the limit (`graph.limit`, 500). The file starts with a `;; [meta]` block naming the plugin and the settings version; a file of another plugin, or of a newer version, is not read and not saved over, and the defaults are used. The layout uses numpy when it is installed, and a slower plain Python version otherwise.

## Related addons
- **Graph View** (a view) and **Network Chart** (a report) draw relationship graphs with Graphviz.
- **Deep Connections Graph** finds the paths between two people.

Family Network needs no Graphviz: it draws with Cairo, inside a gramplet.

## Credits
- **Renee Schmidt ([RenTheRoot](https://github.com/rentheroot))**, for the look of the graph. In [post 23 of the forum topic on visualizing associations](https://gramps.discourse.group/t/how-to-make-visual-research-of-a-person-people-with-with-their-associations/5410/23), she shared a network graph of a tree, drawn from people who share events, with her [extractor script](https://gist.github.com/rentheroot/c9371f8732647eabe3f859670fcff7d2). Family Network takes its style from that picture: small unlabeled dots, thin lines and a force directed layout that gathers each family into a cluster. It uses none of her code; it draws families and their members rather than shared events.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
