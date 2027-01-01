"""srsmem: deterministic state-grounded current-state briefs and gated record store."""

__version__ = "0.2.1"

from .brief import DEFAULT_MAX_CHARS, render_brief
from .record import (
    DOMAINS,
    SCHEMA_VERSION,
    RecordError,
    brief_sha256,
    canonical_json,
    canonical_record_sha256,
    load_record,
    validate_record,
)

__all__ = [
    "DEFAULT_MAX_CHARS",
    "DOMAINS",
    "SCHEMA_VERSION",
    "RecordError",
    "__version__",
    "brief_sha256",
    "canonical_json",
    "canonical_record_sha256",
    "load_record",
    "render_brief",
    "validate_record",
]
