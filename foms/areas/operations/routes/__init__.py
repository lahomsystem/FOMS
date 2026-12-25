"""운영 점검 구역의 주소. 옛 endpoint 이름마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.operations.routes import approvals, backup, checks, rum

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**backup.NEW_VIEWS, **approvals.NEW_VIEWS, **checks.NEW_VIEWS, **rum.NEW_VIEWS}
