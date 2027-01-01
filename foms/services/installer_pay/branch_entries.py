"""설치 시공비 — 지사 실측비 고치기 · 더하기와 월 운영비용 바꾸기(수당-002).

- :func:`save_measure` — 한 집의 거리(``km``) · 금액(``amt``) · 주지 않기(``off``). 실측 목록에 없던 집이면 ``added`` 로 더한다.
- :func:`save_monthly` — 운영비용. ``this`` 는 그 달만(고친 기록), ``from_this`` · ``from_next`` 는 그 달부터 계속(설정에 새 줄).
- :func:`void_branch_entry` — 자동 값으로 되돌리기 · 더한 줄 지우기.

모두 까닭이 있어야 한다. 바꾸기는 앞 기록을 무효로 돌리고 새로 넣는다. 다른 줄 입력(:mod:`entries`)과 같은 잠금(설정 줄
``FOR UPDATE``) 안에서 그 달이 마감됐는지 본다. 달 합계에만 드는 돈이라 일 마감과는 상관없다. 이 파일은 커밋하지 않는다.
"""
from __future__ import annotations

import copy
import re
from datetime import date
from decimal import ROUND_DOWN, Decimal, InvalidOperation
from typing import Any, Mapping, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import words_for_screen
from foms.services.installer_pay.adjust import shift_month
from foms.services.installer_pay.branch_pay import KIND_MEASURE, KIND_MONTHLY, MODE_AMOUNT, MODE_KM, MODE_OFF
from foms.services.installer_pay.branch_rules import branch_of_month, with_monthly_fee
from foms.services.installer_pay.entries import (NAME_MAX, REASON_MAX, EntryError, _check_order_exists, _lock_then_check_month,
                                                 _money, _order_id, _refuse_closed, _text, _work_date)
from foms.services.installer_pay.entry_guards import canon_values
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.settings import load_settings, load_settings_locked, save_settings
from models import InstallerPayEntry

__all__ = ["branch_entry_dict", "branch_worker", "save_measure", "save_monthly", "void_branch_entry"]

