# What's Next? - Changelog

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md) ● [SEEDED_ADDONS.md](SEEDED_ADDONS.md) ● [CORE_MIGRATION.md](CORE_MIGRATION.md)

All notable differences between this addon and the built-in "What's Next" gramplet in Gramps.

Baseline for comparison: the built-in "What's Next" gramplet, version 1.0.0. Its registration is in [gramplet.gpr.py](https://github.com/gramps-project/gramps/blob/e9c09a44791def6a6b81079dc7f8cbe8c7e69cc0/gramps/plugins/gramplet/gramplet.gpr.py#L434-L448), and its source file is [whatsnext.py on maintenance/gramps61](https://github.com/gramps-project/gramps/blob/maintenance/gramps61/gramps/plugins/gramplet/whatsnext.py). The `maintenance/gramps52` copy, also registered as 1.0.0, has the same behavior.

## [2.0.0]
Every change listed here is measured against the built-in gramplet, version 1.0.0.

### Added
- Guidance when no Family Tree is loaded, with steps for creating or loading a tree, or importing a Gramps backup or a GEDCOM file. When Import works with no tree loaded (the Import With No Tree change), the step to create an empty tree first is left out. The built-in gramplet shows only "No Family Tree loaded."
- Guidance when the tree contains no people, with steps for adding a family or importing people. The built-in gramplet shows "No Home Person set." instead.
- Guidance when no Home Person is set, with steps for setting one. The built-in gramplet shows only "No Home Person set."
- A first line naming the Home Person, so the starting point of the search is visible.
- A 👣 suggested next step under every reported Person or Family, for each kind of problem: a missing name, a missing Birth, Death or Marriage event, an event without a full date or a place, an unknown relationship type, and a missing partner, father, mother or parent family. Each step is shown once per line.
- A "Show suggested 👣 Next Steps" option, on by default, that turns the guidance and the 👣 suggestions off for a shorter list.
- An option for every test: 18 check boxes in two columns to the right of the other options, under the headings People, Families, Relationships and Events (headings that Gramps already translates).
- A "Missing Death event" test, which reports a person without a Death event only when Gramps judges that the person is no longer alive (the same "probably alive" check that Gramps uses elsewhere, with the limits set in Preferences).
- A "Report a missing parent family" test, on by default.
- Three tags that shape the list, each applied to a Person or a Family. Complete and Ignore hide the object from the list, while the search still travels through it to reach relatives. Prune hides the object and the search does not travel through it. Each of the three must be a different tag.
- A menu on a right-click over any shown Person or Family: "Review" opens the editor, three items tag that one object as Complete, Ignore or Prune, and "Organize Tags" opens the tag organizer. A right-click anywhere else keeps the usual Copy and Select All menu, with "Organize Tags" added at the bottom.
- Default tags, created at the top of the tag list the first time one is needed if none has been chosen: "Completed" (grey), "Ignored" (pale grey) and "Pruned" (dark amber). The created tag is then remembered as the chosen tag.
- The Complete, Ignore and Prune tags are chosen separately for each Family Tree, since tags belong to a tree.
- A Help button at the lower left. It shows a larger color icon when the MarkdownUtils addon is installed, and a plain text button otherwise. It is hidden while the gramplet is collapsed on the Dashboard or undocked.
- A background search. The list is built a little at a time, so a large tree no longer freezes the window, and a new refresh replaces a search that has not finished.
- Refreshes when an event is added, changed or deleted, and when a tag is added, changed or deleted, so fixing a date or deleting a tag updates the list at once.
- A small gap above each reported Person or Family, so it and its 👣 suggested next steps read as one group. The gap is about 60% of a line, measured from the font of the gramplet.
- A short tooltip for every option, shown over both the label and the control.
- A settings file, `WhatsNext.ini`, in the folder of the addon. It holds the tags and the newer options, with a `[meta]` block (plugin id and schema version) kept as `;;` comment lines at the top. A file written by a newer version is used but never saved over, and a file without the block is replaced with fresh settings.
- Unit tests in `test/whatsnext_test.py` (44 tests, Python `unittest`): the settings file and its meta block, the date descriptions, the checks of people and families, the tag rules, the guidance text and the option tables.

### Changed
- Problem descriptions are reworded to read as complete sentences.
- Dates are described more exactly. A range, a span, "before", "after" or "about", or a date marked as estimated or calculated, is reported as "date inexact". A date that Gramps could only keep as text is reported as "date is text only". "Date incomplete" means a single date without its day or month.
- Option labels are shorter: "Minimum number of items to display" is now "Search Quota", and "Descendant generations per ancestor generation" is now "Depth per loop".
- The default "Depth per loop" is lowered from 2 to 1, and the default "Pause search expansion" is raised from 1 to 5, so the search stays closer to direct ancestors for longer.
- The search reads the preferred Birth and Death events of a Person, rather than every event of every Person, so it does less database work on a large tree.
- Each refresh clears the clickable links of the previous list, so moving the mouse over the list does not grow slower over the life of the session.
- The default height is raised from 230 to 300 pixels, to make room for the button row.
- The help link points to the folder of the addon in the CuratedGrampsPlugins collection, rather than the Gramps wiki page of the built-in gramplets.
- Translations use the addon translator. Strings that Gramps already translates keep their core translations, and new strings can be translated in the consolidated addon catalog.
- The registration is limited to Gramps 5.2.0 through 6.2.0, using `VERSION_TUPLE` and `major_version` from `gramps.version`. It keeps the id, name, description and title of the built-in gramplet, so the addon replaces it: a Dashboard or gramplet bar that showed the built-in gramplet shows this one after a restart.

### Fixed
- A person with no Birth and no Death event is no longer listed as "Birth event missing., Death event missing.", with doubled punctuation.

## Earlier versions
The addon was tested as "Beta What's Next?" (folder `Betawhatsnext`), in versions 0.1.11 and 0.2.0, registered beside the built-in gramplet under its own id. Version 1.1.0 was the first release under the id of the built-in gramplet. Version 2.0.0 has the same behavior as 1.1.0. Its number marks the first release measured against the built-in gramplet rather than against the beta versions.

A gramplet added under the old "Beta What's Next?" name must be added again as "What's Next?", with its tags and options chosen again. Settings of the beta versions are not carried over. Remove an old `Betawhatsnext` folder after installing.

## Outstanding issues
### Planned, not yet implemented
- The data integrity tests from the [Verify the Data](https://github.com/gramps-project/gramps/blob/maintenance/gramps61/gramps/plugins/tool/verify.py) tool are to be offered as further options, so one gramplet can report the same concerns.

### Needs discussion
- A "Use fallback events" option: when a person has no Birth event but has a Baptism or Christening event (or no Death event but a Burial or Cremation event), whether to accept the fallback event instead of reporting the missing one, and check its date and place instead, as Gramps does when it shows dates.
- A clearer interface for tagging every shown object at once, to replace the hidden batch buttons.
- Whether a batch "Complete" should tag every shown object, or only the shown objects that have no remaining finding, since marking an object Complete is a claim that its gaps will never be filled.

### Beyond scope
- Moving the Search Quota and the two loop controls into `WhatsNext.ini`. For now they stay with each placed gramplet in the Dashboard or gramplet bar, as in the built-in gramplet, while the tags and the newer options are kept in `WhatsNext.ini`.
- Removing the saved tags of a Family Tree that has been deleted. Its entry stays in `WhatsNext.ini`, where it is harmless.
