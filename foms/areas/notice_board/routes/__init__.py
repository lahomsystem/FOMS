from __future__ import annotations

from collections.abc import Callable

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS: dict[str, Callable] = {}
