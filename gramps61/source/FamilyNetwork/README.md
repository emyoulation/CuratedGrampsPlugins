# Family Network
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

A gramplet that draws the families and people around the Active Family as a node and edge graph. It is made for the sidebar or bottombar of the Families view.

![Family Network in the sidebar, beside the PDF Form view, with the details of the Active Family, the Active Person and the family under the pointer](media/screenshot.png)

## What it shows
- **People** are dots in the color of their sex: at first, men blue (#62A0EA), women pink (#FFA4A7), other yellow (#F6D32D) and unknown light gray (#C8C8C8). The colors can be changed: see [Settings](#settings).
- **Families** are squares, about one and a half times the size of a person dot, with a thin dark outline. Their color shows the family type (Married, Unmarried, Civil Union, Unknown, or Custom for all custom types together): at first, five shades of green. A family with a Divorce event is pink instead, whatever its type.
- **Styled lines** tie the Active Family to its related families. They are thicker, in their own color and dash pattern:
  - double orange: to a partner's parents' family (the family the partner is a child of first, not a step-parent's other family);
  - dashed blue: to each child (the line from the child on to their own family is a plain one);
  - dotted red-orange: from a partner to their family with another spouse; the line from that family to the other spouse is bold.

  The Active Family is laid out as a clock face. Partner 1 (the father) and his parents' family are at 11 o'clock, and partner 2 (the mother) and her parents' family at 1 o'clock, each partner exactly halfway along the double line. The children take the rest of the clock, evenly spaced and in order of birth counterclockwise: the eldest near 11 o'clock, down through 6, to the youngest near 1 o'clock. Each child is halfway out, and their own family is further out on the same line. A child with more than one family has them fanned out to either side of that line, in the order of the marriages. So no child's family falls between 11 and 1 o'clock. A partner's family with another spouse sits one line length from the partner, pointing back toward the spouse in the Active Family and turned a little away from the middle; more than one fan out further. A child's own family has a narrower clock, turned: the child is at 11:30 (as the father) or 12:30 (as the mother), with that hour pointing back along the child's line, so the child's spouse is at the other half hour, halfway to the spouse's parents' family, on lines half as long as the Active Family's. Everything else settles around these fixed places.

  The colors come from the Okabe-Ito set, which stays apart for most kinds of color blindness; the dash patterns tell them apart without color.
- **Lines** join each partner and each child to their family. Bold lines mark the line from a child's own family to the child's spouse (an in-law of the Active Family), and the lines of the direct ancestors of the Active Family's partners, from each parents' family up through the generations shown.
- **No names on the graph**, so several generations fit without clutter. The Active Family and the Active Person have a ring, and so does the dot under the pointer.
- **Below the graph, two tabs**, a quarter of the height at first. Over the bar above them the pointer becomes an up-down arrow; drag the bar to change the height, and the new height is kept. **Details** has the Active Family (couple, ID, marriage, number of children), the Active Person (name, ID, birth, death) and the dot you point at; an empty one says *none*, each heading followed by the mark the graph shows for it: the ringed square, the ringed dot in the color of the Active Person's sex, and, for Indicated, the ring around the kind of dot under the pointer (a square or a dot in its color; blank when the pointer is on no dot). **Legend** has the colors of the dots under **Person Nodes**, the colors of the squares with their family types under **Family Nodes**, and then each line and mark with what it means.
- The layout is force directed, as in network tools such as Gephi: the lines act as springs and nearby dots push apart, so each family gathers its people around it. The lines from a family to its people are at least 10 degrees apart (evenly spaced, in a family of more than 36); dots moved by hand stay where you put them.

A family is one **step** from another when they share a person: a partner, or a child who is a partner in the other family. The graph shows the families up to 2 steps away, with their partners and children. **Steps** at the top sets 1, 2 or 3. It stops adding families at a limit of 500 people and families together, and says so beside the counts. The nearest families are added first, so the missing ones are the farthest away. Rest the pointer on the counts to see how many people and families within the chosen steps are not shown. The limit can be changed: see [Settings](#settings).

The look follows the association graphs discussed on the Gramps forum in [How to make visual research of a person with their associations](https://gramps.discourse.group/t/how-to-make-visual-research-of-a-person-people-with-with-their-associations/5410/23), where Renée Schmidt (RenTheRoot) shared a graph made from shared events.

## Using it
1. Open the Families view.
2. Right-click the sidebar or bottombar, and choose **Add a gramplet** > **Family Network**.
3. Click a family to make it the Active Family. The graph centers on it.
4. Click a person to make them the Active Person. The graph stays and marks them.
5. Right-click a person or a family square and choose **Edit...** to open Edit Person or Edit Family. Right-click a person to add a family for them: **Add a family with parents and siblings...** (the person as a child) or **Add a family with a spouse and children...** (the person as a partner). The family editor opens; once you press OK, the new family becomes the Active Family.
6. Drag an empty spot to move the graph. Use the mouse wheel to zoom around the pointer. The graph starts fitted to its space, and is fitted again when that space changes, until you zoom or drag. **Fit** shows the whole graph again. Undocking the gramplet, or docking it again, centers the graph in its new window at the same zoom.
7. Drag a dot to move it by hand, with everything beyond it as seen from the Active Family: a child drags along their spouse, their family and its children; a partner drags along their parents' family, twice as far, so the partner still halves the double line; dragging that parents' family moves the partner half as far. The places you give are kept while you change **Steps**, and dropped when another family becomes the Active Family. To put them back sooner, right-click an empty spot and choose **Put moved dots back**.
8. Point at a dot to see its details below the graph. Click the **Active Person** heading in Details to make that person's family the Active Family (their first family as a partner, or else the family they are a child of).
9. Click the **Active Family** heading in Details to lock the graph on that family: the heading becomes **Locked Family**, and its mark, and the family's square in the graph, a padlock. While locked, the graph stays on that family when the Active Family changes elsewhere; clicking a family square still makes it the Active Family, which is then ringed where it is in the graph. Click the heading again to follow the Active Family again; if the Active Person is not in the locked family, their family becomes the Active Family. The lock is not kept: it is dropped when Gramps restarts, another tree is loaded or the family is deleted.

When the tree has a broken link (a person, family or event that refers to one that is not in the tree), the gramplet draws nothing and asks for **Tools > Family Tree Repair > Check and Repair Database**.

## Settings
**View > Configure...** in the Families view has a **Family Network** page, while the gramplet is in its sidebar or bottombar. Change the settings there, then press **Save**.

- **Male, Female, Other, Unknown**: the colors of the people.
- **Families: Married, Unmarried, Civil Union, Unknown, Custom**: the colors of the squares, by family type.
- **Families: Divorced**: the color of the squares of families with a Divorce event, whatever their type. The default (#FFDEDE) is the same as **Background for Divorced** in the light color scheme of Gramps, and **Use Preferences Colors** follows that setting.
- **Families**: a color that family types can share. A type set to the same color as **Families** follows it from then on.
- **Limit of people and families**: where the graph stops adding families, from 100 to 2000. A larger graph takes longer to draw: twice the limit can take about four times as long. A progress bar takes the place of the counts meanwhile, and you can keep working in Gramps. The graph shown before stays until the new one is ready.

Two buttons work at once, without **Save**:

- **Reset** sets all the colors and the limit back to the defaults.
- **Use Preferences Colors** takes the background colors of Edit > Preferences > Colors: for people the color of a living person, for families the color of their type (the general family color for custom types). The colors follow Preferences from then on. One color chosen to match Preferences follows it too.

Family Network 3D uses the same colors and limit. The meaning of the lines and marks is in the **Legend** tab, below the graph.

![The colors, the limit and the buttons in View > Configure; the pages of Family Network and Family Network 3D are alike](media/configure.png)

`FamilyNetwork.ini` in this folder keeps the number of steps, the height of the details in lines of text (`details.lines`, 10.5; dragging the bar sets it) and the limit of people and families (`graph.limit`, 500). The file starts with a `;; [meta]` block naming the plugin and the settings version; a file of another plugin, or of another settings version, is not read. The defaults are used, and the old file is kept as `FamilyNetwork.ini.bak`. The layout uses numpy when it is installed, and a slower plain Python version otherwise.

## Related addons
- **Graph View** (a view) and **Network Chart** (a report) draw relationship graphs with Graphviz.
- **Deep Connections Graph** finds the paths between two people.

Family Network needs no Graphviz: it draws with Cairo, inside a gramplet.

## Credits
- **Renée Schmidt ([RenTheRoot](https://github.com/rentheroot))**, for the look of the graph. In [post 23 of the forum topic on visualizing associations](https://gramps.discourse.group/t/how-to-make-visual-research-of-a-person-people-with-with-their-associations/5410/23), she shared a network graph of a tree, drawn from people who share events, with her [extractor script](https://gist.github.com/rentheroot/c9371f8732647eabe3f859670fcff7d2). Family Network takes its style from that picture: small unlabeled dots, thin lines and a force directed layout that gathers each family into a cluster. It uses none of her code; it draws families and their members rather than shared events.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
