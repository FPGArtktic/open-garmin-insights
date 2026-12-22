"""Reading data out of Garmin devices and services.

``fit_import`` works offline and is the fallback whenever the unofficial API
breaks, so it is the one path that must always work.
"""

from . import fit_import, watch
from .watch import WATCH_CODES, WatchError, activity_folder, import_folder, likely_folders

__all__ = [
    "WATCH_CODES",
    "WatchError",
    "activity_folder",
    "fit_import",
    "import_folder",
    "likely_folders",
    "watch",
]
