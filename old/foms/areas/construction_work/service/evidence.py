"""시공 사진 · 서명을 지금 방문의 증빙에 올리고 뺀다."""

import copy
from datetime import datetime, timezone
from typing import Any, NamedTuple

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.construction_work.service.requests import audit_construction
from foms.areas.construction_work.service.visit_fail import evidence_reuse_blocked
from foms.core.auth import get_user_by_id
from foms.core.order_doc import read_doc
from models import Order, OrderAttachment, OrderEvent


class Photo(NamedTuple):
    """올리거나 뺄 사진 하나. `kind` 는 before(시공 전) · after(시공 뒤) · signature(서명)이다."""

    kind: str
    attachment_id: int


class PhotoRefused(ValueError):
    """사진을 받지 않는 까닭. `body` 가 그대로 400 답이 된다."""

    def __init__(self, message: str, **more: str) -> None:
        super().__init__(message)
        self.body: dict[str, Any] = {"success": False, "error": message, **more}


def read_photo(payload: dict[str, Any], kinds: tuple[str, ...]) -> Photo:
    """요청 본문에서 사진 종류와 첨부 번호를 읽는다.

    Raises:
        PhotoRefused: 종류가 `kinds` 에 없거나 첨부 번호가 숫자가 아닐 때.
    """
    kind = (payload.get("kind") or "").strip()
    if kind not in kinds:
        raise PhotoRefused("kind 값이 올바르지 않습니다.")
    try:
        return Photo(kind, int(payload.get("attachment_id")))
    except (TypeError, ValueError):
        raise PhotoRefused("attachment_id 가 필요합니다.") from None


def add_photo(db: Any, order: Order, photo: Photo, user_id: Any) -> dict[str, Any]:
    """올려 둔 첨부를 증빙에 잇고, 바뀐 증빙 묶음을 돌려준다.

    Raises:
        PhotoRefused: 이 주문의 시공 첨부가 아니거나 지난 방문에서 이미 쓴 사진일 때.
    """
    attachment = db.get(OrderAttachment, photo.attachment_id)
    if not attachment or attachment.order_id != order.id or (attachment.category or "") != "construction":
        raise PhotoRefused("유효한 시공 첨부가 아닙니다.")
    if evidence_reuse_blocked(db, order, photo.attachment_id):
        raise PhotoRefused("이전 방문 사진이에요", code="PREVIOUS_VISIT_PHOTO")

    user = get_user_by_id(user_id)
    evidence = _evidence_of(read_doc(order.structured_data))
    if photo.kind == "signature":
        evidence["signature_att_id"] = photo.attachment_id
        evidence["signed_at"] = datetime.now(timezone.utc).isoformat()
        evidence["signed_by_name"] = user.name if user else "Unknown"
    elif photo.attachment_id not in evidence[photo.kind]:
        evidence[photo.kind].append(photo.attachment_id)
    _put_evidence(order, evidence)
    _record(db, order, photo, user_id, event="CONSTRUCTION_EVIDENCE_ADDED", note=photo.kind)
    return evidence


def remove_photo(db: Any, order: Order, photo: Photo, user_id: Any) -> dict[str, Any]:
    """증빙에서 사진 하나를 빼고, 남은 증빙 묶음을 돌려준다. 없던 사진이면 아무것도 적지 않는다.

    첨부 파일을 지우는 일은 화면이 첨부 삭제 주소로 따로 부른다.
    """
    evidence = _evidence_of(read_doc(order.structured_data))
    if photo.attachment_id not in evidence[photo.kind]:
        return evidence
    evidence[photo.kind] = [kept for kept in evidence[photo.kind] if kept != photo.attachment_id]
    _put_evidence(order, evidence)
    _record(db, order, photo, user_id, event="CONSTRUCTION_EVIDENCE_REMOVED", note="remove_" + photo.kind,
            removed=True)
    return evidence


def _evidence_of(doc: dict[str, Any]) -> dict[str, Any]:
    """문서에 적힌 증빙 묶음의 사본. 시공 전 · 뒤 목록은 비어 있어도 늘 채워 준다."""
    evidence = dict((doc.get("construction") or {}).get("evidence") or {})
    evidence["before"] = list(evidence.get("before") or [])
    evidence["after"] = list(evidence.get("after") or [])
    return evidence


def _put_evidence(order: Order, evidence: dict[str, Any]) -> None:
    """주문 문서의 증빙 묶음을 바꿔 넣는다. 주문은 부른 쪽이 이미 잠가 두었고, 버전은 올리지 않는다."""
    doc = copy.deepcopy(read_doc(order.structured_data))
    construction = doc.get("construction") or {}
    construction["evidence"] = evidence
    doc["construction"] = construction
    order.structured_data = doc
    flag_modified(order, "structured_data")


def _record(db: Any, order: Order, photo: Photo, user_id: Any, *, event: str, note: str, **more: bool) -> None:
    """사진을 바꾼 일을 주문 이벤트와 감사 기록에 남긴다. `more` 는 감사 기록에만 더한다."""
    payload = {"kind": photo.kind, "attachment_id": photo.attachment_id}
    db.add(OrderEvent(order_id=order.id, event_type=event, payload=payload, created_by_user_id=user_id))
    audit_construction(order, "CONSTRUCTION_EVIDENCE_UPDATED", user_id, note=note, extra={**payload, **more})
