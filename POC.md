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
