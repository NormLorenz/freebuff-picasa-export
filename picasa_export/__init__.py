"""Windows GUI automation for exporting whole Picasa 3 folders.

The package launches Picasa 3 (or attaches to it), sizes the window to the
calibrated 1152x737, walks the folder tree, exports each folder through
Picasa's own export dialog, records the result in a report and closes Picasa
when the run ends.
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
