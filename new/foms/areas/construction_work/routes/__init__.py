"""시공 처리의 주소. 파일마다 내놓은 새 view 표를 하나로 모은다."""

from __future__ import annotations

from foms.areas.construction_work.routes import evidence, fail, start_complete, undo, visit_items

__all__ = ["NEW_VIEWS"]

#: endpoint 이름 → 새 view.
NEW_VIEWS = {**evidence.NEW_VIEWS, **fail.NEW_VIEWS, **start_complete.NEW_VIEWS, **undo.NEW_VIEWS, **visit_items.NEW_VIEWS}
