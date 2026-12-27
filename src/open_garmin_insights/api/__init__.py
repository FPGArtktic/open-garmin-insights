"""FastAPI routers. These stay thin: they call business logic and return plain data.

The UI and the MCP tools must always report the same numbers, so no calculation happens here.
"""

from .activities import router as activities_router
from .assistant import router as assistant_router
from .backup import router as backup_router
from .balance import router as balance_router
from .catalogue import router as catalogue_router
from .charts import router as charts_router
from .export import router as export_router
from .fasting import router as fasting_router
from .garmin import router as garmin_router
from .nutrition import router as nutrition_router
from .photo import router as photo_router
from .recovery import router as recovery_router
from .router import api_router
from .tiles import router as tiles_router
from .weight import router as weight_router

__all__ = [
    "activities_router",
    "api_router",
    "assistant_router",
    "backup_router",
    "balance_router",
    "catalogue_router",
    "charts_router",
    "export_router",
    "fasting_router",
    "garmin_router",
    "nutrition_router",
    "photo_router",
    "recovery_router",
    "tiles_router",
    "weight_router",
]
