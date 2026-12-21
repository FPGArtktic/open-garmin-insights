"""Talking to a model endpoint.

Nothing here is on the critical path. Eight of the nine screens never reach a model, and a user
who never configures one has a complete application; see "The assistant is not on the critical
path" in the architecture notes.

Describes: this package. See ``docs/dev/architecture.md``.
"""

from __future__ import annotations

from .discovery import (
    DISCOVERY_CODES,
    DiscoveredModel,
    DiscoveryError,
    discover_models,
    models_url,
)

__all__ = [
    "DISCOVERY_CODES",
    "DiscoveredModel",
    "DiscoveryError",
    "discover_models",
    "models_url",
]
