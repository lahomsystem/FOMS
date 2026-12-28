"""입력 줄을 넣고 끄는 주소."""

from __future__ import annotations

import logging

from foms.areas.crew_pay.routes.access import accounting_user, ok, request_body, save_or_refuse
from foms.areas.crew_pay.service.entries import entry_dict, set_manual_distance, void_entry
from foms.areas.crew_pay.service.extra_split import create_lines, void_extra_group
from foms.areas.crew_pay.service import live_cache
from models import SecurityLog

logger = logging.getLogger(__name__)


def _picked(entry) -> dict:
    """시공자 · 분류 정하기면 정한 값(감사 기록에 남긴다). 다른 종류는 빈 사전."""
    snap = entry.snapshot if isinstance(entry.snapshot, dict) else {}
    if entry.kind == "WORKER":
        return {"workers": list(snap.get("workers") or []), **({"cleared": True} if snap.get("cleared") else {})}
    if entry.kind == "CATEGORY":
        return {"category": snap.get("category")}
    return {}


def _log(db, actor, action: str, target_id, message: str, detail: dict) -> None:
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry",
                       target_id=target_id, message=message, detail=detail))


def api_create_entry():
    """줄 입력 한 건 넣기(추가 금액 · 직접 고침 · 시공비 없음 확정 · AS 방문 확정 · 시공자 · 분류 정하기).
    앞 행을 바꾸는 것이면 ``replaces``."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = request_body()

    def work(db):
        pairs = create_lines(db, body, actor_user_id=int(actor.id))
        for entry, old in pairs:
            _log(db, actor, "INSTALLER_PAY_ENTRY_CREATED", entry.id,
                 f"설치 시공비 줄 입력: {entry.kind} {entry.work_date.isoformat()}",
                 {"kind": entry.kind, "work_date": entry.work_date.isoformat(), "worker": entry.worker_name,
                  "order_id": entry.order_id, "item_ref": entry.item_ref, "amount": int(entry.amount or 0),
                  "replaces": old.id if old is not None else None, "reason": entry.reason, **_picked(entry),
                  **({"together": len(pairs)} if len(pairs) > 1 else {})})
        return pairs

    pairs, refused = save_or_refuse(logger, "[INSTALLER_PAY] 줄 입력 저장 실패", work)
    if refused:
        return refused
    live_cache.drop()   # 가불 · 줄 고침은 다음 달로 넘기는 가불도 바꾼다 — 달 가리지 않고 전부 지운다
    first, *rest = [{"entry": entry_dict(entry), "voided": entry_dict(old) if old is not None else None}
                    for entry, old in pairs]
    return ok({**first, "together": rest}, 201)


def _void_one(db, entry_id: int, *, reason, actor_user_id: int) -> list:
    return [void_entry(db, entry_id, reason=reason, actor_user_id=actor_user_id)]


def api_void_entry(entry_id: int):
    """줄 입력을 무효로 돌린다([자동으로 되돌리기]). 까닭 필수. ``together`` 가 참이면 같이 나눈 추가 금액을 모두 뺀다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = request_body()
    reason = body.get("reason")

    def work(db):
        void = void_extra_group if body.get("together") is True else _void_one
        entries = void(db, entry_id, reason=reason, actor_user_id=int(actor.id))
        for entry in entries:
            _log(db, actor, "INSTALLER_PAY_ENTRY_VOIDED", entry.id,
                 f"설치 시공비 줄 입력 무효: {entry.kind} {entry.work_date.isoformat()}",
                 {"kind": entry.kind, "work_date": entry.work_date.isoformat(), "worker": entry.worker_name,
                  "order_id": entry.order_id, "item_ref": entry.item_ref, "reason": str(reason).strip(),
                  **_picked(entry)})
        return entries

    entries, refused = save_or_refuse(logger, "[INSTALLER_PAY] 줄 입력 무효 실패", work)
    if refused:
        return refused
    live_cache.drop()   # 저장할 때와 같다 — 다음 달로 넘기는 가불도 바뀐다
    return ok({"entry": entry_dict(entries[0]), "together": [entry_dict(e) for e in entries[1:]]})


def api_manual_distance():
    """주문의 현장 거리(km)를 직접 넣는다. 까닭 필수 · 앞 값은 남긴다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = request_body()

    def work(db):
        data = set_manual_distance(db, body, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_DISTANCE_MANUAL", None,
             f"설치 시공비 거리 직접 넣기: 주문 {data['order_id']} {data['km']}km",
             {**data, "reason": str(body.get("reason")).strip()})
        return data

    data, refused = save_or_refuse(logger, "[INSTALLER_PAY] 거리 직접 넣기 실패", work)
    if refused:
        return refused
    live_cache.drop()   # 거리는 주문에 붙어 어느 달인지 모른다 — 전부 지운다
    return ok(data)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.create_entry": api_create_entry,
    "installer_pay_api.void_entry": api_void_entry,
    "installer_pay_api.manual_distance": api_manual_distance,
}
