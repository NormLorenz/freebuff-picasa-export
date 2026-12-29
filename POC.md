# Picasa Folder Export - Changes and Proof of Concept

## 1) Calibration changes

I changed the calibration to the new screenshot,
`Screenshot 2026-12-24 061943.png`, and ran the tests: 29 passed.

The changes are in `picasa_export/calibration.py`:

- Reference window size: `1124 x 722` (the new image size).
- `folders_header`: `(50, 141)`.
- `first_folder`: `(85, 163)` (the row "2025-01-03 (14)").
- `save_icon_center`: `(418, 154)` (the floppy icon, now disabled/grey-blue in
  the screenshot).
- `photo_right_click`: `(600, 430)` (empty photo area).
- `save_min_colorful_pixels`: `90`. The disabled icon in the new screenshot has
  59 coloured pixels. The old threshold of 60 was too close to that value. The
  enabled icon in the old screenshot had 138.
- I updated `tests/test_gui.py` for the new reference size (`1124 x 722`).
- `README.md` already points to the new screenshot, so no change was needed
  there.

I did not test this against the real Picasa window. The clicks and the Save
detection are checked only by unit tests.

## 2) Proof of concept with `11111111`

Yes, it is possible. `11111111` is one of the 346 folders in the Picasa tree,
and it has 3 photos. Copy it, and its `.picasa.ini` if present, to a test root,
then run the tool on that root:

```
python -m picasa_export --root "G:\My Drive\Pictures\Test" --folders 1
```

Note: `goto_top_folder` clicks the first folder row, then presses `Home`. So if
the test root contains only `11111111`, it becomes the top row and the loop
handles one folder. Two limits:

- The new screenshot shows `11111111` near the bottom of the list, not the top.
  A POC on the full Picasa tree would need about 330 `down` presses to reach it.
- The README test description and tests now use the top folder name
  `20000217` (`TOP_FOLDER` in `picasa_export/config.py`). The top folder changed
  from the old folder names, so the tests no longer use those names.

## 3) Test that fires up and closes Picasa

The test is `tests/test_picasa_launch.py`:
`test_fire_up_and_close_picasa`.

How it works:

1. It skips on a system that is not Windows.
2. It skips if the Picasa 3 executable is not found.  The default is
   `C:\Program Files (x86)\Google\Picasa3\Picasa3.exe`.  Set `PICASA_EXE`
   to use another path.
3. It skips if a Picasa 3 window is already open.  This way, the test never
   closes a window that the user has open.
4. It makes a `PicasaGui` object with a 30 second open timeout, then calls
   `gui.open()`.  This starts Picasa 3 if it is not running and waits for the
   window title `Picasa`.
5. It checks that the window object and the window title are found.
6. In a `finally` block it calls `gui.close()`.  The close always runs, even
   when a check fails.  `close()` closes the window, then sends `Alt+F4` if the
   window is still active.
7. It checks that `gui._window` is `None`, then waits up to 10 seconds until
   the window title is gone.  The test fails if the window is still open.

How to run it:

```
python -m pytest tests/test_picasa_launch.py -v
```

To use a different Picasa 3 executable, set `PICASA_EXE` first.  In Git Bash:

```
PICASA_EXE="/c/Program Files (x86)/Google/Picasa3/Picasa3.exe" python -m pytest tests/test_picasa_launch.py -v
```

If Picasa 3 is already open, close it before you run the test.  The test
needs a real Windows desktop, so it does not run in a headless session.

## 4) Test that selects the `Test (1)` folder and saves with Ctrl+S

The test is `tests/test_picasa_save.py`:
`test_select_test_folder_and_save`.

What it does, and nothing else:

1. It skips on a system that is not Windows, if Picasa 3 is not found, or if
   a Picasa 3 window is already open.
2. It opens Picasa 3 with the default executable path (or `PICASA_EXE`), then
   resizes the window to the calibration size (`resize_window`).  Without this,
   the window size changes the scaled click points and the test can click the
   wrong folder row.
3. It selects the folder `Test (1)`.  Picasa 3 shows a folder named `Test`
   with 1 photo as `Test (1)`.  Typing in the folder list does not move the
   selection because Picasa sends typed text to its search box.  Picasa lists
   the folders alphabetically, so `PicasaGui.select_folder()` clicks inside
   the folder list (at `folder_list_center`), reads the dark blue selected row
   and the visible rows around it with Windows OCR (`ocr.ps1`), then moves
   toward the target with the Up/Down keys.  If the target sorts before the
   nearest row above the selection, it presses Up.  If it sorts after the
   nearest row below the selection, it presses Down.  If it sorts between
   both rows, the selected row is the target.  When the selected row is at
   the top or bottom edge of the visible list, it turns the mouse wheel one
   notch to show more rows.  The scan stops with `LookupError` after 400
   passes if the folder is not found.  Each pass prints one line that starts
   with `[select_folder]` (pass number, row y, number of visible rows, move).
   The search stops with `LookupError` after 120 seconds, after 400 passes,
   when the same view repeats 3 times, or when the list edge does not scroll.
   An OCR call has a 20 second timeout.  Set `PICASA_TEST_FOLDER` to use
   another folder name.  The default is `Test`.
   The test also prints `[test] ...` lines for each step, so you can see
   where it stops.
   The selected row has white text on dark blue.  `_read_selected_text()`
   reads it from the raw image, from an inverted copy, or from a black-and-
   white copy.  OCR can still misread odd names (for example `11111111`),
   but the neighbours above and below the selected row decide the direction,
   so a bad read of the selected row does not stop the search.
