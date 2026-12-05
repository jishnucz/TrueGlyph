"""Check multilingual PDF text for extraction errors and repair what can be recovered."""
__version__ = "0.2.1"

from .assess import assess  # noqa: E402
from .guard import Reader, read  # noqa: E402
from .repair import repair  # noqa: E402

__all__ = ["read", "Reader", "assess", "repair", "__version__"]
