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
3. Move to the top of the Picasa 'Folders' section to a folder whose name starts
   with '20000217' and select that folder.
4. Right-click 'Select All Pictures'.
5. Then move to the first picture and and right click on that picture. If the 
   'Save' action is not greyed out, click the 'Save (Ctrl+S)' action. Answer
   the dialog 'Save changes to disk?'
6. Move down one folder and repeat steps 4 and 5 for the complete tree, from
   `20000217` (`TOP_FOLDER`) to `ZZ Wilhelmshaven Germany` (`BOTTOM_FOLDER`),
   about 346 folders.
7. Close the Picasa application.
8. Go through the root folder and delete all `.picasa.ini` and `.picasaoriginals`
   files.
9. Go through the root folder and add, update or delete a caption at the bottom
   of each photo, based on the caption attribute. This step needs a database
   that stores each photo and its caption. The database lets the tool see when a
   caption is added, changed or deleted, so it can decide whether to add, update
   or remove the caption, or do nothing.
10. Report the results of all the operations above in a CSV file with a date and
   time stamp placed in a folder called `reports`.

Also create several tests that use the top Picasa folder (`20000217`) and the
root folder `G:\My Drive\Pictures\Export`.

![Picasa window used for calibration](<Screenshot 2026-12-29 081441.png>)

## Summary

The tool is the Python package `picasa_export`. It runs the ten steps in
order and writes a CSV report for each run. Steps 2 through 7 use `pyautogui`
to drive the Picasa 3 window. Steps 1, 8, 9 and 10 use files, SQLite and Pillow.

## Structure

```mermaid
flowchart LR
    CLI[cli.py] --> P[pipeline.py]
    P --> FS[filesystem.py]
    P --> GUI[gui.py + calibration.py]
    P --> META[photo_metadata.py]
    P --> DB[database.py]
    P --> CAP[captions.py]
    P --> REP[report.py]
```

- `picasa_export/config.py` - default paths, top folder name, extensions.
- `picasa_export/calibration.py` - Picasa window positions from the screenshot.
- `picasa_export/filesystem.py` - empty folder cleanup and Picasa file cleanup.
- `picasa_export/gui.py` - Picasa 3 window controls with pyautogui.
- `picasa_export/photo_metadata.py` - reads the Title (caption) from the photo file metadata.
- `picasa_export/database.py` - SQLite table of photo captions.
- `picasa_export/captions.py` - draws, updates or removes the caption band.
- `picasa_export/report.py` - writes `reports/report_YYYYMMDD_HHMMSS.csv`.
- `picasa_export/pipeline.py` - runs steps 1 to 10.
- `picasa_export/cli.py` - command line entry point.

## How a run flows

```mermaid
flowchart TD
    S1[1. Delete empty folders] --> S2[2. Open and resize Picasa]
    S2 --> S3[3. Select top folder]
    S3 --> S4[4. Select All Pictures]
    S4 --> S5[5. Click Save if enabled]
    S5 --> S6[6. Next folder, repeat ~346 times]
    S6 --> S7[7. Close Picasa]
    S7 --> S8[8. Read photo Titles, delete Picasa files]
    S8 --> S9[9. Add, update, delete or keep captions]
    S9 --> S10[10. Write CSV report]
```

## Usage

```
pip install -r requirements.txt
python -m picasa_export --root "G:\My Drive\Pictures\Picasa"
```

Options:

- `--folders N` - number of folders in the GUI loop (default 346).
- `--reports-dir PATH` - report folder (default `reports`).
- `--db PATH` - caption database (default `data/captions.db`).
- `--layout PATH` - JSON file to adjust Picasa window positions.
- `--picasa-exe PATH` - Picasa 3 executable (or set `PICASA_EXE`).
- `--skip-gui` - skip steps 2 to 7.
- `--skip-empty-cleanup` - skip step 1.

To start with a test tree, use the Export root and the test folders:

```
python -m picasa_export --root "G:\My Drive\Pictures\Test" --folders 1
```

## Report

Each run writes `reports/report_YYYYMMDD_HHMMSS.csv` with the columns
`timestamp, step, folder, file, action, status, detail`.

## Tests

```
python -m pytest
```

The tests use the `Export` root and folder names based on the top Picasa folder
(`20000217`). They build this tree in a temporary folder named `Export`, so the
real `G:\My Drive\Pictures\Export` folder is not changed. A fake driver
replaces the Picasa 3 window.

`tests/test_picasa_launch.py` and `tests/test_e2e.py` use the real Picasa 3
window. The launch test opens Picasa 3 and closes it, then checks that the
window is gone. It is skipped on other systems, when Picasa 3 is not installed,
or when Picasa 3 is already open. Set `PICASA_EXE` to point to another
executable.

The E2E test in `tests/test_e2e.py` runs all ten steps, then runs the pipeline
two more times with the same caption database. It checks kept captions, a
changed Title and a removed Title. It uses the `Test` root and changes files in
that root. It is skipped on other systems, when Picasa 3 is not installed, when
Picasa 3 is already open, or when the `Test` root is missing. See `E2E.md`.

## Project brief

The caption database records the wanted caption from the photo file Title and the
caption drawn on the photo. This lets step 9 see an added, changed or deleted
caption between runs. The caption is drawn on a dark band at the bottom of the
photo. The stored band height lets a later update or delete remove the old band
without stacking bands or touching the original photo area.
