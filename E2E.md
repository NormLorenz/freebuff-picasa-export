# Picasa Export - End-to-End (E2E) Tests

This document describes the end-to-end test for the Picasa Export Python application. The
application steps 1 through 10 are described in the `README.md`. The discovery work and the
proof of concept are described in the `POC.md`. The application must make a clear distinction
between file system folders and Picasa folders.

The E2E tests must use the same architecture and code that is used in production code. It
should not call any private shortcuts. It runs the real pipeline and the real Picasa driver.

There are three E2E tests. The Read Only and Complete tests use the following test folders (`E2E_FOLDERS`),

- `folder1`
- `subfolder1`
- `folder2`
- `subfolder2`

## Read Only E2E Test
This test uses the `Picasa Folder Walk Logic` specified below, but doesn't perform any Pisaca actions.

## Complete E2E Test
This test is more comprehensive and uses steps 1 through 10 specified in the `README.md` file but only uses
the Picasa (`E2E_FOLDERS`) specified. This test also uses the `(E2E_ROOT)` for the file system root.

## Save Action E2E Test
This test helps to refine the Picasa `save` action (step 5). It uses one Picasa folder only: the folder
that is highlighted in the Picasa `Folders` list when Picasa 3 first opens. It runs steps 2 through 7
in order and no other steps. It does not walk down to other folders, so step 6 (move down one folder)
has no next folder. It does not run steps 1, 8, 9 or 10.

The test opens Picasa 3, resizes the window, and reads the highlighted folder with
`PicasaGui.read_selected_folder_name()`. The folder must be under `E2E_ROOT`, or the test skips. The test
then selects all pictures, checks the Save state, right-clicks the first picture, clicks the
`Save (Ctrl+S)` action only when it is not greyed out, and answers the `Save changes to disk?` dialog.
Then it closes Picasa 3. The test logs what it sees at each step so the save action can be adjusted.

To keep the highlighted folder selected, the test opens the folder context menu inside the header area
of that folder at the top of the photo pane (`photo_right_click`, `600, 120`), then clicks
`Select All Pictures` (the second item, offset `60, 43`). A right-click in a lower folder section
selects that other folder and moves down one folder.

## Picasa E2E Folder Walk Logic
Both the `Read Only E2E Test` and the `Complete E2E Test` scroll to `TOP_FOLDER` (`20000217`) first
with `PicasaGui.goto_top_folder()`. The test then walks down the tree and stops when it finds the 
`BOTTOM_FOLDER` (`ZZ Wilhelmshaven Germany`), even if all the test folders have been found. Success is measured if all the test folders have been
found. The tree currently has 346 folders, but that could change in the future. This value should not
be hard coded.

## What the E2E test covers

The Complete E2E test runs the ten steps in order:

1. Delete empty folders under `E2E_ROOT`, including folders that hold only `.picasa.ini` and `.picasaoriginals`.
2. Open Picasa 3 and resize the window to the calibration size (`1102 x 710`).
3. Select the top folder in the Picasa `Folders` list.
4. Right-click the photo area and click `Select All Pictures`.
5. Right-click the first picture. If the `Save` action is not greyed out, click `Save (Ctrl+S)` and answer the `Save changes to disk?` dialog.
6. Move down one folder and repeat steps 4 and 5.
7. Close Picasa 3.
8. Read the Title (caption) from each photo, then delete all `.picasa.ini` files and `.picasaoriginals` folders.
9. Add, update, delete, or keep the caption on each photo, based on the caption database.
10. Write the CSV report to `reports/report_YYYYMMDD_HHMMSS.csv`.

Steps 2 through 7 use only the `E2E_FOLDERS` folders in Picasa. Steps 1, 8 and 9 use only `E2E_ROOT`.

The Save Action E2E test uses only steps 2 through 7, and only on the highlighted folder.

## Test data

- File system root (`E2E_ROOT`): `G:\My Drive\Pictures\Test`.
- Picasa folders (`E2E_FOLDERS`): `folder1`, `subfolder1`, `folder2`, `subfolder2`.
- Highlighted folder for the Save Action E2E test: the folder that Picasa 3 highlights when it opens. It must be under `E2E_ROOT`.

Use `E2E_ROOT` for steps 1, 8 and 9. Do not point the E2E test at the production root
`G:\My Drive\Pictures\Picasa`, because steps 1 and 8 delete working production files.

`E2E_ROOT` must hold at least two photos with a Title and at least one photo without a Title.
The Complete E2E test checks this and fails if the photos are missing.

The Picasa list sorts folders by name. `goto_top_folder()` clicks the folder list and
presses `Home`, then moves to `TOP_FOLDER`. Step 6 then moves down with the `Down` key.

## Reports

