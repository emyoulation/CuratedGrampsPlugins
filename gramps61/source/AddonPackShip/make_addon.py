#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# Copyright (C) 2026  Brian McCullough <emyoulation@yahoo.com>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation; either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, see <https://www.gnu.org/licenses/>.

"""
Simplified make script bundled with AddonPackShip tool
Handles build, compile, listing, and clean operations for individual addons.

'listing' is delegated to the real gramps-project/addons-source make.py
(bundled alongside this file as make<NN>.py, e.g. make52.py for Gramps
5.2) whenever one is present for the target version, via
run_upstream_command() -- so listing entries always follow the current
upstream rules instead of a separate reimplementation that could drift
out of sync. If no matching make<NN>.py is present, create_listing()
below is used as an English-only fallback.

'build', 'compile' and 'clean' are intentionally NOT delegated:
  - build: the upstream 'build' command auto-increments the addon's
    .gpr.py patch version on every run. This tool keeps version bumps
    under the developer's manual control, so build_addon() below never
    touches version numbers.
  - clean: the upstream 'clean' command deletes locale/ entirely.
    clean_addon() below preserves compiled translations so local
    testing isn't disrupted.
  - compile: simple msgfmt wrapping with negligible drift risk; kept
    bundled to avoid subprocess-staging overhead for no real benefit.

Author: Brian McCullough
Development: AI-assisted using Claude (Anthropic)
Created: February 2026
"""

import os
import io
import re
import sys
import ast
import glob
import logging
import datetime
import contextlib
import subprocess
import shutil
import tarfile
import filecmp
import tempfile
import time
import json
import warnings

LOG = logging.getLogger(__name__)

# ── Bootstrap: inject Gramps into sys.path when run standalone ───────────────
# AddonPackShip.py now imports this module directly and calls
# run_command() in-process, so it already shares AddonPackShip's own
# sys.path and this bootstrap is not needed for that path. It remains
# here only for backward compatibility with running this file
# standalone from the command line / CI (main(), below), where
# GRAMPS_PYTHONPATH can still be set manually to make `import gramps`
# work without a separate GRAMPSPATH configuration -- the same
# technique make52.py/make60.py use, just delivered via env rather
# than a CLI arg.
_gramps_pythonpath = os.environ.get('GRAMPS_PYTHONPATH', '')
if _gramps_pythonpath:
    for _p in _gramps_pythonpath.split(os.pathsep):
        if _p and _p not in sys.path:
            sys.path.insert(0, _p)

# ── Default when no explicit choice is given (2026-08) ────────────────────
# Non-English addon listings were disabled by default while a
# Windows-specific 'listing' bug was tracked down. AddonPackShip's GUI
# now overrides this per-run via run_command()'s own `multilingual`
# parameter (see its "Multilingual" checkbox, deselected by default to
# match this same value) -- this constant now only matters for
# standalone CLI use of this module, where nothing else specifies a
# preference. It does NOT remove any of the multi-language machinery
# below (_stage_addon()'s po stub generation, create_listing()'s
# per-language loop, the upstream make<NN>.py delegation's own
# language detection all still run exactly as before) -- it only
# stops a run from creating NEW non-English listing files when
# neither the GUI nor a CLI caller has said otherwise. Listing files
# that already exist are always kept and updated (see
# _remove_new_non_english_listings()).
ENABLE_NON_ENGLISH_LISTINGS = False

# Set by run_command() for the duration of one command, from its
# wait_callback argument: called about ten times a second while
# _run_subprocess() waits on a child process, so a GUI caller
# (AddonPackShip.py) can keep its window responsive and avoid the
# desktop's "not responding" warning during long steps. None for the
# command-line main(), which has no window to keep alive.
_WAIT_CALLBACK = None

# Validated standalone Python interpreter per GRAMPSPATH (see
# _find_real_python_executable()), so the probe -- a separate Python
# importing Gramps, a second or more each time -- runs once per Gramps
# session instead of once per addon per version.
_PYTHON_EXE_CACHE = {}


def _run_subprocess(cmd, timeout=None, **kwargs):
    """
    subprocess.run(cmd, capture_output=True, text=True, ...) that,
    while a _WAIT_CALLBACK is set, waits in short slices and calls it
    between them instead of blocking until the child exits.

    :param cmd: The command list.
    :param timeout: Seconds before the child is killed and
        subprocess.TimeoutExpired raised, or None for no limit.
    :param kwargs: Passed to subprocess.Popen (e.g. cwd, env).
    :returns: A subprocess.CompletedProcess.
    """
    callback = _WAIT_CALLBACK
    if callback is None:
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=timeout, **kwargs)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, **kwargs)
    deadline = None if timeout is None else time.monotonic() + timeout
    while True:
        try:
            stdout, stderr = proc.communicate(timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            if deadline is not None and time.monotonic() > deadline:
                proc.kill()
                proc.communicate()
                raise
            try:
                callback()
            except Exception:  # pylint: disable=broad-except
                LOG.exception("wait callback failed")
    return subprocess.CompletedProcess(cmd, proc.returncode, stdout, stderr)

# Plugin type to number mapping (for JSON output)
PTYPE_TO_NUM = {
    'REPORT': 0,
    'QUICKVIEW': 1,
    'TOOL': 2,
    'IMPORT': 3,
    'EXPORT': 4,
    'DOCGEN': 5,
    'GENERAL': 6,
    'MAPSERVICE': 7,
    'VIEW': 8,
    'RELCALC': 9,
    'GRAMPLET': 10,
    'SIDEBAR': 11,
    'DATABASE': 12,
    'RULE': 13,
    'THUMBNAILER': 14,
    'CITE': 15,
}

# Shown after .mo files are compiled. AddonPackShip shows any results
# line starting with "⚠ Restart Gramps" in bold red.
RESTART_NOTICE = (
    "⚠ Restart Gramps to see the new translations. Gramps keeps the"
    " translations cached until it restarts. Reloading the plugin is"
    " not enough to see updated strings."
)

# English plugin-type words for the template.pot title line. Kept
# untranslated on purpose: one template is read by translators of every
# language, and the rest of a .pot header is English too.
PTYPE_POT_LABEL = {
    0: 'report',
    1: 'quick view',
    2: 'tool',
    3: 'importer',
    4: 'exporter',
    5: 'document generator',
    6: 'general',
    7: 'map service',
    8: 'view',
    9: 'relationship calculator',
    10: 'gramplet',
    11: 'sidebar',
    12: 'database',
    13: 'filter rule',
    14: 'thumbnailer',
    15: 'citation formatter',
}

# Status to number mapping
STATUS_TO_NUM = {
    'UNSTABLE': 0,
    'EXPERIMENTAL': 1,
    'BETA': 2,
    'STABLE': 3,
}

# Audience to number mapping  
AUDIENCE_TO_NUM = {
    'EVERYONE': 0,
    'DEVELOPER': 1,
    'EXPERT': 2,
}

def get_version_from_gpr(addon_path):
    """Extract version from .gpr.py file"""
    addon_name = os.path.basename(addon_path)
    gpr_file = os.path.join(addon_path, f"{addon_name}.gpr.py")
    
    if not os.path.exists(gpr_file):
        return "0.0.0"
    
    try:
        with open(gpr_file, 'r') as f:
            for line in f:
                if 'version' in line and '=' in line:
                    # Extract version string
                    parts = line.split('=', 1)
                    if len(parts) == 2:
                        version = parts[1].strip().strip(',').strip('"').strip("'")
                        return version
    except:
        pass
    
    return "0.0.0"

def misnamed_marker_warnings(addon_path):
    """
    Find strings marked with _N() in the addon's *.py files.

    xgettext is run with the usual gettext name N_(), as in the Gramps
    project's make scripts, so strings marked _N() are left out of
    template.pot without any message.

    :param addon_path: Path to the addon's (bundle's) top folder.
    :returns: List of warnings, one for each file that uses _N().
    """
    found = []
    for path in sorted(glob.glob(os.path.join(addon_path, '*.py'))):
        try:
            with open(path, 'rb') as fh, warnings.catch_warnings():
                # Other people's code: keep Python's own remarks quiet.
                warnings.simplefilter('ignore')
                tree = ast.parse(fh.read())
        except (OSError, SyntaxError, ValueError):
            continue  # xgettext or Gramps reports an unreadable file
        lines = [node.lineno for node in ast.walk(tree)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name)
                 and node.func.id == '_N'
                 and node.args
                 and isinstance(node.args[0], ast.Constant)
                 and isinstance(node.args[0].value, str)]
        if lines:
            found.append(
                f"Warning: {os.path.basename(path)} uses _N() {len(lines)}"
                f" time(s), first on line {min(lines)}. These strings were"
                f" left out of template.pot. Rename _N to N_ in the"
                f" addon's code.")
    return found


def prepare_template(addon_path):
    """
    Make po/template.pot current: regenerate it from the addon's *.py
    (and *.glade) files with xgettext, fill its header from the
    .gpr.py, and replace the existing file only when its strings,
    references or header changed -- a new POT-Creation-Date alone does
    not count, so an unchanged addon leaves no diff for Git.

    When xgettext is not available, an existing template is kept and
    only its header and "#:" references are tidied.

    Used by compile_translations() and by prepare_local_po() (the
    "Edit translation" button of AddonPackShip).

    :param addon_path: Path to the addon's (bundle's) top folder.
    :returns: Path to po/template.pot, or None when there is none.
    """
    addon_name = os.path.basename(addon_path)
    po_dir = os.path.join(addon_path, 'po')
    os.makedirs(po_dir, exist_ok=True)
    template_pot = os.path.join(po_dir, 'template.pot')
    fresh_pot = template_pot + '.new'
    info = _pot_header_info(addon_path)

    # Plain file names, run from inside the addon folder, so the "#:"
    # source references read "Name.py:12" instead of carrying the
    # absolute path of this machine (home folder included).
    py_files = sorted(os.path.basename(f) for f in
                      glob.glob(os.path.join(addon_path, '*.py')))
    glade_files = sorted(os.path.basename(f) for f in
                         glob.glob(os.path.join(addon_path, '*.glade')))
    fresh_rel = os.path.join('po', 'template.pot.new')

    if not py_files:
        print("  No .py files found — cannot generate template.pot")
    else:
        if os.path.exists(fresh_pot):
            os.remove(fresh_pot)
        try:
            ret = _run_subprocess(
                ['xgettext', '--language=Python', '--keyword=_',
                 '--keyword=_:1,2c', '--keyword=N_', '--from-code=UTF-8',
                 '--add-comments=Translators', '-o', fresh_rel] + py_files,
                cwd=addon_path).returncode
        except FileNotFoundError:
            ret = 127
        if ret == 127:
            print("  Warning: xgettext not found -- template.pot not updated")
            print("  Install gettext tools: dnf install gettext /"
                  " apt install gettext / brew install gettext")
        elif ret != 0:
            print(f"  Warning: xgettext failed (return code {ret})")
        elif not os.path.exists(fresh_pot):
            # xgettext exits 0 but writes no file when it finds no
            # translatable _() strings.
            print(f"  No translatable strings found in {addon_name}/*.py"
                  f" -- no template.pot created")
        if os.path.exists(fresh_pot) and glade_files:
            try:
                _run_subprocess(
                    ['xgettext', '-j', '--add-comments', '-L', 'Glade',
                     '--from-code=UTF-8', '-o', fresh_rel] + glade_files,
                    cwd=addon_path)
            except FileNotFoundError:
                pass

    for warning in misnamed_marker_warnings(addon_path):
        print(f"  {warning}")

    if os.path.exists(fresh_pot):
        if info:
            _customize_pot_header(fresh_pot, info)
        if not os.path.exists(template_pot):
            os.replace(fresh_pot, template_pot)
            print(f"  ✓ Created template.pot ({len(py_files)} Python file(s))")
        elif _pot_body(fresh_pot) == _pot_body(template_pot):
            os.remove(fresh_pot)  # nothing changed but the creation date
        else:
            os.replace(fresh_pot, template_pot)
            print("  ✓ Updated template.pot (strings or header changed)")
    elif os.path.exists(template_pot):
        # No fresh template (no xgettext): tidy the existing one.
        if _relativize_pot_references(template_pot, addon_path):
            print("  Made template.pot source references relative"
                  " (removed absolute folder paths)")
        if info and _customize_pot_header(template_pot, info):
            print(f"  Updated template.pot header for {info['name']}"
                  f" {info['version']}")

    return template_pot if os.path.exists(template_pot) else None


def _pot_body(pot_path):
    """
    Return the text of a .pot file without its POT-Creation-Date line,
    for telling a real change from a mere regeneration.

    :param pot_path: Path to a .pot file.
    :returns: The file text minus that one header line.
    """
    with open(pot_path, 'r', encoding='utf-8') as fh:
        return ''.join(line for line in fh
                       if not line.startswith('"POT-Creation-Date:'))


def prepare_local_po(addon_path, lang):
    """
    Make po/<lang>-local.po ready for a translator to edit.

    - Missing: created from template.pot with msginit (which also sets
      the Language and Plural-Forms headers for `lang`), or as a plain
      copy of the template with the Language header filled when
      msginit is not available.
    - Present but older than template.pot: new and changed strings are
      merged in with msgmerge, keeping every existing translation
      (no backup file is left behind).

    :param addon_path: Path to the addon's (bundle's) top folder.
    :param lang: Language code as used in the file name, e.g. 'de' or
        'pt_BR'.
    :returns: ``(po_path, notes)`` -- the path (None on failure) and a
        list of short messages describing what was done.
    """
    notes = []
    po_rel = os.path.join('po', f'{lang}-local.po')
    po_path = os.path.join(addon_path, po_rel)
    template_pot = prepare_template(addon_path)
    # The "Edit translation" button shows only the notes, not the
    # printed output of prepare_template().
    notes.extend(misnamed_marker_warnings(addon_path))
    pot_rel = os.path.join('po', 'template.pot')

    if not os.path.exists(po_path):
        if not template_pot:
            notes.append("no template.pot could be made (are the gettext"
                         " tools installed, and does the addon use _()?)")
            return None, notes
        try:
            result = _run_subprocess(
                ['msginit', '--no-translator', f'--locale={lang}',
                 '-i', pot_rel, '-o', po_rel], cwd=addon_path)
            created = result.returncode == 0 and os.path.exists(po_path)
        except FileNotFoundError:
            created = False
        if created:
            notes.append(f"created {po_rel} from template.pot")
        else:
            with open(template_pot, 'r', encoding='utf-8') as fh:
                text = fh.read()
            text = text.replace('"Language: \\n"', f'"Language: {lang}\\n"')
            with open(po_path, 'w', encoding='utf-8', newline='\n') as fh:
                fh.write(text)
            notes.append(f"created {po_rel} as a copy of template.pot"
                         " (msginit not available)")
    elif template_pot and os.path.getmtime(template_pot) > os.path.getmtime(
            po_path):
        try:
            result = _run_subprocess(
                ['msgmerge', '--update', '--backup=off', '--quiet',
                 po_rel, pot_rel], cwd=addon_path)
            if result.returncode == 0:
                notes.append(f"merged new strings from template.pot into"
                             f" {po_rel}")
            else:
                notes.append(f"could not merge template.pot into {po_rel}:"
                             f" {result.stderr.strip()[:200]}")
        except FileNotFoundError:
            notes.append("msgmerge not available -- new strings were not"
                         " merged in")
    return po_path, notes


