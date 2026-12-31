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

This CLI command runs the pipeline one time only. It does not check the photos
or the report. See "Difference between the CLI command and the pytest test" below.

## How to run the complete E2E test

`tests/test_e2e.py` has two tests:

1. `test_e2e_walk_four_folders_read_only` - the read-only test. It walks the
   four Picasa test folders and checks that the `Test` root does not change.
2. `test_e2e_pipeline_on_test_root` - the complete E2E test. It runs all ten
   steps: it deletes `.picasa.ini` files and `.picasaoriginals` folders under
   the `Test` root, moves through the four Picasa test folders, selects all
   pictures in each folder, and clicks Save. It then runs a second time, then a
   third time with a changed Title and a removed Title.

### Before you start

Do these steps first:

1. Use Windows and a real desktop.
2. Install the requirements with `pip install -r requirements.txt`.
3. Install Picasa 3. Use the default path
   `C:\Program Files (x86)\Google\Picasa3\Picasa3.exe`, or set the
   `PICASA_EXE` variable to the real path.
4. Close Picasa 3. The test skips when Picasa 3 is already open.
5. Make sure the `Test` root exists at `G:\My Drive\Pictures\Test`.
   Do not use the production `Picasa` root, because the test changes files.
6. Make sure the `Test` root has at least two photos with a Title and at least
   one photo without a Title. The test checks this and fails if the photos are
   missing.
7. Open a terminal in the project folder.

### Run the test

Run only the complete E2E test:

```
python -m pytest tests/test_e2e.py -k pipeline -v -s
```

Run both tests in `tests/test_e2e.py` (the read-only walk first, then the
complete test):

```
python -m pytest tests/test_e2e.py -v -s
```

### Difference between the CLI command and the pytest test

The command in "How to run" and the `pytest` test both call
`run_pipeline` with the real `PicasaGui` on the `Test` root. They differ in
what they set up and what they check.

| Item | CLI command (`python -m picasa_export ... --folders 4`) | `pytest` test (`-k pipeline`) |
| --- | --- | --- |
| Number of runs | One run of the pipeline. | Three runs: first run, second run with no change, third run with one changed Title and one removed Title. |
| Caption database | Uses `data/captions_e2e.db` as it is. Delete the file first if you need an empty database. | Deletes `data/captions_e2e.db` at the start. |
| Folder loop | Walks 4 rows from the top folder (`--folders 4`) and runs steps 4 and 5 on each row. | Moves through the four E2E folders (`target_folders`) and runs steps 4 and 5 on each. `folder_count` is 346, and the walk stops when it finds all four. |
| Photo checks | None. | Fails if the root has fewer than two captioned photos or no uncaptioned photo. |
| Result checks | Checks the exit code only (0 or 1). Prints the report path and the row counts. | Checks the report rows, the photo heights, the captions after each run, and the CSV columns. Fails if a check does not match. |
| Picasa executable | Uses `--picasa-exe`, or the default path. It does not read the `PICASA_EXE` variable. | Uses the `PICASA_EXE` variable, or the default path. |
| Exit code | 0 when no operation failed, 1 when the root is missing or a report row is `failed`. | 0 when all checks pass, non-zero on a failed check. Skips when a condition in "Before you start" is not met. |

The CLI command is a quick manual run of the tool on the `Test` root. The
`pytest` test is the full E2E test: it also proves that captions are kept,
updated, and deleted as expected.

### What the test does

- It deletes the old caption database `data/captions_e2e.db` at the start.
- It sets `target_folders` to the four E2E folders. It walks the Picasa
  folder list from the top folder and stops when it finds all four E2E folders.
  `folder_count` is 346, so a missing folder can cause a long walk of 30 minutes
  or more.
- Steps 1, 8 and 9 change files in the `Test` root.
- Step 10 writes `reports/report_YYYYMMDD_HHMMSS.csv`.
- The `pytest` hook writes no test result CSV for this test. That CSV is only
  for the read-only test.

### How to know it passed

- `pytest` shows `2 passed` (or `1 passed`) and returns exit code 0.
- No test is skipped. A skip means a condition in "Before you start" is not
  met.
- The newest `reports/report_YYYYMMDD_HHMMSS.csv` has no row with `status` =
  `failed`.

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
columns are `test_name`, `status`, `duration_seconds`, `folder`, and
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
  those four folders, and the walk stops when it finds all four. The report has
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

Each test file has one job. The table shows what each test runs against and what it proves.

| Test file | Driver | What it checks | What it does not do |
| --- | --- | --- | --- |
| `tests/test_pipeline_export.py` | `FakePicasaDriver` | Runs the ten pipeline steps on a temporary `Export` root. Checks report rows, caption results, the second run, and the skip options. | Does not use real Picasa 3 or real photos. |
| `tests/test_filesystem.py` | none | Checks step 1 and step 8 file cleanup: empty folder detection and deletion, `.picasa.ini` and `.picasaoriginals` removal, photo listing. | Does not run the pipeline or Picasa. |
| `tests/test_photo_metadata.py` | none | Reads the photo Title from XMP and IPTC metadata. Checks the caption harvest into the database. | Does not change photos. |
| `tests/test_captions.py` | none | Adds, updates, keeps, and deletes captions on test photos. Checks caption band height and original photo size. | Does not run the pipeline or Picasa. |
| `tests/test_report_cli.py` | none | Checks the CSV report name and columns, the CLI exit codes, and `--skip-gui`. | Does not run Picasa. |
| `tests/test_gui.py` | `FakePicasaDriver` | Checks calibration scaling, layout overrides, Save icon detection, OCR helpers, the 346-folder loop, target-folder filtering, bottom-folder stop, and close on error. | Does not use real Picasa 3. |
| `tests/test_picasa_launch.py` | real `PicasaGui` | Opens Picasa 3, checks the window, and closes it. | Does not change photos or folders. |
| `tests/test_picasa_save.py` | real `PicasaGui` | Selects the `Test (1)` folder, selects all pictures, and saves with `Ctrl+S`. It is marked `skip` (on hold). | Does not run while it is marked `skip`. |
| `tests/test_picasa_folders.py` | real `PicasaGui` | Walks the folder list from `20000217` down 50 rows and writes each name to `reports/folders.txt`. | Does not change photos or folders. |
| `tests/test_e2e.py` (pipeline test) | real `run_pipeline` and `PicasaGui` | Runs all ten steps on the `Test` root. Then runs a second time to check kept captions, changes one Title, and removes another Title. | Changes files in the `Test` root. Skips if the `Test` root is missing. |
| `tests/test_e2e.py` (read-only test) | real `PicasaGui` | Walks the four E2E folders and checks the `Test` tree is the same before and after. | Does not run the pipeline, change files, or write a pipeline report. |
| `tests/test_test_results.py` | none | Checks the test result CSV file name and one row per folder. | Does not run the pytest hook or Picasa. |

Run the whole suite:

```
python -m pytest
```

Run the complete E2E test and the read-only E2E test:

```
python -m pytest tests/test_e2e.py -v -s
```

See "How to run the complete E2E test" above for the full steps.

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