The pipeline writes one file per run: `reports/report_YYYYMMDD_HHMMSS.csv`. The columns are
`timestamp, step, folder, file, action, status, detail`.

- Steps 1 to 7 add rows such as `cleanup_empty_folders`, `open_picasa`, `resize_window`,
  `select_top_folder`, `select_all_pictures`, `save`, `next_folder` and `close_picasa`.
  A `save` row has status `applied` or `skipped`. The report has `N - 1` `next_folder` rows
  for `N` rows walked.
- Step 8 adds `harvest_captions`, `delete_picasa_ini`, `delete_picasaoriginals` and
  `cleanup_picasa_files` rows.
- Step 9 adds `add_caption`, `update_caption`, `delete_caption` or `keep_caption` rows.
- A failed operation has status `failed`.

The pytest hook in `tests/conftest.py` writes a test result CSV only for the read-only test:
`reports/test_results_YYYYMMDD_HHMMSS.csv`. The columns are
`test_name, status, duration_seconds, folder, message`. It has one row per folder that the
walk reads, in the order seen. On failure, the error text is in `message` on the first row
only. If the test skips before the walk, the file has one row with an empty `folder`.

## Measure of success

The read-only test passes when:

- the walk continues to `BOTTOM_FOLDER` and finds all four `E2E_FOLDERS` folders;
- the files and folders under `E2E_ROOT` have the same size and modification time before and after the test.

The Save Action E2E test passes when:

- steps 2 through 7 run with no error, and the Picasa 3 window is closed at the end;
- the highlighted folder is under `E2E_ROOT`, and the test reads its name from Picasa;
- `select_all_pictures()` selects the pictures in that folder;
- the Save check gives one result: when `Save` is greyed out, the test right-clicks the first picture
  and does not click Save; when it is not greyed out, the test right-clicks the first picture, clicks
  `Save (Ctrl+S)` and answers the `Save changes to disk?` dialog;
- the files and folders under `E2E_ROOT` outside the highlighted folder keep the same size and modification
  time. Files in the highlighted folder can change because Picasa saves them.

The save result on the photos in the highlighted folder is checked by hand at first, because the save action is
still in development.

The Complete E2E test passes when:

- all ten steps run with no `gui_error` and no row with `status` = `failed`;
- the report has one `select_all_pictures` row and one `save` row per E2E folder, and a
  `close_picasa` row;
- step 1 leaves no empty folder, and step 8 leaves no `.picasa.ini` file or
  `.picasaoriginals` folder under `E2E_ROOT`;
- step 9 adds a caption band to each captioned photo and keeps the size of each uncaptioned
  photo;
- the report CSV has the expected columns and the name `report_YYYYMMDD_HHMMSS.csv`;
- a second run with the same database adds no caption, updates no caption, deletes no
  caption, keeps all captions, and does not stack bands;
- a third run with one changed Title and one removed Title gives one `update_caption` row and
  one `delete_caption` row, and the removed caption restores the original photo height.

`pytest` returns 0 when all checks pass. A skip means that a condition under "Before you
start" is not met.

## Status

- 2027-01-01: the Read Only E2E test (`test_e2e_walk_four_folders_read_only`) passed. The walk
  reached `BOTTOM_FOLDER`, found all four `E2E_FOLDERS`, and left `E2E_ROOT` unchanged.
- 2027-01-02: the Save Action E2E test (`test_e2e_save_action_selected_folder`) passed on the real Picasa 3. The highlighted folder `folder2` stayed selected, the Save icon was enabled, and the test clicked `Save (Ctrl+S)` and answered the dialog.
- The Complete E2E test has not been run on the real Picasa 3 yet.

## How to run

Before you start:

1. Use Windows with a real desktop.
2. Install the requirements: `pip install -r requirements.txt`.
3. Install Picasa 3 at the default path, or set `PICASA_EXE` to the real path.
4. Close Picasa 3. The tests skip when Picasa 3 is already open.
5. Make sure `E2E_ROOT` exists with the test photos. Do not use the production `Picasa` root. Open Picasa 3 once and select the folder you want to test under `E2E_ROOT`, so that folder is highlighted when the test opens Picasa 3.
6. Open a terminal in the project folder.

Run only the Complete E2E test:

```
python -m pytest tests/test_e2e.py -k pipeline -v -s
```

Run only the read-only test:

```
python -m pytest tests/test_e2e.py -k read_only -v -s
```

Run only the Save Action E2E test:

```
python -m pytest tests/test_e2e.py -k save_action -v -s
```

Run all E2E tests (read-only first, then complete, then save action):

```
python -m pytest tests/test_e2e.py -v -s
```

The CLI runs the pipeline one time on `E2E_ROOT`. It does not check the photos or the report:

