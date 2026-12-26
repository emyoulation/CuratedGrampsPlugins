# What's Next? - Committing the addon as the core gramplet

[README.md](README.md) ● [CHANGELOG.md](CHANGELOG.md) ● [SEEDED_ADDONS.md](SEEDED_ADDONS.md) ● [CORE_MIGRATION.md](CORE_MIGRATION.md)

This document is for developers. It describes how to turn the What's Next addon into the built-in "What's Next?" gramplet of Gramps, through a pull request to the Gramps source, for the 6.1 or 6.2 release. It is the near-term route. [SEEDED_ADDONS.md](SEEDED_ADDONS.md) describes a longer-term idea, in which most plugins that come with Gramps are shipped as addons instead; the two do not conflict, because a gramplet that is in core can later be seeded like any other.

## How the addon replaces the built-in gramplet today
The addon registers the same plugin id as the built-in gramplet, `"What's Next"`. Gramps registers its built-in plugins first and the addons in the user plugins folder second, and a later registration with the same id replaces the earlier one. Nothing in Gramps is patched, so the takeover is easy to reverse: remove the addon folder and restart Gramps, and the built-in gramplet returns.

The addon is already shaped like the core file: it defines the same gramplet class, `WhatNextGramplet`, that the core registration names. Only three parts of it belong to the addon alone (see step 3).

## What goes where
| Addon file | Core file |
|---|---|
| `WhatsNext.py` | `gramps/plugins/gramplet/whatsnext.py` (replaces the current file) |
| `WhatsNext.gpr.py` | the `"What's Next"` entry in `gramps/plugins/gramplet/gramplet.gpr.py` |
| `test/whatsnext_test.py` | `gramps/plugins/gramplet/test/whatsnext_test.py` |
| `WhatsNext.ini` (settings) | `WhatsNext.ini` in the Gramps settings folder, next to `gramps.ini` |
| `po/template.pot`, `po/*-local.po` | not copied: the core catalog in `po/` picks the strings up |
| `README.md` | the Gramps wiki page of the gramplet |
| `media/` screenshots | the pull request description and the wiki page |

## Steps
### 1. Prepare a Gramps source checkout
1. On GitHub, fork `gramps-project/gramps`, then clone the fork.
2. Create a branch from `master`, for example `whatsnext-update`. New features go to `master`, which becomes the next release; the Gramps maintainers decide whether it is 6.1 or 6.2. Ask on the [Gramps forum](https://gramps.discourse.group/) before starting, so the plan is agreed first.
3. Run Gramps from the checkout once (`python3 Gramps.py`) to make sure it works before anything is changed.

### 2. Copy the gramplet
Copy `WhatsNext.py` over `gramps/plugins/gramplet/whatsnext.py`. Keep the lower-case core file name, because the core registration names it.

### 3. Change the three addon-only parts
- **Translations.** Replace `_ = glocale.get_addon_translator(__file__).sgettext` with `_ = glocale.translation.sgettext`. In core, every string goes into the core catalog.
- **Settings.** The addon keeps `WhatsNext.ini` next to its own file, created with `configman.register_manager("WhatsNext", __file__, use_plugins_path=False)`. The program folder of an installed Gramps is read-only, so in core use `configman.register_manager("WhatsNext", use_config_path=True)`, which puts `WhatsNext.ini` in the Gramps settings folder, next to `gramps.ini`. Keep the `;;` meta block and the schema version. Optionally, on first use, copy the settings (the chosen tags of each tree and the test options) from the addon file `<user plugins folder>/WhatsNext/WhatsNext.ini`, so that users of the addon do not have to choose them again.
- **Help button.** Remove the block between `BEGIN HELP BUTTON BLOCK` and its end, and the `MarkdownUtils` import. Keep the plain **Help** button that the block defines as its fallback; it opens the `help_url` of the registration.

Also remove anything that only makes sense in an addon, such as notes about replacing the built-in gramplet and the version-range check (core always matches its own version).

### 4. Update the registration
In `gramps/plugins/gramplet/gramplet.gpr.py`, keep the `"What's Next"` entry, with its `id`, `fname="whatsnext.py"` and `gramplet="WhatNextGramplet"`. Update the fields that changed in the addon, such as `height`, and raise `version` (for example from `1.0.0` to `2.0.0`). Keep `help_url=GRAMPLET_HELP`, the wiki page of the built-in gramplets.

### 5. Move the tests
Copy `test/whatsnext_test.py` to `gramps/plugins/gramplet/test/whatsnext_test.py` (create the folder if it does not exist), and change its imports from the addon module to `gramps.plugins.gramplet.whatsnext`. Run the tests from the root of the checkout:

```
python3 -m unittest gramps.plugins.gramplet.test.whatsnext_test
```

All 44 tests must pass, and so must the existing Gramps test suite.

### 6. Translations
`gramps/plugins/gramplet/whatsnext.py` is already listed in `po/POTFILES.in`, so its new strings reach the translators through the normal core process. Do not edit the `.po` files: translators update them. Strings the built-in gramplet already used keep their translations.

### 7. Bring the code up to the Gramps standards
Follow the [Gramps AGENTS.md](https://github.com/gramps-project/gramps/blob/master/AGENTS.md): Black formatting, pylint, type hints, Sphinx docstrings, the three import sections and the full GPL header. Keep every existing copyright line, and the AI credit line `Copyright (C) 2026  Claude AI (wish coding by Brian McCullough)`.

### 8. Commit
Commit the changed files with a message in the Gramps format: a short summary line, a blank line, then what changed and why. [COMMIT_MESSAGE.txt](COMMIT_MESSAGE.txt) in this folder is a good starting point. The [Gramps AI policy](https://www.gramps-project.org/wiki/index.php/Howto:_Contribute_to_Gramps#AI_generated_code) requires a disclosure: end the message with a `Generated-by:` line naming the AI tool, its provider and version, with a short summary of the prompts that produced the code.

### 9. Open the pull request
Push the branch to the fork and open a pull request against `gramps-project/gramps` `master`. In the description, compare the new gramplet with the built-in one (the CHANGELOG has the list), add screenshots from `media/`, link the forum discussion, and say that users can try it now as the What's Next addon.

## After the pull request
### While it is reviewed
Nothing changes for users: the addon keeps replacing the built-in gramplet. If the pull request is not accepted, the addon simply continues.

### When it is merged
Make the addon step aside on the Gramps versions that contain the new gramplet, so that it keeps helping users of older versions only. In `WhatsNext.gpr.py`, lower the upper limit of the version check to the last version without it. For example, if the new gramplet is in 6.2:

```python
if (5, 2, 0) <= VERSION_TUPLE < (6, 2, 0):
```

Then pack and ship the addon again with Addon Pack and Ship.

### Retire the addon from the listings and GitHub
For each Gramps version folder in the repository whose Gramps contains the new gramplet, retire the addon as described in the Addon Pack and Ship README section **Retire an addon or a beta fork**: remove it from that version's `addons-<lang>.json` listings and delete its `.addon.tgz` from that version's `download/` folder, then commit and push the removal to GitHub with GitHub Desktop. Keep it listed for the older versions.

### Tell users
Add a note to the README and the CHANGELOG of the addon that the gramplet is built into Gramps from that version on, and that users of that version can uninstall the addon. Their settings in the addon `WhatsNext.ini` are copied over if step 3 included the optional copy.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
