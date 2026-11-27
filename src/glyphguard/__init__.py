"""GlyphGuard: tells AI agents when text extracted from a PDF cannot be trusted - in every script - and fixes it."""
__version__ = "0.1.0"

from .assess import assess  # noqa: E402
from .guard import Reader, read  # noqa: E402
from .repair import repair  # noqa: E402

__all__ = ["read", "Reader", "assess", "repair", "__version__"]
