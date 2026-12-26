# Package Import Options
A Gramps package (a `.gpkg` file) holds a family tree together with its pictures, documents and other media files. When you import a package, this addon asks how those media files should be handled, and then makes sure Gramps can find them afterward.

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

## File types in the Import dialog
This addon also shows the file extension of each format in the **Select file type** list of the Import dialog, for example "Gramps package (portable XML) (.gpkg)" and "Gramps XML Family Tree (.gramps)". This makes it easier to tell the formats apart.

## Using Gramps from the command line
When you import a package from the command line, no dialog is shown. The addon uses the choice you made last time in the dialog. If a different file with the same name is already there, it keeps the existing file. To change that, edit `import.conflict_action` in the settings file below and set it to `keep`, `overwrite` or `rename`.

## Settings file
The addon keeps its settings in `PackageImportOptions.ini`, in the same folder as the addon. It stores the last choice from the dialog and the command line answer for conflicts.

## Assumptions I made
This README is a draft for review. These are the assumptions behind it:

- The screenshots are kept in a `media` folder in the addon. The images are the ones from testing, and some show older wording ("copied" instead of "extracted", and a mention of the Media Manager tool). The image `dialog.png` (the old, tall dialog) and `Untitled.png` (the same view as `conflict.png`) are not used.
- The first choice is selected the first time the dialog opens. After that, the dialog opens on the last choice you made.
- **Overwrite** does not keep a backup copy of the old file.
- **Into matching folders** never changes the base media path, because the files it finds in matching folders depend on the current base media path.
- The addon supports Gramps 5.2 and newer. It was tested with Gramps 6.0.8.

## For developers
The dialogs, the conflict question, the extraction and the after-import steps are in `PackageImportMedia.py`. [PR Gedcom](../PR%20Gedcom/README.md) has the same file, as `PRGedcomMedia.py`, for GEDZIP archives. Change one, then copy it over the other. Its log messages go to the logger of the importer registered in the addon folder (`.PackageImportOptions` here), so that each addon installs on its own. If both importers become part of Gramps, the copies can become one shared module. `PackageImportRecord.py` (the import record, change dates and import tag) is shared with PR Gedcom the same way, as `PRGedcomImportRecord.py`.

The addon also replaces the import function of the core Gramps XML importer (plugin id `im_xml`), to keep the change dates, reuse existing tags and add the import record.

The addon is a monkey patch, loaded when Gramps starts (`load_on_reg`). It replaces the import function of the core Gramps package importer (plugin id `im_gpkg`) with one that shows the dialog and then either calls the core function (as packed) or extracts the media itself. It also wraps `GrampsFormatWidget.set` in `gramps/gui/dbloader.py` to add the extensions to the **Select file type** list.

- Media files are found in the archive by their stored path. The package writer removes the leading `/` from absolute paths, so "into matching folders" tries each path first inside the base media path and then (on Linux and macOS) as an absolute path.
- Identical files are found by comparing md5 checksums, the same method Gramps uses for media.
- The `<mediapath>` element of the package is removed from a temporary copy of the XML before import, so the core importer neither adopts it nor warns about it. Gramps 5.2 and 6.0 have no setting for this.
- Archive entries that could write outside the destination folder (`..`, absolute paths, drive letters) are skipped.
- Bookmarks are written to `gtk-3.0/bookmarks` in the user configuration folder.

This addon came out of the Gramps Discourse discussion [Lowest common denominator: XML schema in .gramps files?](https://gramps.discourse.group/t/lowest-common-denominator-xml-schema-in-gramps-files/8658).

Written by Claude AI, with wish coding by Brian McCullough.
