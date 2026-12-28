"""한 집의 처리 상태와 진행을 화면에 줄 값으로 만든다."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver_desk.queries.progress import household_keys, links_of_households
from foms.areas.naver_desk.schemas.labels import FULFILLMENT_ACTION_LABELS, WORK_GROUP_LIMIT
from foms.areas.naver_desk.service.siblings import household_of_link
from models import ExternalOrderLink

#: 진행을 한 번에 물을 수 있는 집 수. 고를 수 있는 집은 목록에 보이는 집뿐이라 목록의 한도와 같다.
PROGRESS_LINK_ID_LIMIT = WORK_GROUP_LIMIT


@dataclass(frozen=True)
class _Marks:
    """상품주문 한 줄에 남은 처리 시각들. 아직 없는 시각은 빈 글자다."""

    link_id: int
    confirmed_at: str
    dispatched_at: str
    canceled_at: str
    error_at: str
    error: str
    error_action: str
    synced_at: str
    return_requested_at: str
    return_approved_at: str
    return_rejected_at: str
    cancel_approved_at: str

    def fingerprint(self) -> str:
        """어느 시각이든 바뀌면 달라지는 글자.

        빠뜨린 시각이 있으면 그 단추를 눌러도 값이 그대로라, 화면은 끝난 일을 계속 기다린다.
        """
        claims = f"{self.return_approved_at}~{self.return_rejected_at}~{self.cancel_approved_at}"
        return (f"{self.link_id}|{self.confirmed_at}|{self.dispatched_at}|{self.canceled_at}"
                f"|{self.error_at}|{self.synced_at}|{self.return_requested_at}|{claims}")


def household_fulfillment(db, link: ExternalOrderLink) -> dict[str, Any]:
    """이 줄이 속한 집의 처리 시각과 마지막 오류를 모은다.

    단추를 누르면 작업 서버가 나중에 처리하므로, 화면은 이 값을 되풀이해 물어 끝났는지 안다. ``rev`` 는 처리 시각이
    하나라도 바뀌면 달라지고, ``sync_at`` 은 네이버에서 마지막으로 다시 읽은 시각이다.
    무엇을 눌러도 되는지는 여기서 정하지 않는다. 그 판단은 상세 칸을 그리는 쪽에만 있다.
    """
    marks = [_marks_of(row) for row in _members_of_household(db, link)]
    return {
        "link_id": link.id,
        "total": len(marks),
        "confirmed": sum(1 for mark in marks if mark.confirmed_at),
        "dispatched": sum(1 for mark in marks if mark.dispatched_at),
        "canceled": sum(1 for mark in marks if mark.canceled_at),
        "returned": sum(1 for mark in marks if mark.return_requested_at),
        **_latest_error(marks),
        "sync_at": max(mark.synced_at for mark in marks),
        "rev": _revision([mark.fingerprint() for mark in marks]),
    }


def _members_of_household(db, link: ExternalOrderLink) -> list[ExternalOrderLink]:
    """집에 든 상품주문 줄을 번호 차례로 준다. 집을 못 찾으면 받은 줄 하나다."""
    group, rows = household_of_link(db, link)
    member_ids = set(group["link_ids"]) if group else {link.id}
    members = sorted((row for row in rows if row.id in member_ids), key=lambda row: row.id)
    return members or [link]


def _marks_of(row: ExternalOrderLink) -> _Marks:
    """한 줄의 ``triage_state`` 에서 처리 시각을 꺼낸다."""
    saved = row.triage_state or {}
    fulfillment = saved.get("fulfillment") or {}
    returning = saved.get("return") or {}
    return _Marks(
        link_id=row.id,
        confirmed_at=_text(fulfillment, "place_confirmed_at"),
        dispatched_at=_text(fulfillment, "dispatched_at"),
        canceled_at=_text(fulfillment, "canceled_at"),
        error_at=_text(fulfillment, "last_error_at"),
        error=_text(fulfillment, "last_error"),
        error_action=_text(fulfillment, "last_error_action"),
        synced_at=_text(saved.get("claim_sync") or {}, "refreshed_at"),
        return_requested_at=_text(returning, "requested_at"),
        return_approved_at=_text(returning, "approved_at"),
        return_rejected_at=_text(returning, "rejected_at"),
        cancel_approved_at=_text(saved.get("cancel") or {}, "approved_at"),
    )


def _text(saved: dict[str, Any], key: str) -> str:
    """값을 글자로 준다. 없거나 비었으면 빈 글자다."""
    return str(saved.get(key) or "")


def _latest_error(marks: list[_Marks]) -> dict[str, str]:
    """집에서 가장 최근에 난 오류. 상품주문마다 따로 실패할 수 있어 하나를 골라 보인다."""
    latest = max((mark for mark in marks if mark.error_at),
                 key=lambda mark: mark.error_at, default=None)
    action = latest.error_action.strip().lower() if latest else ""
    if action not in FULFILLMENT_ACTION_LABELS:
        action = ""
    return {
        "last_error": latest.error if latest else "",
        "last_error_at": latest.error_at if latest else "",
        "last_error_action": action,
        "action_label": FULFILLMENT_ACTION_LABELS.get(action, ""),
    }


def _revision(fingerprints: list[str]) -> str:
    """줄마다의 글자를 짧은 값 하나로 줄인다.

    ``hash()`` 는 프로세스마다 값이 달라 쓸 수 없다. 물을 때마다 다른 서버가 답할 수 있다.
    """
    return hashlib.sha1(";".join(fingerprints).encode("utf-8")).hexdigest()[:16]


def fulfillment_progress(db, link_ids: list[int]) -> dict[str, Any]:
    """한꺼번에 보낸 집들의 발주확인이 얼마나 남았는지 센다.

    남은 수는 보내기 전 확인 창과 같은 함수(:func:`is_place_pending`)로 센다. 다르면 창에서 본 건수와 진행이 어긋난다.
    화면이 몇 초마다 물으므로 집마다 따로 읽지 않는다. 집이 몇이든 조회는 두 번이다.
    """
    keys = household_keys(db, link_ids) if link_ids else []
    if not keys:
        return {"links": 0, "place_pending": 0, "failed_links": 0, "last_error": "", "rev": ""}
    rows = links_of_households(db, keys)
    marks = [_marks_of(row) for row in rows]
    failed = [mark for mark in marks if mark.error.strip()]
    return {
        "links": len(rows),
        "place_pending": sum(1 for row in rows if is_place_pending(row)),
        "failed_links": len(failed),
        "last_error": _latest_error(failed)["last_error"],
        "rev": _revision([f"{mark.link_id}|{mark.confirmed_at}|{mark.error_at}" for mark in marks]),
    }
