"""마법사에 저장해 둔 시트를 직접 올린 파일과 함께 보낼 수 있게 모은다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from foms.areas.drawing_base.service.transfer import materialize_pending_snapshot
from foms.areas.drawing_wizard.service.blank_sheet import blank_sheet_ids
from foms.areas.drawing_wizard.service.pending_versions import stage_pending_snapshot
from models import Order, User


@dataclass
class SheetsToSend:
    """보낼 파일과, 보낸 뒤 임시본에서 뺄 시트. ``stale_keys`` 에는 저장한 뒤 지울 지난 판의 파일이 쌓인다."""

    files: list[Any]
    sheet_ids: list[str]
    stale_keys: list[str] = field(default_factory=list)


def collect_sheets(order: Order, sheet_ids: list[str], manual_files: list[Any], targets: Any = None) -> SheetsToSend | None:
    """고른 시트의 저장본을 앞에, 직접 올린 파일을 뒤에 놓는다. 빈 시트를 빼고 나서 보낼 것이 없으면 ``None``.

    못 찾은 시트는 빈 시트로 치지 않는다. ``targets`` 는 시트마다 고른 바꿀 도면 ``{시트: 도면 key 나 NEW}`` 다.
    """
    if not sheet_ids:
        return SheetsToSend(manual_files, sheet_ids)
    chosen = targets if isinstance(targets, dict) else {}
    sheets = [{'key': p['key'], 'filename': p['filename'], 'sheet_id': p['sheet_id'], 'sig': p['sig'] or '',
               'replace_of': chosen.get(p['sheet_id'])}
              for p in materialize_pending_snapshot(order) if p['sheet_id'] in sheet_ids]
    blank = blank_sheet_ids(order.structured_data, [p['sheet_id'] for p in sheets])
    sheets = [p for p in sheets if p['sheet_id'] not in blank]
    if blank and not sheets and not manual_files:
        return None
    return SheetsToSend(sheets + manual_files, [x for x in sheet_ids if x not in blank])


def document_change(
    order_id: int, user: User, user_id: int, sheets: SheetsToSend, review: Callable[[dict[str, Any], int], None] | None,
) -> Callable[[dict[str, Any]], None] | None:
    """전달을 저장할 때 함께 저장할 것. 보낸 시트의 지난 판을 남기고, 고친 협력사 옵션을 적는다. 할 것이 없으면 ``None``."""
    if not sheets.sheet_ids and not review:
        return None

    def change(doc: dict[str, Any]) -> None:
        """저장할 문서에 더한다."""
        if sheets.sheet_ids:
            stage_pending_snapshot(doc, order_id, user, sheet_ids=sheets.sheet_ids, stale_keys=sheets.stale_keys)
        if review:
            review(doc, user_id)

    return change
