# Picasa folder export — usage

Starts Picasa 3, sizes its window to 1152×737 (the size `assets/calibration.json`
was measured on), exports whole folders one after another and writes a report of
what was exported.

## Install

```
pip install -r requirements.txt
```

## Run

Picasa does not need to be open: the tool launches `Picasa3.exe` when no Picasa
window exists and closes it again after the last folder has been exported (pass
`--no-launch` to attach to a running one and leave it open instead, or
`--picasa-exe <path>` / `PICASA_EXE` to point at a non-standard install). The
folder tree must be visible with the `Folders` group expanded; the run starts at
the folder row configured in `assets/calibration.json`
(`tree_first_folder_row_y`).

```
# Proof of concept: export the first two folders only
python -m picasa_export

# Same thing, with debug logging
python -m picasa_export -v

# Check calibration without exporting anything
python -m picasa_export --dry-run

# Verify that the buttons and folder rows sit on the calibrated coordinates
python -m picasa_export --verify

# Export 10 folders starting from a specific tree row, to a different report folder
python -m picasa_export --limit 10 --start-row-y 317 --reports-dir reports

# Walk the whole tree (~341 folders)
python -m picasa_export --all
```

The mouse is moved by the automation: leave the machine alone during a run, and
keep the PyAutoGUI failsafe in mind (throwing the mouse into a screen corner
aborts the run).

## What it does per folder

The four steps from the README:

1. Select every picture of the folder with Picasa's `Edit > Select All` command
   (the same command as the folder context menu's `Select All Pictures`; the
   menu bar is the only part of Picasa that Windows accessibility exposes, so it
   is used instead of clicking a context-menu entry).
2. Click the `Export` button in Picasa's bottom bar, then `Export` in the
   `Export to Folder` dialog. Both buttons are found by pixel template first and
   fall back to calibrated coordinates.
3. Clear the selection with `Edit > Clear Selection`, which also empties the
   photo tray (the tray mirrors the selection in Picasa 3).
4. Press `Down` in the tree to select the next folder. Group header rows
   (`2017`, `Folders (341)`) are detected by their expand-button icon and skipped,
   and scrolling is handled by checking whether the tree content moved.

Picasa keeps the destination it is already configured with, so each folder lands
in its own export folder (by default `G:\My Drive\Pictures\Export\<folder>`).
`--export-root` tells the reporter where to look; it does not type into Picasa's
dialog (that dialog has no accessible edit control and its pre-filled location
already appends the folder name).

## Report

Each run writes three files into `reports/`:

- `export_report_<timestamp>.md` — summary, per-folder table, errors
- `export_report_<timestamp>.csv` — one row per folder (status, file count,
  size, duration, error)
- `export_report_<timestamp>.json` — the same data for other tooling

Exported photos are attributed to a folder by diffing the export root before and
after each export, so the report reflects what Picasa actually wrote to disk.

## Calibration

Picasa 3 is one owner-drawn window (`ytWindow`): its photo area, tree and
buttons are invisible to Windows accessibility, so those are addressed by a
window-relative coordinate plus a pixel template. Menu commands are not
pixel-driven at all — they go through the real Win32 menu bar.

- `assets/calibration.json` — coordinates, measured on a 1152×737 Picasa window
- `assets/templates/*.png` — `Export` button, dialog `Export` button, folder
  icon (normal/selected), expanded group header

`python -m picasa_export --verify` starts/sizes Picasa, then reports how each
calibrated coordinate lines up with the live window: window size, tree region,
tree row click x, the first folder row and the row pitch, the bottom-bar
`Export` button, and the dialog's `Export` button (the dialog is opened and
cancelled, nothing is exported). Any `FAIL` means `calibration.json` no longer
matches this Picasa window.

If Picasa's window size or UI scaling changes, recapture the screenshot and
re-crop the templates:

```
python tools/capture_window.py   # saves calibration/live_now.png + row measurements
python tools/crop_templates.py   # re-crops templates from calibration/ screenshots
```

`--start-row-y` overrides the starting tree row without editing the JSON, and the
dry run warns when the live window size differs from the calibrated size.

## Limitations

- The whole run happens through mouse/keyboard input, so the desktop must stay
  free and Picasa must stay in the foreground (the tool re-focuses Picasa after
  each export, because Picasa opens the destination folder in Explorer).
- Folder names are read back from the created export folders; folders that
  produce no files are reported by their tree row.
- Resize/quality are whatever Picasa's dialog is set to (1024 px "Normal" by
  default). Setting them from the CLI is deliberately left for later — see the
  README's TODO list.
- `python -m picasa_export --limit 2` performs real exports. Nothing is deleted
  from the Picasa library. Exporting a folder twice keeps both copies: Picasa
  appends `-002`, `-003`, … instead of overwriting.
- Each export makes Picasa open the destination in Explorer; the tool refocuses
  Picasa afterwards but leaves those Explorer windows for you to close.