4. It focuses the photo area, then sends `Ctrl+A` to select all photos.
   After the folder click, the folder tree has focus, and Picasa sends
   `Ctrl+A` and `Ctrl+S` to the photo pane, not to the folder tree.
   `focus_photo_area()` activates the window and clicks the empty photo area
   (`photo_right_click`) so the shortcuts reach Picasa.
5. It sends `Ctrl+S` to save the captions in the selected folder.  Picasa
   then opens the dialog `Save changes to disk?`.  `_confirm_save_dialog()`
   finds the dialog window with the title `Save` and presses Enter to click
   its default `Save` button.  The same dialog is handled after a click on the
   Save icon.
6. In a `finally` block it closes Picasa 3.  It then checks that the window
   title is gone within 10 seconds.

The OCR helper is `picasa_export/ocr.ps1`. It uses the Windows OCR engine
through PowerShell and works on Windows 10 and Windows 11.  The folder list
area uses `folder_list_right` and `folder_list_bottom`, and the mouse wheel
scrolls the list at `folder_list_center` in `picasa_export/calibration.py`.
A mouse-wheel value above zero scrolls up, and below zero scrolls down.
If a folder is not found, the test raises `LookupError`.

How to run it:

```
python -m pytest tests/test_picasa_save.py -v
```

To use a different executable or folder name prefix, in Git Bash:

```
PICASA_EXE="/c/Program Files (x86)/Google/Picasa3/Picasa3.exe" \
PICASA_TEST_FOLDER="Test" \
python -m pytest tests/test_picasa_save.py -v
```

Before you run the test, close Picasa 3 if it is open.  Check the folder tree:
make sure that no other folder whose name starts with `Test` comes before
`Test (1)`.  The Ctrl+S step writes Picasa captions to the photos in the
selected folder.  This test does not use a fake driver, so it works on the real
Picasa library.

This test is on hold for now.  It is marked `skip`.

## 5) Test that walks all folders from top to bottom

The test is `tests/test_picasa_folders.py`:
`test_walk_folders_top_to_bottom`.

It uses the same start and close steps as test 4.  Then it calls
`PicasaGui.walk_folders(output_path, top_name, down_steps=50)`:

1. It calls `goto_top_folder(top_name)`: clicks inside the folder list (at
   `folder_list_center`), presses Home to scroll to the top row, reads the
   selected row with OCR, and presses Up until the name starts with
   `20000217` (`TOP_FOLDER`).  Set `PICASA_TOP_FOLDER` to use another name.
2. It reads the selected row, adds the name to the list, and writes the list
   to the file.  Then it presses the Down key one time and reads again.
   After 50 Down presses it stops.  The top folder and the 50 rows below it
   are written.  Set `PICASA_DOWN_STEPS` to use another count.
3. When `wanted_names` is given, the walk stops when every wanted folder is
   found.  This is the test walk through the tree for the four E2E folders.
   When `bottom_name` is given, the walk stops at that folder.  Production
   walks from `TOP_FOLDER` to `BOTTOM_FOLDER` (`ZZ Wilhelmshaven Germany`).
4. The file `reports/folders.txt` gets one name per line, in the order seen.
   Set `PICASA_FOLDERS_FILE` to use another file.
5. Each step prints one line that starts with `[walk_folders]`.  `_folder_base`
   compares names without the ` (n)` photo count, so a bad OCR read of the
   count does not stop the walk.  `_folder_matches` accepts a name that starts
   with the given text.
6. The walk stops with `LookupError` when the selection does not move (Up at
   the top or Down at the bottom) before the top folder is selected or the
   Down count is done, or after 1000 steps.  The error shows the last name that OCR read, the
   visible rows, and the path of the saved folder list image
   (`reports/folders.fail.png`).  Look at the image if OCR reads the wrong
   name or no name.

`_read_selected_text()` tries the row strip in more ways when the first OCR
fails: raw, inverted, black-and-white and inverted black-and-white at two
strip heights, then the nearest row from the full folder list OCR.

Windows OCR drops a word that contains an underscore, so a row like
`2012_04_16 (11)` reads as only `(11)`.  When the row has underscore bars,
the code reads two copies: one with the bars erased and one with the bars
moved up to mid text height (where OCR reads them as hyphens).  A gap in
the first read becomes `_` in the second read, so `2012_04_16 (11)` comes
back whole.  Real hyphens stay hyphens.

OCR can misread some names.  For example, a name like `11111111 (3)` can be
saved in a broken form.  Open the file and check it after the run.

How to run it:

```
python -m pytest tests/test_picasa_folders.py -v -s
```
