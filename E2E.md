# Picasa Folder Export - End-to-End (E2E) Test

This document describes the end-to-end test for the application. The
application steps 1 through 10 are in `README.md`. The discovery work and the
proof of concept are in `POC.md`.

The E2E test must use the same architecture and code that the release uses. It
does not call private shortcuts. It runs the real pipeline
(`picasa_export.pipeline.run_pipeline`) and the real Picasa driver
(`picasa_export.gui.PicasaGui`), the same code that `python -m picasa_export`
uses.

## What the E2E test covers

The E2E test runs the ten steps in order:

1. Delete empty folders under the E2E root, including folders that hold only
   `.picasa.ini` and `.picasaoriginals`.
2. Open Picasa 3 and resize the window to the calibration size (`1102 x 710`,
   from `Screenshot 2026-12-29 081441.png`).
3. Select the top folder in the Picasa `Folders` list.
4. Right-click the photo area and click `Select All Pictures`.
5. If the Save icon is not greyed out, click `Save (Ctrl+S)` and answer the
   `Save changes to disk?` dialog.
6. Move down one folder and repeat steps 4 and 5.
7. Close Picasa 3.
8. Read the Title (caption) from each photo, then delete all `.picasa.ini`
   files and `.picasaoriginals` folders.
9. Add, update, delete, or keep the caption on each photo, based on the caption
   database.
10. Write the CSV report to `reports/report_YYYYMMDD_HHMMSS.csv`.

## Test data

### File system root

The E2E test uses the file system folder:

```
G:\My Drive\Pictures\Test
```

Use this root for steps 1, 8 and 9. Do not point the E2E test at the production
root `G:\My Drive\Pictures\Picasa`, because step 1 and step 8 delete working production files.

### Picasa folders

The E2E test uses these Picasa application folders for steps 2 through 7:

- `folder1`
- `subfolder1`
- `folder2`
- `subfolder2`

`folder1` is one of the 346 folders in the Picasa tree and has 4 photos (see
`POC.md`, section 2). The new calibration screenshot shows `folder1` near the
bottom of the folder list, not at the top. The E2E test must select the top
folder in the test tree first. If the test root holds only these folders, the
first tested folder becomes the top row of the list.

Note: `goto_top_folder()` clicks the first folder row and presses `Home`. Step
6 then moves down with the `Down` key. If the test root also holds other
folders, the folder order in the Picasa list must be known before the test
checks the results.

## How to run

Install the requirements, then run the tool on the `Test` root:

```
pip install -r requirements.txt
python -m picasa_export --root "G:\My Drive\Pictures\Test" --folders 4 \
    --reports-dir reports --db data/captions_e2e.db
```

Options that the E2E test uses:

- `--root PATH` - the E2E root (`G:\My Drive\Pictures\Test`).
- `--folders N` - number of folders in the GUI loop. Use 4 for the four
  folders above, or 346 for the full tree.
- `--reports-dir PATH` - report folder (default `reports`).
- `--db PATH` - caption database. Use a separate database for the E2E test so
  the production captions are not changed.
- `--skip-gui` - skip steps 2 through 7, to check steps 1, 8, 9 and 10 only.
- `--skip-empty-cleanup` - skip step 1.
- `--layout PATH` - JSON file to adjust the Picasa window positions.
- `--picasa-exe PATH` - Picasa 3 executable (or set `PICASA_EXE`).

The command returns 0 when no operation failed, and 1 when the root is missing
or when the report has a failed row.

## Read-only folder walk E2E test

`test_e2e_walk_four_folders_read_only` in `tests/test_e2e.py` checks the Picasa
folder list without changing files. It uses the real `PicasaGui` only. It does
not call `run_pipeline`, because the pipeline deletes files (steps 1 and 8),
changes photos (step 9), and writes a CSV report (step 10).

The test does these steps:

1. Records the size and modification time of every file and folder under the
   `Test` root.
2. Opens Picasa 3 and resizes the window.
3. Scrolls to the top folder (`TOP_FOLDER`, `20000217`) in the `Folders` list.
4. Walks down the folder tree with the `Down` key and reads each selected name
   with OCR. It stops when it has found all four folders: `folder1`,
   `subfolder1`, `folder2`, `subfolder2`.
5. Closes Picasa 3.
6. Checks that the folder tree under `Test` is the same as before the test.

It does not select pictures, click Save, change a caption, delete `.picasa.ini`
files or `.picasaoriginals` folders, open the caption database, or write a
pipeline report, folder list, or failure image. Windows OCR uses a temporary
screenshot file and removes it after each read.

The pytest hook in `tests/conftest.py` writes the test result to
`reports/test_results_YYYYMMDD_HHMMSS.csv`. Each run writes a new file. The file
has one line for each folder that the walk reads, in the order seen. The
columns are `run_at`, `test_name`, `status`, `duration_seconds`, `folder`, and
`message`. When the test fails, the error text is in the `message` column on
the first line only. If the test is skipped before the walk, the file has one
line with an empty `folder`.

It skips on the same conditions as the full E2E test: not Windows, no Picasa 3,
Picasa 3 already open, or missing `Test` root.

Run it alone:

```
python -m pytest tests/test_e2e.py -k read_only -v -s
```

## Expected results

After a clean run on the `Test` root:

