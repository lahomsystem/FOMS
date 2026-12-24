"""생산 '바뀐 것' 항목 만들기 — 장의 공장 바뀜 · 도면 수정 시작 · 취소 · 요청 반려 한 건을 항목으로(``production_change_alerts`` 에서 뗀 도우미).

쿼리 없음. 밖에서는 계속 ``production_change_alerts`` 이름으로 부른다(거기서 다시 내보낸다).
"""
from __future__ import annotations

from typing import Any

from models import OrderEvent
from foms.services.production.change_tag import factory_targets, fix_line_targets
from foms.services.production.factory_constants import factory_label
from foms.services.orders.drawing_fix import numbers_text
from foms.services.orders.drawing_fix_marks import FIX_STARTED_EVENT, FIX_STOPPED_EVENT
from foms.services.orders.drawing_fix_requests import REJECT_EVENT, reject_detail

#: 도면팀 [수정 시작] · [수정 취소] · 공장 요청 [요청 반려](설계서 2026-11-25 §6 — '바뀐 것' 한 줄). ``drawing_fix_marks`` ·
#: ``drawing_fix_requests`` 의 이벤트와 같은 값.
DRAWING_FIX_LINE_LABELS: dict[str, str] = {FIX_STARTED_EVENT: "도면 수정 중", FIX_STOPPED_EVENT: "도면 수정 취소",
                                           REJECT_EVENT: "도면 수정 요청 반려"}


def _factory_change_item(event: OrderEvent) -> dict[str, Any] | None:
    """장의 공장 바뀜 한 건 → '바뀜' 항목 "공장 바뀜" · "도면 2/2 1공장 → 2공장"(설계서 2026-11-23 §11, 쿼리 0).

    생산에 내려간 장(도면 번호가 있는 줄)만 싣는다 — 아직 안 보낸 시트만 옮긴 것은 생산 일이 아니라 None. 바꾼 사람은 이벤트의
    ``created_by_user_id``(팀 글은 화면이 붙인다) · payload ``by_name``.
    """
    payload = event.payload if isinstance(event.payload, dict) else {}
    rows = [r for r in payload.get("changes") or [] if isinstance(r, dict) and isinstance(r.get("index"), int)]
    if not rows:
        return None
    detail = ", ".join(
        f"도면 {r['index']}/{r.get('total') or r['index']} {factory_label(r.get('from'))} → {factory_label(r.get('to'))}"
        for r in rows
    )
    by_name = payload.get("by_name")
    return {
        "kind": "factory",
        "label": "공장 바뀜",
        "detail": detail,
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        "targets": factory_targets(rows),  # 옮긴 장(카드 표는 그 장에만 — 답 66)
    }


def _drawing_fix_item(event: OrderEvent, moved: dict[str, str] | None = None) -> dict[str, Any] | None:
    """도면팀 [수정 시작] · [수정 취소] · 공장 요청 [요청 반려] 한 건 → '바뀐 것' 항목 "도면 고치는 중" · "도면 2"(반려는
    "도면 수정 요청 반려" · "도면 3 · 사유: …")(설계서 2026-11-25 §2-4 · §6 · §10, 쿼리 0).

    그 밖 이벤트 · 번호 없는 줄은 None. 누른 사람은 이벤트의 ``created_by_user_id``(팀 글은 화면이 붙인다) · payload ``by_name``.
    ``targets`` = 적힌 장 열쇠(+ 이어받은 열쇠 ``moved``, 답 99 — change_tag.fix_line_targets). 열쇠 없는 옛 줄은 키 없음(= 모든 장).
    """
    label = DRAWING_FIX_LINE_LABELS.get(event.event_type)
    payload = event.payload if isinstance(event.payload, dict) else {}
    numbers = [n for n in payload.get("numbers") or [] if isinstance(n, int) and not isinstance(n, bool)]
    if label is None or not numbers:
        return None
    by_name = payload.get("by_name")
    targets = fix_line_targets(payload, moved)
    return {
        "kind": "drawing",
        "label": label,
        "detail": reject_detail(numbers, str(payload.get("note") or "").strip()) if event.event_type == REJECT_EVENT
        else f"도면 {numbers_text(numbers)}",
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        **({"targets": targets} if targets else {}),
    }
