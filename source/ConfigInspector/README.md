# Configuration Inspector
[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md)

This tool was quickly cobbled together to help diagnose Gramps Configuration (data stored in `.ini` files scattered around the Gramps User Directory.

After installing this (**EXPERIMENTAL** status **DEVELOPER** audience) addon tool with the **Addon Manager**, Open from the **Tools -> Debug** submenu.
![undocked Config Inspector](media/menu.png)

This initial version helps diagnose problems with the configuration of Gramplets in the various containers: the Dashboard and splitbars (sidebar and bottombar) for the various view modes of the Navigator categories.  

![undocked Config Inspector](media/screenshot.png)

Dashboard layouts made by the Named Dashboards addon are listed with the name of their dashboard, and the active dashboard is marked.

To share what the tool shows, click **Copy Report** (every row) or **Copy Selected Rows** (also Ctrl+C or the right-click menu), then paste. The text is tab-separated, so it pastes into a spreadsheet as columns.