def compile_translations(addon_path, output_dir):
    """
    Compile .po files to .mo files.

    If po/ does not exist it is created. po/template.pot is brought up
    to date first (see prepare_template()).
    """
    addon_name = os.path.basename(addon_path)

    po_dir = os.path.join(addon_path, 'po')

    # ── Create po/ if it doesn't exist (Bug 3 fix) ───────────────────────────
    if not os.path.exists(po_dir):
        print(f"  Creating po/ directory for {addon_name}...")
        os.makedirs(po_dir, exist_ok=True)

    prepare_template(addon_path)

    # ── Compile *-local.po files ──────────────────────────────────────────────
    po_files = [
        os.path.join(po_dir, fn)
        for fn in os.listdir(po_dir)
        if fn.endswith('-local.po')
    ]

    if not po_files:
        print(f"  No *-local.po translation files found in {addon_name}/po/")
        print(f"  Create {addon_name}/po/<lang>-local.po to add translations.")
        return True

    print(f"  Found {len(po_files)} translation file(s)")
    locale_dir = os.path.join(addon_path, 'locale')
    os.makedirs(locale_dir, exist_ok=True)

    compiled_count = 0
    for po_file in po_files:
        basename = os.path.basename(po_file)
        # fr-local.po → fr
        lang = basename[:-len('-local.po')]

        mo_dir = os.path.join(locale_dir, lang, 'LC_MESSAGES')
        os.makedirs(mo_dir, exist_ok=True)
        mo_file = os.path.join(mo_dir, 'addon.mo')

        try:
            result = _run_subprocess(['msgfmt', po_file, '-o', mo_file])
            if result.returncode == 0:
                print(f"  Compiled {lang}: {basename}")
                compiled_count += 1
            else:
                print(f"  Warning: Failed to compile {lang}: {result.stderr}")
        except FileNotFoundError:
            print(f"  Error: msgfmt not found.")
            print(f"    Debian/Ubuntu: sudo apt install gettext")
            print(f"    Fedora: sudo dnf install gettext")
            print(f"    macOS: brew install gettext")
            return False

    if compiled_count > 0:
        print(f"  Successfully compiled {compiled_count} translation(s)")
        print(f"  {RESTART_NOTICE}")

    return True



def read_manifest(addon_path, filename='MANIFEST'):
    """
    Read a MANIFEST or MANIFEST.beta file and return list of patterns.
    Returns None if the file does not exist.
    """
    manifest_file = os.path.join(addon_path, filename)
    
    if not os.path.exists(manifest_file):
        return None
    
    patterns = []
    try:
        with open(manifest_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Skip empty lines and comments
                if not line or line.startswith('#'):
                    continue
                patterns.append(line)
        
        print(f"  Using {filename} with {len(patterns)} pattern(s)")
        return patterns
    except Exception as e:
        print(f"  Warning: Could not read {filename}: {e}")
        return None

def expand_manifest_pattern(pattern, addon_path, addon_name):
    """
    Expand a MANIFEST pattern to actual file paths
    Supports:
    - AddonName/file.py (specific file)
    - AddonName/*.py (wildcard in directory)
    - AddonName/subdir/* (all files in subdirectory)
    - AddonName/subdir/*.csv (specific extension in subdirectory)
    """
    files = []
    
    # Remove addon name prefix if present
    if pattern.startswith(f"{addon_name}/"):
        pattern = pattern[len(addon_name)+1:]
    
    # Handle wildcards
    if '*' in pattern:
        # Glob pattern
        glob_pattern = os.path.join(addon_path, pattern)
        matched_files = glob.glob(glob_pattern, recursive=True)
        
        # Filter out directories
        files.extend([f for f in matched_files if os.path.isfile(f)])
    else:
        # Specific file
        file_path = os.path.join(addon_path, pattern)
        if os.path.isfile(file_path):
            files.append(file_path)
        elif os.path.isdir(file_path):
            # If it's a directory without wildcard, include all files
            for root, dirs, filenames in os.walk(file_path):
                for filename in filenames:
                    files.append(os.path.join(root, filename))
    
    return files

def find_unpacked_files(addon_path, files_to_include):
    """
    Return addon-relative paths of files in the addon folder that are
    not in ``files_to_include``.

    Build leftovers are skipped: ``__pycache__`` and ``.git`` folders,
    and ``*.pyc``, ``*.pyo`` and ``*~`` files.
    """
    packed = {os.path.normpath(os.path.abspath(f)) for f in files_to_include}
    skip_dirs = {'__pycache__', '.git'}
    unpacked = []
    for root, dirs, filenames in os.walk(addon_path):
        dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
        for fname in sorted(filenames):
            if fname.endswith(('~', '.pyc', '.pyo')):
                continue
            full = os.path.normpath(os.path.abspath(os.path.join(root, fname)))
            if full not in packed:
                unpacked.append(os.path.relpath(full, addon_path))
    return unpacked

def _github_folder_url(folder):
    """
    Return the GitHub web URL of `folder` when it sits inside a local
    clone of a GitHub repository, e.g.
    ``https://github.com/emyoulation/CuratedGrampsPlugins/tree/main/gramps61/source/MyAddon``.

    Reads only ``.git/config`` (the ``origin`` remote) and
    ``.git/HEAD`` (the checked-out branch), so no git executable is
    needed.

    :param folder: A folder inside the clone (it need not exist yet).
    :returns: The URL, or ``None`` when the folder is not in a GitHub
        clone or the branch cannot be read.
    """
    folder = os.path.abspath(folder)
    root = folder
    while not os.path.isdir(os.path.join(root, '.git')):
        parent = os.path.dirname(root)
        if parent == root:
            return None
        root = parent
    git_dir = os.path.join(root, '.git')

    remote_url = None
    try:
        with open(os.path.join(git_dir, 'config'), encoding='utf-8') as fh:
            in_origin = False
            for line in fh:
                line = line.strip()
                if line.startswith('['):
                    in_origin = line == '[remote "origin"]'
                elif in_origin and line.startswith('url'):
                    remote_url = line.split('=', 1)[1].strip()
                    break
        with open(os.path.join(git_dir, 'HEAD'), encoding='utf-8') as fh:
            head = fh.read().strip()
    except OSError:
        return None
    if not remote_url or not head.startswith('ref: refs/heads/'):
        return None
    branch = head[len('ref: refs/heads/'):]

    match = re.match(
        r'^(?:https?://github\.com/|git@github\.com:|ssh://git@github\.com/)'
        r'([^/]+)/(.+?)(?:\.git)?/?$', remote_url)
    if not match:
        return None
    owner, repo = match.groups()
    rel = os.path.relpath(folder, root).replace(os.sep, '/')
    url = f"https://github.com/{owner}/{repo}/tree/{branch}"
    return url if rel == '.' else f"{url}/{rel}"


def _gpr_help_urls(addon_path):
    """
    Return the help_url values of the register() calls in the addon's
    .gpr.py, read without importing Gramps (a plain text search).

    :returns: A list of help_url strings (possibly empty).
    """
    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file:
        return []
    try:
        with open(gpr_file, encoding='utf-8', errors='replace') as fh:
            text = fh.read()
    except OSError:
        return []
    urls = []
    for match in re.finditer(r'help_url\s*=\s*\(?((?:\s*["\'][^"\']*["\'])+)',
                             text):
        # Join implicitly concatenated string pieces, as Black writes
        # a long URL split inside parentheses.
        urls.append("".join(re.findall(r'["\']([^"\']*)["\']',
                                       match.group(1))))
    return urls


def update_source_folder(addon_path, source_dir, files_to_include):
    """
    Mirror the files of one build into an uncompressed source folder,
    ``<source_dir>/<addon_name>/`` -- the counterpart of the
    addons-source repository next to the addons (downloads and
    listings) repository.

    Afterwards the source folder holds exactly the files of this build
    (the beta or release file set): only files whose content differs
    are copied, and any other file in ``<source_dir>/<addon_name>/`` is
    removed, along with folders left empty. Nothing outside that folder
    is touched, and ``.git`` folders are never entered.

    :param addon_path: Path to the addon's directory.
    :param source_dir: Parent folder of the per-addon source folders.
    :param files_to_include: The absolute file paths this build packed.
    :returns: ``True`` on success, ``False`` if any copy failed.
    """
    addon_name = os.path.basename(os.path.normpath(addon_path))
    dest_root = os.path.join(source_dir, addon_name)
    print(f"  Updating source folder: {dest_root}")

    copied, unchanged, failed = [], 0, []
    packed_rel = set()
    for src in files_to_include:
        rel = os.path.relpath(src, addon_path)
        packed_rel.add(os.path.normpath(rel))
        dst = os.path.join(dest_root, rel)
        if os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False):
            unchanged += 1
            continue
        try:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(rel)
        except OSError as exc:
            failed.append(f"{rel}: {exc}")

    print(f"    {len(copied)} file(s) updated, {unchanged} unchanged")
    for rel in copied:
        print(f"     + {rel}")
    for line in failed:
        print(f"    Error: could not copy {line}")

    # The source folder holds exactly the files of this build: anything
    # else in it (left over from an earlier build, the other build mode,
    # or a hand copy) is removed. Only <source_dir>/<addon_name>/ is
    # touched; .git folders are never entered.
    removed = []
    for root, dirs, filenames in os.walk(dest_root):
        dirs[:] = [d for d in dirs if d != '.git']
        for fname in filenames:
            full = os.path.join(root, fname)
            rel = os.path.relpath(full, dest_root)
            if os.path.normpath(rel) in packed_rel:
                continue
            try:
                os.remove(full)
                removed.append(rel)
            except OSError as exc:
                failed.append(f"{rel}: {exc}")
                print(f"    Error: could not remove {rel}: {exc}")
    # Remove folders left empty, deepest first.
    for root, dirs, filenames in os.walk(dest_root, topdown=False):
        if root != dest_root and not os.listdir(root):
            try:
                os.rmdir(root)
            except OSError:
                pass
    if removed:
        print(f"    {len(removed)} file(s) removed (not in this build):")
        for rel in sorted(removed):
            print(f"     - {rel}")

    # The GitHub URL of this source folder is the preferred help_url
    # for an addon in development.
    url = _github_folder_url(dest_root)
    if url:
        print(f"    Source on GitHub: {url}")
        help_urls = _gpr_help_urls(addon_path)
        if not help_urls:
            print("    Note: the .gpr.py has no help_url; the URL above"
                  " could be used.")
        elif url not in help_urls:
            print(f"    Note: the .gpr.py help_url is {help_urls[0]}"
                  " (not the source folder URL above).")
        if os.path.isfile(os.path.join(dest_root, 'CHANGELOG.md')):
            print("    Changelog on GitHub: "
                  + url.replace('/tree/', '/blob/', 1) + "/CHANGELOG.md")

    return not failed


def build_addon(addon_path: str, output_dir: str,
                 build_mode: str = 'beta',
                 source_dir: str | None = None) -> bool:
    """
    Build .addon.tgz file.

    When `source_dir` is given, the same files are also mirrored,
    uncompressed, into ``<source_dir>/<addon_name>/`` -- see
    update_source_folder(). Empty or ``None`` keeps no source folder.

    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's ``<output_parent>/<version_code>``
        output directory.
    :param build_mode: 'beta' (default) includes everything for
        testers and translators; 'release' produces a clean end-user
        package, intentionally lossy.
    :returns: ``True`` on success, ``False`` on failure.

    Beta extras auto-included (beyond core .py/.glade/.xml):
        *.md, po/*.po, po/template.pot, MANIFEST, MANIFEST.beta,
        locale/*.mo, all subdirectory contents.
    
    If MANIFEST.beta is present, it is used INSTEAD of the auto-extras
    (still additive on top of core files).

    Release auto-included:
        core files, README.md only, locale/*.mo.
    
    If MANIFEST is present, its patterns are applied additively.
    """
    addon_name = os.path.basename(addon_path)
    build_mode = (build_mode or 'beta').lower()
    mode_label = "β Beta" if build_mode == 'beta' else "Δ Release"
    
    print(f"Building {addon_name} [{mode_label}]...")

    # The folder name becomes part of the download address. Gramps does not
    # encode it, so an addon with a space in its name cannot be installed
    # from the Addon Manager.
    if not re.fullmatch(r"[A-Za-z0-9._-]+", addon_name):
        print(f"  Error: '{addon_name}' cannot be downloaded by Gramps. Rename"
              f" the folder: use only the letters A to Z, digits, '_', '-'"
              f" and '.' (no spaces).")
        return False
    
    # Compile translations first (both modes)
    compile_translations(addon_path, output_dir)
    
    files_to_include = []
    # Every MANIFEST / MANIFEST.beta pattern applied in this build, for
    # the "no files found" error report.
    manifest_patterns = []

    # ── 1. Core files (always included in both modes) ────────────────────
    core_py = glob.glob(os.path.join(addon_path, '*.py'))
    files_to_include.extend(core_py)
    print(f"  Including {len(core_py)} core Python file(s)")

    glade_files = glob.glob(os.path.join(addon_path, '*.glade'))
    if glade_files:
        files_to_include.extend(glade_files)
        print(f"  Including {len(glade_files)} Glade file(s)")

    xml_files = glob.glob(os.path.join(addon_path, '*.xml'))
    if xml_files:
        files_to_include.extend(xml_files)
        print(f"  Including {len(xml_files)} XML file(s)")

    # ── 2. Compiled translations (always included in both modes) ─────────
    locale_dir = os.path.join(addon_path, 'locale')
    mo_count = 0
    if os.path.exists(locale_dir):
        for root, dirs, filenames in os.walk(locale_dir):
            for fname in filenames:
                if fname.endswith('.mo'):
                    files_to_include.append(os.path.join(root, fname))
                    mo_count += 1
    if mo_count:
        print(f"  Including {mo_count} compiled translation(s)")

    # ── 3. Mode-specific extras ───────────────────────────────────────────
    if build_mode == 'beta':
        manifest_beta_path = os.path.join(addon_path, 'MANIFEST.beta')
        manifest_rel_path  = os.path.join(addon_path, 'MANIFEST')

        if os.path.exists(manifest_beta_path):
            # Use MANIFEST.beta patterns (additive on top of core)
            patterns = read_manifest(addon_path, filename='MANIFEST.beta')
            if patterns:
                manifest_patterns.extend(patterns)
                print(f"  β Beta: using MANIFEST.beta ({len(patterns)} pattern(s)):")
                for pattern in patterns:
                    matched = expand_manifest_pattern(pattern, addon_path, addon_name)
                    files_to_include.extend(matched)
                    if matched:
                        print(f"     '{pattern}' → {len(matched)} file(s)")
        else:
            # Auto-include all beta extras
            print(f"  β Beta: auto-including development extras")

            # All *.md files
            md_files = glob.glob(os.path.join(addon_path, '*.md'))
            if md_files:
                files_to_include.extend(md_files)
                print(f"    *.md: {len(md_files)} file(s)")

            # MANIFEST and MANIFEST.beta themselves
            for mf in ['MANIFEST', 'MANIFEST.beta']:
                mf_path = os.path.join(addon_path, mf)
                if os.path.exists(mf_path):
                    files_to_include.append(mf_path)
                    print(f"    {mf}: included")

            # po/*.po and po/template.pot
            po_dir = os.path.join(addon_path, 'po')
            if os.path.exists(po_dir):
                po_files = (
                    glob.glob(os.path.join(po_dir, '*.po')) +
                    glob.glob(os.path.join(po_dir, '*.pot'))
                )
                if po_files:
                    files_to_include.extend(po_files)
                    print(f"    po/: {len(po_files)} translation file(s)")

            # All subdirectories (excluding locale, __pycache__, po already handled)
            skip_dirs = {'locale', '__pycache__', 'po', '.git'}
            for entry in os.scandir(addon_path):
                if entry.is_dir() and entry.name not in skip_dirs:
                    for root, dirs, filenames in os.walk(entry.path):
                        dirs[:] = [d for d in dirs if d != '__pycache__']
                        for fname in filenames:
                            if not fname.endswith(('~', '.pyc', '.pyo')):
                                files_to_include.append(
                                    os.path.join(root, fname)
                                )
                    print(f"    {entry.name}/: subdirectory included")

            # Also apply MANIFEST if present (still additive)
            if os.path.exists(manifest_rel_path):
                patterns = read_manifest(addon_path, filename='MANIFEST')
                if patterns:
                    manifest_patterns.extend(patterns)
                    print(f"  Also applying MANIFEST ({len(patterns)} pattern(s)):")
                    for pattern in patterns:
                        matched = expand_manifest_pattern(
                            pattern, addon_path, addon_name
                        )
                        files_to_include.extend(matched)
                        if matched:
                            print(f"     '{pattern}' → {len(matched)} file(s)")

    else:  # release mode
        manifest_path = os.path.join(addon_path, 'MANIFEST')

        # README.md always included in release
        readme = os.path.join(addon_path, 'README.md')
        if os.path.exists(readme):
            files_to_include.append(readme)
            print(f"  Δ Release: README.md included")

        # MANIFEST extras (additive)
        if os.path.exists(manifest_path):
            patterns = read_manifest(addon_path, filename='MANIFEST')
            if patterns:
                manifest_patterns.extend(patterns)
                print(f"  Δ Release: applying MANIFEST ({len(patterns)} pattern(s)):")
                for pattern in patterns:
                    matched = expand_manifest_pattern(
                        pattern, addon_path, addon_name
                    )
                    files_to_include.extend(matched)
                    if matched:
                        print(f"     '{pattern}' → {len(matched)} file(s)")
        else:
            print(f"  Δ Release: no MANIFEST (core + README.md + translations only)")

    # ── 4. De-duplicate, preserving order ────────────────────────────────
    seen = set()
    unique_files = []
    for fp in files_to_include:
        if fp not in seen:
            seen.add(fp)
            unique_files.append(fp)
    files_to_include = unique_files
    
    if not files_to_include:
        print(f"  Error: No files found to include in {addon_name}")
        if manifest_patterns:
            print(f"  Checked patterns: {manifest_patterns}")
        return False
    
    print(f"  Including {len(files_to_include)} file(s) in archive")

    # ── 5. Report files in the addon folder that this mode leaves out ────
    # Adapted from the "unaccounted files" check in Kevin White's
    # package_addon.py (github.com/ghcaveman/gramps_devutil), but based on
    # the folder contents rather than git, since APS packs installed
    # plugin folders that are usually not git checkouts.
    unpacked = find_unpacked_files(addon_path, files_to_include)
    if unpacked:
        manifest_name = 'MANIFEST.beta' if build_mode == 'beta' else 'MANIFEST'
        print(f"  Note: {len(unpacked)} file(s) in {addon_name}/ will NOT be "
              f"packed in {mode_label} mode (add them to {manifest_name} "
              f"if they are needed):")
        for rel in unpacked:
            print(f"     {rel}")

    # Create output directory
    download_dir = os.path.join(output_dir, 'download')
    os.makedirs(download_dir, exist_ok=True)
    
    # Create tarball
    tgz_file = os.path.join(download_dir, f"{addon_name}.addon.tgz")
    
    try:
        with tarfile.open(tgz_file, 'w:gz') as tar:
            for file_path in files_to_include:
                # Get relative path from addon parent directory
                arcname = os.path.relpath(file_path, os.path.dirname(addon_path))
                tar.add(file_path, arcname=arcname)
        
        print(f"  Created: {tgz_file}")
    except Exception as e:
        print(f"  Error creating tarball: {e}")
        return False

    # ── 6. Mirror the same files into the uncompressed source folder ─────
    if source_dir:
        return update_source_folder(addon_path, source_dir, files_to_include)
    return True

