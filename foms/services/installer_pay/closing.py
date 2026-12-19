"""설치 시공비 — 확인 끝 · 마감 · 마감 풀기 · 돈 드림(설계서 §5.2.4 · §5.3, 3-A).

모든 쓰기는 같은 차례를 지킨다: **설정 줄 ``FOR UPDATE``(:func:`load_settings_locked`) → 그 달이 마감됐나
(:func:`is_month_closed`) → 일**. 줄 입력 저장(:mod:`entries`)도 같은 차례라서, 마감이 잠금을 잡은 사이에 들어온 줄 입력은
잠금이 풀린 뒤 '마감된 달'로 거절되고, 두 마감이 동시에 와도 뒤에 온 쪽은 '이미 마감'으로 거절된다.

- 확인 끝(:func:`set_check`): 화면이 본 지문을 같이 받는다. 서버가 지금 다시 셈한 지문과 다르면 409(그사이 내용이 바뀜).
- 마감(:func:`close_month`): 달 화면(:func:`month_view`)의 마감 칸이 ``can_close`` 일 때만. 사람마다 그때 사전을 통째로
  ``lines`` 에 굳히고 합계 · 세금 · 받을 돈 · 지급 방식 · 폰 명세서 계정(``user_id``) · 설정 버전을 행에 적는다.
- 마감 풀기(:func:`reopen_month`): 관리자만(권한은 API 가 본다), 까닭 필수, 돈 드림이 한 사람이라도 있으면 거절.
  앞 사본의 합계를 ``reopen_log`` 에 쌓고 사본을 비운다. 확인 끝 지문은 그대로 둬서 내용이 바뀐 사람만 풀린다.
- 돈 드림(:func:`mark_paid` · :func:`undo_paid`): 마감한 달에서만. 누른 사람 · 시각을 칸과 ``paid_log`` 에 남긴다.

커밋은 부르는 쪽(API)이 한다. ``structured_data`` 는 읽기만 한다.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.installer_pay.month_view import month_view
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.settings import load_settings_locked
from foms.services.installer_pay.statements import (
    STATUS_CLOSED,
    STATUS_OPEN,
    STATUS_PAID,
    is_month_closed,
)
from models import InstallerPayStatement

__all__ = [
    "ClosingError",
    "close_month",
    "closing_preview",
    "mark_paid",
    "reopen_month",
    "set_check",
    "undo_paid",
]

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
REASON_MAX = 500
_CLOSED_MSG = "이미 마감한 달입니다. 고칠 것이 있으면 관리자가 마감을 풀어 주세요."
# 사본에 넣지 않는 칸 — 명세 행의 칸에서 읽는 상태값(사본을 읽을 때 행 칸으로 다시 붙인다).
_STATE_KEYS = ("statement_id", "status", "checked", "checked_at", "checked_by_user_id", "check_stale", "can_check",
               "closed_at", "paid", "paid_at", "paid_by_user_id", "fingerprint")


class ClosingError(Exception):
    """화면에 그대로 보일 글과 HTTP 상태. ``data`` 는 화면이 더 쓸 값(예: 지금 지문 · 마감 칸)."""

    def __init__(self, message: str, status: int = 400, data: Any = None):
        super().__init__(message)
        self.status = status
        self.data = data


# --------------------------------------------------------------------------- #
# 작은 도우미
# --------------------------------------------------------------------------- #
def _month(value: Any) -> str:
    month = str(value or "").strip()
    if not MONTH_RE.match(month):
        raise ClosingError("달을 YYYY-MM 꼴로 보내 주세요.")
    return month


def _reason(value: Any) -> str:
    reason = str(value or "").strip() if not isinstance(value, (dict, list)) else ""
    if not reason:
        raise ClosingError("까닭을 꼭 적어 주세요.")
    if len(reason) > REASON_MAX:
        raise ClosingError(f"까닭은 {REASON_MAX}자 안으로 적어 주세요.")
    return reason


def _view(db: Any, month: str, today: Optional[date], *, with_basis: bool = False) -> dict[str, Any]:
    return month_view(db, month, today=today, with_basis=with_basis)


def _rows(db: Any, month: str, *, lock: bool = False) -> list[InstallerPayStatement]:
    query = db.query(InstallerPayStatement).filter(InstallerPayStatement.month == month)
    if lock:
        query = query.with_for_update()
    return query.order_by(InstallerPayStatement.id).all()


def _lock_open_month(db: Any, month: str) -> tuple[int, dict[str, Any]]:
    """설정 줄을 잠그고, 그 달이 아직 열려 있는지 본다(줄 입력 저장과 같은 차례)."""
    version, settings = load_settings_locked(db)
    if is_month_closed(db, month):
        raise ClosingError(_CLOSED_MSG, 409)
    return version, settings


def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value is not None else None


# --------------------------------------------------------------------------- #
# 확인 끝
# --------------------------------------------------------------------------- #
def set_check(db: Any, payload: Any, *, actor_user_id: int, today: Optional[date] = None) -> dict[str, Any]:
    """사람 하나의 확인 끝 켜기 · 끄기. ``payload``: ``{month, worker_key, checked, fingerprint}``."""
    body = payload if isinstance(payload, dict) else {}
    month = _month(body.get("month"))
    key = norm_name(body.get("worker_key"))
    if not key:
        raise ClosingError("어느 기사님인지 보내 주세요.")
    checked = body.get("checked")
    if not isinstance(checked, bool):
        raise ClosingError("확인 끝을 켤지 끌지 true · false 로 보내 주세요.")
    _lock_open_month(db, month)
    view = _view(db, month, today)
    person = next((p for p in view["people"] if p["worker_key"] == key), None)
    if person is None:
        raise ClosingError("그 달에 그 기사님 줄이 없습니다. 화면을 새로 고쳐 주세요.", 404)
    row = next((r for r in _rows(db, month, lock=True) if r.worker_key == key), None)
    if checked:
        if not person.get("can_check"):
            raise ClosingError("확인 필요가 남아 있어 확인 끝을 누를 수 없습니다.", 409)
        if str(body.get("fingerprint") or "") != person["fingerprint"]:
            raise ClosingError("화면을 연 뒤 내용이 바뀌었습니다. 새로 고친 뒤 다시 확인해 주세요.", 409,
                               {"fingerprint": person["fingerprint"]})
        if row is None:
            row = InstallerPayStatement(month=month, worker_key=key, worker_name=person["worker"],
                                        status=STATUS_OPEN)
            db.add(row)
        row.worker_name = person["worker"]
        row.checked_at = now_utc_naive()
        row.checked_by_user_id = int(actor_user_id)
        row.checked_fingerprint = person["fingerprint"]
    elif row is not None:
        row.checked_at = None
        row.checked_by_user_id = None
        row.checked_fingerprint = None
    db.flush()
    return {"month": month, "worker_key": key, "worker": person["worker"], "checked": checked,
            "fingerprint": person["fingerprint"], "checked_at": _iso(row.checked_at) if row is not None else None,
            "statement_id": row.id if row is not None else None}


# --------------------------------------------------------------------------- #
# 마감
# --------------------------------------------------------------------------- #
def closing_preview(db: Any, month: Any, *, today: Optional[date] = None) -> dict[str, Any]:
    """마감 미리 보기(읽기만) — 마감 칸 · 숫자 칸 · 사람마다 합계 · 받을 돈 · 확인 끝."""
    view = _view(db, _month(month), today)
    people = [{
        "worker": p["worker"], "worker_key": p["worker_key"], "tax_type": p.get("tax_type"),
        "total": p.get("total"), "pay": p.get("pay"), "adjustment": p.get("adjustment"),
        "advance_total": p.get("advance_total"), "pay_after_advance": p.get("pay_after_advance", p.get("pay")),
        "status": p.get("status"), "statement_id": p.get("statement_id"), "checked": p.get("checked"),
        "check_stale": p.get("check_stale"), "can_check": p.get("can_check"), "paid": p.get("paid"),
        "paid_at": p.get("paid_at"), "fingerprint": p.get("fingerprint"),
    } for p in view["people"]]
    return {"month": view["month"], "closed": view["closed"], "closing": view["closing"],
            "summary": view["summary"], "people": people}


def _user_ids(settings: dict[str, Any]) -> dict[str, Optional[int]]:
    out: dict[str, Optional[int]] = {}
    for w in settings.get("workers") or []:
        if isinstance(w, dict) and norm_name(w.get("name")):
            uid = w.get("user_id")
            out[norm_name(w.get("name"))] = int(uid) if isinstance(uid, int) and not isinstance(uid, bool) else None
    return out


def _freeze(row: InstallerPayStatement, person: dict[str, Any], *, version: int, user_id: Optional[int],
            actor_user_id: int, now: Any, basis: dict[str, Any]) -> None:
    tax = person.get("tax") or {}
    row.worker_name = person["worker"]
    row.status = STATUS_CLOSED
    row.closed_at = now
    row.closed_by_user_id = int(actor_user_id)
    row.user_id = user_id
    row.gross = int(person.get("total") or 0)
    row.tax_income = int(tax.get("tax_income") or 0)
    row.tax_local = int(tax.get("tax_local") or 0)
    row.vat = int(tax.get("vat") or 0)
    row.net = int(person.get("pay") or 0)
    row.tax_type = person.get("tax_type")
    row.settings_version = int(version)
    # 셈에 쓴 설정도 같이 굳힌다 — 뒤에 조정을 셀 때 이 설정으로 지금 주문 자료만 다시 셈한다(설정 바뀐 것은 조정이 아님).
    row.lines = {**{k: v for k, v in person.items() if k not in _STATE_KEYS}, "basis": basis}


def close_month(db: Any, month: Any, *, actor_user_id: int, today: Optional[date] = None) -> dict[str, Any]:
    """그 달 마감 — 모든 기사님 행을 한꺼번에 ``CLOSED`` 로 바꾸고 사본을 굳힌다."""
    month = _month(month)
    version, settings = _lock_open_month(db, month)
    view = _view(db, month, today, with_basis=True)
    closing = view["closing"]
    if not closing["can_close"]:
        message = " ".join(b["message"] for b in closing["blocked"]) or "아직 마감할 수 없습니다."
        raise ClosingError(message, 409, {"closing": closing})
    rows = {r.worker_key: r for r in _rows(db, month, lock=True)}
    users = _user_ids(settings)
    now = now_utc_naive()
    for person in view["people"]:
        row = rows.get(person["worker_key"])
        if row is None:
            row = InstallerPayStatement(month=month, worker_key=person["worker_key"], worker_name=person["worker"])
            db.add(row)
        _freeze(row, person, version=version, user_id=users.get(person["worker_key"]),
                actor_user_id=actor_user_id, now=now, basis=view["basis"])
    db.flush()
    return {"month": month, "people": len(view["people"]), "total": view["summary"]["total"],
            "pay": view["summary"]["pay"], "pay_after_advance": view["summary"].get("pay_after_advance"),
            "settings_version": version,
            "notices": list(closing.get("notices") or [])}


# --------------------------------------------------------------------------- #
# 마감 풀기
# --------------------------------------------------------------------------- #
def _adjustments_used_later(db: Any, month: str) -> list[str]:
    """``month`` 에서 온 조정 줄이 이미 들어간 뒤 마감 달들(그 달을 풀면 같은 차액이 두 번 나갈 수 있다).
    모자란 돈 넘김은 석 달보다 뒤 달에도 들어갈 수 있어 뒤 달을 모두 본다(마감 풀기는 드문 일)."""
    rows = (db.query(InstallerPayStatement)
            .filter(InstallerPayStatement.month > month,
                    InstallerPayStatement.status.in_((STATUS_CLOSED, STATUS_PAID)))
            .all())
    found = {r.month for r in rows if isinstance(r.lines, dict)
             and any(a.get("source_month") == month for a in r.lines.get("adjustments") or [])}
    return sorted(found)


def reopen_month(db: Any, month: Any, *, reason: Any, actor_user_id: int) -> dict[str, Any]:
    """마감 풀기 — 그 달 모든 행을 ``OPEN`` 으로. 돈 드림이 한 사람이라도 있으면 거절. 관리자 판정은 API 몫."""
    month = _month(month)
    reason = _reason(reason)
    load_settings_locked(db)
    rows = _rows(db, month, lock=True)
    closed = [r for r in rows if r.status in (STATUS_CLOSED, STATUS_PAID)]
    if not closed:
        raise ClosingError("마감하지 않은 달입니다.", 409)
    paid = [r.worker_name for r in closed if r.status == STATUS_PAID]
    if paid:
        raise ClosingError(f"돈 드림이 {len(paid)}명 있어 마감을 풀 수 없습니다. 그 뒤에 찾은 차이는 다음 달 "
                           "'지난달 조정' 줄로 나가요.", 409)
    used = _adjustments_used_later(db, month)
    if used:
        labels = ", ".join(f"{int(m[5:7])}월" for m in used)
        raise ClosingError(f"이 달 조정 줄이 이미 {labels} 마감에 들어가 있어 마감을 풀 수 없습니다.", 409)
    now = now_utc_naive()
    gross = net = 0
    for row in closed:
        gross += int(row.gross or 0)
        net += int(row.net or 0)
        log = list(row.reopen_log or [])
        log.append({"at": now.isoformat(), "by": int(actor_user_id), "reason": reason, "gross": int(row.gross or 0),
                    "net": int(row.net or 0), "tax_type": row.tax_type, "settings_version": row.settings_version,
                    "closed_at": _iso(row.closed_at), "closed_by": row.closed_by_user_id})
        row.reopen_log = log
        row.status = STATUS_OPEN
        row.closed_at = None
        row.closed_by_user_id = None
        row.user_id = None
        row.gross = row.tax_income = row.tax_local = row.vat = row.net = 0
        row.tax_type = None
        row.lines = []
        row.settings_version = None
    db.flush()
    return {"month": month, "people": len(closed), "total": gross, "pay": net, "reason": reason}


# --------------------------------------------------------------------------- #
# 돈 드림
# --------------------------------------------------------------------------- #
def _locked_statement(db: Any, statement_id: int) -> InstallerPayStatement:
    load_settings_locked(db)
    row = (db.query(InstallerPayStatement).filter(InstallerPayStatement.id == int(statement_id))
           .with_for_update().first())
    if row is None:
        raise ClosingError("그 명세를 찾을 수 없습니다.", 404)
    return row


def _paid_dict(row: InstallerPayStatement) -> dict[str, Any]:
    return {"statement_id": row.id, "month": row.month, "worker": row.worker_name, "worker_key": row.worker_key,
            "status": row.status, "paid": row.status == STATUS_PAID, "paid_at": _iso(row.paid_at),
            "paid_by_user_id": row.paid_by_user_id, "pay": int(row.net or 0),
            # 실제로 드린 돈 = 가불을 뺀 값(§3.8). 마감 사본(lines)에 있고, 가불 칸이 없는 옛 사본은 net 그대로.
            "pay_after_advance": int(((row.lines or {}) if isinstance(row.lines, dict) else {})
                                     .get("pay_after_advance", row.net) or 0)}


def mark_paid(db: Any, statement_id: int, *, actor_user_id: int) -> dict[str, Any]:
    """'돈 드림' — 마감한 달의 그 사람 명세를 ``PAID`` 로. 누른 사람 · 시각을 남긴다."""
    row = _locked_statement(db, statement_id)
    if row.status == STATUS_PAID:
        raise ClosingError("이미 돈 드림으로 표시했습니다.", 409)
    if row.status != STATUS_CLOSED:
        raise ClosingError("마감한 달에서만 돈 드림을 누를 수 있습니다.", 409)
    now = now_utc_naive()
    row.status = STATUS_PAID
    row.paid_at = now
    row.paid_by_user_id = int(actor_user_id)
    row.paid_log = [*(row.paid_log or []), {"action": "PAID", "at": now.isoformat(), "by": int(actor_user_id)}]
    db.flush()
    return _paid_dict(row)


def undo_paid(db: Any, statement_id: int, *, reason: Any, actor_user_id: int) -> dict[str, Any]:
    """잘못 누른 '돈 드림' 되돌리기 — 까닭 필수(관리자 판정은 API 몫). 앞 기록은 ``paid_log`` 에 남는다."""
    reason = _reason(reason)
    row = _locked_statement(db, statement_id)
    if row.status != STATUS_PAID:
        raise ClosingError("돈 드림으로 표시한 명세가 아닙니다.", 409)
    now = now_utc_naive()
    row.paid_log = [*(row.paid_log or []), {
        "action": "UNDO", "at": now.isoformat(), "by": int(actor_user_id), "reason": reason,
        "paid_at": _iso(row.paid_at), "paid_by": row.paid_by_user_id,
    }]
    row.status = STATUS_CLOSED
    row.paid_at = None
    row.paid_by_user_id = None
    db.flush()
    return {**_paid_dict(row), "reason": reason}
