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

Yes, it is possible. `11111111` is one of the 341 folders in the Picasa tree,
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
- The README test description and `TOP_FIVE_FOLDERS` still name the old top five
  folders. The new screenshot shows different top folders: `2025-01-03`,
  `2025-01-04`, `2026_01_16`, `2026_07_06`, `2026_10_22`. Tell me if you want
  the tests moved to the new top folders, or `11111111` added to them.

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
2. It opens Picasa 3 with the default executable path (or `PICASA_EXE`).
3. It selects the folder `Test (1)`.  Picasa 3 shows a folder named `Test`
   with 1 photo as `Test (1)`.  Typing in the folder list does not move the
   selection because Picasa sends typed text to its search box.  So
   `PicasaGui.select_folder()` pages the folder list with the scrollbar
   track, reads the visible folder names with Windows OCR (`ocr.ps1`), and
   clicks the row whose text contains the folder name.  Set
   `PICASA_TEST_FOLDER` to use another folder name.  The default is `Test`.
4. It sends `Ctrl+S` to save the captions in the selected folder.
5. In a `finally` block it closes Picasa 3.  It then checks that the window
   title is gone within 10 seconds.

The OCR helper is `picasa_export/ocr.ps1`. It uses the Windows OCR engine
through PowerShell and works on Windows 10 and Windows 11.  The folder list
page clicks use `folder_page_up` and `folder_page_down` in
`picasa_export/calibration.py`.  The folder list area uses
`folder_list_right` and `folder_list_bottom`.  A full scan takes about
20 seconds.  If a folder is not found, the test raises `LookupError`.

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
