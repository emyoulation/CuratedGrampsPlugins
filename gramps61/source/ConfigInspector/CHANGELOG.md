# Config Inspector — Changelog
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

## 0.0.3
### Added
- Copy Report button: copies every row as tab-separated text, ready to paste into a spreadsheet or a message. The first lines, starting with #, give the Gramps version, the profile folder and the date. The home folder is shown as ~.
- Copy Selected Rows button, Ctrl+C, and a right-click menu: copy only the selected rows. Shift-click or Ctrl-click selects several rows.
- The copied report has File, Dashboard, Tab, Column, Row, Gramplet, State, Showing and Stale columns, plus the cached and registered help_url of stale rows. Rows keep the order shown on screen, including a column sort.
- Named Dashboards (the PR2215 Named Dashboards addon): each Dashboard layout file is listed with the name of its dashboard, and the active dashboard is marked. A layout file not listed in dashboards.ini, or written in a newer layout format, is marked too.

## Outstanding issues
### Planned / not yet implemented
- A second tab that lists and flushes gramps.ini chunks.

### Needs discussion
- Tab-separated text lines up poorly when pasted into a forum post or a terminal. A choice between tab-separated and lined-up columns could be added.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
