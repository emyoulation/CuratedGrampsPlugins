# Package Import Options changelog

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

## 0.2.2
- A **Gramps XML Package (.gpkg)** export now includes the sidecar files of the media, such as `photo.jpg.xmp`, which hold details that other programs saved about a photo. Each one is placed beside its media file.
- Imports keep each sidecar file with its media file. If the photo goes to another folder, gets a new name, or is already in the tree, its sidecar files go to the same place and take the same name.

## 0.2.0
- New export options for **Gramps XML (.gramps)** and **Gramps XML Package (.gpkg)**, in Gramps 6.0 and newer. They take the place of the built-in options pages.
- **Export only** Places, Repositories or Sources, in any combination, with the records they use. A new person filter, "None (no people, families or events)", is selected automatically.
- An **Inventory** text file at the top of each package, with a description, optional contact details, and the number of records of each kind.
- A shorter form of the Inventory is also stored in the file metadata. The Gramps XML itself is written by Gramps and is not changed.
- A **Reset** button sets all the export options to their defaults.
- Package imports skip the Inventory file, so it is not treated as a media file.
- Fixed: the import options for `.gramps` files (change dates, tags and the import record) were not applied, because the built-in importer was looked up under the wrong name.
- The two Gramps formats have the same explicit names in the Export assistant and the Import dialog.

## Outstanding issues

### Planned / not yet implemented
- More safety checks for files that come from someone else. Details: [SECURITY_TODO.md](SECURITY_TODO.md) (a working file of the developer, not included in the download).
- The comment in the file system is written on Linux only. macOS and Windows get the comment inside the file.

### Needs discussion
- Choosing some sources instead of all of them, for example only the most used ones.
