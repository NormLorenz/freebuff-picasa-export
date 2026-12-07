What I learned about Picasa and how it's handled

Picasa 3 is a single owner-drawn window — its folder tree, photo grid and Export button are invisible to Windows accessibility (only the menu bar is a real HMENU). So the app uses a hybrid, verified against your screen pixel-by-pixel:
- Steps 1 and 3 use Picasa's own menu commands ( Edit > Select All ,  Edit > Clear Selection ) — the same commands behind the context menu's "Select All Pictures"/"Clear Selection". I confirmed the  Ctrl+D  keyboard shortcut silently does nothing while the tree has focus, which is why the menu command is used instead.
- Step 2 clicks the bottom-bar Export and the dialog's Export, located by template match (score 1.00 live) with calibrated fallbacks.
- Step 4 presses  Down  in the tree, verifies the highlight actually moved (and that the tree scrolled rather than stopped), and skips group headers like  2017  /  Folders (341)  by their expand-button icon (22 px rows, detected from the real UI rather than assumed).
- Export completion is detected by watching the export folder, then Picasa is refocused (it opens the destination in Explorer each time).

Acceptance test (real run, first two folders)

folder 1/2 [2026_11_12] ok: 117 file(s) in 61.0s
folder 2/2 [2026_11_05] ok:  45 file(s) in 25.4s
Done: 162 photo(s) (22.0 MB) from 2 folder(s) in 1m 31.8s — 0 errors

Report:  reports/export_report_20261207_065602.md  (+  .csv ,  .json ) — per-folder table, error/warning section, and every exported photograph with size and timestamp. Counts match the tree labels exactly; Picasa's  .picasa.ini  sidecars are excluded, and files are attributed per folder by diffing the export root before/after. After the run the tray was back to "Folder Selected", i.e. step 3 really did clear it.

Tests

 python -m pytest -q  → 35 passed. Coverage: calibration/anchor maths, template matching and blue-band detection, tree walking (headers, end-of-tree, scrolling), the runner loop (success, empty folder, failure-continues, tree end), the three report formats, and menu invocation/wait-for-idle plumbing. GUI steps run against fakes, so the suite is headless.

Usage

python -m picasa_export            # first two folders (the POC test)
python -m picasa_export --all      # walk the whole ~341-folder tree
python -m picasa_export --dry-run  # check calibration, export nothing
python -m picasa_export --limit 10 --start-row-y 320 -v

Things worth knowing

- Duplicate exports in your Drive: because I re-ran the acceptance test while iterating,  G:\My Drive\Pictures\Export\2026_11_12  and  ...\2026_11_05  now hold 4 copies each (491 and 180 media files) — Picasa appends  -002 ,  -003  instead of overwriting. I left them untouched; say the word and I'll remove the duplicate copies.
- Destination is whatever Picasa is configured with ( ...\Export\<folder> ); resize/JPEG-quality/other-destination controls are left alone, since your README lists them as the next features.
- Picasa leaves an Explorer window per export open; the tool only refocuses Picasa.
- Keep the mouse off during a run — PyAutoGUI's corner failsafe aborts it.
- If the window size or display scaling changes, run  tools/capture_window.py  then  tools/crop_templates.py  and update  tree_first_folder_row_y .