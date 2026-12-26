# PR1297 First Tree
<!-- undocked=false -->

# This addon is a field-test package of pull request #1297
[Gramps pull request #1297](https://github.com/gramps-project/gramps/pull/1297) by Serge Noiraud ([@SNoiraud](https://github.com/SNoiraud)): "Make an easy way to start gramps for novices"

The feature idea, the Novice Selection dialog and the example family come from that pull request, which grew out of the forum discussion [Novice user UX proposed solution](https://gramps.discourse.group/t/novice-user-ux-proposed-solution/1832). This addon repackages the work so that testers can try it in Gramps 5.2, 6.0 and 6.1 without patching Gramps core files. The pull request was closed in May 2026 because it was old, not because it was rejected. Please leave feedback in the forum.

A brand-new Family Tree is empty, so the Pedigree view and the other charts have nobody to show and no place to start. This addon gives a newcomer a first tree with a few people in it, so the charts have a person to build from.

---

## Using It
1. Open **Family Trees > Manage Family Trees...**
2. Click **First Time**, under **New**. The button is available only when there is no Family Tree yet, or one Family Tree with nobody in it.
3. In the **Novice Selection** dialog, keep or change the tree name.
4. Either click **Load a gedcom/gramps file?** and choose a file you already have, or leave the file empty to start with the example family.
5. Click **OK**. The tree is created, filled and opened.

The example family is "Me" with a father, a mother, a brother, a wife and a child, plus a few places. "Me" becomes the Home Person, so the Pedigree view starts there. Rename the people and add dates to make the tree your own.

The example family is the file `media/FirstTree.gramps` in the addon folder. To change it, import it into an empty Family Tree, edit it in Gramps, then export it as Gramps XML over that file.

### Example families in other languages
A translated example family is a separate file, named with a language code. For a French session, the first of these that exists is used: `media/locale/fr/FirstTree_fr.gramps` (or `FirstTree-fr.gramps`), `media/FirstTree_fr.gramps`, `media/FirstTree-fr.gramps`. A regional code such as `fr_CA` is checked before `fr`. This is the same lookup Markdown Utils uses for translated README files. When no file exists for the language, the English file is used.

## Changes from the pull request
* The button is added while Gramps runs. No Gramps core files are changed.
* The tree opens after the import, instead of staying in the list.
* A single tree with nobody in it is filled, instead of asking to remove it and retry.
* A file the user picked is never deleted. The pull request deleted it after the import.
* The "nobody in your tree" check also works when Gramps runs in another language.
* The dialog has margins, and a line explains what happens when no file is chosen.
* The example family is a Gramps XML file in the media folder instead of text inside the program.

## Assumptions I made
* The **First Time** button sits right under **New**. The pull request put it at the end of the button column.
* The folder text, the "Database path" hint and the "My database" default name are kept from the pull request, although the review questioned showing the path to newcomers.

## Outstanding issues
### Planned / not yet implemented
* **Move the feature out of the Family Trees manager.** The First Time button and its Novice Selection dialog are the wrong place for this. The Manage Family Trees dialog already confuses new users, and another button adds to its complexity. Because the button works only when no Family Tree exists (or one empty tree), it is hard to find, it is confusing when it is grayed out, and it is hard to test on a system that already has trees. A better home is still to be decided, for example a startup prompt like [PR2388 Example Tree Prompt](https://github.com/emyoulation/CuratedGrampsPlugins/blob/main/gramps61/source/PR2388/README.md), the Welcome Dashboard, or a What's Next step.

### Needs discussion
* Review comments from Nick Hall (July 2023): the dialog does not describe what will be added to the tree, it shows the database path to newcomers, and nothing says what to do next after the tree opens. The [What's Next](https://github.com/emyoulation/CuratedGrampsPlugins/blob/main/gramps61/source/WhatsNext/README.md) gramplet can cover the next steps.
* Overlap with [PR2388 Example Tree Prompt](https://github.com/emyoulation/CuratedGrampsPlugins/blob/main/gramps61/source/PR2388/README.md), which offers the sample tree at startup.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