def _build_listing_entry(plugin_data, addon_name):
    """
    Convert one parsed .gpr.py register() call into the compact JSON
    dict used by the Gramps addon listing format (same field layout as
    make52.py/make60.py).
    """
    # Convert symbolic constants to integers exactly as make52.py does:
    # make_environment() puts the integer values in the exec namespace, so
    # these are already integers when Gramps is available; the legacy
    # fallback parser may still supply strings.
    ptype_val = plugin_data.get('ptype', 2)     # 2 = TOOL fallback
    status_val = plugin_data.get('status', 3)   # 3 = STABLE fallback
    if isinstance(ptype_val, str):
        ptype_val = PTYPE_TO_NUM.get(ptype_val.strip().upper(), 2)
    if isinstance(status_val, str):
        status_val = STATUS_TO_NUM.get(status_val.strip().upper(), 3)

    audience_val = plugin_data.get('audience', 0)
    if isinstance(audience_val, str):
        audience_val = AUDIENCE_TO_NUM.get(audience_val.strip().upper(), 0)

    entry = {
        "n": plugin_data.get('name', addon_name),
        "i": plugin_data.get('id', addon_name.lower()),
        "t": ptype_val,
        "d": plugin_data.get('description', ''),
        "v": plugin_data.get('version', '0.0.0'),
        "g": plugin_data.get('gramps_target_version', '5.2'),
        "s": status_val,
        "z": f"{addon_name}.addon.tgz",
    }

    # Optional fields — only add when present (same logic as make52/make60)
    if plugin_data.get('requires_mod'):
        entry['rm'] = plugin_data['requires_mod']
    if plugin_data.get('requires_gi'):
        entry['rg'] = plugin_data['requires_gi']
    if plugin_data.get('requires_exe'):
        entry['re'] = plugin_data['requires_exe']
    if plugin_data.get('help_url'):
        entry['h'] = plugin_data['help_url']
    if 'audience' in plugin_data:
        entry['a'] = audience_val

    return entry


def _write_listing_file(listings_dir, lang, addon_entries):
    """
    Upsert this addon's entries into listings_dir/addons-<lang>.json,
    preserving entries already listed for every other addon.
    """
    listing_file = os.path.join(listings_dir, f"addons-{lang}.json")

    existing_entries = []
    if os.path.exists(listing_file):
        try:
            with open(listing_file, 'r', encoding='utf-8') as fh:
                content = fh.read().strip()
                if content:
                    existing_entries = json.loads(content)
        except (OSError, ValueError):
            pass

    for entry in addon_entries:
        entry_found = False
        for idx, existing in enumerate(existing_entries):
            if existing.get('i') == entry['i']:
                existing_entries[idx] = entry
                entry_found = True
                break
        if not entry_found:
            existing_entries.append(entry)

    try:
        with open(listing_file, 'w', encoding='utf-8') as fh:
            json.dump(existing_entries, fh, indent=2, ensure_ascii=False)
        print(f"  Updated: {listing_file}")
        return True
    except OSError as exc:
        print(f"  Error writing listing: {exc}")
        return False


def _remove_new_non_english_listings(listings_dir, preexisting):
    """
    With Multilingual off, delete the non-English listing files that
    this run created, and keep every one that already existed.

    A listing file that existed before the run is a catalog the
    maintainer has published: it can hold translated entries for
    other addons. It must stay, and _reconcile_listing_with_gpr()
    updates the selected addon in it (translated where a translation
    exists, English otherwise), so that its entry is not left at an
    old version. Earlier versions deleted every non-English file
    here, which removed published catalogs whenever Multilingual was
    off.

    A file that did not exist before was created by the listing
    generator (an upstream make<NN>.py writes one for each
    po/<lang>-local.po of the addon). With Multilingual off, new
    language files are not wanted, so those are removed.

    :param listings_dir: The ``listings/`` directory of this run.
    :param preexisting: Language codes that had a listing file before
        this run (see _listing_file_languages()).
    """
    if not os.path.isdir(listings_dir):
        return
    for fname in sorted(os.listdir(listings_dir)):
        # Legacy addons-<lang>.txt files (Gramps before 5.2) are left
        # alone; only JSON listings are created by these generators.
        if not (fname.startswith('addons-') and fname.endswith('.json')):
            continue
        lang = fname[len('addons-'):-len('.json')]
        if lang == 'en' or lang in preexisting:
            continue
        try:
            os.remove(os.path.join(listings_dir, fname))
            print(f"  Not creating {fname}: Multilingual is off"
                  " (existing language listings are still updated)")
        except OSError as exc:
            print(f"  Warning: could not remove {fname}: {exc}")


def find_non_english_listings(listings_dir):
    """
    Return every non-English addons-<lang>.json in listings_dir,
    translated or not. addons-en.json and legacy addons-<lang>.txt
    files are never included.

    Used by AddonPackShip's "Remove all language listings" action,
    which deliberately prunes a listings folder back to English
    only. Listing runs themselves never delete a language listing
    that already exists (see _remove_new_non_english_listings()).

    :param listings_dir: A <version>/listings/ folder.
    :returns: A sorted list of file paths (empty if there are none,
        or if the folder does not exist).
    """
    if not os.path.isdir(listings_dir):
        return []
    return sorted(
        os.path.join(listings_dir, fname)
        for fname in os.listdir(listings_dir)
        if fname.startswith('addons-') and fname.endswith('.json')
        and fname != 'addons-en.json')


def find_untranslated_listings(listings_dir):
    """
    Return the non-English addons-<lang>.json files in listings_dir
    that hold no translation at all: every entry has an entry with
    the same plugin id ('i') in addons-en.json, and the same name
    ('n') and description ('d'). Such a file only repeats the English
    catalog under another name -- Gramps' Addon Manager already falls
    back to addons-en.json for a language that has no file.

    An empty file counts as untranslated. A file with any entry
    that has no English counterpart, or any differing name or
    description, is kept. Only listing files are considered; an
    addon's po/ and locale/ translation sources are never involved.

    Used by AddonPackShip's "Remove untranslated listings" action;
    deliberately not part of Pack and Ship, so nothing is deleted
    without being asked for.

    :param listings_dir: A <version>/listings/ folder.
    :returns: A sorted list of file paths (empty if there is nothing
        to remove, or if addons-en.json cannot be read).
    """
    en_path = os.path.join(listings_dir, 'addons-en.json')
    try:
        with open(en_path, 'r', encoding='utf-8') as fh:
            en_entries = json.load(fh)
    except (OSError, ValueError):
        return []
    if not isinstance(en_entries, list):
        return []
    english = {e.get('i'): e for e in en_entries if isinstance(e, dict)}

    untranslated = []
    for path in sorted(glob.glob(os.path.join(listings_dir, 'addons-*.json'))):
        if os.path.basename(path) == 'addons-en.json':
            continue
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                entries = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(entries, list):
            continue
        redundant = True
        for entry in entries:
            en_entry = english.get(entry.get('i')) if isinstance(
                entry, dict) else None
            if en_entry is None or entry.get('n') != en_entry.get('n') \
                    or entry.get('d') != en_entry.get('d'):
                redundant = False
                break
        if redundant:
            untranslated.append(path)
    return untranslated


LISTING_BRANCH_RE = re.compile(r'^gramps\d{2,3}$')


def _read_listing_entries(path):
    """
    Read one addons-<lang>.json file. Returns the list of entries,
    or None if the file cannot be read as a JSON list.
    """
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            content = fh.read().strip()
    except OSError:
        return None
    if not content:
        return []
    try:
        entries = json.loads(content)
    except ValueError:
        return None
    return entries if isinstance(entries, list) else None


def _entry_addon_name(entry):
    """
    Return the addon (package folder) name of a listing entry, from
    its 'z' field minus '.addon.tgz', or None.
    """
    z = entry.get('z') if isinstance(entry, dict) else None
    if isinstance(z, str) and z.endswith('.addon.tgz'):
        return z[:-len('.addon.tgz')]
    return None


def listing_branch_dirs(builder_dir):
    """
    Return every <builder_dir>/gramps<NN>/listings/ folder that exists,
    whether or not its Gramps Version is checked or still has a
    make<NN>.py script -- "all branches" means everything on disk.

    :param builder_dir: The output parent folder.
    :returns: A sorted list of (version_code, listings_dir) tuples.
    """
    try:
        names = os.listdir(builder_dir)
    except OSError:
        return []
    found = []
    for name in sorted(names):
        listings_dir = os.path.join(builder_dir, name, 'listings')
        if LISTING_BRANCH_RE.match(name) and os.path.isdir(listings_dir):
            found.append((name, listings_dir))
    return found


def find_listed_addons(builder_dir):
    """
    Collect every addon listed in any addons-<lang>.json of any
    branch under builder_dir. Addons that are no longer installed
    are included -- removing those is the usual reason to ask.

    :param builder_dir: The output parent folder.
    :returns: A dict of addon name -> {'names': set of 'n' values
        from the addons-en.json files, 'branches': set of version
        codes, 'files': set of listing file paths}.
    """
    listed = {}
    for version_code, listings_dir in listing_branch_dirs(builder_dir):
        pattern = os.path.join(listings_dir, 'addons-*.json')
        for path in sorted(glob.glob(pattern)):
            entries = _read_listing_entries(path)
            if not entries:
                continue
            is_english = os.path.basename(path) == 'addons-en.json'
            for entry in entries:
                addon_name = _entry_addon_name(entry)
                if addon_name is None:
                    continue
                info = listed.setdefault(addon_name, {
                    'names': set(), 'branches': set(), 'files': set()})
                info['branches'].add(version_code)
                info['files'].add(path)
                if is_english and entry.get('n'):
                    info['names'].add(str(entry['n']))
    return listed


def remove_addon_from_listings(paths, addon_name):
    """
    Remove every entry of one addon (all of its plugins, matched by
    the 'z' package filename) from the given addons-<lang>.json files.

    A non-English file left with no entries is deleted: an empty
    addons-<lang>.json would make the Addon Manager show nothing in
    that language, while a missing one falls back to addons-en.json.
    An emptied addons-en.json is kept as an empty list.

    :param paths: Listing file paths to edit.
    :param addon_name: Addon folder name ('<addon_name>.addon.tgz').
    :returns: A tuple (changed, deleted, failed): lists of
        (path, removed entry count), deleted paths, and
        "path: reason" strings.
    """
    changed, deleted, failed = [], [], []
    for path in paths:
        entries = _read_listing_entries(path)
        if entries is None:
            failed.append(f"{path}: not a readable listing")
            continue
        kept = [e for e in entries if _entry_addon_name(e) != addon_name]
        removed = len(entries) - len(kept)
        if not removed:
            continue
        try:
            if not kept and os.path.basename(path) != 'addons-en.json':
                os.remove(path)
                deleted.append(path)
            else:
                with open(path, 'w', encoding='utf-8') as fh:
                    json.dump(kept, fh, indent=2, ensure_ascii=False)
                    fh.write('\n')
            changed.append((path, removed))
        except OSError as exc:
            failed.append(f"{path}: {exc}")
    return changed, deleted, failed


def _log_session_command(session_id, command_line, note=None):
    """
    Append one CLI-equivalent command line to this session's teaching
    log at ``<this plugin's own install directory>/logs/<session_id>.log``.

    This exists purely to teach: it lets a developer see, and
    directly reuse, exactly what they could type at a terminal to
    reproduce -- by hand, using the real make.py tools -- each action
    the AddonPackShip GUI just performed for them. It has no effect
    on packaging itself; a failure to write the log is a warning, not
    an error.

    The log lives next to make_addon.py itself (the AddonPackShip
    plugin's own folder) rather than under the (user-redirectable)
    output location, so it sits in one fixed, easy-to-find place
    regardless of where a given run's output was sent -- and so one
    file can span several addons and versions in the same session.

    :param session_id: Identifies one GUI tool session (typically a
        timestamp of when the AddonPackShip window was opened).
        Logging is skipped entirely when this is falsy -- e.g. when
        make_addon.py's own CLI ``main()`` calls run_command()
        directly, there is no GUI session to teach an equivalent for.
    :param command_line: The command a developer could type verbatim.
    :param note: Optional extra context line(s) (e.g. required
        working-directory layout), written immediately above the
        command.
    """
    if not session_id:
        return
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    logs_dir = os.path.join(scripts_dir, 'logs')
    timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        os.makedirs(logs_dir, exist_ok=True)
        log_path = os.path.join(logs_dir, f"{session_id}.log")
        with open(log_path, 'a', encoding='utf-8') as fh:
            # Blank line before every entry (including the first) so
            # each command stands out as its own block when reading
            # the file back -- readability over a compact log.
            fh.write("\n")
            if note:
                for line in note.splitlines():
                    fh.write(f"# {line}\n")
            fh.write(f"[{timestamp}] {command_line}\n")
    except OSError as exc:
        print(f"  Warning: could not write session log: {exc}")


