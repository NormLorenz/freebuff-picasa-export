# Picasa Folder Export

This is a Windows GUI automation tool. It drives **Google Picasa 3** through its
own interface. It moves through the folders, selects all photos in each folder,
and uses the Picasa built-in 'Save' (Ctrl+S) action. It also updates the caption
at the bottom of some photos. Steps 2 through 7 do not touch the file system
directly.

The application is written in Python. Starting from the root folder
`G:\My Drive\Pictures\Picasa`, it does these steps:

1. Go through the root folder and delete all empty folders (including folders
   that have only `.picasa.ini` and `.picasaoriginals` files).
2. Open the Picasa application and resize it to the correct dimensions (see the
   picture below, which is used for calibration).
3. Go to the top of the Picasa 'Folders' section and select the topmost folder.
4. Right-click 'Select All Pictures'.
5. If the Save action is not greyed out, click the 'Save (Ctrl+S)' action.
6. Move down one folder and repeat steps 4 and 5 for about 341 folders, until
   you reach the bottom.
7. Close the Picasa application.
8. Go through the root folder and delete all `.picasa.ini` and `.picasaoriginals`
   files.
9. Go through the root folder and add, update or delete a caption at the bottom
   of each photo, based on the caption attribute. This step may need a database
   that stores each photo and its caption. The database lets the tool see when a
   caption is added, changed or deleted, so it can decide whether to add, update
   or remove the caption, or do nothing.
10. Report the results of all the operations above in a CSV file.

Also create several tests that use the top five Picasa folders using and the root
folder `G:\My Drive\Pictures\Export`.

![Picasa window used for calibration](<Screenshot 2026-12-06 192116.png>)

## Summary

Picasa 3 is one owner-drawn Win32 window (`ytWindow`): its photo area, folder
tree and buttons are invisible to Windows accessibility, so the tool addresses
those with window-relative coordinates plus pixel templates from
`assets/templates/`, while menu commands (`Edit > Select All`,
`Edit > Clear Selection`) go through the real Win32 menu bar.

Per folder it performs the four steps the project was specified around:

