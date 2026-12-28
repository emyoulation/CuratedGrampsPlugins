# PR Gedcom changelog

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

Changes made to the forked baselines. Each baseline links to the branch it was taken from.

## 0.1.2

- GEDZIP (.gdz) imports keep each sidecar file, such as `photo.jpg.xmp`, with its media file. It goes to the same folder and takes the same name, also when the photo is renamed or is already in the tree. Before, sidecar files went into the `unlinked` folder.
- Fixed: a GEDCOM 5.5.1 export removed the commas from a place that has no type and holds a whole place line in its name, so "Thornton, Yorkshire, England" became "Thornton Yorkshire England".
- Fixed: a GEDCOM 7 export failed when a person had an LDS sealing, or other data kept from an import, with an empty link or a link to a record that is not in the export. The link is now written as `@VOID@`.

## 0.1.1

- Fixed: the addon could not be installed from the addon list. Gramps showed only "The following addons had errors". The name of the download had a space in it, which Gramps cannot open.
- The addon folder is now `PR_Gedcom` instead of `PR Gedcom`. If you copied the old folder into the plugins folder by hand, move your `.ini` file from it, if there is one, to the new folder, and delete the old folder.
- A help link, which opens the addon folder on GitHub.

## 0.1.0

### From David Straub, gramps-gedcom7

