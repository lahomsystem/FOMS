"""설치 시공비 — 줄 입력 저장 · 거리 직접 넣기(설계서 §5.3.2, 2-A).

- ``POST /entries`` ``{kind, work_date, ..., replaces?, together?}`` → ``{entry, voided, together}``. ``replaces`` 가 있으면 앞 행
  무효와 새 행 넣기가 한 트랜잭션이다(새 행이 거절되면 앞 행은 그대로 산다). ``together`` 는 같이 시공한 품목 줄 고치기
  (:mod:`foms.services.installer_pay.co_install`)와 추가 금액 나눠 넣기(:mod:`~foms.services.installer_pay.extra_split`) — 같이 넣은 다른 분 것은 ``together`` 칸에 ``{entry, voided}`` 로 싣는다.
- ``POST /entries/<id>/void`` ``{reason, together?}`` → ``{entry, together}``. 까닭 필수. ``together: true`` 면 같이 나눈 추가 금액도 뺀다.
- ``POST /distances/manual`` ``{order_id, km, reason}`` → ``{order_id, km, previous_km}``. 까닭 필수, 앞 값은 남긴다.

잠금 · 마감 확인 · 모양 검사는 :mod:`foms.services.installer_pay.entries` 가 한다. 여기서는 권한 · 커밋 · 감사 기록만 맡는다.
"""
from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.installer_pay import live_cache
from foms.services.installer_pay.entries import (
    EntryError,
    entry_dict,
    set_manual_distance,
    void_entry,
)
from foms.services.installer_pay.extra_split import create_lines, void_extra_group
from models import SecurityLog

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _picked(entry) -> dict:
    """시공자 · 분류 정하기면 정한 값(감사 기록에 남긴다). 다른 종류는 빈 사전."""
    snap = entry.snapshot if isinstance(entry.snapshot, dict) else {}
    if entry.kind == "WORKER":
        return {"workers": list(snap.get("workers") or []), **({"cleared": True} if snap.get("cleared") else {})}
    if entry.kind == "CATEGORY":
        return {"category": snap.get("category")}
    return {}


def _drop() -> None:
    """폰 기억 전부 지우기 — 가불 · 줄 고침은 그 달 받을 돈을 바꾸고, 그러면 다음 달로 넘기는 가불도 달라진다."""
    live_cache.drop()


def _log(db, actor, action: str, target_id, message: str, detail: dict) -> None:
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry",
                       target_id=target_id, message=message, detail=detail))


@installer_pay_api_bp.route("/entries", methods=["POST"], endpoint="create_entry")
def api_create_entry():
    """줄 입력 한 건 넣기(추가 금액 · 직접 고침 · 시공비 없음 확정 · AS 방문 확정 · 시공자 · 분류 정하기).
    앞 행을 바꾸는 것이면 ``replaces``."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    db = get_db()
    try:
        pairs = create_lines(db, body, actor_user_id=int(actor.id))
        for entry, old in pairs:
            _log(db, actor, "INSTALLER_PAY_ENTRY_CREATED", entry.id,
                 f"설치 시공비 줄 입력: {entry.kind} {entry.work_date.isoformat()}",
                 {"kind": entry.kind, "work_date": entry.work_date.isoformat(), "worker": entry.worker_name,
                  "order_id": entry.order_id, "item_ref": entry.item_ref, "amount": int(entry.amount or 0),
                  "replaces": old.id if old is not None else None, "reason": entry.reason, **_picked(entry),
                  **({"together": len(pairs)} if len(pairs) > 1 else {})})
        db.commit()
        _drop()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 입력 저장 실패")
        return fail(500, _SAVE_FAILED)
    (entry, old), rest = pairs[0], pairs[1:]
    return ok({"entry": entry_dict(entry), "voided": entry_dict(old) if old is not None else None,
               "together": [{"entry": entry_dict(e), "voided": entry_dict(o) if o is not None else None}
                            for e, o in rest]}, 201)


def _void_one(db, entry_id: int, *, reason, actor_user_id: int) -> list:
    return [void_entry(db, entry_id, reason=reason, actor_user_id=actor_user_id)]


@installer_pay_api_bp.route("/entries/<int:entry_id>/void", methods=["POST"], endpoint="void_entry")
def api_void_entry(entry_id: int):
    """줄 입력을 무효로 돌린다([자동으로 되돌리기]). 까닭 필수. ``together`` 가 참이면 같이 나눈 추가 금액을 모두 뺀다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    reason = body.get("reason")
    db = get_db()
    try:
        void = void_extra_group if body.get("together") is True else _void_one
        entries = void(db, entry_id, reason=reason, actor_user_id=int(actor.id))
        for entry in entries:
            _log(db, actor, "INSTALLER_PAY_ENTRY_VOIDED", entry.id,
                 f"설치 시공비 줄 입력 무효: {entry.kind} {entry.work_date.isoformat()}",
                 {"kind": entry.kind, "work_date": entry.work_date.isoformat(), "worker": entry.worker_name,
                  "order_id": entry.order_id, "item_ref": entry.item_ref, "reason": str(reason).strip(),
                  **_picked(entry)})
        db.commit()
        _drop()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 입력 무효 실패")
        return fail(500, _SAVE_FAILED)
    return ok({"entry": entry_dict(entries[0]), "together": [entry_dict(e) for e in entries[1:]]})


@installer_pay_api_bp.route("/distances/manual", methods=["POST"], endpoint="manual_distance")
def api_manual_distance():
    """주문의 현장 거리(km)를 직접 넣는다. 까닭 필수 · 앞 값은 남긴다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    db = get_db()
    try:
        data = set_manual_distance(db, body, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_DISTANCE_MANUAL", None,
             f"설치 시공비 거리 직접 넣기: 주문 {data['order_id']} {data['km']}km",
             {**data, "reason": str(body.get("reason")).strip()})
        db.commit()
        live_cache.drop()   # 거리는 주문에 붙어 어느 달인지 모른다 — 전부 지운다
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 거리 직접 넣기 실패")
        return fail(500, _SAVE_FAILED)
    return ok(data)
