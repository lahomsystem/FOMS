"""나눠 시공하는 주문의 방문을 끝내거나 닫을 때 함께 쓰는 토막. 거절하는 답 · 처음 답 되풀이 · 끝낸 제품 표시."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.areas.construction_work.queries.attempts import read_receipt
from foms.areas.construction_work.service.requests import Reply, WorkRequest, fresh_evidence
from foms.core.clock import now_kst
from foms.core.order_doc import RevisionError
from foms.services.orders.item_construction_done import SOURCE_VISIT, apply_done_marks
from models import OrderEvent

#: 영수증에 적는 이름. 완료와 이름이 달라야 같은 열쇠로 완료를 눌렀을 때 방문이 되풀이됐다고 잘못 알지 않는다.
POLICY_VISIT = "STATE_CONSTRUCTION_VISIT"

#: 처음 답을 영수증에 적어 두는 칸. 같은 열쇠로 다시 보내면 그대로 돌려준다.
_RESPONSE_KEY = "construction_response"

ITEM_CONSTRUCTION_DONE = "ITEM_CONSTRUCTION_DONE"
PRODUCTION_STAGES = ("생산", "PRODUCTION")
ERR_NOT_FOUND = "주문을 찾을 수 없습니다."
ERR_DATE = "날짜 형식이 올바르지 않습니다 (YYYY-MM-DD)."


class Visit(NamedTuple):
    """끝내려는 방문 하나.

    Attributes:
        day_iso: 시공한 날.
        note: 기사님이 남긴 말.
        wanted: 오늘 끝냈다고 고른 제품들.
        punched: 관리자가 건너뛴 검사. 검사하면서 채운다.
    """

    work: WorkRequest
    day_iso: str
    note: str
    wanted: list[str]
    punched: list[str]


def refuse(error: str, status: int, **extra: Any) -> Reply:
    """거절하는 답. 화면마다 읽는 칸이 달라 글을 `error` 와 `message` 에 모두 담는다."""
    payload: dict[str, Any] = {"success": False, "data": None, "error": error, "message": error}
    payload.update(extra)
    return payload, status


def revision_refusal(exc: RevisionError) -> Reply:
    """그사이 주문이 바뀌었거나 열쇠가 어긋나 저장하지 못했을 때의 답."""
    return {"success": False, "data": None, "error": str(exc), "code": exc.error_code}, exc.status_code


def remember_response(db: Any, read_receipt_id: Optional[str], payload: dict[str, Any]) -> None:
    """처음 답을 같은 저장 안에서 영수증에 적는다. 같은 열쇠로 다시 보낸 요청이 처음과 같은 답을 받는다."""
    if not read_receipt_id:
        return
    receipt = read_receipt(db, read_receipt_id)
    if receipt is not None:
        receipt.response_body = {**(receipt.response_body or {}), _RESPONSE_KEY: payload}


def replayed(db: Any, stored_body: Any, fallback: dict[str, Any]) -> Reply:
    """다시 보낸 요청의 답. 영수증에 적어 둔 처음 답이고, 적어 둔 것이 없으면 `fallback` 이다."""
    db.commit()  # 쓴 것은 없고 잠금만 풀어 준다.
    stored = stored_body.get(_RESPONSE_KEY) if isinstance(stored_body, dict) else None
    return (stored if isinstance(stored, dict) else fallback), 200


def user_name(user: Any) -> str:
    """이력에 적을 사람 이름."""
    return getattr(user, "name", None) or "Unknown"


def mark_items(doc: dict[str, Any], visit: Visit, attempt_id: Optional[str]) -> list[str]:
    """고른 제품에 '시공 끝'을 찍고, 찍은 제품들을 돌려준다."""
    user = visit.work.user
    return apply_done_marks(
        doc, visit.wanted, day_iso=visit.day_iso, at_iso=now_kst().isoformat(timespec="seconds"),
        user_id=visit.work.user_id, user_name=user_name(user), source=SOURCE_VISIT, attempt_id=attempt_id)


def item_done_event(order_id: int, uids: list[str], names: list[str], day_iso: str,
                    attempt_id: Optional[str], user_id: Any) -> OrderEvent:
    """제품의 시공이 끝났다는 이벤트."""
    return OrderEvent(
        order_id=order_id, event_type=ITEM_CONSTRUCTION_DONE,
        payload={"item_uids": uids, "names": names, "date": day_iso, "attempt_id": attempt_id,
                 "source": SOURCE_VISIT},
        created_by_user_id=user_id,
    )


def clear_evidence(doc: dict[str, Any]) -> None:
    """사진 · 서명 칸을 비운다. 다음 방문에 섞이지 않게 하려는 것이고, 올린 파일은 지우지 않는다."""
    construction = doc.get("construction") if isinstance(doc.get("construction"), dict) else {}
    construction["evidence"] = fresh_evidence()
    doc["construction"] = construction