def _log_build_style_command(command, upstream_script, version_code,
                              addon_name, addon_path, output_dir,
                              build_mode, success, session_id):
    """
    Log the CLI-equivalent for a 'build', 'compile', or 'clean' call.

    make_addon.py is bundled and distributed alongside AddonPackShip
    and is fully supported standalone from the command line (see
    main(), below) -- for at least as long as AddonPackShip continues
    reimplementing 'build'/'compile'/'clean' itself rather than
    delegating them to the upstream make<NN>.py (to avoid its
    automatic version increment on 'build' and its locale/ wipe on
    'clean' -- see this module's docstring). So the logged line is
    always the make_addon.py command that actually ran: accurate,
    and something a developer can copy and reuse with confidence.

    When a make<NN>.py is also bundled for this version, a secondary
    "FYI" note points at the real, standard tool's rough equivalent
    too -- since that is the wider ecosystem's tool and worth knowing
    about -- but is explicit that it is not a drop-in substitute, and
    says exactly how it differs, rather than presenting it as
    interchangeable.

    :param command: 'build', 'compile', or 'clean'.
    :param upstream_script: Path to the bundled make<NN>.py for this
        version, or ``None`` if none is bundled.
    :param version_code: Version code such as 'gramps61'.
    :param addon_name: The addon's directory name.
    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's ``<output_parent>/<version_code>``
        output directory.
    :param build_mode: 'beta' or 'release' -- only relevant to
        'build'; the upstream tool has no equivalent distinction.
    :param success: Whether this command reported success, recorded
        in the log as a trailing ``# succeeded``/``# failed`` comment.
    :param session_id: Forwarded to _log_session_command(); logging
        is a no-op when this is falsy.
    """
    cli_cmd = (f'python3 make_addon.py {command} "{addon_path}"'
               f' "{output_dir}"')
    note_lines = []
    if command == 'build' and build_mode != 'beta':
        note_lines.append(
            f"set BUILD_MODE={build_mode} in the environment first"
            f" (bash: BUILD_MODE={build_mode} <command>; cmd.exe:"
            f" set BUILD_MODE={build_mode} && <command>)")

    if upstream_script:
        script_name = os.path.basename(upstream_script)
        upstream_cmd = (f'python3 {script_name} {version_code} {command}'
                        f' {addon_name}')
        note_lines.append(
            "FYI: the standard make.py tool's rough equivalent would"
            " be:")
        note_lines.append(f"  {upstream_cmd}")
        note_lines.append("but it is NOT a drop-in substitute:")
        if command == 'build':
            note_lines.append(
                f"  - it also bumps the version in {addon_name}"
                "/*.gpr.py every time it runs")
            note_lines.append(
                "  - it has no beta/release distinction (always"
                " builds the minimal, release-style file set: no"
                " po/*.po, template.pot, or MANIFEST.beta)")
        elif command == 'compile':
            note_lines.append(
                "  - it does not auto-create po/ or generate"
                " template.pot the way this tool's 'compile' does"
                " for convenience -- it only compiles po files that"
                " already exist")
        elif command == 'clean':
            note_lines.append(
                f"  - it also deletes {addon_name}/locale/ entirely"
                " (every compiled translation), which this tool's"
                " own 'clean' preserves for local testing")
        note_lines.append(
            f"  - requires {addon_name}/ as a subdirectory of the"
            f" current directory, with ../addons/{version_code}/ as"
            " the sibling output tree (see make.py's own"
            " conventions)")

    outcome = "succeeded" if success else "failed"
    _log_session_command(session_id, f'{cli_cmd}  # {outcome}',
                         note="\n".join(note_lines) or None)


def find_upstream_script(builder_dir, version_code):
    """
    Return the path to the bundled make<NN>.py for this Gramps version
    (version_code like 'gramps52' -> make52.py), or None if it isn't
    present. These files are verbatim mirrors of gramps-project/
    addons-source's own make.py (maintenance/gramps<NN> branch) and
    are never modified by this tool -- see AddonPackShip's "Update
    make.py Scripts" action for keeping them in sync with upstream.

    :param builder_dir: Directory this tool (and make<NN>.py, if
        present) is installed in.
    :param version_code: Version code such as 'gramps52'.
    :returns: absolute path to the script, or None.
    """
    digits = (version_code[len('gramps'):]
              if version_code.startswith('gramps') else version_code)
    candidate = os.path.join(builder_dir, f"make{digits}.py")
    return candidate if os.path.isfile(candidate) else None


def _version_digits(version_code):
    """Strip the 'gramps' prefix from a version code, e.g. 'gramps61' -> '61'."""
    return (version_code[len('gramps'):]
            if version_code.startswith('gramps') else version_code)


def _version_label(digits):
    """Format version digits like '61' as a human label like '6.1'."""
    return f"{digits[0]}.{digits[1:]}" if len(digits) >= 2 else digits


def _patch_listing_target_version(output_dir, addon_name, version_label):
    """
    Force the 'g' (gramps_target_version) field of this addon's own
    entries in every addons-<lang>.json / addons-<lang>.txt listing
    under output_dir/listings/ to `version_label`, overriding whatever
    value the addon's .gpr.py computed when it was exec'd.

    This correction is necessary because a .gpr.py normally sets
    `gramps_target_version = major_version`, which reflects whichever
    single Gramps installation is actually importable in this
    subprocess -- not which <version>/ output folder is currently
    being built for. Since a machine usually only has one Gramps
    installed, every version's listing would otherwise report that
    same single installed version's number in 'g', no matter which
    make<NN>.py / output folder actually produced it.

    Only entries whose 'z' (archive filename) matches this addon are
    touched, so nothing else in a shared listing file is disturbed.

    :param output_dir: <output_parent>/<version_code> for this build.
    :param addon_name: Directory name of the addon just listed.
    :param version_label: The correct target label, e.g. '6.1'.
    """
    listings_dir = os.path.join(output_dir, 'listings')
    if not os.path.isdir(listings_dir):
        return
    tgz_name = f"{addon_name}.addon.tgz"

    # ── JSON listings (Gramps 5.2+) ───────────────────────────────────────────
    for path in glob.glob(os.path.join(listings_dir, 'addons-*.json')):
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                entries = json.load(fh)
        except (OSError, ValueError):
            continue
        changed = False
        for entry in entries:
            if entry.get('z') == tgz_name and entry.get('g') != version_label:
                entry['g'] = version_label
                changed = True
        if changed:
            try:
                with open(path, 'w', encoding='utf-8') as fh:
                    json.dump(entries, fh, indent=2, ensure_ascii=False)
                print(f"  Corrected 'g' (target version) in "
                      f"{os.path.basename(path)} -> {version_label}")
            except OSError as exc:
                print(f"  Warning: could not update {path}: {exc}")

    # ── Legacy .txt listings (Gramps versions before 5.2) ─────────────────────
    # One Python-dict-literal per line, written by make.py itself as:
    #   {"t":'2',"i":'myaddon',"n":'My Addon',"v":'1.0.0',"g":'4.2',
    #    "d":'...',"z":'myaddon.addon.tgz'}
    # ast.literal_eval() reads this safely; the replacement line is
    # rendered with the exact same format make.py uses so older Gramps
    # clients can still parse it.
    for path in glob.glob(os.path.join(listings_dir, 'addons-*.txt')):
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        changed = False
        new_lines = []
        for line in lines:
            entry = None
            if line.strip():
                try:
                    entry = ast.literal_eval(line)
                except (ValueError, SyntaxError):
                    entry = None
            if (isinstance(entry, dict) and entry.get('z') == tgz_name
                    and entry.get('g') != version_label):
                entry['g'] = version_label
                new_lines.append(
                    '{"t":\'%(t)s\',"i":\'%(i)s\',"n":\'%(n)s\','
                    '"v":\'%(v)s\',"g":\'%(g)s\',"d":\'%(d)s\','
                    '"z":\'%(z)s\'}' % entry
                )
                changed = True
            else:
                new_lines.append(line)
        if changed:
            try:
                with open(path, 'w', encoding='utf-8', newline='') as fh:
                    fh.write('\n'.join(new_lines) +
                             ('\n' if new_lines else ''))
                print(f"  Corrected 'g' (target version) in "
                      f"{os.path.basename(path)} -> {version_label}")
            except OSError as exc:
                print(f"  Warning: could not update {path}: {exc}")


def resolve_gramps_path():
    """
    Return the directory that should be passed as GRAMPSPATH to an
    upstream make.py subprocess: the directory containing the
    importable 'gramps' package. sys.path has already been bootstrapped
    from GRAMPS_PYTHONPATH near the top of this module, so a plain
    import is enough to locate it.

    :returns: absolute path, or None if Gramps could not be imported.
    """
    try:
        import gramps
    except ImportError:
        return None
    return os.path.dirname(os.path.dirname(os.path.abspath(gramps.__file__)))


def _copy_tree_contents(src_dir, dst_dir, lenient=False):
    """
    Copy every file under src_dir into the matching relative location
    under dst_dir, creating directories as needed. Used only by the
    copy-based staging fallback (real directory symlinks unavailable,
    e.g. an unprivileged Windows account -- the common case, since
    creating symlinks there requires either admin rights or Developer
    Mode).

    :param src_dir: Directory tree to copy from.
    :param dst_dir: Directory tree to copy into.
    :param lenient: If ``False`` (default), a copy failure (e.g. a
        locked or read-only destination file) raises immediately, as
        before. If ``True``, each file is copied independently and a
        failure on one file is recorded as a warning and skipped
        rather than aborting the rest of the copy -- appropriate when
        the destination tree may contain files this tool does not
        own and should not insist on overwriting (see
        run_upstream_command(), which additionally scopes *which*
        files it ever attempts to copy back for exactly this reason).
    :returns: A list of warning strings, one per file that could not
        be copied. Always empty when ``lenient`` is ``False`` (any
        failure raises instead).
    """
    warnings = []
    for root, _dirs, filenames in os.walk(src_dir):
        rel = os.path.relpath(root, src_dir)
        dest_root = dst_dir if rel == '.' else os.path.join(dst_dir, rel)
        os.makedirs(dest_root, exist_ok=True)
        for fname in filenames:
            src_file = os.path.join(root, fname)
            dst_file = os.path.join(dest_root, fname)
            if lenient:
                try:
                    shutil.copy2(src_file, dst_file)
                except OSError as exc:
                    warnings.append(
                        f"could not update {os.path.relpath(dst_file, dst_dir)}"
                        f" ({exc})")
            else:
                shutil.copy2(src_file, dst_file)
    return warnings


def _locale_languages(addon_path):
    """
    Return language codes with a compiled locale/<lang>/LC_MESSAGES/
    addon.mo under this addon, regardless of whether a matching
    po/<lang>-local.po source file exists.

    :param addon_path: Real path to the addon's source directory.
    :returns: set of language codes.
    """
    locale_dir = os.path.join(addon_path, 'locale')
    languages = set()
    if os.path.isdir(locale_dir):
        for entry in os.listdir(locale_dir):
            mo_path = os.path.join(locale_dir, entry, 'LC_MESSAGES',
                                    'addon.mo')
            if os.path.isfile(mo_path):
                languages.add(entry)
    return languages


def _stage_addon(source_dir, addon_path, extra_po_langs):
    """
    Populate source_dir/<addon_name> as a staging copy of addon_path
    for delegating to an upstream make.py.

    Every top-level entry is symlinked directly to the real addon
    except po/, which is rebuilt as a real directory containing
    symlinks to the addon's actual po files, plus an empty stub
    <lang>-local.po for every language in extra_po_langs that doesn't
    already have a real one.

    The stub files exist only inside this ephemeral staging directory
    -- they are never written into the real addon's po/ folder. They
    exist purely so make.py's own get_all_languages() (which only
    checks for the presence of po/<lang>-local.po, never its contents)
    also includes languages that only have a compiled
    locale/<lang>/LC_MESSAGES/addon.mo and no matching po source. The
    actual translated text in the listing still comes from that real
    .mo file via glocale.get_addon_translator(), never from the stub.

    :param source_dir: The staging cwd make.py will be run from.
    :param addon_path: Real path to the addon's source directory.
    :param extra_po_langs: Language codes to guarantee a
        <lang>-local.po stub for (typically from _locale_languages()).
    :returns: (symlinked, stub_relpaths) -- symlinked is True if
        staging used symlinks (writes land directly on the real addon;
        nothing needs copying back), False if a full copy was used as
        a fallback (caller must copy generated files back afterward,
        e.g. compiled .mo files from a 'compile' run, but must skip
        stub_relpaths -- paths relative to the staged addon directory
        -- so the synthetic po stubs never reach the real addon).
    """
    addon_name = os.path.basename(addon_path)
    staged_addon = os.path.join(source_dir, addon_name)
    real_po_dir = os.path.join(addon_path, 'po')

    def _add_stub_po_files(staged_po_dir, existing_langs):
        os.makedirs(staged_po_dir, exist_ok=True)
        stub_relpaths = []
        for lang in extra_po_langs:
            if lang in existing_langs:
                continue
            fname = f"{lang}-local.po"
            stub_path = os.path.join(staged_po_dir, fname)
            with open(stub_path, 'w', encoding='utf-8') as fh:
                fh.write(
                    "# Placeholder generated by AddonPackShip so"
                    f" '{lang}' (compiled under locale/{lang}/) is"
                    " included in this listing; the actual translated"
                    " text comes from the compiled .mo file, not this"
                    " file.\nmsgid \"\"\nmsgstr \"\"\n"
                )
            stub_relpaths.append(os.path.join('po', fname))
        return stub_relpaths

    try:
        os.makedirs(staged_addon, exist_ok=True)
        for entry in os.listdir(addon_path):
            if entry == 'po':
                continue
            src = os.path.join(addon_path, entry)
            dst = os.path.join(staged_addon, entry)
            os.symlink(os.path.abspath(src), dst,
                       target_is_directory=os.path.isdir(src))

        staged_po_dir = os.path.join(staged_addon, 'po')
        os.makedirs(staged_po_dir, exist_ok=True)
        existing_langs = set()
        if os.path.isdir(real_po_dir):
            for entry in os.listdir(real_po_dir):
                src = os.path.join(real_po_dir, entry)
                dst = os.path.join(staged_po_dir, entry)
                os.symlink(os.path.abspath(src), dst,
                           target_is_directory=os.path.isdir(src))
                if entry.endswith('-local.po'):
                    existing_langs.add(entry[: -len('-local.po')])

        stub_relpaths = _add_stub_po_files(staged_po_dir, existing_langs)
        return True, stub_relpaths
    except OSError:
        shutil.rmtree(staged_addon, ignore_errors=True)
        shutil.copytree(addon_path, staged_addon)
        staged_po_dir = os.path.join(staged_addon, 'po')
        existing_langs = set()
        if os.path.isdir(staged_po_dir):
            existing_langs = {
                fn[: -len('-local.po')]
                for fn in os.listdir(staged_po_dir)
                if fn.endswith('-local.po')
            }
        stub_relpaths = _add_stub_po_files(staged_po_dir, existing_langs)
        return False, stub_relpaths


