# Offline Help: for developers

How the addon works, and the steps for a release. [README.md](README.md) is the guide for users.

Discussion: [Gramps offline user manual, on the Gramps forum](https://gramps.discourse.group/t/gramps-offline-user-manual-user-guide-instructions/3773/26)

## The files

No file of Gramps is changed. At startup, `OfflineHelpButtons.py` replaces the function `display_url` in `gramps.gui.display`, where every Help button ends, and adds the switch to the Help menu.

- `OfflineHelpViewer.py`: the viewer and the gramplet. Its settings are in `OfflineHelpViewer.ini`.
- `OfflineHelpButtons.py`: the Help buttons, the menu item and the window. `OfflineHelpPlaces.py` finds the place in the manual for a help address.
- `OfflineHelpKey.py`: F1 in a gramplet. `OfflineHelpKeyWindows.py`: F1 in the window of a report or a tool. It has a table with the sections of the reports and tools of Gramps; its test tells when Gramps has a new one.
- `OfflineHelpWindows.py`: puts the manual window and Recommended Addons in the Windows menu of Gramps while they are open.
- `OfflineHelpExtras.py`: Help -> Recommended Addons. `OptionalExtras.py` is an exact copy of the file in AddonMarketplace. Change it there, and copy it again.
- `OfflineHelpDownload.py`: the downloads.
- `OfflineHelpFolders.py`: where the PDFs, the list and the indexes are.
- `OfflineHelpMatch.py`: finds the same section in a manual of another language.
- `OfflineHelpEngine.py` and `OfflineHelpPages.py`: copies of `PdfEngine.py` and `PdfPages.py` in PDF Tools, with names of their own. Change them there, and run `tools/copy_engine.py`.
- `PdfList.json`: the manuals that can be downloaded. `kind` is `manual`, `addons` or `form` (family history forms; the viewer does not use those). `previous` is the build before the current one.
- `indexes` for English, and `locale/xx` for other languages: the headings of each build of each PDF, for the Contents list and the Help buttons. `tools/update_list.py` puts each one in its place. An index fits only the PDF with the same SHA-256.
- `po`: the translations. There is one for each language that the Gramps manual has as a PDF: German, French, Hebrew, Dutch and Russian. They are drafts by Claude, to be checked by a native speaker.
- `media/README.pdf` and `locale/xx/README_xx.pdf`: the guide that the Help button of Recommended Addons opens, made from `README.md` and `locale/xx/README_xx.md`: German, French, Dutch, Russian and Hebrew. The translations are drafts by Claude. After a change in the text or a picture, run `python3 tools/make_readme_pdf.py`. It needs WeasyPrint, Pillow and pypdf. The README files have the same sections in the same order. A link in a translated text starts with `../../`, to get from its folder to the folder of the addon. For another language, add `locale/xx/README_xx.md`, its word for "Page" in the script, and run the script again. German has pictures of its own; the others use the English ones. The `clean` command of `make60.py`, when it is run by hand, deletes the whole `locale` folder, with these texts in it. The Clean button of Addon Pack and Ship does not.
- `media/GUI-numbered.png`: made from `media/GUI.png` by `tools/number_controls.py`. After a change of the window, take a new `GUI.png` of the same size, and run it.
- `OfflineHelpSigns.py`: the signs on the buttons for the zoom and the table of contents.
- `tools` and `test` are not in the released package.

## Where the manuals are

Downloads go in the folder `GrampsReferenceUpdates/manuals`, in your user plugins folder. It is next to the folder of this addon, not in it. Updating or removing this addon does not touch them. To remove a manual, delete its PDF there.

You can also put a PDF there yourself. Then restart Gramps.

An update of this addon can have a list with newer manuals. Installing the update does not download them: nothing is downloaded until you press a button. A download that is not exactly the file in the list is refused. If the list has an older manual, the viewer offers that one instead.

`GrampsReferenceUpdates` is a folder for reference files, not an addon. Other kinds of files can get a subfolder next to `manuals`.

## Limits

- It is tested on Linux only, with Gramps 6.0.
- On Windows, close the manual before going back to a dialog that blocks the rest of Gramps. This comes from how GTK works there, and is not tested yet.
- The PDF reader is not available for every computer. There are versions for Windows, macOS 13 or later, and Linux, for Intel/AMD and ARM processors.

## The PDF reader

The reader is PDFium, the engine of the Chrome browser, with the Python module pypdfium2. It is about 4 MB, comes from pypi.org, and goes in `plugins/lib`. The version and the checksums are fixed in `OfflineHelpEngine.py`.

- PDFium: BSD 3-clause license. pypdfium2: Apache 2.0 or BSD 3-clause.
- Parts inside PDFium have their own licenses, for example FreeType, libjpeg-turbo and Abseil (Apache 2.0).
- The notices are in `pypdfium2-*.dist-info/licenses`. They must go along with every copy that is passed on. The download keeps them.

The addon PDF Tools, for PDF forms, uses the same reader. Each addon works without the other, and the reader is downloaded only once.

## For a release: new manuals

1. Upload the new PDFs to SourceForge, in the folder for the version, such as `Manuals/6.0`. **Do not replace or delete the PDFs of the previous build.** Give the new ones a date in the name (`Gramps6.0UserManual_de_2027-01.pdf`), or a folder of their own (`Manuals/6.0/2027-01`).
2. Give the same PDFs to the script:

   `python3 tools/update_list.py FOLDER_WITH_THE_NEW_PDFS`

   With a folder of their own, add `--web Manuals/6.0/2027-01`.
3. If the script says STOPPED, nothing was changed. Correct what it names, and run it again.
4. Raise the version in `OfflineHelp.gpr.py` and publish the addon.
5. Update the addon in Gramps, download a manual, and check that a Help button opens it at the right section.

At any time, `python3 tools/update_list.py --check` tells whether the PDFs on SourceForge are still the ones in the list.

The script needs `pypdf`, and `pdftohtml` and `pdfinfo` from poppler-utils.

This file was written by Claude (Anthropic).