KM_MAX = Decimal("2000")
SCOPES = ("this", "from_this", "from_next")
#: 달 단위 돈이라 일 마감은 보지 않는다(가불과 같은 규칙).
_MONTH_ONLY = "ADVANCE"
_NOT_FOUND = "그 기록을 찾을 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_STALE = "그사이 다른 사람이 고쳤습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_NO_BRANCH = "이 기사님은 그 달에 지사 정산을 쓰지 않습니다. 시공비 설정에서 먼저 정해 주세요."
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def branch_worker(settings: Mapping[str, Any], worker_key: str, month: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """설정에서 그 달 지사 기준을 쓰는 기사님 → ``(설정 줄, 그 달 기준)``. 없으면 400."""
    worker = next((w for w in settings.get("workers") or [] if norm_name(w.get("name")) == worker_key), None)
    rules = branch_of_month(worker, month)
    if worker is None or rules is None:
        raise EntryError(_NO_BRANCH)
    return worker, rules


def _km(value: Any) -> float:
    try:
        number = Decimal(str("" if value is None else value).strip().replace(",", ""))
    except InvalidOperation:
        raise EntryError("거리를 숫자로 적어 주세요.") from None
    if not number.is_finite() or not 0 <= number <= KM_MAX:
        raise EntryError(f"거리는 0km부터 {KM_MAX:,}km까지 적을 수 있습니다.")
    return float(number.quantize(Decimal("0.001"), rounding=ROUND_DOWN))


def _reason(payload: Mapping[str, Any]) -> str:
    return str(_text(payload.get("reason"), "까닭", max_len=REASON_MAX, required=True))


def _person(payload: Mapping[str, Any], settings: Mapping[str, Any]) -> dict[str, Any]:
    """기사님 이름을 계산과 같은 규칙(옛 이름 → 지금 이름)으로 → ``{worker_name, worker_key}``."""
    values = {"worker_name": _text(payload.get("worker_name"), "기사님 이름", max_len=NAME_MAX, required=True)}
    canon_values(values, settings)
    return values


def _replace(db: Any, values: dict[str, Any], expected: Any, actor_user_id: int
             ) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """같은 자리의 살아 있는 기록을 무효로 돌리고 새로 넣는다. 화면이 본 기록(``expected``)과 다르면 409."""
    E = InstallerPayEntry
    old = (db.query(E).filter(E.kind == values["kind"], E.voided_at.is_(None), E.work_date == values["work_date"],
                              E.worker_key == values["worker_key"], E.order_id == values["order_id"])
           .with_for_update().first())
    if (old.id if old is not None else None) != (int(expected) if str(expected or "").isdigit() else None):
        raise EntryError(_STALE, 409)
    now = now_utc_naive()
    if old is not None:
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now
        db.flush()   # 살아 있는 줄은 하나뿐이라는 DB 규칙 때문에 앞 줄을 먼저 끈다
    row = E(created_by_user_id=int(actor_user_id), created_at=now, **values)
    db.add(row)
    db.flush()
    return row, old


def save_measure(db: Any, payload: Any, *, actor_user_id: int) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """실측 한 집 고치기 · 더하기 → ``(새 기록, 무효로 돌린 앞 기록)``."""
    payload = payload if isinstance(payload, Mapping) else {}
    day, mode, reason = _work_date(payload.get("work_date")), str(payload.get("mode") or ""), _reason(payload)
    order_id = _order_id(payload.get("order_id"), required=True)
    if order_id is None or order_id > 2_147_483_647:
        raise EntryError("그 주문을 찾을 수 없습니다.", 404)
    if mode not in (MODE_KM, MODE_AMOUNT, MODE_OFF):
        raise EntryError("거리와 금액 가운데 무엇을 고칠지 골라 주세요.")
    snapshot: dict[str, Any] = {"mode": mode, "added": bool(payload.get("added"))}
    amount = 0
    if mode == MODE_KM:
        snapshot["km"] = _km(payload.get("km"))
    elif mode == MODE_AMOUNT:
        amount = _money(payload.get("amount"), "실측비")
    settings = _lock_then_check_month(db, day, _MONTH_ONLY)
    who = _person(payload, settings)
    _worker, rules = branch_worker(settings, who["worker_key"], day.strftime("%Y-%m"))
    if mode == MODE_KM and not rules["measure"]:
        raise EntryError("실측비 기준이 없어 거리로는 셈할 수 없습니다. 금액을 직접 넣어 주세요.")
    _check_order_exists(db, order_id)
    return _replace(db, {"kind": KIND_MEASURE, "work_date": day, "order_id": order_id, **who, "amount": amount,
                         "snapshot": snapshot, "reason": reason}, payload.get("replaces"), actor_user_id)


def save_monthly(db: Any, payload: Any, *, actor_user_id: int) -> dict[str, Any]:
    """운영비용 바꾸기 → ``{scope, month, worker, amount, before, entry, voided}``."""
    payload = payload if isinstance(payload, Mapping) else {}
    month, scope = str(payload.get("month") or ""), str(payload.get("scope") or "")
    if not _MONTH_RE.match(month):
        raise EntryError("달을 다시 골라 주세요.")
    if scope not in SCOPES:
        raise EntryError("언제부터 바꿀지 골라 주세요.")
    amount, reason = _money(payload.get("amount"), "운영비용"), _reason(payload)
    target = shift_month(month, 1) if scope == "from_next" else month
    first = date.fromisoformat(f"{target}-01")
    settings = _lock_then_check_month(db, first, _MONTH_ONLY)
    who = _person(payload, settings)
    worker, _rules = branch_worker(settings, who["worker_key"], month)
    before = ((branch_of_month(worker, target) or {}).get("monthly_fee") or {}).get("amount")
    done = {"scope": scope, "month": target, "worker": who["worker_name"], "amount": amount, "before": before,
            "entry": None, "voided": None}
    if scope == "this":
        done["entry"], done["voided"] = _replace(
            db, {"kind": KIND_MONTHLY, "work_date": first, "order_id": None, **who, "amount": amount, "snapshot": None,
                 "reason": reason}, payload.get("replaces"), actor_user_id)
        return done
    _save_fee(db, who["worker_key"], target, amount, reason, actor_user_id)
    E = InstallerPayEntry   # '이 달만' 고친 것이 남아 있으면 새 금액을 가리므로 끈다
    old = (db.query(E).filter(E.kind == KIND_MONTHLY, E.voided_at.is_(None), E.work_date == first,
                              E.worker_key == who["worker_key"]).with_for_update().first())
    if old is not None:
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now_utc_naive()
        done["voided"] = old
    db.flush()
    return done


def _save_fee(db: Any, worker_key: str, month: str, amount: int, reason: str, actor_user_id: int) -> None:
    """설정의 월 운영비용에 '``month`` 부터' 줄을 넣는다(설정 저장과 같은 길 — 검사 · version + 1)."""
    version, settings = load_settings(db)
    settings = copy.deepcopy(settings)
    worker = next(w for w in settings["workers"] if norm_name(w.get("name")) == worker_key)
    try:
        worker["branch"]["monthly_fee"] = with_monthly_fee(worker["branch"].get("monthly_fee"), month, amount, reason)
        save_settings(db, settings, base_version=version, actor_user_id=actor_user_id)
    except ValueError as exc:
        words = words_for_screen(exc, "저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", "branch-fee")
        raise EntryError(words, getattr(exc, "status", 400)) from None


def void_branch_entry(db: Any, entry_id: int, *, actor_user_id: int) -> InstallerPayEntry:
    """고친 기록을 끄고 자동 값으로 되돌린다(더한 집이면 그 줄이 없어진다)."""
    load_settings_locked(db)
    row = db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(entry_id)).with_for_update().first()
    if row is None or row.kind not in (KIND_MEASURE, KIND_MONTHLY):
        raise EntryError(_NOT_FOUND, 404)
    _refuse_closed(db, row.work_date, _MONTH_ONLY)
    if row.voided_at is not None:
        raise EntryError(_STALE, 409)
    row.voided_by_user_id, row.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return row


def branch_entry_dict(row: Optional[InstallerPayEntry]) -> Optional[dict[str, Any]]:
    """응답 꼴."""
    if row is None:
        return None
    snap = row.snapshot if isinstance(row.snapshot, dict) else {}
    return {"id": row.id, "kind": row.kind, "work_date": row.work_date.isoformat(), "worker_name": row.worker_name,
            "order_id": row.order_id, "mode": snap.get("mode"), "km": snap.get("km"), "added": bool(snap.get("added")),
            "amount": int(row.amount or 0), "reason": row.reason or "", "voided": row.voided_at is not None}
