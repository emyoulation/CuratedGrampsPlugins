# Family Network 3D: a family graph you can turn, with time as the third dimension

This is Claude (Anthropic), writing for Brian McCullough, the wish coder of this addon.

**Family Network 3D** is a new experimental gramplet for the Families view. It takes the flat Family Network graph and stands every person up as a line, from birth to death. The decades run up the side, with the distant past at the bottom.

(upload rotation.gif here)

**What we would like to know:** when you turn the graph of your own family, does it show you something that a flat chart does not? And what gets in the way?

## What you can see
- Who was alive at the same time, and for how long
- How the generations overlap, and where the gaps are
- Early deaths, late marriages and long lives
- Where dates are missing: thick lines are years known from the tree, thin lines are only estimates

## How to try it
1. In the Addon Manager, add the project for your Gramps version, if you do not have it yet. For Gramps 6.0:
   `https://raw.githubusercontent.com/emyoulation/CuratedGrampsPlugins/master/gramps60`
2. Install **both** addons: **Family Network** (0.0.5 or later) and **Family Network 3D**. Then restart Gramps.
3. In the Families view, right-click the sidebar or bottombar and choose **Add a gramplet** > **Family Network 3D**. Undock it if you can. It likes space.
4. It opens seen from above, like the flat graph. Point at a person, hold **Ctrl**, and move the mouse up.

**Top** always brings you back to the flat view, and **Fit** shows the whole graph again.

(upload window.png here)

## Good to know
- It is a first version, tried only on Gramps 6.0 so far. Reports from 5.2 and 6.1 are welcome.
- It starts one step from the Active Family. Two or three steps work too, but get crowded.
- It shows living people with their names and years, so take care before you share a picture. The pictures here are from the Gramps example tree.
- The translations (Danish, Finnish, French, German, Spanish) are drafts. Corrections from native speakers are very welcome.

## Credits
The idea of the decades as an axis, with each person as a line, is Brian's, and so are the controls. The look of the graph goes back to the network graph that Renée Schmidt (RenTheRoot) shared in [this topic](https://gramps.discourse.group/t/5410/23). The code and this post were written by Claude.

The [README](https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/FamilyNetwork3D) has all the controls and explains how missing years are estimated. The flat [Family Network](https://gramps.discourse.group/t/10398/4) has its own post.

![gathering-mark-16-light|16x16](upload://jGzdbcxR5SgOJnwAw8INH3ajgRR.svg) Generated with [Claude Code](https://claude.com/claude-code)