- Step 1: empty folders are gone. Folders with photos remain.
- Steps 2 through 7: production starts at `TOP_FOLDER` (`20000217`) and walks
  the complete tree to `BOTTOM_FOLDER` (`ZZ Wilhelmshaven Germany`). The report
  has one `select_all_pictures` row per folder, one `save` row per folder
  (`applied` or `skipped`), and a `close_picasa` row. The E2E test sets
  `target_folders` to the four test folders, so steps 4 and 5 run only for
  those four folders while the walk continues through the tree. The report has
  `N - 1` `next_folder` rows for `N` rows walked.
- Step 8: no `.picasa.ini` file and no `.picasaoriginals` folder remains under
  the root. The report has `harvest_captions` and `cleanup_picasa_files` rows.
- Step 9: the report has `add_caption`, `update_caption`, `delete_caption`, or
  `keep_caption` rows. A photo with a caption is taller than the original
  because the caption band is added at the bottom. A photo without a caption
  keeps its original size.
- Step 10: the report CSV has the columns
  `timestamp, step, folder, file, action, status, detail`, and no row has
  `status` = `failed`.

Run the pipeline a second time with the same database to check that captions
are kept and do not stack. A changed Title must give one `update_caption` row.
A removed Title must give one `delete_caption` row and restore the original
photo size.

## Unit tests and Picasa tests in the repository

The test suite uses the `Export` root and folder names based on the top Picasa
folder (`20000217`). The `export_root` fixture in `tests/conftest.py` builds the
tree in a temporary folder named `Export`, so the real
`G:\My Drive\Pictures\Export` folder is not changed.

| Test file | Driver | What it checks |
| --- | --- | --- |
| `tests/test_pipeline_export.py` | `FakePicasaDriver` | All ten steps, report rows, second run, skip options |
| `tests/test_filesystem.py` | none | Step 1 and step 8 file cleanup |
| `tests/test_photo_metadata.py` | none | Title from XMP and IPTC, caption harvest |
| `tests/test_captions.py` | none | Add, update, keep, delete caption and band height |
| `tests/test_report_cli.py` | none | CSV report, CLI exit codes, `--skip-gui` |
| `tests/test_gui.py` | `FakePicasaDriver` | Calibration scaling, layout overrides, Save detection, OCR helpers, 346-folder loop, close on error |
| `tests/test_picasa_launch.py` | real `PicasaGui` | Open Picasa 3 and close it |
| `tests/test_picasa_save.py` | real `PicasaGui` | Select the `Test (1)` folder and save with `Ctrl+S` (currently marked `skip`) |
| `tests/test_picasa_folders.py` | real `PicasaGui` | Walk the folder list from the `20000217` folder down 50 rows |
| `tests/test_e2e.py` | real `Pipeline` and `PicasaGui` | All ten steps on the `Test` root, second run, changed Title, removed Title; read-only walk of the four E2E folders |
| `tests/test_test_results.py` | none | Test result CSV file name and one row per folder |

Run the whole suite:

```
python -m pytest
```

Run the E2E test alone:

```
python -m pytest tests/test_e2e.py -v -s
```

The real Picasa tests skip on a system that is not Windows, when the
Picasa 3 executable is not found, or when Picasa 3 is already open. They need a
real Windows desktop. Close Picasa 3 before you run them. The E2E test also
skips when the `Test` root is missing. It changes files in the `Test` root.

## Environment variables

| Variable | Default | Use |
| --- | --- | --- |
| `PICASA_EXE` | `C:\Program Files (x86)\Google\Picasa3\Picasa3.exe` | Picasa 3 executable |
| `PICASA_TEST_FOLDER` | `Test` | Folder name prefix for `test_picasa_save.py` |
| `PICASA_TOP_FOLDER` | `20000217` | Top folder name for `test_picasa_folders.py` |
| `PICASA_DOWN_STEPS` | `50` | Number of `Down` presses for `test_picasa_folders.py` |
| `PICASA_FOLDERS_FILE` | `reports/folders.txt` | Output file for `test_picasa_folders.py` |

Example in Git Bash:

```
PICASA_EXE="/c/Program Files (x86)/Google/Picasa3/Picasa3.exe" \
PICASA_TEST_FOLDER="Test" \
python -m pytest tests/test_picasa_save.py -v
```

## Known limits

- The calibration values come from `Screenshot 2026-12-29 081441.png`. They are
  checked by unit tests only. They are not yet checked against the real Picasa
  window.
- Windows OCR can misread some folder names (for example `folder1 (4)`). It
  also drops words with an underscore. The GUI code reads the neighbours above
  and below the selected row to choose the move direction, and it uses two
  copies of the row to restore underscores.
- A folder that the OCR cannot read can stop the folder walk. The walk saves
  `reports/folders.fail.png` and shows the visible rows in the error text. Look
  at the image to find the cause.
- The `Test (1)` folder test (`tests/test_picasa_save.py`) is on hold and
  marked `skip`.
- The E2E test changes files in the `Test` root. Use a copy of the photos, and
  keep the production `Picasa` root out of the test.


## Folder walk logic

Both the test and production logic scroll to `TOP_FOLDER` (`20000217`) first
with `PicasaGui.goto_top_folder()`. The test then walks down the tree and stops
when it finds the four specified folders (`E2E_FOLDERS`). Production walks the
complete tree down to `BOTTOM_FOLDER` (`ZZ Wilhelmshaven Germany`). The tree
currently has 346 folders, so a full walk can take 30 minutes or more.