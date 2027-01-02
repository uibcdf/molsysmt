"""Load the mmCIF provider without changing the caller's import precedence."""

import sys
from importlib import import_module
from pathlib import Path


def load_io(module=None):
    """Undo only the extra search entry inserted by the mmcif 1.1.1 fallback."""
    package = import_module("mmcif")
    root = str(Path(package.__file__).parent.parent)
    before = sys.path.copy()
    try:
        return import_module("mmcif.io" if module is None else f"mmcif.io.{module}")
    finally:
        # The provider prepends its installation root when the C++ import
        # fails. Preserve any unrelated changes made during the import.
        if sys.path == [root, *before]:
            del sys.path[0]