def _find_real_python_executable(gramps_path=None):
    """
    Return a *validated* Python interpreter for running make<NN>.py's
    ``listing`` command, or ``None`` if none could be found.

    This script may itself be running inside a frozen copy of Gramps
    -- in which case ``sys.executable`` is the Gramps application
    itself, not a usable interpreter (see the module docstring
    history). ``sys.executable`` is validated the same way as any
    other candidate rather than trusted whenever ``sys.frozen`` is
    unset: that flag reliably marks cx_Freeze builds (e.g. the
    Windows AIO installer) but is not set by every frozen packaging
    -- notably not by the macOS .app bundle, where ``sys.executable``
    can still resolve to the app bundle path itself even though
    ``sys.frozen`` is absent.

    Candidates found via ``shutil.which()`` are not trusted blindly:
    each is actually run with a trivial ``-c`` script and a short
    timeout before being accepted. This matters most on Windows,
    where ``python``/``python3`` on PATH can resolve to the Microsoft
    Store's "App Execution Alias" stub rather than a real interpreter,
    on a machine that only has Gramps installed (e.g. via the AIO
    installer) and no separately-installed system Python. That stub
    typically exits having produced no output at all, which is
    exactly what made an earlier version of this function look like
    it was working (a path was found) while actually running nothing
    -- silently producing no listing output with no error at all.

    :param gramps_path: If given, forwarded to
        _validate_python_executable() so a candidate must actually be
        able to import Gramps from this path, not just run Python --
        and a version-specific candidate name (e.g. ``python3.13``,
        parsed from a ``.../python3.13/site-packages`` -style path
        segment) is tried ahead of the generic ``python3``/``python``
        names. This directly targets the case observed in practice: a
        system ``python3`` of a different, incompatible major/minor
        version than the one this Gramps tree was actually built for,
        which can run Python fine but can't import this particular
        ``gramps`` package -- and which the old plain "does it run"
        check had no way to notice.
    :returns: Path to a working Python interpreter, or ``None``.
    """
    cached = _PYTHON_EXE_CACHE.get(gramps_path)
    if cached is not None:
        return cached

    candidates = []
    if gramps_path:
        version_match = re.search(r'python(\d+\.\d+)', gramps_path)
        if version_match:
            candidates.append(f'python{version_match.group(1)}')
    candidates.extend(("python3", "python"))

    found_exe = None
    if _validate_python_executable(sys.executable, gramps_path=gramps_path):
        found_exe = sys.executable
    else:
        for candidate in candidates:
            found = shutil.which(candidate)
            if found and _validate_python_executable(
                    found, gramps_path=gramps_path):
                found_exe = found
                break
    if found_exe is not None:
        # Only a success is cached, so a missing interpreter is looked
        # for again next time (e.g. after the user installs one).
        _PYTHON_EXE_CACHE[gramps_path] = found_exe
    return found_exe


