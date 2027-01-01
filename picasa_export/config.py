"""Shared paths and constants for Picasa Folder Export."""

from pathlib import Path

# Default root named in README.md.
PICASA_ROOT = Path(r"G:\My Drive\Pictures\Picasa")

# End-to-end test root and Picasa folders named in E2E.md.
E2E_ROOT = Path(r"G:\My Drive\Pictures\Test")
E2E_FOLDERS = (
    "folder1",
    "subfolder1",
    "folder2",
    "subfolder2",
)
E2E_FOLDER_COUNT = len(E2E_FOLDERS)
E2E_DB_PATH = Path("data") / "captions_e2e.db"

# Selected Picasa folder for the Save Action E2E test.
SAVE_FOLDER = "folder1"

# Folder that stores timestamped CSV files with results of the read-only E2E test.
TEST_RESULTS_DIR = Path("reports")

# Top and bottom folders in the Picasa folder list.
# They are also used by the test suite.
TOP_FOLDER = "20000217"
BOTTOM_FOLDER = "ZZ Wilhelmshaven Germany"

# Picasa metadata markers removed in steps 1 and 8.
PICASA_INI_NAME = ".picasa.ini"
PICASA_ORIGINALS_NAME = ".picasaoriginals"

PHOTO_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".bmp",
    ".gif",
    ".tif",
    ".tiff",
    ".webp",
}

# Number of folders handled by the GUI loop (step 6: about 346 folders).
FOLDER_COUNT = 346

# Folder name for CSV reports, relative to the current directory.
REPORTS_DIR_NAME = "reports"

# Default caption database path, relative to the current directory.
DEFAULT_DB_PATH = Path("data") / "captions.db"

# Default Picasa executable used when Picasa 3 is not running.
DEFAULT_PICASA_EXE = Path(r"C:\Program Files (x86)\Google\Picasa3\Picasa3.exe")