Baseline: [gramps-gedcom7](https://github.com/DavidMStraub/gramps-gedcom7/tree/main) 0.6.1, branch main at [b5331c2](https://github.com/DavidMStraub/gramps-gedcom7/commit/b5331c243ca96d706799c28f78ae8fc3363fa1e6). Used as a library from the plugins `lib` folder; none of its files were changed.

- Connected to the Gramps Import dialog and Export Assistant for the first time: [import_gedcom and import_gedzip](https://github.com/DavidMStraub/gramps-gedcom7/blob/main/gramps_gedcom7/importer.py) for .ged and .gdz files, and the [exporter](https://github.com/DavidMStraub/gramps-gedcom7/blob/main/gramps_gedcom7/export/exporter.py) for the 7.0 choice in the export options.
- The export now uses the tree as filtered by the export options (people filter, privacy, living people), which the library itself does not offer.
- The FORM written under every PLAC is reduced to one file-wide FORM in the header (HEAD.PLAC.FORM), the most common one, plus a FORM for each place that differs. With **Write place types** off, no FORM is written.
- On import, place type names the library does not know (Township, Continent and the like) are kept as custom place types instead of Unknown. This replaces [_map_place_type](https://github.com/DavidMStraub/gramps-gedcom7/blob/main/gramps_gedcom7/event.py) in memory.
- The import shows a progress bar and a report of what was not imported. The export reports what was not written, and a dataset that fails validation gives an error message instead of a broken file.

### From Gramps 6.0.8, GEDCOM 5.5.1 import

Baselines: [importgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/importer/importgedcom.py), [libgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/lib/libgedcom.py) and [libplaceimport.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/lib/libplaceimport.py), branch [maintenance/gramps60](https://github.com/gramps-project/gramps/tree/maintenance/gramps60).

- The import reads the GEDCOM version in the file header and sends GEDCOM 7 files to gramps-gedcom7.
- PLAC FORM, file-wide and for one PLAC, is now applied at any depth. The seven fixed location levels of libplaceimport.py are replaced, so every level becomes a place, enclosed by the next.
- FORM type names Gramps does not know are kept as custom place types instead of being dropped.
- A place with more or fewer names than its FORM is lined up from the largest place down, instead of the FORM being ignored.
- Fixed: with an unknown type name at the first level, the name of the place itself was lost (for example "Hickory" in "Hickory, Lawrence, Pennsylvania" with a FORM starting "Township").
- Fixed: a place read a second time was matched against the FORM again by its shortened name, which could give it the wrong type and drop its enclosing places.
- A place the file names by itself is reused as the enclosing place of longer place names, instead of a second copy being made.
- Fixed: FORM, MAP, NOTE and SOUR under the PLAC of an LDS ordinance were skipped. They are now read as for event places.
- Ancestry `UID` and MyHeritage `_UPD` lines now become attributes instead of events ([forum](https://gramps.discourse.group/t/gedcom-related-reports-on-mantis/3441)).
- Fixed: a free-form ADDR line was dropped when CITY or STAE was given without ADR1. The parts missing from the structured address are now kept as the street ([forum](https://gramps.discourse.group/t/address-not-imported-correctly/6184)).
- Postal code words in a FORM (zip code, post code) set the code of the place instead of making a level.

### From Gramps 6.0.8, GEDCOM 5.5.1 export

Baseline: [exportgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/export/exportgedcom.py), branch maintenance/gramps60.

- Place types are written as PLAC FORM: the types most event places use once in the header, and a FORM under each PLAC that differs. A place with no known types gets no FORM, unless the header FORM would otherwise apply to it.
- PLAC names and FORM follow the place format chosen in Preferences, level by level, so a format with fewer levels still exports fewer names.
- A comma inside a place name is written as a space, so that the names stay in line with the FORM.
- The export options add a **GEDCOM version** choice (5.5.1 or 7.0) and a **Write place types (PLAC FORM)** check box, remembered in `PR Gedcom.ini`.

### New in PR Gedcom

- GEDZIP import does not duplicate media: files with the checksum of a media object already in the tree, and web links already in the tree, use that media object. A second import of the same archive uses the same folder and skips identical files. GEDZIP keeps the archive's paths.
- GEDCOM 7 import gives a new ID to a record whose ID the tree already has, instead of a duplicate ID.
- Imports set a change date only from the file's `CHAN`. Objects with none keep no change date instead of the import time, and exports write no `CHAN` for them. Gramps lists such objects as last changed in 1970.
- A GEDCOM 5.5.1 import keeps the file's record IDs (I1, S1) where they are free, instead of renumbering them to the Gramps ID formats.
- The export header names Gramps with the PR Gedcom addon, in GEDCOM 7 as in 5.5.1, instead of gramps-gedcom7.
- GEDCOM 7 export no longer adds `SEX U` for an unknown sex or `QUAY 2` for Normal confidence, which the file imported never said.
- Standard GEDCOM forms where they exist: a FamilySearch ID (_FSFTID) is written as EXID with the registered FamilySearch type in GEDCOM 7, and a source medium from _MEDI goes under the call number of the repository link. GEDCOM 5.5.1 exports keep the extension tags for the programs that wrote them.
- Exports write the data the importer did not read back as its GEDCOM lines, in the place it came from, in 5.5.1 and 7. Attributes named for an extension tag, such as _FSFTID, _MEDI and _APID, are written as that tag instead of a FACT; _UID becomes the GEDCOM 7 UID.
- Each import adds a private citation of the source "PR Gedcom importer", with the date and the file path, and a private note under it with the consolidated report, linking to the objects it names. Every import uses the same source and adds a new citation.
- With **Add default source on GEDCOM import** checked in Preferences, imported people, families and media objects that have no citation get the import citation, in place of the separate "Import from GEDCOM" source of the built-in importer. This works for GEDCOM 5.5.1 and 7. Feature request [0014420](https://gramps-project.org/bugs/view.php?id=14420) asks for this option to apply to every importer in Gramps.
- GEDCOM 7 import applies the **Add tag on import** preference, which gramps-gedcom7 did not. The tag and the citation do not change the change dates.
- GEDCOM 7 import marks each person's birth and death events, which gramps-gedcom7 left unmarked.
- The GEDCOM 7 export report opens on top of the Export Assistant, with selectable text and a Copy button. It is also saved beside the export and logged.
- Lines under a source extension such as _MEDI stay under it through import and export.
- GEDZIP import extracts the media files, which gramps-gedcom7 leaves in the archive, with the same choices as Package Import Options: as packed, into matching folders, or Tree Data only. Files no media object uses go into an `unlinked` folder.
- Data the importer does not read is kept as attributes of type "GEDCOM <tag>", with the GEDCOM lines as written as their value, for both GEDCOM 5.5.1 and GEDCOM 7. Gramps 6.0 put it in "GEDCOM import" notes (5.5.1) or dropped it (gramps-gedcom7 reports it only). The note remains for objects that cannot hold attributes.
- **PR Gedcom: hide the built-in GEDCOM** hides the built-in GEDCOM importer and exporter while the PR Gedcom ones are registered and not hidden in the Plugin Manager.
- `--debug=.PRGedcom` logs which version each import and export used.
- `PR Gedcom.ini` starts with a commented meta block (plugin id and settings schema version). A file without it, or from another schema version, is set aside as `PR Gedcom.ini.bak` and the defaults are used.

## Outstanding issues

### Planned / not yet implemented

- More safety checks for files that come from someone else. Details: [SECURITY_TODO.md](SECURITY_TODO.md) (a working file of the developer, not included in the download).
- GEDZIP export, with the sidecar files of the media.

### Needs discussion

- GEDCOM 5.5.1 allows no value on `EVEN`, but Gramps writes the event description there (`1 EVEN <description>`), and validators report it ([forum](https://gramps.discourse.group/t/gedcom-5-5-1-compliance-gedcom-export-warnings/3135)). Writing the description as a NOTE would meet the standard, but the description would come back as a note after a 5.5.1 export and import. GEDCOM 7 keeps it either way.
- PLAC names over 120 characters are continued with CONC, which GEDCOM 5.5.1 does not allow under PLAC. This is unchanged from Gramps.
- Whether a file with no FORM should still have its places split into a hierarchy, as gramps-gedcom7 does for GEDCOM 7.
- Attributes that GEDCOM has no place for, such as a custom attribute on a source or media object, are left out and listed in the export report. They could be written as an extension structure shaped like FACT (`1 _FACT Cloth` / `2 TYPE Book Cover Type`), which keeps the name and value apart and comes back exactly, or as a NOTE (`Book Cover Type: Cloth`), which other programs show but which comes back as a note. Held back: PR Gedcom keeps to GEDCOM, and a new extension tag is a last resort.

### Beyond scope

- GEDCOM 7 export follows the first "enclosed by" link of each place and ignores the dates on those links. That belongs to [gramps-gedcom7](https://github.com/DavidMStraub/gramps-gedcom7).
- GEDCOM-L place records (`_LOC`), raised on the [forum](https://gramps.discourse.group/t/plac-type-orte-art/10069).

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
