# PR Gedcom

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

GEDCOM import and export for Gramps 6.0 that handles both GEDCOM 5.5.1 and GEDCOM 7, and that carries place types between programs with the PLAC FORM structure. It is a fork of the Gramps 6.0 GEDCOM importer and exporter, joined with the GEDCOM 7 library by David Straub. While it is installed, it takes the place of the built-in GEDCOM entries.

![the GEDCOM export options, with the GEDCOM version and place type choices](media/screenshot.png)

## What it adds

- **GEDCOM 7 import.** A .ged file is read as GEDCOM 7 or GEDCOM 5.5.1 according to the version stated in its header. There is nothing to choose.
- **GEDZIP import.** A .gdz archive (a GEDCOM 7 file with its media files) can be imported.
- **GEDCOM 7 export.** The export options have a **GEDCOM version** choice: 5.5.1 or 7.0.
- **Place types in both directions.** Export writes the place types (City, County, State and so on) as PLAC FORM. Import reads them back and rebuilds the place hierarchy, at any depth, with each place type.
- **Fixes to 5.5.1 import** reported on the Gramps forum. See [Fixes](#fixes-to-gedcom-551-import).

## Baselines

PR Gedcom started from these versions. The [CHANGELOG](CHANGELOG.md) lists every change made to them.

| Baseline | Version | Used for |
|---|---|---|
| Gramps [importgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/importer/importgedcom.py) | 6.0.8, branch [maintenance/gramps60](https://github.com/gramps-project/gramps/tree/maintenance/gramps60) | GEDCOM 5.5.1 import, entry point |
| Gramps [libgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/lib/libgedcom.py) | 6.0.8, branch maintenance/gramps60 | GEDCOM 5.5.1 parser |
| Gramps [libplaceimport.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/lib/libplaceimport.py) | 6.0.8, branch maintenance/gramps60 | replaced: place hierarchy building |
| Gramps [exportgedcom.py](https://github.com/gramps-project/gramps/blob/maintenance/gramps60/gramps/plugins/export/exportgedcom.py) | 6.0.8, branch maintenance/gramps60 | GEDCOM 5.5.1 export |
| David Straub, [gramps-gedcom7](https://github.com/DavidMStraub/gramps-gedcom7/tree/main) | 0.6.1, branch main at [b5331c2](https://github.com/DavidMStraub/gramps-gedcom7/commit/b5331c243ca96d706799c28f78ae8fc3363fa1e6) | GEDCOM 7 import and export, used as a library |

The Gramps files were copied into the addon and changed there; the original copies are kept in the hidden `.core` folder for comparison. The gramps-gedcom7 library is used as it is, from the Gramps plugins `lib` folder. PR Gedcom only wraps it.

## Installing

1. Copy the `PR_Gedcom` folder into the Gramps plugins folder.
2. Install the GEDCOM 7 library into the plugins `lib` folder: `pip3 install --target ~/.local/share/gramps/gramps60/plugins/lib --no-deps gramps-gedcom7==0.6.1 gedcom7==1.4.0`
3. Restart Gramps.

Without the library, GEDCOM 5.5.1 import and export work as usual, and a GEDCOM 7 file gives a message saying the library could not be loaded.

## Importing

Use **Family Trees > Import…** and choose the file as usual.

- A file whose header says `2 VERS 7.0` (or any 7.x) is read by gramps-gedcom7.
- Any other .ged file is read by the PR Gedcom 5.5.1 parser.
- A .gdz file is read by gramps-gedcom7 as a GEDZIP archive.

Records keep the change date of their `CHAN` in the file. A record with no `CHAN`, and anything that is not a record in GEDCOM, such as an event, gets no change date, instead of the time of the import. Gramps shows that as the earliest date it can (1970 or the last day of 1969), and exports write no `CHAN` for it, so a sync compares only the dates the file really has. This holds when the Gramps preferences add a tag or a default source to each imported object: adding them does not change the dates.

Records keep the IDs the file gives them, such as I1 or S1, so that a file sent back to the program that made it still matches. Only an ID already used in the tree is replaced with a new one.

## GEDZIP media files

A GEDZIP archive holds a GEDCOM 7 file and the media files it names. Before importing one, PR Gedcom asks how the media files should be handled, with the same dialog as the [Package Import Options](../PackageImportOptions/README.md) addon for Gramps packages:

- **Tree Data and media, as packed:** the files go into one new folder named after the archive, such as `Smith.gdz.media`, in the base media path, with the paths the archive gives them. When the tree has no media yet, that folder becomes the base media path, so each media object keeps the archive's path, such as `photos/a.jpg`.
- **Tree Data and media, into matching folders:** each file goes into the folder with the same path under the base media path, when that folder exists. Identical files are skipped. For a different file with the same name you choose Keep, Overwrite or Rename, before anything is extracted. Files with no matching folder go into the new folder.
- **Tree Data only:** no files are extracted.

A file that is the same (md5 checksum) as a media object already in the tree is not extracted again, and no new media object is made for it: the imported records link to the media object already there. A web link already in the tree is used the same way. Importing the same archive again uses the same folder, not a `(2)` folder: identical files are skipped, and for a different file with the same name you choose Keep, Overwrite or Rename.

**Sidecar files.** A sidecar file, such as `photo.jpg.xmp`, holds details that another program saved about a photo. It stays with its media file: it goes to the same folder, and takes the same name if the photo is renamed or is already in the tree. If you keep a different photo that has the same name, the sidecar file is not extracted. If the photo is the same but a different sidecar file is already beside it, you choose Keep or Overwrite. The [Package Import Options](../PackageImportOptions/README.md#sidecar-files) README lists the file names that are recognized.

Other files in the archive that no media object uses go into an `unlinked` folder inside that folder. Web links stay links. As for packages, the base media path is set when the tree had no media (the import record note gives the old and the new path), every media object is checked for its file, the folder is added to the file selector bookmarks, and a summary is shown. The last choice is remembered, and used on the command line.

The media code is in `PRGedcomMedia.py`. [Package Import Options](../PackageImportOptions/README.md) has the same file as `PackageImportMedia.py`, so that each addon installs on its own.

## Exporting

Use **Family Trees > Export…** and choose **GEDCOM 5.5.1 or 7**. Below the usual filters and privacy choices:

- **GEDCOM version:** 5.5.1 or 7.0.
- **Write place types (PLAC FORM):** on by default.

The header names Gramps, with the PR Gedcom addon, as the program that wrote the file. A GEDCOM 7 export, like a 5.5.1 export, writes no `SEX` for a person whose sex Gramps does not know, and no `QUAY` for a citation of Gramps' default confidence, Normal.

When a GEDCOM 7 export leaves something out because GEDCOM 7 has no place for it, a report window lists each item. The text can be selected, and **Copy** puts the whole list on the clipboard. The same list is saved beside the export, as `<name>-not-written.txt`, and it goes to the terminal when Gramps runs with `--debug=.PRGedcom`.

![the list of things a GEDCOM 7 export did not write](media/NotWritten.png)

The choices are remembered in `PR Gedcom.ini` in the addon folder. An export from the command line uses the remembered choices. A settings file from an incompatible version of the addon is not read: the default choices are used, and the old file is kept as `PR Gedcom.ini.bak`.

## Place types (PLAC FORM)

A GEDCOM place is one line of names separated by commas, from the smallest place to the largest. The FORM structure says what each of those names is:

```
1 PLAC
2 FORM City, County, State, Country
...
2 PLAC Gainesville, Llano, TX, USA
...
2 PLAC Hickory, Lawrence, Pennsylvania, USA, North America
3 FORM Township, County, State, Country, Continent
```

### Export

- The place types that most event places use are written once, in the file header.
- A place whose types differ gets its own FORM, under its PLAC.
- In GEDCOM 5.5.1, the place names follow the place format chosen in Preferences. A format with fewer levels writes fewer names, with the matching types. So the zero-level format suggested in [0012938](https://gramps-project.org/bugs/view.php?id=12938), which exports only the place name, still works.
- In GEDCOM 7, gramps-gedcom7 always writes the whole hierarchy. PR Gedcom moves its most common FORM into the header.
- A comma inside the name of a place that has a type, such as the city "Washington, D.C.", becomes a space, because a comma would shift every name after it against the FORM. If the place has no type, its name is taken as a whole place line, such as "Thornton, Yorkshire, England", and keeps its commas.

### Import

- The FORM in the file header applies to every place. A FORM under one PLAC applies to that place only.
- Every level becomes a place, enclosed by the next one, at any depth.
- Type names Gramps does not know, such as Township or Continent, are kept as custom place types, so they survive a round trip.
- When a place has more or fewer names than the FORM has types, they are lined up from the largest place down. The smaller places without a type get the Unknown type.
- A place that the file names by itself is reused as the enclosing place of smaller places, so "Logan, Cache, Utah, USA" is one place, whether it was an event place or only part of a longer place name.
- When a file has no FORM, places are imported as single places with the whole line as their name, as Gramps does now.

## Data the importer does not read

Lines that Gramps does not understand, such as extension tags from other programs, are kept as **attributes**, so that they can be processed later, by hand or by a tool. This applies to GEDCOM 5.5.1 and GEDCOM 7 files.

- The attribute type is "GEDCOM " followed by the tag, for example **GEDCOM _MILT**.
- The value is the GEDCOM lines as they are in the file, with their level numbers and everything under them.
- In GEDCOM 5.5.1, the attribute goes on the object being read: the event, citation, media object, source, family or person.
- In GEDCOM 7, it goes on the person, family, source or media object of the record, and the value starts with the lines leading to it, such as `1 BIRT` above `2 _AGNC County clerk`.
- Where the object can hold no attributes (a place, a repository, a note or the file header), the lines go into a note of type "GEDCOM import", as Gramps does now.
- All of them are still listed in the import report.

Exports write these attributes back as the GEDCOM lines they hold, in the place they came from, in GEDCOM 5.5.1 and in GEDCOM 7, so the data survives a round trip. Attributes named for an extension tag, such as **_APID** on a citation, are written as that tag rather than as a FACT, so that a file can go back to the program that made it. Where GEDCOM has a standard form, that is used as well:

- A FamilySearch person ID, **_FSFTID**, is written as `_FSFTID` in GEDCOM 5.5.1, which Ancestry reads, and as `EXID` with the registered type `https://gedcom.io/exid-type/FamilySearch-PersonId` in GEDCOM 7. Both are imported as the `_FSFTID` attribute.
- A source medium that Ancestry writes as **_MEDI** on the source is also set on the source's repository links, and so written in the standard place, `MEDI` under the call number (`REPO` > `CALN` > `MEDI`). GEDCOM 5.5.1 exports keep the `_MEDI` line too. GEDCOM 7 exports write `_MEDI` only for a source with no call number, where GEDCOM has no place for it.
- `_UID` is written as `UID` in GEDCOM 7.

## A record of each import

Each import adds a citation of the source **PR Gedcom importer**, dated the day of the import, with the path of the file as its Volume/Page. Every import uses the same source and adds a new citation. Under the citation, a note of type "Import report" holds the consolidated report: the file, the date, the GEDCOM version, the number of new objects of each kind, every problem the importer reported, and the objects that kept unread data. Each object it names is a link: Ctrl-click it in the note editor to open the object.

The source, the citation and the note are private, so an export with **Do not include records marked private** leaves them out.

When **Add default source on GEDCOM import** is checked in **Preferences > Import**, this citation is added to each imported person, family and media object that has no citation of its own. The separate "Import from GEDCOM" source of the built-in importer is not made. The [Package Import Options](../PackageImportOptions/README.md) addon does the same for `.gramps` and `.gpkg` imports. Feature request [0014420](https://gramps-project.org/bugs/view.php?id=14420) asks for this option to apply to every importer in Gramps.

## Births and deaths in GEDCOM 7 imports

The GEDCOM 7 library does not mark which event is a person's birth or death, so Gramps showed no birth or death date. PR Gedcom marks the first Birth and the first Death in which the person is the primary participant, as Gramps itself does.

## Fixes to GEDCOM 5.5.1 import

These problems were reported on the [Gramps forum](https://gramps.discourse.group/) and checked against Gramps 6.0.8:

| Problem | Fix |
|---|---|
| Place types were lost on export ([forum](https://gramps.discourse.group/t/plac-type-orte-art/10069)) | PLAC FORM, as above |
| A FORM with unknown type names, or a different number of levels, dropped the hierarchy or lost the name of the place itself | Every level is kept |
| FORM and the lines under the PLAC of an LDS ordinance were skipped | Read as for event places |
| Ancestry `UID` and MyHeritage `_UPD` lines became events ([forum](https://gramps.discourse.group/t/gedcom-related-reports-on-mantis/3441)) | They become attributes, as `_UID` already did |
| A free-form ADDR line was lost when CITY or STAE was given without ADR1 ([forum](https://gramps.discourse.group/t/address-not-imported-correctly/6184)) | The parts missing from the structured address are kept as the street |

Two other reports were checked and left as they are: Gramps 6.0.8 already writes `2 TYPE birth` for birth names ([forum](https://gramps.discourse.group/t/distinguish-birth-and-married-names-in-ged-file/815)), and HUSB and WIFE for unmarried parents are what the GEDCOM standard asks for ([forum](https://gramps.discourse.group/t/unmarried-parents-in-gedcom/9183)).

## The built-in GEDCOM entries

Gramps opens a file with the first importer that accepts its extension, and the built-in GEDCOM importer comes first. So PR Gedcom includes a small plugin, **PR Gedcom: hide the built-in GEDCOM**, that hides the built-in GEDCOM importer and exporter while the PR Gedcom ones are registered. This covers the Import dialog, the Export Assistant, the Family Trees manager and the command line.

![the export formats, with one entry for GEDCOM 5.5.1 or 7](media/importformatselection.png)

To get the built-in entries back, disable that plugin in **Help > Plugin Manager** and restart Gramps.

## Limits

- GEDCOM 7 export follows the first "enclosed by" link of each place and ignores the dates on those links.
- There is no GEDZIP export.
- In GEDCOM 5.5.1, an event of a type GEDCOM does not name is written as `1 EVEN <description>`. GEDCOM 5.5.1 allows no value on EVEN, so validators report it. Whether to move the description into a NOTE is still being decided. See the [CHANGELOG](CHANGELOG.md#outstanding-issues).

## Reporting problems

Start Gramps from a terminal with:

`gramps --debug=.PRGedcom`

The terminal then says which GEDCOM version each import and export used, and whether place types were written. Please include those lines, and a small GEDCOM file that shows the problem, in a problem report.

For the media files of a GEDZIP import, add `--debug=".PR GedzipImport"` (with the quotes, as the name has a space). The media code logs under the ID of the importer registered in the addon folder.

## Credits

- The Gramps GEDCOM importer and exporter are the work of the Gramps developers named in their file headers.
- The GEDCOM 7 import and export are the work of David Straub, in [gramps-gedcom7](https://github.com/DavidMStraub/gramps-gedcom7).
- The idea, the testing and the requests for this fork come from Brian McCullough.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
