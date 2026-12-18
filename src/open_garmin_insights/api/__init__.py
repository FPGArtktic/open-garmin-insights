"""FastAPI routers. These stay thin: they call business logic and return plain data.

The UI and the MCP tools must always report the same numbers, so no calculation happens here.
"""

from .router import api_router

__all__ = ["api_router"]