1. **Select** every picture of the folder (`Edit > Select All`, the same command
   as the folder context menu's `Select All Pictures`).
2. **Export** — click the bottom-bar `Export` button, then `Export` in the
   `Export to Folder` dialog. Both are found by pixel template first and fall back
   to calibrated coordinates.
3. **Clear** the selection (`Edit > Clear Selection`, which also empties the photo
   tray in Picasa 3).
4. **Advance** with `Down` in the tree, skipping group headers (`2017`,
   `Folders (341)`) detected by their expand-button icon, and verifying that an
   actual scroll happened when the tree moves.

Completion is detected by watching the export folder on disk (size/mtime of
media files, stable for a few seconds), so the report reflects what Picasa really
wrote. Picasa opens the destination in Explorer after every export, which steals
the foreground — the runner refocuses Picasa before the next folder. Those
Explorer windows are left open for you to close.

## Structure

```mermaid
graph LR
    root["picasa-export"]

    root --> pkg["picasa_export/<br/>automation package"]
    root --> tests["tests/<br/>headless unit tests (fakes)"]
    root --> assets["assets/<br/>calibration + templates"]
    root --> tools["tools/<br/>recalibration scripts"]
    root --> docs["docs/USAGE.md"]
    root --> reports["reports/<br/>generated, git-ignored"]
    root --> cfg["requirements.txt · pytest.ini · .gitignore"]
    root --> followup["FOLLOWUP.md<br/>acceptance notes"]

    pkg --> entry["__main__.py · cli.py<br/>argument parsing, run orchestration"]
    pkg --> win["window.py · launcher.py<br/>find / start / resize / close Picasa"]
    pkg --> app["picasa.py · menus.py<br/>the four per-folder GUI steps"]
    pkg --> walk["walker.py<br/>folder-tree cursor"]
    pkg --> run["runner.py<br/>export loop + DestinationWatcher"]
    pkg --> see["vision.py · driver.py<br/>template match · mouse, keys, screenshots"]
    pkg --> rep["report.py<br/>markdown / csv / json report"]
    pkg --> chk["verify.py · config.py<br/>calibration checks and geometry"]

    assets --> calib["calibration.json<br/>coordinates, destination root"]
    assets --> tmpl["templates/*.png<br/>Export button, folder icon, header"]

    tools --> capture["capture_window.py<br/>screenshot + row measurements"]
    tools --> crop["crop_templates.py<br/>re-crop templates"]
```

## How a run flows

```mermaid
flowchart TD
    A["python -m picasa_export"] --> B{"Picasa already open?"}
    B -- no --> C["launch Picasa3.exe"]
    B -- yes --> D["attach to its window"]
    C --> E["resize to 1152x737, verify"]
    D --> E
    E --> F["walk to the first folder row"]
    F --> G["snapshot export folder"]
    G --> H["Select All, Export, Export"]
    H --> I["wait until the folder stops growing"]
    I --> J["clear selection and tray, refocus Picasa"]
    J --> K{"more folders?"}
    K -- yes --> L["press Down, skip headers"]
    L --> G
    K -- no --> M["write report (md / csv / json)"]
    M --> N["close Picasa unless --no-launch"]
```

## Usage

Install the dependencies, then run from the project root:

```
pip install -r requirements.txt
```

```
# Proof of concept: export the first two folders only
python -m picasa_export

# Same with debug logging
python -m picasa_export -v

# Check calibration without exporting anything
python -m picasa_export --dry-run

# Verify buttons and folder rows sit on their calibrated coordinates
python -m picasa_export --verify

# Export 10 folders from a specific tree row, to a chosen report folder
python -m picasa_export --limit 10 --start-row-y 317 --reports-dir reports

# Walk the whole tree (~341 folders)
python -m picasa_export --all

# Attach to a Picasa you started yourself and leave it open afterwards
python -m picasa_export --no-launch
```

Folder range, destination root, timings and window size are adjustable with
`--limit`, `--start-row-y`, `--export-root`, `--settle`, `--timeout` and
`--window-size`; point at a non-standard install with `--picasa-exe` or
`PICASA_EXE`. Full details in [`docs/USAGE.md`](docs/USAGE.md).

Leave the mouse alone during a run: the automation moves it, and PyAutoGUI's
corner failsafe aborts the run if the pointer is thrown into a screen corner.

## Report

Each run writes three files into `reports/` (git-ignored):

| File | Contents |
| --- | --- |
| `export_report_<timestamp>.md` | summary, per-folder table, errors |
| `export_report_<timestamp>.csv` | one row per folder: status, file count, size, duration, error |
| `export_report_<timestamp>.json` | the same data for other tooling |

## Tests

```
python -m pytest -q
```

The suite is headless: it uses fakes for the driver, Picasa window, folder walker
and destination watcher, so it runs anywhere without Picasa installed.

## Recalibrating

If Picasa's window size or display scaling changes:

```
python tools/capture_window.py   # saves calibration/live_now.png + row measurements
python tools/crop_templates.py   # re-crops templates from the calibration screenshots
```

then update `assets/calibration.json` (`tree_first_folder_row_y` in particular).

## Project brief

Originally specified as: automate the desktop Google Picasa application to
extract photos into export folders with Python (instead of AutoHotkey), walking
roughly 341 folders by (1) `Select All Pictures`, (2) `Export` then `Export`,
(3) `Clear Items from the selection` then `Clear Tray`, (4) move down to the next
folder — for example to establish whether many albums can be exported without
manual intervention.

### TODO: features to build next

1. Select individual photographs, albums, or entire folders.
2. Apply all previously saved Picasa editing instructions.
3. Specify maximum image dimensions.
4. Specify JPEG quality.
5. Select the destination folder.
6. Automatically determine the screen coordinates.
