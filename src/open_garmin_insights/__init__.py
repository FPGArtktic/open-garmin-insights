"""open-garmin-insights: self-hosted training and nutrition insights from your own Garmin data.

This project is independent and is not affiliated with or endorsed by Garmin.
"""

__version__ = "0.1.0"

#: Schema version expected by this build. Bumped by each new migration file.
SCHEMA_VERSION = 4

APP_NAME = "open-garmin-insights"

__all__ = ["APP_NAME", "SCHEMA_VERSION", "__version__"]
