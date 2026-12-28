# Package Import Options

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

A Gramps package (a `.gpkg` file) holds a family tree together with its pictures, documents and other media files. When you import a package, this addon asks how those media files should be handled, and then makes sure Gramps can find them afterward.

It also adds options when you export to Gramps XML: see [Export options](#export-options).

![The Import Gramps package dialog](media/ImportOptions.png)

## How to use it
Choose **Family Trees > Import...** and select a `.gpkg` file. Before anything is imported, the **Import Gramps package** dialog shows how many media files the package contains and offers four choices. Gramps remembers the choice you made last time.

Hold the mouse pointer over a choice to see the details for this package: which folder will be used, an example of where a file will go, and what will happen to the base media path of your tree.

![A tooltip with the details for this package](media/matchingMedia.png)

## The four choices
The choices are listed in the dialog in this order, from the most common to the last resort.

### Tree Data and media, as packed
The standard Gramps import. The media files are extracted, with the paths they have in the package, into a folder named after the package, such as `Smith.gpkg.media`, inside the base media path of your tree. Gramps is then set up to find them there.

### Tree Data and media, into matching folders
For a package made on this computer, or on a computer with the same folders. Each media file is extracted into the folder where it belongs, like copying a folder onto another folder. The tooltip shows how many files have a matching folder here.

- Files that are identical to the ones already there are skipped.
- If a different file with the same name is already there, Gramps asks what to do (see below).
- Files with no matching folder go into one folder named after the package.

### Tree Data and media, tidy folders
For a package from another computer or another operating system. The media files are extracted into one folder named after the package, such as `Smith`. Packages made on another computer often contain long chains of empty folders, such as `home/name/Pictures`. These empty folder levels are left out, so the files are easy to find.

### Tree Data only
A last resort. The people, families, events and other records are imported, but no media files are extracted. Use this if the media files are already on this computer, for example from an earlier import, or if importing the media did not go well. The catalog of media files is kept, so each entry can be linked to a copy you already have.

## Importing the same package again
Importing a package again does not make duplicates:

- **Media already in the tree.** A file that is the same (md5 checksum) as a media object already in the tree is not extracted, and no new media object is made for it: the imported records link to the media object already there. That media object is not changed.
- **The same folder.** The folder named after the package is used again, not a `Smith (2)` folder. Identical files in it are skipped.

The people, families and other records are still imported again, as in any Gramps import. With **Tree Data only**, no files are compared, so media objects are made again.

## When a file is already there
A different file with the same name may already be in the folder: in the matching folders, or in the package folder from an earlier import. Gramps shows both files with their size and the date they last changed, and asks what to do:

![A different file has the same name](media/conflict.png)

- **Keep** leaves the file on this computer as it is. This is the safe choice.
- **Overwrite** replaces it with the file from the package. The old file is gone afterward.
- **Rename** extracts the file from the package with a new name, such as `y (2).png`, so you keep both.
- **Cancel** stops the import. Nothing has been changed at this point, because all questions are asked before any file is extracted.

When there is more than one conflict, check **Do the same for the other conflicts** to answer them all at once.

## After the import
A short summary tells you what happened, for example how many files were extracted, skipped or renamed, and where they went.

The addon also takes care of these details:

- **Base media path.** If your tree had no media before the import, its base media path (in Preferences) is set to the folder the files were extracted into. If your tree already had media, the base media path is not changed, and the new entries in the catalog of media files are written to match it. If the base media path was empty, it is filled in with the folder that Gramps was actually using, so Preferences shows the real folder.
- **Every file is checked.** Each new entry in the catalog of media files is checked to make sure Gramps finds its file. The summary tells you if any entries do not find their files.
- **Bookmarks.** The folder that received the media files is added to the bookmarks of the file selector, so you can find it again in any Gramps file dialog.

## Change dates, tags and a record of each import
These apply to `.gramps` files as well as to packages.

- **Change dates.** Each record keeps the change date the file gives it. A record with no change date in the file gets none, instead of the time of the import. Adding the import tag or the import citation does not change the dates, so a sync compares only the dates the file really has.
- **Tags.** Gramps has no way to merge tags. A tag of the file whose handle or name your tree has already uses the tag of your tree, with its own color and priority, instead of adding a second tag of that name.
- **A record of each import.** Each import adds a citation of the source **Package Import Options importer**, dated the day of the import, with the path of the file as its Volume/Page. Every import uses the same source and adds a new citation. Under the citation, a note of type "Import report" holds the number of new objects of each kind and the summary of the media files. The source, the citation and the note are private, so an export with **Do not include records marked private** leaves them out.
- **Default source.** When **Add default source on GEDCOM import** is checked in **Preferences > Import**, the import citation is also added to each imported person, family and media object that has no citation of its own. Gramps itself applies this option only to GEDCOM imports. Feature request [0014420](https://gramps-project.org/bugs/view.php?id=14420) asks for it to apply to every importer.

## Export options
These options are on the **Export options** page of the Export assistant (**Family Trees > Export...**), below the usual filters. They are for both Gramps formats, in Gramps 6.0 and newer.

### Export only: Places, Repositories, Sources
Use this to copy, for example, all places to a new family tree. Check one or more:

- The records they use are included: enclosing places, citations, sources, repositories, notes, media and tags.
- People, families and events are left out. The **Person Filter** changes to "None (no people, families or events)" automatically. This entry is just after "Include all selected people". If you select another person filter, the check marks are removed.
- Links in notes to records that are not exported become plain text.
- All sources are exported, not only the ones you use most.

The **Privacy** and **Note** filters still work as usual. The check marks are not remembered, so the next export is complete again.

### Description, Researcher and Database owner
Type a description of the export, and choose the contact details to add. At first, only the researcher is included. An option is dimmed when its form is blank. The researcher is filled in with **Edit > Preferences > Researcher**, and the database owner with **Tools > Family Tree Processing > Edit Database Owner Information**.

They are stored in these places, together with the date and the number of records of each kind:

- **The Inventory** (packages only): a text file at the top of the package, such as `Inventory_20261226.txt`. It has the description first, then the number of records, then the contact details.
- **A comment inside the file**, which programs such as ExifTool can read without decompressing the file: `exiftool -Comment data.gramps`. It is a shorter form of the Inventory, without the kinds of records that were not exported. It is limited to 500 characters. A `.gramps` file exported without **Use Compression** has no such comment.
- **A comment in the file system** (Linux only), with the same short text: `getfattr -d data.gramps`. It can be lost when the file is copied or sent.

These options do not change the Gramps XML. As always in Gramps, the XML contains the database owner. To leave the owner out, edit the family tree.

### Sidecar files
A sidecar file is a small file beside a photo or other media file, with the same name, in which another program keeps details such as captions, face names or photo edits. When a media file is included in a package, its sidecar files are always included with it.

These are found for a media file named `photo.jpg`, in capital or small letters:

- With the full name: `photo.jpg.xmp`, `.pp3`, `.dop`, `.mie`, `.json` or `.supplemental-metadata.json`.
- With the name without its extension: `photo.xmp`, `.aae`, `.mie` or `.thm`.

**Privacy.** The filters of the Export assistant choose which media files are exported, but they do not change what is inside a sidecar file. It can hold names of living people or the place where a photo was taken, as the photo itself can. If a media file is left out, a sidecar file that belongs only to it is left out too.

**Importing.** Each sidecar file stays with its media file:

- **Another folder:** the sidecar file goes to the folder of its media file.
- **A new name:** if `photo.jpg` becomes `photo (2).jpg`, then `photo.jpg.xmp` becomes `photo (2).jpg.xmp`.
- **Media already in the tree:** the photo is not extracted again, but its sidecar file is placed beside the photo you already have, and takes its name. If that folder cannot be written to, the sidecar file is left out.
- **Overwrite:** if you overwrite a photo, its sidecar file is overwritten too.
- **Keep:** if you keep a different photo that has the same name, the sidecar file is not extracted, because it describes the other photo.

If the photo is the same but a different sidecar file is already beside it, the addon asks if you want to keep it or overwrite it. The summary counts sidecar files separately from media files, and no media objects are made for them.

### Reset
The **Reset** button sets all the options on the page to their defaults: the filters and their order, the check marks, the contact details and the description.

## File types in the Export and Import dialogs
The two Gramps formats have similar names, so this addon makes clear what each one holds. The names are the same on the **Choose the output format** page of the Export assistant and in the **Select file type** list of the Import dialog:

- **Gramps XML (.gramps) family tree records**
- **Gramps XML Package (.gpkg) family tree records and media**

The **Select file type** list also shows the file extension of every other format, for example "GEDCOM (.ged)".

## Using Gramps from the command line
When you import a package from the command line, no dialog is shown. The addon uses the choice you made last time in the dialog. If a different file with the same name is already there, it keeps the existing file. To change that, edit `import.conflict_action` in the settings file below and set it to `keep`, `overwrite` or `rename`.

## Settings file
The addon keeps its settings in `PackageImportOptions.ini`, in the same folder as the addon. It stores the last choice from the dialog, the command line answer for conflicts, the last description, and the choice of contact details.

## Assumptions I made
This README is a draft for review. These are the assumptions behind it:

- The screenshots are kept in a `media` folder in the addon. The images are the ones from testing, and some show older wording ("copied" instead of "extracted", and a mention of the Media Manager tool). The image `dialog.png` (the old, tall dialog) and `Untitled.png` (the same view as `conflict.png`) are not used.
- The first choice is selected the first time the dialog opens. After that, the dialog opens on the last choice you made.
- **Overwrite** does not keep a backup copy of the old file.
- **Into matching folders** never changes the base media path, because the files it finds in matching folders depend on the current base media path.
- The addon supports Gramps 5.2 and newer. The export options need Gramps 6.0. It was tested with Gramps 6.0.8.

## For developers
The dialogs, the conflict question, the extraction and the after-import steps are in `PackageImportMedia.py`. [PR Gedcom](../PR_Gedcom/README.md) has the same file, as `PRGedcomMedia.py`, for GEDZIP archives. Change one, then copy it over the other. Its log messages go to the logger of the importer registered in the addon folder (`.PackageImportOptions` here), so that each addon installs on its own. If both importers become part of Gramps, the copies can become one shared module. `PackageImportRecord.py` (the import record, change dates and import tag) is shared with PR Gedcom the same way, as `PRGedcomImportRecord.py`.

The addon also replaces the import function of the core Gramps XML importer (plugin id `im_gramps`), to keep the change dates, reuse existing tags and add the import record.

The addon is a monkey patch, loaded when Gramps starts (`load_on_reg`). It replaces the import function of the core Gramps package importer (plugin id `im_gpkg`) with one that shows the dialog and then either calls the core function (as packed) or extracts the media itself. It also wraps `GrampsFormatWidget.set` in `gramps/gui/dbloader.py` for the names in the **Select file type** list, and changes the `name_accell` of the core exporters `ex_gramps` and `ex_gpkg`.

The export options are in `PackageExportOptions.py`. It replaces the export function and the options page of `ex_gramps` and `ex_gpkg`, and calls the XML writer of Gramps. The names of sidecar files are matched in `find_sidecars` for an export, and in `split_sidecars` and `plan_sidecars` in `PackageImportMedia.py` for an import. The tests are in the `test` folder.

- Media files are found in the archive by their stored path. The package writer removes the leading `/` from absolute paths, so "into matching folders" tries each path first inside the base media path and then (on Linux and macOS) as an absolute path.
- Identical files are found by comparing md5 checksums, the same method Gramps uses for media.
- The `<mediapath>` element of the package is removed from a temporary copy of the XML before import, so the core importer neither adopts it nor warns about it. Gramps 5.2 and 6.0 have no setting for this.
- Archive entries that could write outside the destination folder (`..`, absolute paths, drive letters) are skipped.
- Bookmarks are written to `gtk-3.0/bookmarks` in the user configuration folder.

This addon came out of the Gramps Discourse discussion [Lowest common denominator: XML schema in .gramps files?](https://gramps.discourse.group/t/lowest-common-denominator-xml-schema-in-gramps-files/8658).

Written by Claude AI, with wish coding by Brian McCullough.