```
python -m picasa_export --root "G:\My Drive\Pictures\Test" --folders 4 \
    --reports-dir reports --db data/captions_e2e.db
```

CLI options:

- `--root PATH` - file system root (`E2E_ROOT`).
- `--folders N` - number of rows in the GUI loop. Use 4 for `E2E_FOLDERS`.
- `--reports-dir PATH` - report folder (default `reports`).
- `--db PATH` - caption database. Use a separate database for E2E runs.
- `--skip-gui` - skip steps 2 through 7.
- `--skip-empty-cleanup` - skip step 1.
- `--layout PATH` - JSON file to adjust Picasa window positions.
- `--picasa-exe PATH` - Picasa 3 executable (default `PICASA_EXE`, then the default path).

The CLI returns 0 when no operation failed. It returns 1 when the root is missing or when the
report has a failed row.

The Complete E2E test calls `run_pipeline` with the real `PicasaGui` three times. It deletes
`data/captions_e2e.db` at the start, sets `target_folders` to `E2E_FOLDERS`, and walks the
folder list until it finds all four folders or reaches `BOTTOM_FOLDER`. It does not hard code
the number of folders in the tree.

All real Picasa tests skip on a system that is not Windows, when the Picasa 3 executable is
not found, or when Picasa 3 is already open. The E2E tests also skip when `E2E_ROOT` is
missing. The Complete E2E test changes files in `E2E_ROOT`.

## Other tests in the repository

The unit tests use the `Export` root and folder names based on `TOP_FOLDER` (`20000217`). The
`export_root` fixture in `tests/conftest.py` builds the tree in a temporary folder named
`Export`, so the real `G:\My Drive\Pictures\Export` folder is not changed.

| Test file | Driver | What it checks |
| --- | --- | --- |
| `tests/test_pipeline_export.py` | `FakePicasaDriver` | The ten pipeline steps, report rows, captions, the second run, and the skip options. |
| `tests/test_filesystem.py` | none | Step 1 and step 8 cleanup: empty folders, `.picasa.ini`, `.picasaoriginals`, photo listing. |
| `tests/test_photo_metadata.py` | none | Title from XMP and IPTC metadata, and the caption harvest. |
| `tests/test_captions.py` | none | Add, update, keep and delete captions, band height and original photo size. |
| `tests/test_report_cli.py` | none | Report name and columns, CLI exit codes, and `--skip-gui`. |
| `tests/test_gui.py` | `FakePicasaDriver` | Calibration scaling, layout overrides, Save icon detection, OCR helpers, folder loop, target filtering, bottom-folder stop, close on error. |
| `tests/test_picasa_launch.py` | real `PicasaGui` | Opens Picasa 3, checks the window, closes it. |
| `tests/test_picasa_save.py` | real `PicasaGui` | Selects `Test (1)`, selects all pictures, saves with `Ctrl+S`. Marked `skip` (on hold). |
| `tests/test_picasa_folders.py` | real `PicasaGui` | Walks from `20000217` down 50 rows and writes `reports/folders.txt`. |
| `tests/test_test_results.py` | none | Test result CSV name and one row per folder. |

Run the whole suite:

```
python -m pytest
```

The read-only E2E test does not call `run_pipeline`. It records the tree under `E2E_ROOT`,
opens Picasa 3, resizes the window, walks the folder list from `TOP_FOLDER` to
`BOTTOM_FOLDER` with the `Down` key and OCR, closes Picasa 3, and compares the tree. It
continues to the bottom folder even when all `E2E_FOLDERS` are found.
It does not select pictures, click Save, change captions, delete Picasa files, open the
caption database, or write a pipeline report. Windows OCR uses a temporary screenshot file
and removes it after each read.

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
python -m pytest tests/test_picasa_launch.py -v
```

## Known limits

- The calibration values come from `Screenshot 2026-12-29 081441.png`. Unit tests check them
  only; they are not yet checked against the real Picasa window.
- Windows OCR can misread some folder names and drops words with an underscore. The GUI code
  uses the rows above and below to choose the move direction and restores underscores with
  two OCR reads.
- A folder that OCR cannot read can stop the walk. The walk saves `reports/folders.fail.png`
  and shows the visible rows in the error text.
- `tests/test_picasa_save.py` is on hold and marked `skip`. The Save Action E2E test is the planned
  replacement for it.
- The Save Action E2E test right-clicks the first picture at `first_picture` (`398, 284`) and finds the
  `Save (Ctrl+S)` menu item with OCR. The Save icon center is `470, 154` in the live resized window:
  the enabled icon has 138 colourful pixels and the disabled icon about 60.
- The Complete E2E test changes files in `E2E_ROOT`. Use a copy of the photos.
- A missing folder can cause a long folder walk of 30 minutes or more.