def _validate_python_executable(candidate, gramps_path=None, timeout=5):
    """
    Confirm ``candidate`` is an actually-runnable Python interpreter,
    not merely a name that ``shutil.which()`` happened to resolve.

    :param candidate: Path to the candidate interpreter.
    :param gramps_path: If given, the probe also does exactly what
        upstream make.py's own ``listing`` command does --
        ``sys.path.insert(0, gramps_path)`` then import the two
        ``gramps.gen`` names it actually needs -- so a candidate that
        can run Python but can't import Gramps from this path (e.g. a
        system Python with a different major/minor version than the
        one this Gramps tree was built for) is rejected here instead
        of being handed to make.py, which would otherwise report
        success (exit 0) while having silently done nothing.
    :param timeout: Seconds to wait before giving up on a candidate
        that hangs (e.g. an interactive alias stub waiting on stdin).
    :returns: ``True`` if running ``candidate -c "..."`` produced the
        expected marker text; ``False`` on any failure, non-zero exit,
        timeout, or unexpected output.
    """
    probe = 'print("APS_PYTHON_OK")'
    if gramps_path:
        probe = (
            f'import sys; sys.path.insert(0, {gramps_path!r})\n'
            'from gramps.gen.const import GRAMPS_LOCALE\n'
            'from gramps.gen.plug import make_environment\n'
            'print("APS_PYTHON_OK")'
        )
    try:
        result = _run_subprocess([candidate, '-c', probe], timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0 and "APS_PYTHON_OK" in result.stdout


def run_upstream_command(script_path, version_code, command, addon_path,
                          output_dir):
    """
    Delegate `command` to the real upstream make.py bundled as
    `script_path`, so this tool never has to duplicate -- and
    therefore never has to keep in sync with -- gramps-project/
    addons-source's own packaging/listing rules.

    make.py expects to run with its target addon as a subdirectory of
    the current working directory, writing results to a sibling
    '../addons/<version>/...' tree. The output tree is staged via
    symlink (a real directory + copy-back as fallback where symlinks
    aren't permitted, e.g. unprivileged Windows) so results land
    directly in this tool's existing <version>/download,
    <version>/listings folders. The addon itself is staged via
    _stage_addon(), which also ensures every language with a compiled
    locale/<lang>/LC_MESSAGES/addon.mo is included in the listing (see
    that function's docstring) even when po/*-local.po alone wouldn't
    be enough for make.py to notice it.

    :param script_path: Path to the bundled make<NN>.py.
    :param version_code: Version code such as 'gramps52', passed
        through to make.py as-is (it only uses it to build output
        paths, matching this tool's own <version>/... layout).
    :param command: 'listing' (or any other command make.py supports
        that operates on a single addon by name).
    :param addon_path: Real path to the addon's source directory.
    :param output_dir: This run's <output_parent>/<version_code> output
        directory (the parent of download/ and listings/). Not
        necessarily where this script or its make<NN>.py siblings are
        installed -- AddonPackShip.py may point output_dir at a
        different, user-chosen parent folder.
    :returns: (success, stdout, stderr), where success is ``True``
        (ran and the expected output was verified on disk), ``False``
        (ran and failed, or ran but did not produce the expected
        output), or ``None`` (could not even be attempted -- no
        working standalone Python interpreter was found; the caller
        should fall back to the in-process, subprocess-free
        create_listing() instead of treating this as a hard failure).
    """
    addon_name = os.path.basename(addon_path)
    output_parent = os.path.dirname(os.path.abspath(output_dir))

    gramps_path = resolve_gramps_path()
    if not gramps_path:
        # None: could not even be attempted (see the tri-state note
        # in the docstring) -- let the caller fall back to
        # create_listing() instead of reporting a hard failure.
        return None, "", (
            "Could not resolve GRAMPSPATH for the upstream make.py "
            "(Gramps is not importable in this subprocess)."
        )

    with tempfile.TemporaryDirectory(prefix='aps_stage_') as stage_root:
        source_dir = os.path.join(stage_root, 'source')
        os.makedirs(source_dir, exist_ok=True)
        addons_link = os.path.join(stage_root, 'addons')
        staged_addon = os.path.join(source_dir, addon_name)

        extra_po_langs = _locale_languages(addon_path)
        addon_symlinked, stub_relpaths = _stage_addon(
            source_dir, addon_path, extra_po_langs)
        copy_back_addon = not addon_symlinked

        try:
            os.symlink(os.path.abspath(output_parent), addons_link,
                       target_is_directory=True)
            output_symlinked = True
        except OSError:
            output_symlinked = False
            os.makedirs(addons_link, exist_ok=True)

        env = os.environ.copy()
        env['GRAMPSPATH'] = gramps_path

        python_exe = _find_real_python_executable(gramps_path=gramps_path)
        if python_exe is None:
            # None (not False) is a deliberate third state here,
            # distinct from "ran and failed": it means delegation
            # could not even be attempted. run_command() treats this
            # as a signal to fall back to the bundled English-only
            # create_listing() -- which needs no subprocess at all --
            # rather than reporting a hard failure that produces
            # nothing on a machine with no working standalone Python
            # (e.g. a Gramps AIO install with no separate Python, on
            # a Windows PATH where 'python'/'python3' only resolve to
            # the Microsoft Store's non-functional alias stub) or none
            # that can actually import Gramps from gramps_path (e.g. a
            # system Python of a different major/minor version than
            # this Gramps tree was built for -- observed in practice
            # on a frozen macOS build).
            return None, "", (
                "No standalone Python 3 interpreter capable of"
                f" importing Gramps from {gramps_path!r} could be"
                " found on PATH to run the upstream make.py script."
            )

        cmd = [python_exe, os.path.abspath(script_path),
               version_code, command, addon_name]
        try:
            result = _run_subprocess(cmd, cwd=source_dir, env=env)
        except OSError as exc:
            # _find_real_python_executable() validates each candidate
            # before returning it, but that check can still miss a
            # packaging-specific quirk (as happened in practice on a
            # macOS .app build). Treat that the same as "no working
            # interpreter found" -- None, not False -- so the caller
            # falls back to the bundled create_listing() rather than
            # taking down the whole Gramps session.
            return None, "", (
                f"Could not run the upstream make.py with interpreter "
                f"{python_exe!r}: {exc}"
            )

        if copy_back_addon:
            # Copy back anything make.py generated/updated inside the
            # staged copy -- compiled locale/*.mo and merged po files.
            # 'listing' can only ever produce/modify those two
            # subtrees, so only they are copied back, rather than the
            # whole staged_addon tree: staged_addon is a full copy of
            # the *entire* addon (see _stage_addon()'s copy fallback),
            # which can include files this delegation has no business
            # touching -- e.g. the addon's own .gpr.py/.py source, or
            # (as happened in practice) another file that happened to
            # be locked because it was a live, currently-running
            # Gramps plugin file. Copying those back unnecessarily
            # both risks a permission failure on files that were never
            # actually changed, and risks silently propagating a
            # make.py bug into the addon's real source tree.
            #
            # The synthetic po stubs must never reach the real addon,
            # so they are removed from the staged copy first.
            for rel in stub_relpaths:
                stub_path = os.path.join(staged_addon, rel)
                if os.path.isfile(stub_path):
                    os.remove(stub_path)

            copy_warnings = []
            for subdir in ('locale', 'po'):
                staged_subdir = os.path.join(staged_addon, subdir)
                if os.path.isdir(staged_subdir):
                    copy_warnings.extend(_copy_tree_contents(
                        staged_subdir, os.path.join(addon_path, subdir),
                        lenient=True))
            for warning in copy_warnings:
                # Non-fatal: by this point the listing itself has
                # already been written to output_dir by the
                # subprocess above. These are just local-tree
                # translation-file conveniences (e.g. for offline
                # testing), so a locked/read-only file here should
                # not turn a successful listing into a reported
                # failure.
                print(f"  Warning: {warning}")

        if not output_symlinked:
            # A real (empty) 'addons' dir was created instead of a
            # symlink to output_parent -- copy whatever output landed
            # in it into this run's real output tree. Lenient here
            # too: a single locked file (e.g. a listing JSON open in
            # another program) should produce a warning, not abort a
            # run that otherwise completed.
            staged_output = os.path.join(addons_link, version_code)
            if os.path.isdir(staged_output):
                for warning in _copy_tree_contents(
                        staged_output,
                        os.path.join(output_parent, version_code),
                        lenient=True):
                    print(f"  Warning: {warning}")

        if command == 'listing' and result.returncode == 0:
            # Do not trust returncode == 0 alone as proof that
            # anything was actually produced. A subprocess that
            # silently ran nothing useful (e.g. python_exe resolved
            # to a non-functional stub that validation didn't catch,
            # or make.py itself changed its output layout) can still
            # exit 0 -- as happened in practice, with no console
            # output of any kind to hint at the problem. Verify the
            # one file this call must have produced actually exists.
            expected_json = os.path.join(output_dir, 'listings',
                                          'addons-en.json')
            if not os.path.isfile(expected_json):
                diag_stdout = result.stdout or '(no output captured)'
                diag_stderr = result.stderr or '(no output captured)'
                # None, not False: a script that exits 0 having
                # silently done nothing (see this function's own
                # preflight-probe comment above, and the ImportError
                # case that motivated it) is functionally identical to
                # "delegation could not be attempted" -- the
                # environment cannot make this upstream script do its
                # job, whatever the reason. Reporting a hard failure
                # here left the caller with no working listing at all
                # even though create_listing() (the existing fallback
                # for a genuinely unusable interpreter) runs in-process
                # against the same live Gramps and doesn't share
                # whatever problem just prevented a *separate*
                # interpreter from importing it.
                return None, "", (
                    f"make.py reported success (exit 0) but did not "
                    f"produce {expected_json}.\n"
                    f"Command: {' '.join(cmd)}\n"
                    f"Working directory: {source_dir}\n"
                    f"--- stdout ---\n{diag_stdout}\n"
                    f"--- stderr ---\n{diag_stderr}"
                )

        return result.returncode == 0, result.stdout, result.stderr


def _find_gpr_file(addon_path: str) -> str | None:
    """
    Find this addon's .gpr.py registration file.

    Tries the two conventional names first (matching / lowercased
    addon directory name), then falls back to the first .gpr.py found
    in the directory.

    :param addon_path: Path to the addon's source directory.
    :returns: Path to the .gpr.py file, or ``None`` if none was found.
    """
    addon_name = os.path.basename(addon_path)
    for candidate in [
        os.path.join(addon_path, f"{addon_name}.gpr.py"),
        os.path.join(addon_path, f"{addon_name.lower()}.gpr.py"),
    ]:
        if os.path.exists(candidate):
            return candidate
    for fn in os.listdir(addon_path):
        if fn.endswith('.gpr.py'):
            return os.path.join(addon_path, fn)
    return None


def _canonical_version_tuple(version_code):
    """
    Return a representative (major, minor, 0) VERSION_TUPLE for a
    version code like 'gramps61', e.g. (6, 1, 0).

    This is used only to evaluate a .gpr.py's own version-range gate
    (e.g. ``if (5, 2, 0) <= VERSION_TUPLE <= (6, 2, 0):``) for a
    *different* version than whichever Gramps is actually running --
    the patch digit is irrelevant to that comparison, so 0 is always
    safe to use.

    :returns: A 3-tuple, or ``None`` if version_code isn't in the
        expected 'grampsNN' form.
    """
    digits = _version_digits(version_code)
    if len(digits) < 2 or not digits.isdigit():
        return None
    return (int(digits[0]), int(digits[1:]), 0)


def _extract_literal_target_version(source):
    """
    Statically find a single, literal (hardcoded string)
    ``gramps_target_version=`` value across every ``register()`` call
    in a .gpr.py's source, without executing any of it.

    Many real .gpr.py files -- including ones with no version-range
    gate at all -- hand-write a single fixed version string here
    rather than computing it from ``major_version``. That's a genuine,
    precise compatibility declaration (this addon supports exactly
    this one version), just not expressed as a range. Detecting it
    statically lets check_gpr_version_coverage() give a real
    True/False verdict for that case instead of falling back to a
    generic "unverified".

    :param source: The .gpr.py file's source text.
    :returns: The literal string (e.g. ``'6.1'``) if every
        ``register()`` call that specifies ``gramps_target_version``
        with a plain string literal agrees on the same value, and at
        least one does. ``None`` if no call specifies one as a
        literal (it may be a computed expression like
        ``major_version``, or omitted), or if different calls
        disagree -- either way there's no single value to check
        against.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None

    literals = set()
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == 'register'):
            continue
        for kw in node.keywords:
            if (kw.arg == 'gramps_target_version'
                    and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)):
                literals.add(kw.value.value)

    return literals.pop() if len(literals) == 1 else None


def gpr_is_adaptive(addon_path: str) -> bool | None:
    """
    Whether this addon's .gpr.py is "adaptive": it decides for itself
    which Gramps versions it registers under, with a version-range
    gate such as ``if VERSION_TUPLE >= (5, 2, 0):`` around its
    register() calls.

    Only an adaptive .gpr.py can safely be packed into several
    Gramps versions at once, because only then does each Gramps
    version check the claim when it loads the addon. A .gpr.py that
    registers unconditionally, or that names one hardcoded
    ``gramps_target_version``, was written for one Gramps version;
    duplicating it into other versions lists it there as compatible
    without anyone having checked.

    Tested the same way as check_gpr_version_coverage(): the .gpr.py
    is run once with an impossible Gramps version (0.0.0). An
    adaptive .gpr.py registers nothing for that version.

    :param addon_path: Path to the addon's source directory.
    :returns: ``True`` when a version-range gate was found, ``False``
        when the .gpr.py registers even under the impossible version,
        or ``None`` when this could not be tested (no .gpr.py, Gramps
        not importable, or the .gpr.py raised an error).
    """
    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file:
        return None
    try:
        import gramps.version as gramps_version_module
        from gramps.gen.plug import make_environment
    except ImportError:
        return None
    try:
        with open(gpr_file, encoding='utf-8',
                  errors='backslashreplace') as fh:
            code_obj = compile(fh.read(), gpr_file, 'exec')
    except (OSError, SyntaxError):
        return None

    registered = []

    def register(*_args, **_kwargs):
        registered.append(True)

    original_tuple = gramps_version_module.VERSION_TUPLE
    original_major = gramps_version_module.major_version
    gramps_version_module.VERSION_TUPLE = (0, 0, 0)
    gramps_version_module.major_version = '0.0'
    try:
        exec(code_obj,  # pylint: disable=exec-used
             make_environment(_=lambda text: text),
             {'register': register, 'build_script': True})
    except Exception:  # pylint: disable=broad-except
        return None
    finally:
        gramps_version_module.VERSION_TUPLE = original_tuple
        gramps_version_module.major_version = original_major
    return not registered


def check_gpr_version_coverage(addon_path: str,
                                version_codes: list[str]) -> dict:
    """
    Check whether this addon's own .gpr.py would actually register
    itself under each of ``version_codes``, by re-exec'ing the file
    once per version with ``gramps.version.VERSION_TUPLE`` and
    ``major_version`` temporarily patched to that version's values.

    This exists because a multi-version build duplicates one built
    .addon.tgz into every selected version's download/ folder (see
    AddonPackShip.build_for_versions()) on the assumption that the
    addon's own code and .gpr.py are already compatible with all of
    them. That assumption can be wrong -- a .gpr.py written or
    updated while only a newer Gramps was installed may use syntax or
    values that a genuinely older target version's gate does not
    expect -- and the previous behaviour was to duplicate unchecked
    either way.

    Never rewrites the .gpr.py itself, even when it disagrees with a
    target version -- only reports the mismatch so the caller can
    refuse to duplicate into it. Silently rewriting version-related
    metadata during packaging is exactly the upstream make.py behavior
    (always bumping the version on every build) that motivated keeping
    this tool's own packaging engine in the first place.

    Most .gpr.py files have no explicit version-range gate at all
    (they just register unconditionally). A sentinel probe with an
    implausible version tells a genuine gate apart from this common
    case -- if register() fires even for that, there's no real gate.
    When there isn't one, this also checks for a hardcoded, literal
    ``gramps_target_version=`` string (see
    _extract_literal_target_version()): many real addons declare
    compatibility with exactly one version this way rather than a
    range, and that's a precise, checkable claim even without a gate.
    Only when neither a gate nor a literal value can be found is a
    version reported as genuinely unverified.

    :param addon_path: Path to the addon's source directory.
    :param version_codes: Version codes to check, e.g.
        ``['gramps52', 'gramps60', 'gramps61']``.
    :returns: ``{version_code: True/False/None}``. ``True`` means
        either a version-range gate registered under that version, or
        a hardcoded literal ``gramps_target_version`` matches it
        exactly. ``False`` means a gate excluded it (or raised while
        evaluating it), or a hardcoded literal names a different
        version. ``None`` means this could not be verified at all --
        no .gpr.py found, Gramps/the version module unavailable, or
        (the common case) no gate and no literal value either.
        Callers should treat ``None`` as "unverified", not as a
        failure, and should not treat it as equivalent to a confirmed
        ``True``.
    """
    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file:
        return {code: None for code in version_codes}

    try:
        import gramps.version as gramps_version_module
        from gramps.gen.plug import make_environment
    except ImportError:
        return {code: None for code in version_codes}

    with open(gpr_file, encoding='utf-8', errors='backslashreplace') as fh:
        source = fh.read()
    code_obj = compile(source, gpr_file, 'exec')

    original_tuple = gramps_version_module.VERSION_TUPLE
    original_major = gramps_version_module.major_version
    results = {}

    def _registers_under(target_tuple, version_label):
        """Exec the .gpr.py under a patched VERSION_TUPLE/major_version
        and report whether register() actually fired. Returns None on
        an exception during exec (ambiguous, not a clean signal either
        way), rather than False, so the sentinel probe below doesn't
        misread a genuinely gate-related crash as "no gate"."""
        registered = []

        def register(*_args, **_kwargs):
            registered.append(True)

        gramps_version_module.VERSION_TUPLE = target_tuple
        gramps_version_module.major_version = version_label
        try:
            exec(code_obj,
                 make_environment(_=lambda s: s),
                 {'register': register, 'build_script': True})
        except Exception:  # pylint: disable=broad-except
            return None
        return bool(registered)

    try:
        # Sentinel: an absurd version no real addon should legitimately
        # claim to support. If register() fires even under this, the
        # .gpr.py has no genuine version-range gate at all -- it's
        # registering unconditionally, and a True result below for any
        # real version_code would be a false positive (the developer
        # made no compatibility claim, positive or negative, not
        # confirmation the code actually works there). In that case
        # every result for this addon is reported as unverified rather
        # than falsely "covered", so callers know to warn rather than
        # duplicate silently.
        has_real_gate = _registers_under((0, 0, 0), '0.0') is not True
        literal_target_version = (
            None if has_real_gate else _extract_literal_target_version(source))

        for version_code in version_codes:
            target_tuple = _canonical_version_tuple(version_code)
            if target_tuple is None:
                results[version_code] = None
                continue
            target_label = _version_label(_version_digits(version_code))
            if not has_real_gate:
                if literal_target_version is not None:
                    results[version_code] = (
                        literal_target_version == target_label)
                else:
                    results[version_code] = None
                continue
            results[version_code] = _registers_under(
                target_tuple, target_label)
    finally:
        gramps_version_module.VERSION_TUPLE = original_tuple
        gramps_version_module.major_version = original_major

    return results


@contextlib.contextmanager
def _listing_language(glocale, lang):
    """
    Temporarily set Gramps' global locale language list to [lang]
    while one listing language is generated, and always put the
    original list back afterward.

    This module runs inside Gramps (AddonPackShip imports it), so
    glocale is the live locale of the whole Gramps session -- not a
    private copy, as it is for an upstream make.py run as a separate
    process. Earlier versions set ``glocale.language = [lang]`` and
    never restored it, leaving the session on whatever language was
    listed last (e.g. 'uk'). Gramps' Addon Manager reads that same
    list (glocale.get_language_list()) to choose which
    ``addons-<lang>.json`` to download, so it then asked for
    ``addons-uk.json``, got a 404, and logged a warning from its
    background thread -- which in Gramps 6.0.8 can crash GTK.

    :param glocale: Gramps' GRAMPS_LOCALE.
    :param lang: The language code to list, e.g. 'fr'.
    """
    saved = glocale.language
    glocale.language = [lang]
    try:
        yield
    finally:
        glocale.language = saved


def create_listing(addon_path: str, output_dir: str,
                    target_languages: list[str] | None = None) -> bool:
    """
    Create / update the addons-<lang>.json listing entries for this
    addon, for every language in ``target_languages``. 'en' is always
    included as the base/fallback listing language; it is added
    automatically even if not requested.

    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's ``<output_parent>/<version_code>``
        output directory.
    :param target_languages: Languages to generate listing entries
        for (e.g. ``['en', 'fr', 'nl']``). Defaults to English only
        when not given.
    :returns: ``True`` on success, ``False`` on failure.

    Uses exec() + gramps.gen.plug.make_environment() to parse the
    .gpr.py file once per requested language, with
    glocale.get_addon_translator() supplying the localized name/
    description text (falling back to English for addons that have no
    translation of their own for a given language) — the same approach
    used by make52.py's and make60.py's own "listing" command.

    Falls back to the legacy custom parser only when Gramps cannot be
    imported; in that case only English can be listed, since the
    legacy parser has no access to Gramps' translation machinery.
    """
    addon_name = os.path.basename(addon_path)

    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file:
        print(f"  Error: No .gpr.py file found for {addon_name}")
        return False

    # ── Check .tgz exists ────────────────────────────────────────────────────
    tgz_file = os.path.join(output_dir, 'download', f"{addon_name}.addon.tgz")
    if not os.path.exists(tgz_file):
        # Return True (not an error) so the UI shows ✓ with a warning
        # rather than ✗ with "Error:". A missing .tgz is a workflow
        # reminder ("Build first"), not a fault. This must be a plain
        # return, not sys.exit(): this function is called in-process
        # (see run_command()), and sys.exit() here would tear down the
        # whole calling Gramps application rather than just this step.
        print(f"  ⚠  {addon_name}.addon.tgz not found — run Build first.")
        print(f"  Skipping listing for {addon_name}.")
        return True

    # ── Resolve which languages to generate ───────────────────────────────────
    # 'en' is always produced; any other requested language still lists
    # every addon (falling back to English text) so the catalog for that
    # language remains a complete, usable addon list on its own.
    resolved_languages = []
    for lang in (target_languages or ['en']):
        lang = lang.strip()
        if lang and lang not in resolved_languages:
            resolved_languages.append(lang)
    if 'en' not in resolved_languages:
        resolved_languages.insert(0, 'en')
    target_languages = resolved_languages

    # Compile any *-local.po files to .mo so glocale.get_addon_translator()
    # can find them for the non-English languages requested above.
    compile_translations(addon_path, output_dir)

    use_gramps = True
    try:
        # Silence the PyGIWarning "Gtk was imported without specifying a
        # version first" that comes from gramps.gui transitively importing
        # Gtk. We target Gtk 3.0 because Gramps 5.2/6.0 use Gtk 3.
        try:
            import gi
            gi.require_version('Gtk', '3.0')
        except (ImportError, ValueError):
            pass  # gi not available or version already set — harmless

        from gramps.gen.plug import make_environment
        from gramps.gen.const import GRAMPS_LOCALE as glocale
    except ImportError as exc:
        print(f"  Warning: Could not import Gramps ({exc})")
        print("  Falling back to legacy gpr parser — only 'en' can be"
              " listed and help_url/some fields may be unreliable.")
        use_gramps = False

    listings_dir = os.path.join(output_dir, 'listings')
    os.makedirs(listings_dir, exist_ok=True)

    updated_any = False
    for lang in target_languages:
        if not use_gramps and lang != 'en':
            print(f"  Skipping '{lang}' listing (Gramps not importable)")
            continue

        plugins = []

        def register(ptype, **kwargs):
            kwargs['ptype'] = ptype
            plugins.append(kwargs)

        if use_gramps:
            with _listing_language(glocale, lang):
                local_gettext = glocale.get_addon_translator(
                    gpr_file, languages=[lang, 'en.UTF-8']
                ).gettext

                with open(gpr_file, encoding='utf-8',
                           errors='backslashreplace') as fh:
                    code = compile(fh.read(), gpr_file, 'exec')
                exec(code,
                     make_environment(_=local_gettext),
                     {'register': register, 'build_script': True})
        else:
            plugins = _parse_gpr_legacy(gpr_file, addon_name)

        if not plugins:
            print(f"  Error: register() was never called in "
                  f"{os.path.basename(gpr_file)} ('{lang}')")
            continue

        entries = []
        for p in plugins:
            if not p.get('include_in_listing', True):
                if lang == 'en':
                    print(f"  Skipping (include_in_listing=False): "
                          f"{p.get('name', '?')}")
                continue
            entry = _build_listing_entry(p, addon_name)
            entries.append(entry)
            print(f"  ✓ Listed [{lang}]: {entry['n']}")

        if not entries:
            print(f"  Nothing listed for {addon_name} ('{lang}')")
            continue

        if _write_listing_file(listings_dir, lang, entries):
            updated_any = True

    if not updated_any:
        print(f"  Nothing listed for {addon_name}")
        return False
    return True


def _listing_sort_key(entry):
    """
    Sort key for addons-<lang>.json entries: by 'n' (the name shown
    in the Addon Manager), case-insensitively, so a person reading the
    file finds an addon where the GUI lists it. Then 'i' and 't' as
    tiebreakers, so plugins sharing a name (e.g. a CSV importer and
    exporter) always come out in the same order.

    This is a reading order only. make52.py's single-addon merge
    assumes (type, id) order, but _reconcile_listing_with_gpr()
    repairs whatever that merge leaves, so file order no longer
    affects correctness.

    :param entry: One listing entry dict.
    :returns: A sortable tuple.
    """
    try:
        ptype = int(entry.get('t', 0))
    except (TypeError, ValueError):
        ptype = 0
    return (
        str(entry.get('n', '')).casefold(),
        str(entry.get('i', '')).casefold(),
        ptype,
    )


def _fresh_listing_entries(gpr_file, addon_name, lang):
    """
    Return the listing entries this addon's .gpr.py produces right now
    for `lang` -- the same exec() + make_environment() approach as
    create_listing() -- or None if Gramps can't be imported here.

    :param gpr_file: Path to the addon's .gpr.py.
    :param addon_name: The addon's directory name.
    :param lang: Listing language code, e.g. 'en'.
    :returns: A list of entry dicts, or None.
    """
    plugins = _gpr_register_calls(gpr_file, lang)
    if plugins is None:
        return None
    return [_build_listing_entry(p, addon_name) for p in plugins
            if p.get('include_in_listing', True)]


def _gpr_register_calls(gpr_file, lang='en'):
    """
    Return the keyword arguments of every register() call this .gpr.py
    makes right now, with its _() strings in `lang`, or None if Gramps
    can't be imported here.

    :param gpr_file: Path to a .gpr.py.
    :param lang: Language code for the _() strings, e.g. 'en'.
    :returns: A list of dicts (each with 'ptype' added), or None.
    """
    try:
        from gramps.gen.plug import make_environment
        from gramps.gen.const import GRAMPS_LOCALE as glocale
    except ImportError:
        return None

    plugins = []

    def register(ptype, **kwargs):
        kwargs['ptype'] = ptype
        plugins.append(kwargs)

    with _listing_language(glocale, lang):
        local_gettext = glocale.get_addon_translator(
            gpr_file, languages=[lang, 'en.UTF-8']).gettext
        with open(gpr_file, encoding='utf-8', errors='backslashreplace') as fh:
            code = compile(fh.read(), gpr_file, 'exec')
        exec(code,  # pylint: disable=exec-used
             make_environment(_=local_gettext),
             {'register': register, 'build_script': True})
    return plugins


def _pot_header_info(addon_path):
    """
    Collect what the template.pot header needs from this addon's
    .gpr.py file(s): name, version, plugin type, copyright holder and
    bug-report address.

    A bundle can register several plugins (e.g. a gramplet plus a
    library) but has one template.pot, so one registration names it:
    the first whose fname sits in the top folder of the bundle, else
    the first registration of all.

    :param addon_path: Path to the addon's (bundle's) top folder.
    :returns: A dict, or None when no registration could be read.
    """
    addon_name = os.path.basename(addon_path)
    preferred = _find_gpr_file(addon_path)
    if not preferred:
        return None
    gpr_files = [preferred] + sorted(
        os.path.join(addon_path, fn) for fn in os.listdir(addon_path)
        if fn.endswith('.gpr.py')
        and os.path.join(addon_path, fn) != preferred)

    calls = []
    for gpr_file in gpr_files:
        try:
            found = _gpr_register_calls(gpr_file, 'en')
        except Exception:  # pylint: disable=broad-except
            found = None
        if found is None:
            found = _parse_gpr_legacy(gpr_file, addon_name)
        calls.extend(found or [])
    if not calls:
        return None

    top_level = [c for c in calls if c.get('fname') and os.path.isfile(
        os.path.join(addon_path, str(c['fname'])))]
    main = (top_level or calls)[0]

    ptype = main.get('ptype', 2)
    if isinstance(ptype, str):
        ptype = PTYPE_TO_NUM.get(ptype.strip().upper(), 2)
    people = main.get('maintainers') or main.get('authors') or []
    emails = main.get('maintainers_email') or main.get('authors_email') or []
    return {
        'name': str(main.get('name') or addon_name),
        'version': str(main.get('version') or '0.0.0'),
        'type': PTYPE_POT_LABEL.get(ptype, 'plugin'),
        'holder': ', '.join(str(p) for p in people if p),
        'email': next((str(e) for e in emails if e), ''),
    }


def _relativize_pot_references(template_pot, addon_path):
    """
    Remove the absolute addon-folder path from the "#:" source
    reference lines of a template.pot made by an older build, so
    "#: /home/me/.../Addon/Addon.py:12" becomes "#: Addon.py:12".
    Only "#:" lines are touched; msgid/msgstr text never is.

    :param template_pot: Path to po/template.pot.
    :param addon_path: The addon folder the references are relative to.
    :returns: True when the file was rewritten, False when unchanged.
    """
    base = os.path.abspath(addon_path)
    prefixes = {base + os.sep, base.replace(os.sep, '/') + '/'}
    with open(template_pot, 'r', encoding='utf-8', newline='\n') as fh:
        lines = fh.read().split('\n')
    new = list(lines)
    for idx, line in enumerate(new):
        if line.startswith('#:'):
            for prefix in prefixes:
                line = line.replace(prefix, '')
            new[idx] = line
    if new == lines:
        return False
    with open(template_pot, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(new))
    return True


def _customize_pot_header(template_pot, info):
    """
    Replace the xgettext placeholders in the header of template_pot
    with values from the .gpr.py (see _pot_header_info()).

    Changed: the title line (also when it is an older title written by
    this function, so it follows the version), YEAR and the copyright
    holder, PACKAGE in the license line, Project-Id-Version, an empty
    Report-Msgid-Bugs-To, and charset=CHARSET. Left alone: a title
    someone wrote by hand, and the translator placeholders (FIRST
    AUTHOR, Last-Translator, Language-Team, PO-Revision-Date), which
    msginit or a .po editor fill in for each translator.

    :param template_pot: Path to po/template.pot.
    :param info: Dict from _pot_header_info().
    :returns: True when the file was rewritten, False when unchanged.
    """
    with open(template_pot, 'r', encoding='utf-8', newline='\n') as fh:
        lines = fh.read().split('\n')

    # The header is everything up to the first blank line after the
    # msgid "" / msgstr "" header entry.
    end = len(lines)
    seen_header_entry = False
    for idx, line in enumerate(lines):
        if line.startswith('msgid ""'):
            seen_header_entry = True
        elif seen_header_entry and not line.strip():
            end = idx
            break

    title_prefix = '# Translation template for the '
    title = (f"{title_prefix}{info['version']} {info['name']}"
             f" {info['type']} addon for Gramps.")
    year = str(datetime.date.today().year)
    new = list(lines)
    for idx in range(end):
        line = new[idx]
        if line == '# SOME DESCRIPTIVE TITLE.' or line.startswith(
                title_prefix):
            new[idx] = title
        elif line.startswith('# Copyright (C) YEAR'):
            holder = line[len('# Copyright (C) YEAR'):].strip()
            if holder in ("THE PACKAGE'S COPYRIGHT HOLDER", '') and \
                    info['holder']:
                holder = info['holder']
            new[idx] = f"# Copyright (C) {year} {holder}".rstrip()
        elif line.startswith('# This file is distributed under the same'
                             ' license as the PACKAGE package.'):
            new[idx] = line.replace('the PACKAGE package',
                                    f"the {info['name']} package")
        elif line.startswith('"Project-Id-Version:'):
            new[idx] = (f'"Project-Id-Version: {info["name"]}'
                        f' {info["version"]}\\n"')
        elif line == '"Report-Msgid-Bugs-To: \\n"' and info['email']:
            new[idx] = f'"Report-Msgid-Bugs-To: {info["email"]}\\n"'
        elif 'charset=CHARSET' in line:
            new[idx] = line.replace('charset=CHARSET', 'charset=UTF-8')

    if new == lines:
        return False
    with open(template_pot, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(new))
    return True


def _listing_entries_match(current, fresh):
    """
    Whether the entries already in a listing file for one addon
    (`current`) are exactly the ones its .gpr.py produces now
    (`fresh`): same count, one entry per plugin id, and every field
    _build_listing_entry() produces equal -- except 'g', which
    _patch_listing_target_version() sets separately. Extra fields an
    upstream make<NN>.py adds (e.g. make61.py's 'do') are ignored.
    """
    if len(current) != len(fresh):
        return False
    by_id = {}
    for entry in current:
        if entry.get('i') in by_id:
            return False  # duplicate entry for one plugin
        by_id[entry.get('i')] = entry
    for entry in fresh:
        existing = by_id.get(entry['i'])
        if existing is None:
            return False
        for key, value in entry.items():
            if key != 'g' and existing.get(key) != value:
                return False
    return True


def _listing_file_languages(listings_dir):
    """
    Return the language codes that already have an addons-<lang>.json
    in listings_dir, e.g. {'en', 'fr'}.

    :param listings_dir: A <version>/listings/ folder.
    :returns: A set of language codes (empty if the folder is missing).
    """
    if not os.path.isdir(listings_dir):
        return set()
    return {
        fname[len('addons-'):-len('.json')]
        for fname in os.listdir(listings_dir)
        if fname.startswith('addons-') and fname.endswith('.json')
    }


def _addon_translation_languages(addon_path):
    """
    Return the languages this addon has any translation files for:
    po/<lang>-local.po sources and compiled locale/<lang>/LC_MESSAGES/
    addon.mo files. Having a file does not mean the .gpr.py strings
    are translated -- see _gpr_strings_translated().

    :param addon_path: Path to the addon's source directory.
    :returns: A set of language codes, never including 'en'.
    """
    languages = set(_locale_languages(addon_path))
    po_dir = os.path.join(addon_path, 'po')
    if os.path.isdir(po_dir):
        for fname in os.listdir(po_dir):
            if fname.endswith('-local.po'):
                languages.add(fname[:-len('-local.po')])
    languages.discard('en')
    return languages


def _gpr_strings_translated(fresh, en_fresh):
    """
    Whether a language's listing entries carry at least one genuinely
    translated .gpr.py string: a plugin whose name ('n') or
    description ('d') differs from its English entry. Untranslated
    strings fall back to English through the addon translator, so
    entries identical to English mean nothing is translated.

    :param fresh: Entries from _fresh_listing_entries() for a language.
    :param en_fresh: The same addon's English entries.
    :returns: True if any name or description is translated.
    """
    english = {e['i']: e for e in en_fresh}
    for entry in fresh:
        en_entry = english.get(entry['i'])
        if en_entry is None:
            continue
        if entry.get('n') != en_entry.get('n') or (
                entry.get('d') != en_entry.get('d')):
            return True
    return False


def _apply_multilingual_rules(addon_path, output_dir, preexisting):
    """
    Decide which non-English listing files this addon may *create*,
    when the Multilingual option is on. Run after the listing
    generator and before _reconcile_listing_with_gpr().

    The rules:

    - A language that already had an addons-<lang>.json before this
      run is always updated with this addon's entries (by
      _reconcile_listing_with_gpr(), translated where a translation
      exists, English otherwise) -- other addons may be translated
      into it even if this one is not.
    - A language with no addons-<lang>.json yet gets a new one only if
      this addon's .gpr.py strings (plugin name or description) are
      actually translated into it. Having a po/<lang>-local.po or a
      compiled .mo is not enough: those can exist with the .gpr.py
      strings still untranslated, and the upstream make<NN>.py creates
      a file for every such language, filled with English text. Any
      such file this run created is removed again.

    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's <output_parent>/<version_code>.
    :param preexisting: Languages that had an addons-<lang>.json
        before this run (see _listing_file_languages()).
    """
    addon_name = os.path.basename(addon_path)
    listings_dir = os.path.join(output_dir, 'listings')
    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file or not os.path.isdir(listings_dir):
        return
    try:
        en_fresh = _fresh_listing_entries(gpr_file, addon_name, 'en')
    except Exception as exc:  # pylint: disable=broad-except
        print(f"  Warning: could not read the .gpr.py for languages: {exc}")
        return
    if en_fresh is None:
        print("  Warning: Gramps not importable -- non-English listings"
              " were not checked for translations.")
        return

    created_now = _listing_file_languages(listings_dir) - set(preexisting)
    candidates = (_addon_translation_languages(addon_path) | created_now)
    for lang in sorted(candidates - {'en'} - set(preexisting)):
        path = os.path.join(listings_dir, f"addons-{lang}.json")
        try:
            fresh = _fresh_listing_entries(gpr_file, addon_name, lang)
        except Exception as exc:  # pylint: disable=broad-except
            print(f"  Warning: could not check '{lang}' translations:"
                  f" {exc}")
            continue
        if fresh and _gpr_strings_translated(fresh, en_fresh):
            if not os.path.exists(path):
                # The generator did not make one (e.g. the bundled
                # English-only fallback ran) -- start an empty file;
                # _reconcile_listing_with_gpr() fills in the entries.
                try:
                    with open(path, 'w', encoding='utf-8') as fh:
                        fh.write('[]\n')
                except OSError as exc:
                    print(f"  Warning: could not create"
                          f" addons-{lang}.json: {exc}")
                    continue
            print(f"  addons-{lang}.json: new language listing --"
                  f" {addon_name} has a translated name or description")
        elif os.path.exists(path):
            try:
                os.remove(path)
                print(f"  Not creating addons-{lang}.json: {addon_name}"
                      f" has a '{lang}' translation file, but its .gpr.py"
                      " name and description are not translated.")
            except OSError as exc:
                print(f"  Warning: could not remove addons-{lang}.json:"
                      f" {exc}")


def _reconcile_listing_with_gpr(addon_path, output_dir):
    """
    Make sure every addons-<lang>.json under output_dir/listings/
    lists this addon exactly as its .gpr.py does now -- run after the
    'listing' command, whichever generator produced it.

    Needed because make52.py still has the old upstream single-addon
    merge: it inserts the new entry before the first existing line
    whose (type, id) sorts after it, and KEEPS the addon's old line
    wherever that sits. On a file not sorted by (type, id) this leaves
    a stale duplicate (e.g. Photo Tagging 1.2.4 *and* 1.1.3), and a
    later dedupe that keeps the last occurrence then kept the stale
    one. make60.py/make61.py replace the addon's entries instead, so
    they were not affected. Reported success was based only on
    addons-en.json existing, so nothing flagged it.

    When a file's entries for this addon differ from the .gpr.py
    (missing, stale, duplicated), all of this addon's entries are
    removed and the fresh ones inserted, and the file is written in
    name order (see _listing_sort_key()). Fields an upstream script added that this
    module does not produce (e.g. 'do') are carried over from the
    old entry for the same plugin id. Files that already match are
    left byte-for-byte untouched.

    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's <output_parent>/<version_code>.
    """
    addon_name = os.path.basename(addon_path)
    tgz_name = f"{addon_name}.addon.tgz"
    listings_dir = os.path.join(output_dir, 'listings')
    gpr_file = _find_gpr_file(addon_path)
    if not gpr_file or not os.path.isdir(listings_dir):
        return

    for path in sorted(glob.glob(os.path.join(listings_dir, 'addons-*.json'))):
        fname = os.path.basename(path)
        lang = fname[len('addons-'):-len('.json')]
        try:
            fresh = _fresh_listing_entries(gpr_file, addon_name, lang)
        except Exception as exc:  # pylint: disable=broad-except
            print(f"  Warning: could not check {fname} against the"
                  f" .gpr.py: {exc}")
            continue
        if fresh is None:
            print("  Warning: Gramps not importable -- listings were not"
                  " checked against the .gpr.py.")
            return
        try:
            with open(path, 'r', encoding='utf-8') as fh:
                existing = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(existing, list):
            continue

        current = [e for e in existing
                   if isinstance(e, dict) and e.get('z') == tgz_name]
        if _listing_entries_match(current, fresh):
            continue

        known = set(_build_listing_entry({}, addon_name)) | {
            'rm', 'rg', 're', 'h', 'a'}
        extras_by_id = {}
        for entry in current:
            extras = {k: v for k, v in entry.items() if k not in known}
            if extras:
                extras_by_id.setdefault(entry.get('i'), {}).update(extras)
        repaired = []
        for entry in fresh:
            merged = dict(extras_by_id.get(entry['i'], {}))
            merged.update(entry)
            repaired.append(merged)

        fresh_keys = {(e['t'], e['i']) for e in repaired}
        kept = [e for e in existing
                if not (isinstance(e, dict) and e.get('z') == tgz_name)
                and not (isinstance(e, dict)
                         and (e.get('t'), e.get('i')) in fresh_keys)]
        result = sorted(kept + repaired, key=_listing_sort_key)
        try:
            with open(path, 'w', encoding='utf-8') as fh:
                json.dump(result, fh, indent=2, ensure_ascii=False)
                fh.write('\n')
        except OSError as exc:
            print(f"  Warning: could not repair {fname}: {exc}")
            continue
        old_versions = ", ".join(
            f"{e.get('i')} {e.get('v')}" for e in current) or "none"
        new_versions = ", ".join(f"{e['i']} {e['v']}" for e in repaired)
        if old_versions == new_versions:
            print(f"  Updated {fname}: {addon_name} names/descriptions"
                  " now match the .gpr.py")
        else:
            print(f"  Repaired {fname}: was [{old_versions}],"
                  f" now [{new_versions}]")


def _parse_gpr_legacy(gpr_file, addon_name):
    """
    Fallback .gpr.py parser used only when Gramps cannot be imported.

    Limitations vs exec()+make_environment():
    - Cannot evaluate bare symbolic constants (STABLE, EXPERT, GRAMPLET …)
    - Multi-line values with bare constants may parse incorrectly

    Returns a list with one plugin dict (like register() would produce),
    or an empty list on failure.
    """
    metadata = {
        'id': addon_name.lower(),
        'name': addon_name,
        'description': '',
        'version': '0.0.0',
        'gramps_target_version': '5.2',
        'ptype': 'TOOL',
        'help_url': '',
        'status': 'STABLE',
        'audience': 'EVERYONE',
        'include_in_listing': True,
    }

    try:
        with open(gpr_file, 'r', encoding='utf-8') as fh:
            content = fh.read()

        # Extract ptype from register(PTYPE, …)
        import re
        m = re.search(r'register\s*\(\s*(\w+)', content)
        if m:
            metadata['ptype'] = m.group(1)

        # Extract simple quoted fields: field = "value" or field = 'value'
        # Handles _("..."), ("..." "..."), and single-quoted variants.
        for field in ['id', 'name', 'version', 'gramps_target_version',
                      'help_url', 'description']:
            # Two-pass: find the field assignment, then extract all quoted parts
            m = re.search(
                r'\b' + re.escape(field) + r'\s*=\s*(.+?)(?:,$|\),$)',
                content, re.DOTALL | re.MULTILINE
            )
            if m:
                raw = m.group(1)
                # Extract all quoted substrings (double or single) and join
                dq = re.findall(r'"([^"]*)"', raw)
                sq = re.findall(r"'([^']*)'" , raw)
                parts = dq if dq else sq
                if parts:
                    metadata[field] = ''.join(parts).strip()
                    metadata[field] = ''.join(parts).strip()

    except Exception as exc:
        print(f"  Legacy parser error: {exc}")
        return []

    return [metadata]



def extract_value(line):
    """
    Extract value from a line like: name = _("Something") 
    or multi-line: description = _("Line one " "Line two")
    Handles implicit string concatenation from Black formatting.
    """
    try:
        # Find = sign
        if '=' not in line:
            return ""
        
        value = line.split('=', 1)[1].strip()
        value = value.rstrip(',').strip()
        
        # Check if it's a variable reference (like major_version or MODULE_VERSION)
        if value in ['major_version', 'MODULE_VERSION']:
            # Try to resolve it by importing
            try:
                if value == 'major_version':
                    from gramps.version import major_version
                    return major_version
                elif value == 'MODULE_VERSION':
                    from gramps.version import MODULE_VERSION
                    return MODULE_VERSION
            except:
                return "5.2"  # fallback
        
        # Remove translation wrapper _( ) if present
        # Handle both _("...") and _('...')
        while value.startswith('_(') or value.startswith('glocale.translation.gettext('):
            if value.startswith('_('):
                value = value[2:].strip()
            elif value.startswith('glocale.translation.gettext('):
                value = value[28:].strip()
            
            # Remove trailing )
            if value.endswith(')'):
                value = value[:-1].strip()
        
        # Handle implicit string concatenation from multi-line Black formatting
        # e.g., "Packaging and distribution tool - create release-ready " 
        #       "Gramps addon plugin packages..."
        # Python concatenates adjacent string literals automatically
        parts = []
        current_part = ""
        in_quote = False
        quote_char = None
        
        i = 0
        while i < len(value):
            ch = value[i]
            
            if not in_quote:
                if ch in ('"', "'"):
                    in_quote = True
                    quote_char = ch
                    i += 1
                    continue
                elif ch.isspace():
                    i += 1
                    continue
            else:
                if ch == quote_char:
                    # Check if it's escaped
                    if i > 0 and value[i-1] == '\\':
                        current_part += ch
                    else:
                        # End of this string literal
                        parts.append(current_part)
                        current_part = ""
                        in_quote = False
                        quote_char = None
                    i += 1
                    continue
                else:
                    current_part += ch
            
            i += 1
        
        # If we exited while still in a quote, add what we have
        if current_part:
            parts.append(current_part)
        
        # Join all parts (Python's implicit concatenation)
        result = ''.join(parts)
        
        return result.strip()
    except Exception as e:
        print(f"  Warning: Could not extract value from '{line[:80]}...': {e}")
        return ""

def clean_addon(addon_path, output_dir):
    """Clean temporary Python cache files (safe for translation workflow)"""
    addon_name = os.path.basename(addon_path)
    print(f"Cleaning {addon_name}...")
    
    files_removed = 0
    
    # Remove __pycache__ directories
    pycache_dir = os.path.join(addon_path, '__pycache__')
    if os.path.exists(pycache_dir):
        shutil.rmtree(pycache_dir)
        print(f"  Removed: __pycache__/")
        files_removed += 1
    
    # Remove .pyc and .pyo files in root directory
    for pattern in ['*.pyc', '*.pyo']:
        for file in glob.glob(os.path.join(addon_path, pattern)):
            os.remove(file)
            print(f"  Removed: {os.path.basename(file)}")
            files_removed += 1
    
    # Remove backup files
    for file in glob.glob(os.path.join(addon_path, '*~')):
        os.remove(file)
        print(f"  Removed: {os.path.basename(file)}")
        files_removed += 1
    
    # Also check po directory for backup files
    po_dir = os.path.join(addon_path, 'po')
    if os.path.exists(po_dir):
        for file in glob.glob(os.path.join(po_dir, '*~')):
            os.remove(file)
            print(f"  Removed: po/{os.path.basename(file)}")
            files_removed += 1
    
    if files_removed == 0:
        print(f"  No temporary files found (already clean)")
    else:
        print(f"  Removed {files_removed} temporary file(s)")
    
    return True

def run_command(
        command: str, addon_path: str, output_dir: str,
        build_mode: str = 'beta',
        target_languages: list[str] | None = None,
        session_id: str | None = None,
        multilingual: bool | None = None,
        wait_callback=None,
        source_dir: str | None = None
) -> tuple[bool, str, str]:
    """
    Run one packaging command and return its outcome.

    This is the single entry point for the packaging engine: it holds
    the command dispatch logic previously duplicated between main()
    and AddonPackShip.py's own subprocess-launching code, now that
    AddonPackShip.py imports this module directly and calls this
    function in-process instead of shelling out to
    ``sys.executable`` (which, under a frozen/cx_Freeze build of
    Gramps, is the Gramps application itself rather than a usable
    Python interpreter -- see the module docstring history).

    Because this runs in-process, nothing it calls may call
    ``sys.exit()`` -- doing so would terminate the calling
    application, not just this packaging step. Any such calls have
    been converted to plain ``return`` statements in the functions
    this dispatches to. Any unexpected exception is caught here and
    reported as a failure rather than propagating into the caller.

    All of the functions this dispatches to communicate progress via
    ``print()``; that output is captured here so callers get the same
    ``(success, stdout, stderr)`` shape that used to come from
    ``subprocess.run(..., capture_output=True, text=True)``, without
    needing any changes on the caller's side.

    :param command: One of ``'build'``, ``'compile'``, ``'listing'``,
        ``'clean'``.
    :param addon_path: Path to the addon's source directory.
    :param output_dir: This run's ``<output_parent>/<version_code>``
        output directory.
    :param build_mode: ``'beta'`` or ``'release'`` -- only used by
        ``'build'``.
    :param target_languages: Languages to generate listing entries
        for -- only used by ``'listing'`` (English-only fallback
        path). Defaults to English only.
    :param session_id: When given (by AddonPackShip.py, once per GUI
        tool session), the CLI-equivalent of whatever this call ends
        up doing is appended to this plugin's own
        ``logs/<session_id>.log`` -- a teaching transcript a
        developer can read to learn how to drive make.py by hand.
        ``None`` (the default, used by this module's own CLI
        ``main()``) skips logging entirely.
    :param multilingual: Only used by ``'listing'``. Every
        ``addons-<lang>.json`` that already exists is updated with the
        addon either way (translated where a translation exists,
        English otherwise). ``True`` also lets the run create a new
        ``addons-<lang>.json`` when the .gpr.py name or description is
        translated into that language (see
        _apply_multilingual_rules()); ``False`` creates no new
        language files. ``None`` (the default,
        used by this module's own CLI ``main()``) falls back to the
        module-level ``ENABLE_NON_ENGLISH_LISTINGS`` constant.
        AddonPackShip.py's GUI always passes an explicit value here,
        from its "Multilingual" checkbox.
    :param wait_callback: Optional function with no arguments, called
        about ten times a second while this command waits on a child
        process (msgfmt, the interpreter probe, an upstream
        make<NN>.py) -- lets a GUI caller keep its window responsive.
        ``None`` (the default, used by this module's own CLI
        ``main()``) waits normally.
    :param source_dir: Only used by ``'build'``. Parent folder of the
        uncompressed per-addon source folders that are kept in step with
        each build (see update_source_folder()). Empty or ``None`` (the
        default) keeps no source folder.
    :returns: ``(success, stdout, stderr)``.
    """
    global _WAIT_CALLBACK  # pylint: disable=global-statement
    previous_wait_callback = _WAIT_CALLBACK
    _WAIT_CALLBACK = wait_callback
    try:
        return _run_command(command, addon_path, output_dir, build_mode,
                            target_languages, session_id, multilingual,
                            source_dir)
    finally:
        _WAIT_CALLBACK = previous_wait_callback


def _run_command(command, addon_path, output_dir, build_mode,
                 target_languages, session_id, multilingual,
                 source_dir=None):
    """
    The body of run_command(), separated so run_command() can set and
    reliably reset _WAIT_CALLBACK around it. See run_command() for the
    parameters and return value.
    """
    effective_multilingual = (
        ENABLE_NON_ENGLISH_LISTINGS if multilingual is None else multilingual)

    if not os.path.isdir(addon_path):
        return False, "", f"Error: Addon path does not exist: {addon_path}"

    # version_code is this tool's own output-directory naming (e.g.
    # 'gramps52'), passed in via output_dir = <output_parent>/<version_code>.
    # output_dir's parent is NOT necessarily where this script (and its
    # sibling make<NN>.py copies) live -- AddonPackShip.py lets the user
    # redirect output to a different parent folder (e.g. a Git repo
    # clone) independently of where the tool itself is installed. Use
    # this script's own location to find make<NN>.py, not output_dir's.
    version_code = os.path.basename(os.path.normpath(output_dir))
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    upstream_script = find_upstream_script(scripts_dir, version_code)
    addon_name = os.path.basename(addon_path)

    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()
    success = False

    try:
        with (contextlib.redirect_stdout(stdout_buffer),
              contextlib.redirect_stderr(stderr_buffer)):
            if command == 'build':
                # See module docstring: intentionally not delegated (no
                # automatic version increments).
                success = build_addon(addon_path, output_dir,
                                       build_mode=build_mode,
                                       source_dir=source_dir)
                _log_build_style_command(
                    'build', upstream_script, version_code, addon_name,
                    addon_path, output_dir, build_mode, success, session_id)
            elif command == 'compile':
                # See module docstring: intentionally not delegated (low
                # drift risk, no staging overhead needed).
                success = compile_translations(addon_path, output_dir)
                _log_build_style_command(
                    'compile', upstream_script, version_code, addon_name,
                    addon_path, output_dir, build_mode, success, session_id)
            elif command == 'listing':
                target_label = _version_label(_version_digits(version_code))
                # Which languages already had a listing file before
                # this run -- see _apply_multilingual_rules().
                languages_before = _listing_file_languages(
                    os.path.join(output_dir, 'listings'))
                listings_dir = os.path.join(output_dir, 'listings')
                upstream_result = None
                upstream_failure_detail = None
                if upstream_script:
                    # Delegating to the upstream make<NN>.py: kept as a
                    # subprocess call (inside run_upstream_command())
                    # rather than imported, because that script is
                    # fetched as-is from gramps-project/addons-source
                    # (see "Update make.py Scripts") and so is treated
                    # as untrusted, unmodified third-party code that
                    # should stay process-isolated.
                    upstream_result, up_stdout, up_stderr = (
                        run_upstream_command(upstream_script, version_code,
                                              'listing', addon_path,
                                              output_dir))
                    success = bool(upstream_result)
                    if up_stdout:
                        print(up_stdout,
                              end='' if up_stdout.endswith('\n') else '\n')
                    if up_stderr:
                        print(up_stderr,
                              end='' if up_stderr.endswith('\n') else '\n',
                              file=sys.stderr)
                    if upstream_result is not None:
                        # A real attempt was made (whether it
                        # succeeded or failed) -- log the actual
                        # make<NN>.py invocation, since that is the
                        # real upstream CLI tool this is teaching.
                        outcome = "succeeded" if success else "failed"
                        script_name = os.path.basename(upstream_script)
                        note = (
                            f"requires {addon_name}/ as a subdirectory"
                            " of the current directory, with"
                            f" ../addons/{version_code}/ as the"
                            " sibling output tree (see make.py's own"
                            " conventions)"
                        )
                        if not success:
                            # The explanatory note above is always the
                            # same text regardless of *why* this run
                            # failed -- on its own it gave no way to
                            # tell a real make.py error apart from
                            # this delegation's own layout assumptions
                            # not holding. Include whatever the
                            # subprocess actually said, so the log is
                            # useful for diagnosing this after the
                            # fact, not just for learning the
                            # equivalent CLI form.
                            failure_detail = (up_stderr or up_stdout
                                               or '(no output captured)')
                            # No truncation here (unlike the GUI
                            # dialog's 200-char cap in
                            # _collect_command_result()) -- this is a
                            # plain text log file with no size
                            # constraint to justify one, and a short
                            # cap has already once cut off the single
                            # most diagnostic detail (the actual
                            # resolved GRAMPSPATH value) in practice.
                            note += f"\n  Command output: {failure_detail}"
                        _log_session_command(
                            session_id,
                            f'python3 {script_name} {version_code} listing'
                            f' {addon_name}  # {outcome}',
                            note=note)
                    else:
                        # Could not really be attempted (e.g. no
                        # working standalone Python interpreter on
                        # this machine, or -- as observed in practice
                        # -- a version-mismatched interpreter that
                        # can't import the gramps tree at GRAMPSPATH;
                        # see run_upstream_command()'s docstring and
                        # its artifact-verification comment). Fall
                        # back below to the bundled, subprocess-free
                        # English-only generator rather than reporting
                        # a hard failure that produces nothing at all.
                        # Keep the real diagnostic (if any) so it's
                        # still logged rather than silently lost the
                        # moment recovery succeeds.
                        upstream_failure_detail = (
                            up_stderr or up_stdout or None)
                        print("  Falling back to bundled English-only "
                              "listing generator (any other languages "
                              "this addon has will not be included).")

                if not upstream_script or upstream_result is None:
                    if not upstream_script:
                        print(f"  No make{_version_digits(version_code)}.py"
                              f" found for {version_code} -- using bundled"
                              " English-only fallback. Use AddonPackShip's"
                              " \"Update make.py Scripts\" action to fetch"
                              " it from GitHub.")
                    if not effective_multilingual:
                        # Cheap early narrowing for this path only (we
                        # control it entirely, unlike the upstream
                        # script): avoids compiling/exec'ing languages
                        # that _remove_new_non_english_listings() would
                        # just delete again below. create_listing()
                        # itself is untouched and still accepts
                        # target_languages normally.
                        target_languages = ['en']
                    success = create_listing(addon_path, output_dir,
                                              target_languages)
                    fallback_note = None
                    if upstream_failure_detail:
                        fallback_note = (
                            "upstream make.py delegation was attempted"
                            " but could not actually produce a listing"
                            " -- falling back to this bundled"
                            " generator instead. What make.py reported:"
                            f"\n  {upstream_failure_detail}")
                    _log_session_command(
                        session_id,
                        f'python3 make_addon.py listing "{addon_path}"'
                        f' "{output_dir}"'
                        f'  # {"succeeded" if success else "failed"}',
                        note=fallback_note)
                if success:
                    # First make sure the listing really holds this
                    # addon's current .gpr.py entries -- make52.py can
                    # leave a stale duplicate behind (see
                    # _reconcile_listing_with_gpr()). Done before the
                    # 'g' correction below, since the repaired entries
                    # carry the running Gramps version in 'g'.
                    if effective_multilingual:
                        _apply_multilingual_rules(
                            addon_path, output_dir, languages_before)
                    else:
                        # Remove only the language files this run
                        # created; files that already existed are
                        # kept and updated just below.
                        _remove_new_non_english_listings(
                            listings_dir, languages_before)
                    # Updates the selected addon in EVERY listing file
                    # that is left, whatever its language and whether
                    # or not the addon has a translation for it.
                    _reconcile_listing_with_gpr(addon_path, output_dir)
                    # Correct 'g' (target version) for this addon's own
                    # entries: the addon's .gpr.py computed it from
                    # whichever single Gramps is actually installed,
                    # not from version_code.
                    _patch_listing_target_version(output_dir, addon_name,
                                                   target_label)
                    if os.path.isdir(listings_dir) and any(
                            fn.startswith('addons-') and fn.endswith('.txt')
                            for fn in os.listdir(listings_dir)):
                        print(f"  Note: Gramps {target_label} uses the "
                              "legacy addons-<lang>.txt listing format, "
                              "not JSON -- expected for Gramps versions "
                              "before 5.2, not an error.")
            elif command == 'clean':
                # See module docstring: intentionally not delegated
                # (preserves compiled translations for local testing).
                success = clean_addon(addon_path, output_dir)
                _log_build_style_command(
                    'clean', upstream_script, version_code, addon_name,
                    addon_path, output_dir, build_mode, success, session_id)
            else:
                print(f"Unknown command: {command}", file=sys.stderr)
                success = False
    except Exception as exc:  # pylint: disable=broad-except
        # Mirrors the previous subprocess boundary: a failure inside
        # the packaging engine must never propagate into (and
        # potentially crash) the process that called run_command().
        LOG.exception("run_command(%s) failed", command)
        print(str(exc), file=stderr_buffer)
        success = False

    return success, stdout_buffer.getvalue(), stderr_buffer.getvalue()


def main() -> None:
    """
    Command-line entry point.

    Kept for standalone/CI use (``python3 make_addon.py <command>
    <addon_path> <output_dir>``); AddonPackShip.py itself no longer
    goes through this -- it imports this module and calls
    run_command() directly. BUILD_MODE, ADDON_LANGUAGES and SOURCE_DIR
    environment variables are only read here, at the CLI boundary, and
    passed into run_command() as plain arguments.
    """
    if len(sys.argv) < 4:
        print("Usage: make_addon.py <command> <addon_path> <output_dir>")
        print("Commands: build, compile, listing, clean")
        sys.exit(1)

    command = sys.argv[1]
    addon_path = sys.argv[2]
    output_dir = sys.argv[3]
    build_mode = os.environ.get('BUILD_MODE', 'beta')
    requested = os.environ.get('ADDON_LANGUAGES', 'en')
    target_languages = [lang.strip() for lang in requested.split(',')
                         if lang.strip()]

    success, stdout, stderr = run_command(
        command, addon_path, output_dir, build_mode=build_mode,
        target_languages=target_languages,
        source_dir=os.environ.get('SOURCE_DIR') or None)

    if stdout:
        print(stdout, end='' if stdout.endswith('\n') else '\n')
    if stderr:
        print(stderr, end='' if stderr.endswith('\n') else '\n',
              file=sys.stderr)

    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()
