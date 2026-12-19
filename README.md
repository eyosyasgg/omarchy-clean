# Omarchy Clean

An interactive disk cleanup checklist for [Omarchy](https://omarchy.org/). See which caches have grown, inspect the paths, and choose what to remove. Nothing starts checked.

```text
 OMARCHY CLEAN                                      18.2 GiB free on /
 2 selected   ~372.3 MiB

     ITEM                                      STATUS       ESTIMATE
 [ ] Pacman · all package downloads            sudo           3.0 GiB
 [ ] Archived crash dumps                      sudo           2.1 GiB
 [ ] Codex runtime download                    review         1.4 GiB
 [x] Copilot older downloads                   cache       235.4 MiB
 [x] Image thumbnails                          cache       136.9 MiB
  -  Google Chrome web cache                   locked      128.0 MiB

 File previews regenerate when viewed.

 5/6  i details  a show empty  r rescan  q quit

 ↑↓ move   Space toggle   Enter review   Esc cancel
```

## Try it without deleting anything

Use a normal user terminal on Omarchy or Arch Linux. The executable uses Python 3.11 or newer with `curses` and requires no pip packages.

```bash
git clone https://github.com/eyosyasgg/omarchy-clean.git
cd omarchy-clean
./omarchy-clean --list
./omarchy-clean --dry-run
```

In the dry run, press **Space** to check items and **Enter** to review. Press **Enter** again to print the selected paths and commands, then exit without changing anything.

## Install

From the cloned directory, copy the script to your user bin directory.

```bash
install -Dm755 omarchy-clean "$HOME/.local/bin/omarchy-clean"
omarchy-clean
```

If your shell can't find the command, run `~/.local/bin/omarchy-clean` directly. If you already have an alias or function called `omarchy-clean`, check `type -a omarchy-clean` first. An older definition can take precedence over the executable.

Run the tool as your own user. Scanning requires no administrator access. After confirmation, selected system actions request `sudo`. The script refuses to run as root.

## Controls

| Key | Action |
| --- | --- |
| ↑ / ↓ or `k` / `j` | Move through the list |
| Space | Toggle one item |
| `i` | Inspect target paths, commands and warnings |
| `a` | Show or hide empty categories |
| `r` | Rescan and reset the selection |
| Enter | Review selected items |
| PgUp / PgDn or `g` / `G` | Page through a long list or jump to the start or end |
| `y` | Confirm deletion at the end of the review |
| `n` or Esc | Return from review |
| `q` | Quit without starting cleanup |

For a locked item, highlight it to see why it was skipped. Close the relevant app or wait for the package operation to finish, then press `r`.

### Command-line options

| Command | Result |
| --- | --- |
| `omarchy-clean` | Open the interactive checklist |
| `omarchy-clean -l` or `--list` | Print a read-only report |
| `omarchy-clean -n` or `--dry-run` | Rehearse a selection without deleting anything |
| `omarchy-clean -a` or `--all` | Include empty categories without selecting them |
| `omarchy-clean --list --all` | Show the full report with descriptions |

When input or output is redirected, the tool prints a report and exits. There is no automatic deletion mode.

## What it can clean

| Category | Scope |
| --- | --- |
| Pacman | Keep the newest cached version of each package or remove all cached downloads. These options are mutually exclusive. Installed packages stay in place. |
| Yay | Untracked built package archives in recognized Git build directories. Keeps source files, recipes and Git history. |
| System logs | Compressed systemd crash dumps older than an hour and archived journal files above a 100 MiB target. |
| Codex | Web caches, component downloads, cached runtime, older daemon versions, and specific test caches and package downloads in dated scratch folders. |
| Browsers and media | Chrome and Chromium web caches, older component downloads, and Spotify streaming caches. |
| Development | uv, npm, Cargo, Go, mise, VS Code caches and older Copilot downloads. Removing unused mise tools has its own preview and confirmation. |
| Graphics and desktop | Mesa and NVIDIA shader caches, Winetricks downloads, thumbnails and Omarchy image previews. |
| Recovery and Trash | Eligible NVIDIA rollback folders older than the running driver, plus desktop Trash. Review both carefully. |

The scanner uses the default Omarchy paths. It checks for available apps and files, so the list varies by machine. Pacman cleanup uses `paccache` from `pacman-contrib`. Other integrations use local tools such as Git, mise, GNU find and journalctl.

## Before confirming

- **Deletion is permanent.** Clearing Trash removes the files and their restore information. Removing rollback packages or installer caches can make offline recovery harder.
- **Inspect unfamiliar items with `i`.** The tool checks for open files, mounts, symlinks and changed targets. Close applications that could write to the selected folders during cleanup.
- **Cache sizes are estimates.** Btrfs compression, shared blocks, snapshots and concurrent writes affect the space recovered. The final report shows the measured change in free space on `/`.
- The checklist does not offer to delete whole browser profiles, Codex chats, project repositories, swap files, Btrfs snapshots or installed drivers.

## Update or uninstall

To update, run these commands in the clone.

```bash
git pull --ff-only
install -Dm755 omarchy-clean "$HOME/.local/bin/omarchy-clean"
```

To uninstall the user-local copy, run `rm -- "$HOME/.local/bin/omarchy-clean"`. If you added a shell wrapper yourself, remove that definition too.

## Tests

```bash
python3 -B -m unittest discover -s tests -v
```

The tests use temporary home directories and simulated system commands. They never request sudo or clean your actual caches.
