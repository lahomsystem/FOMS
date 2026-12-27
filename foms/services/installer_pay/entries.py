"""설치 시공비 — 줄 입력 저장(설계서 §5.2.3 · §5.3.2): 추가 금액 · 직접 고침 · 시공비 없음 확정 · AS 방문 확정 ·
시공자 정하기 · 분류 정하기, 거리 직접 넣기.

행은 고쳐 쓰지 않는다. 바꾸려면 앞 행을 무효로 돌리고(``voided_at``) 새 행을 넣는다 — ``replaces=<id>`` 를 같이 받으면 둘을 한
트랜잭션에서 한다. 이 파일은 **커밋하지 않는다**(부르는 쪽이 커밋 · 실패하면 롤백). 넣기와 무효로 돌리기는 둘 다 설정 줄을
``FOR UPDATE`` 로 먼저 잡고(마감이 잡는 것과 같은 줄, 줄 순서) 그 안에서 그 달이 마감됐는지를 다시 본다.

모양 규칙(어기면 :class:`EntryError`, ``status`` 는 HTTP 코드):

- 금액은 0 이상의 정수 원만 받는다(빼는 금액은 없다).
- 직접 고침과 시공비 없음 확정은 까닭이 꼭 있어야 한다. 무효로 돌리기도 까닭이 꼭 있다(까닭은 감사 기록에 남는다).
- 운임 · 5자 채움 고침(``FREIGHT`` · ``FILL``)은 하루 값이라 주문 · 품목이 없고 금액(``AMOUNT``)만 받는다.
- 품목 고침(``ITEM``)과 시공비 없음 확정은 넣을 때의 품목 이름 · 자수(``snapshot``)가 꼭 있어야 한다.
- 시공자 정하기(``WORKER``)와 분류 정하기(``CATEGORY``)는 품목 하나에 걸리고 금액이 늘 0 이다(:mod:`item_picks`).
  시공자는 1~6명, 설정에 있는 기사님만(외주 · 협력사는 안 됨). 분류는 그날 단가표에 있는 것(또는 '시공비 아님')만.
  시공자 지우기(``cleared: true``)만 이름 없이 받는다 — 그 품목은 시공비에서 빠진다.
- 살아 있는 같은 자리 고침 · 확정이 이미 있으면 409(부분 유일 색인이 마지막으로 막는다). AS 확정은 같은 줄(날 · 주문 ·
  줄의 기사 칸)에 하나만, 추가 금액은 같은 사람이 10초 안에 똑같이 또 넣으면 409(:mod:`entry_guards`).
- 기사님 이름은 계산과 같은 규칙(설정의 옛 이름 → 지금 이름)으로 바꿔 저장한다.
- 마감된 달이면 409. 마감 표시는 ``installer_pay_statements.status`` 가 ``CLOSED``/``PAID`` 인 것(:func:`is_month_closed` 한 곳).
"""
from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError

from foms.services import datetime_kst
from foms.services.datetime_kst import now_utc_naive
from foms.services.installer_pay.advance_guards import advance_block
from foms.services.installer_pay.day_close_rows import MSG_DAY_CLOSED, is_day_closed
from foms.services.installer_pay.distance import origin_from_settings
from foms.services.installer_pay.entry_guards import (canon_values, check_as_slot, check_extra_double, check_pick,
                                                      check_zero_units_amount)
from foms.services.installer_pay.issues import reason_for_issue_kind
from foms.services.installer_pay.line_locks import locked_message
from foms.services.installer_pay.line_types import REASON_NO_WORKER, REASON_ZERO_UNITS
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.settings import MONEY_MAX, load_settings_locked
# 마감 표지는 한 곳(statements) — 이 모듈 이름으로도 다시 내보낸다(시험이 이 이름을 바꿔 끼운다).
from foms.services.installer_pay.statements import is_month_closed
from models import InstallerPayDistance, InstallerPayEntry, Order

__all__ = [
    "EntryError",
    "KINDS",
    "create_entry",
    "entry_dict",
    "is_month_closed",
    "set_manual_distance",
    "void_entry",
]

KINDS = ("EXTRA", "OVERRIDE", "DISMISS", "AS_VISIT", "WORKER", "CATEGORY", "ADVANCE")
WORKERS_MAX = 6
OVERRIDE_TARGETS = ("ITEM", "FILL", "FREIGHT")
OVERRIDE_MODES = ("AMOUNT", "RATE_UNITS")
DISMISS_REASONS = (REASON_NO_WORKER, REASON_ZERO_UNITS)
REASON_MAX = 500
NAME_MAX = 80
REF_MAX = 64
UNITS_MAX = Decimal("9999")
KM_MAX = Decimal("10000")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_CLOSED_MSG = "이미 마감한 달이라 바꿀 수 없습니다. 먼저 마감을 풀어 주세요."
_DUP_MSG = "같은 자리에 살아 있는 입력이 이미 있습니다. 화면을 새로 고친 뒤 다시 해 주세요."


class EntryError(ValueError):
    """화면에 그대로 보일 수 있는 거부 이유. ``status`` 는 HTTP 코드(409 = 겹침 · 마감 · 이미 무효)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# --------------------------------------------------------------------------
# 값 검사
# --------------------------------------------------------------------------
def _text(value: Any, label: str, *, max_len: int, required: bool = False) -> Optional[str]:
    text = str(value if value is not None else "").strip()
    if not text:
        if required:
            raise EntryError(f"{label}을 적어 주세요.")
        return None
    if len(text) > max_len:
        raise EntryError(f"{label}은 {max_len}자까지 적을 수 있습니다.")
    return text


def _money(value: Any, label: str) -> int:
    """0 이상의 정수(원). 글자 · 음수 · 소수 · 너무 큰 값은 거절한다."""
    if isinstance(value, bool) or value is None or value == "":
        raise EntryError(f"{label}을 숫자로 적어 주세요.")
    try:
        number = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        raise EntryError(f"{label}을 숫자로 적어 주세요.") from None
    if not number.is_finite() or number != number.to_integral_value():
        raise EntryError(f"{label}은 원 단위 정수로 적어 주세요.")
    if number < 0:
        raise EntryError(f"{label}은 0원 이상으로 적어 주세요.")
    if number > MONEY_MAX:
        raise EntryError(f"{label}이 너무 커요.")
    return int(number)


def _units(value: Any, label: str) -> Decimal:
    """0 이상 소수 둘째 자리까지의 수(자수 · 수량)."""
    if isinstance(value, bool) or value is None or value == "":
        raise EntryError(f"{label}을 숫자로 적어 주세요.")
    try:
        number = Decimal(str(value).strip().replace(",", ""))
    except InvalidOperation:
        raise EntryError(f"{label}을 숫자로 적어 주세요.") from None
    if not number.is_finite() or number < 0:
        raise EntryError(f"{label}은 0 이상으로 적어 주세요.")
    if number > UNITS_MAX:
        raise EntryError(f"{label}이 너무 커요.")
    return number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _work_date(value: Any) -> date:
    text = str(value or "").strip()
    try:
        if not _DATE_RE.match(text):
            raise ValueError(text)
        return date.fromisoformat(text)
    except ValueError:
        raise EntryError("날짜는 2026-12-05 처럼 연-월-일로 적어 주세요.") from None


def _order_id(value: Any, *, required: bool) -> Optional[int]:
    if value in (None, ""):
        if required:
            raise EntryError("주문을 골라 주세요.")
        return None
    if isinstance(value, bool) or not str(value).strip().isdigit():
        raise EntryError("주문 번호를 다시 확인해 주세요.")
    return int(str(value).strip())


# --------------------------------------------------------------------------
# 종류별 값 만들기 — 칸 이름 → 값 사전(행은 아직 만들지 않는다)
# --------------------------------------------------------------------------
def _person(payload: dict, *, required: bool = True) -> dict[str, Any]:
    name = _text(payload.get("worker_name"), "기사님 이름", max_len=NAME_MAX, required=required)
    return {"worker_name": name, "worker_key": norm_name(name) if name else None}


def _item_part(payload: dict, *, required_ref: bool) -> dict[str, Any]:
    ref = _text(payload.get("item_ref"), "품목", max_len=REF_MAX, required=required_ref)
    return {"order_id": _order_id(payload.get("order_id"), required=required_ref), "item_ref": ref}


def _auto_amount(payload: dict) -> Optional[int]:
    raw = payload.get("auto_amount")
    return None if raw in (None, "") else _money(raw, "자동 금액")


def _extra_values(payload: dict) -> dict[str, Any]:
    out = {**_person(payload), **_item_part(payload, required_ref=False)}
    if out["item_ref"] and out["order_id"] is None:
        raise EntryError("품목을 적으려면 주문도 골라 주세요.")
    qty = None if payload.get("qty") in (None, "") else _units(payload.get("qty"), "수량")
    price = None if payload.get("unit_price") in (None, "") else _money(payload.get("unit_price"), "단가")
    if payload.get("amount") not in (None, ""):
        amount = _money(payload.get("amount"), "금액")
    elif qty is not None and price is not None:
        amount = int((qty * price).to_integral_value(rounding=ROUND_HALF_UP))
    else:
        raise EntryError("금액을 적어 주세요.")
    out.update(extra_key=_text(payload.get("extra_key"), "추가 항목", max_len=REF_MAX), qty=qty, unit_price=price,
               amount=amount)
    return out


def _item_snapshot(payload: dict) -> dict[str, Any]:
    """넣을 때의 품목 이름 · 자수(둘 다 꼭). 뒤에 품목이 바뀌면 계산이 이것과 견주어 고침 · 확정을 풀어 확인 필요로
    올린다 — 빠지면 바뀐 것을 알아챌 수 없어 엉뚱한 품목에 덮일 수 있다."""
    snap = payload.get("snapshot") if isinstance(payload.get("snapshot"), dict) else {}
    name = _text(snap.get("item_name"), "품목 이름(snapshot.item_name)", max_len=NAME_MAX, required=True)
    if snap.get("item_units") in (None, ""):
        raise EntryError("품목 자수(snapshot.item_units)를 같이 보내 주세요.")
    return {"item_name": name, "item_units": str(_units(snap.get("item_units"), "품목 자수"))}


def _override_values(payload: dict, reason: Optional[str]) -> dict[str, Any]:
    if not reason:
        raise EntryError("직접 고친 까닭을 적어 주세요.")
    target = str(payload.get("override_target") or "").strip().upper()
    if target not in OVERRIDE_TARGETS:
        raise EntryError("고칠 것을 다시 골라 주세요.")
    mode = str(payload.get("override_mode") or "AMOUNT").strip().upper()
    if mode not in OVERRIDE_MODES:
        raise EntryError("고치는 방식을 다시 골라 주세요.")
    out: dict[str, Any] = {**_person(payload), "override_target": target, "override_mode": mode,
                           "auto_amount": _auto_amount(payload)}
    if target != "ITEM":
        if mode != "AMOUNT":
            raise EntryError("운임과 5자 채움은 금액으로만 고칠 수 있습니다.")
        out.update(order_id=None, item_ref=None, amount=_money(payload.get("amount"), "금액"))
        return out
    out.update(_item_part(payload, required_ref=True), snapshot=_item_snapshot(payload))
    if mode == "AMOUNT":
        out["amount"] = _money(payload.get("amount"), "금액")
        return out
    units, rate = _units(payload.get("override_units"), "자수"), _money(payload.get("override_rate"), "단가")
    out.update(override_units=units, override_rate=rate,
               amount=int((units * rate).to_integral_value(rounding=ROUND_HALF_UP)))
    return out


def _dismiss_values(payload: dict, reason: Optional[str]) -> dict[str, Any]:
    if not reason:
        raise EntryError("시공비 없음으로 확정하는 까닭을 적어 주세요.")
    # 영문 열쇠(NO_WORKER)로 와도 화면 글('시공자 없음') 하나로 저장한다 — 계산 · 유일 색인이 같은 값을 본다.
    issue = reason_for_issue_kind(payload.get("issue_kind"))
    if issue not in DISMISS_REASONS:
        raise EntryError("확정할 확인 필요 종류를 다시 골라 주세요.")
    out = {**_person(payload, required=False), **_item_part(payload, required_ref=True), "issue_kind": issue,
           "snapshot": _item_snapshot(payload), "amount": 0}
    return out


def _as_values(payload: dict) -> dict[str, Any]:
    out = {**_person(payload), **_item_part(payload, required_ref=False)}
    if out["order_id"] is None:
        raise EntryError("AS 주문을 골라 주세요.")
    out["item_ref"] = None
    # 줄의 기사 칸이 빈 AS 줄이면 빈 칸 그대로 둔다(기사님 이름으로 채우면 다른 줄이 돼 그 줄이 안 닫힌다).
    # 칸을 아예 안 보낸 옛 화면만 기사님 이름을 줄로 본다.
    if "slot_worker" in payload:
        slot = _text(payload.get("slot_worker"), "AS 줄의 기사님", max_len=NAME_MAX) or ""
    else:
        slot = out["worker_name"]
    out["snapshot"] = {"slot_worker": slot}
    item_key = _text(payload.get("as_item_key"), "AS 항목", max_len=REF_MAX)
    if payload.get("absent") is True:  # 줄에 적혔지만 실제로 안 간 기사님 — 0원으로 닫고 운임에도 안 넣는다
        out["snapshot"]["absent"] = True
        out.update(as_item_key=None, amount=0)
    elif item_key:  # 항목을 골랐으면 셈은 단가표의 AS 항목 금액을 쓴다 — 칸의 금액은 참고로 남기는 값
        blank = payload.get("amount") in (None, "")
        out.update(as_item_key=item_key, amount=0 if blank else _money(payload.get("amount"), "금액"))
    else:
        out.update(as_item_key=None, amount=_money(payload.get("amount"), "금액"))
    return out


def _worker_pick_values(payload: dict) -> dict[str, Any]:
    """시공자 정하기 — 이름 1~6명(겹친 이름은 하나로). 지금 이름으로 바꾸기 · 명단 확인은 잠금 안에서(:mod:`entry_guards`).
    ``cleared: true`` 면 시공자 지우기 — 이름 없이 받아 그 품목을 시공비에서 뺀다(이름을 같이 보내면 거절)."""
    cleared = payload.get("cleared") is True
    raw = payload.get("workers")
    names: list[str] = []
    for value in raw if isinstance(raw, list) else []:
        name = _text(value, "시공자 이름", max_len=NAME_MAX)
        if name and name not in names:
            names.append(name)
    if cleared and names:
        raise EntryError("시공자를 지울 때는 이름을 같이 보내지 않습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    if not names and not cleared:
        raise EntryError("시공자를 한 명 이상 골라 주세요.")
    if len(names) > WORKERS_MAX:
        raise EntryError(f"시공자는 {WORKERS_MAX}명까지 고를 수 있습니다.")
    snap = {"workers": names, **({"cleared": True} if cleared else {}), **_item_snapshot(payload)}
    return {**_item_part(payload, required_ref=True), "worker_name": None, "worker_key": None,
            "snapshot": snap, "amount": 0}


def _category_pick_values(payload: dict) -> dict[str, Any]:
    """분류 정하기 — 분류 이름 하나. 그날 단가표에 있는지는 잠금 안에서(:mod:`entry_guards`)."""
    category = _text(payload.get("category"), "분류", max_len=NAME_MAX, required=True)
    return {**_item_part(payload, required_ref=True), "worker_name": None, "worker_key": None,
            "snapshot": {"category": category, **_item_snapshot(payload)}, "amount": 0}


def _advance_values(payload: dict) -> dict[str, Any]:
    """가불(2026-12-19 §3.8) — 기사님 · 금액(0원보다 크게)만. 드린 날은 ``work_date``, 메모는 ``reason`` 칸에 담는다."""
    amount = _money(payload.get("amount"), "가불 금액")
    if amount <= 0:
        raise EntryError("가불 금액은 0원보다 크게 적어 주세요.")
    return {**_person(payload), "order_id": None, "item_ref": None, "amount": amount}


def parse_entry(payload: Any) -> dict[str, Any]:
    """화면에서 온 줄 입력 한 건을 검사해 칸 값 사전으로 만든다. 틀리면 :class:`EntryError`."""
    if not isinstance(payload, dict):
        raise EntryError("입력 모양이 맞지 않아요.")
    kind = str(payload.get("kind") or "").strip().upper()
    if kind not in KINDS:
        raise EntryError("입력 종류를 다시 골라 주세요.")
    reason = _text(payload.get("reason"), "까닭", max_len=REASON_MAX)
    if kind == "EXTRA":
        values = _extra_values(payload)
    elif kind == "OVERRIDE":
        values = _override_values(payload, reason)
    elif kind == "DISMISS":
        values = _dismiss_values(payload, reason)
    elif kind == "WORKER":
        values = _worker_pick_values(payload)
    elif kind == "CATEGORY":
        values = _category_pick_values(payload)
    elif kind == "ADVANCE":
        values = _advance_values(payload)
    else:
        values = _as_values(payload)
    values.update(kind=kind, work_date=_work_date(payload.get("work_date")), reason=reason)
    return values


# --------------------------------------------------------------------------
# 잠금 · 마감 확인
# --------------------------------------------------------------------------
def _refuse_closed(db, work_date: date, kind: str = "") -> None:
    """마감한 달이거나 일 마감한 날이면 409. 가불은 달 단위 돈이라 일 마감과 상관없이 넣는다."""
    if is_month_closed(db, work_date.strftime("%Y-%m")):
        raise EntryError(_CLOSED_MSG, 409)
    if kind != "ADVANCE" and is_day_closed(db, work_date):
        raise EntryError(MSG_DAY_CLOSED, 409)


def _lock_then_check_month(db, work_date: date, kind: str = "") -> dict[str, Any]:
    """설정 줄을 먼저 잠그고, 잠근 뒤에 그 달 · 그날이 마감됐는지 본다(마감과 같은 잠금 · 같은 차례) → 잠근 설정.

    설정 줄이 아직 없으면 잠글 것이 없다 — 그때는 단가표가 없어 마감도 할 수 없다.
    """
    _version, settings = load_settings_locked(db)
    _refuse_closed(db, work_date, kind)
    return settings


def _refuse_locked(db, change: Any, settings: Any) -> None:
    if message := locked_message(db, change, settings):
        raise EntryError(message, 409)


def _check_order_exists(db, order_id: Optional[int]) -> None:
    if order_id is not None and db.get(Order, order_id) is None:
        raise EntryError("그 주문을 찾을 수 없습니다.", 404)


# --------------------------------------------------------------------------
# 넣기 · 무효로 돌리기
# --------------------------------------------------------------------------
def _replaced_row(db, replaces: Any, values: dict[str, Any]) -> InstallerPayEntry:
    if isinstance(replaces, bool) or not str(replaces).strip().isdigit():
        raise EntryError("바꾸려는 앞 입력 번호를 다시 확인해 주세요.")
    entry_id = int(str(replaces).strip())
    old = db.query(InstallerPayEntry).filter(InstallerPayEntry.id == entry_id).with_for_update().first()
    if old is None:
        raise EntryError("바꾸려는 앞 입력을 찾을 수 없습니다.", 404)
    if old.voided_at is not None:
        raise EntryError("바꾸려는 앞 입력이 이미 무효입니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
    if old.kind != values["kind"]:
        raise EntryError("다른 종류의 입력으로는 바꿀 수 없습니다.")
    _refuse_closed(db, old.work_date, old.kind)
    if old.kind == "ADVANCE" and (block := advance_block(db, old.work_date)):
        raise EntryError(*block)
    return old


def create_entry(db, payload: Any, *, actor_user_id: int,
                 snapshot: Optional[dict[str, Any]] = None) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """줄 입력 한 건을 넣는다 → ``(새 행, 무효로 돌린 앞 행 또는 None)``. 커밋은 부르는 쪽.

    ``payload["replaces"]`` 가 있으면 그 행을 무효로 돌린 뒤 새 행을 넣는다. 둘은 같은 트랜잭션이라 새 행이 거절되면(겹침 ·
    마감 등) 부르는 쪽이 롤백해 앞 행이 그대로 산다. 잠금 · 마감 확인은 맨 앞에서 한다.
    """
    values = parse_entry(payload)
    if snapshot is not None:   # 서버가 붙이는 표시(추가 금액 나누기 묶음) — 화면이 보낸 값이 아니다
        values["snapshot"] = snapshot
    settings = _lock_then_check_month(db, values["work_date"], values["kind"])
    if values["kind"] == "ADVANCE" and (block := advance_block(db, values["work_date"], today=datetime_kst.get_today_kst())):
        raise EntryError(*block)
    _check_order_exists(db, values.get("order_id"))  # 없는 주문은 여기서 404 — 아래 IntegrityError 는 겹침뿐
    canon = canon_values(values, settings)
    zero = check_pick(values, settings, canon) or check_zero_units_amount(db, values)
    if zero:
        raise EntryError(zero)
    _refuse_locked(db, values, settings)
    now = now_utc_naive()
    old = None
    if payload.get("replaces") not in (None, ""):
        old = _replaced_row(db, payload.get("replaces"), values)
        _refuse_locked(db, old, settings)
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now
        db.flush()  # 앞 행이 먼저 비어야 같은 자리의 새 행이 유일 색인에 걸리지 않는다
    clash = check_as_slot(db, values, canon) or check_extra_double(db, values, actor_user_id=actor_user_id, now=now)
    if clash:
        raise EntryError(clash, 409)
    entry = InstallerPayEntry(created_by_user_id=int(actor_user_id), created_at=now, **values)
    db.add(entry)
    try:
        db.flush()
    except IntegrityError:
        raise EntryError(_DUP_MSG, 409) from None
    return entry, old


def void_entry(db, entry_id: int, *, reason: Any, actor_user_id: int) -> InstallerPayEntry:
    """줄 입력을 무효로 돌린다(까닭 필수). 이미 무효면 409, 마감된 달이면 409. 커밋은 부르는 쪽."""
    _text(reason, "무효로 돌리는 까닭", max_len=REASON_MAX, required=True)  # 까닭은 감사 기록(부르는 쪽)에 남는다
    _version, settings = load_settings_locked(db)
    entry = db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(entry_id)).with_for_update().first()
    if entry is None:
        raise EntryError("그 입력을 찾을 수 없습니다.", 404)
    _refuse_closed(db, entry.work_date, entry.kind)
    if entry.voided_at is not None:
        raise EntryError("이미 무효로 돌린 입력입니다.", 409)
    if entry.kind == "ADVANCE" and (block := advance_block(db, entry.work_date)):
        raise EntryError(*block)
    _refuse_locked(db, entry, settings)
    entry.voided_by_user_id, entry.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return entry


def entry_dict(entry: InstallerPayEntry) -> dict[str, Any]:
    """응답 꼴(금액은 정수, 날짜는 ISO 글)."""
    def _num(value):
        return None if value is None else str(value)

    return {
        "id": entry.id, "kind": entry.kind, "override_target": entry.override_target, "override_mode": entry.override_mode,
        "as_item_key": entry.as_item_key, "issue_kind": entry.issue_kind, "snapshot": entry.snapshot,
        "work_date": entry.work_date.isoformat(), "worker_key": entry.worker_key, "worker_name": entry.worker_name,
        "order_id": entry.order_id, "item_ref": entry.item_ref, "extra_key": entry.extra_key, "qty": _num(entry.qty),
        "unit_price": entry.unit_price, "override_rate": entry.override_rate, "override_units": _num(entry.override_units),
        "amount": int(entry.amount or 0), "auto_amount": entry.auto_amount, "reason": entry.reason,
        "created_by_user_id": entry.created_by_user_id, "voided_by_user_id": entry.voided_by_user_id,
        "voided": entry.voided_at is not None,
    }


# --------------------------------------------------------------------------
# 거리 직접 넣기
# --------------------------------------------------------------------------
def _previous_meters(row: InstallerPayDistance) -> Optional[int]:
    """바꾸기 전에 셈에 쓰이던 값(미터). 직접 넣은 값이었으면 그 값, 아니면 잰 값."""
    if row.status == "MANUAL" and row.manual_km is not None:
        return int((Decimal(str(row.manual_km)) * 1000).to_integral_value(rounding=ROUND_HALF_UP))
    return row.distance_m if row.distance_m is not None else row.prev_distance_m


def _parse_km(value: Any) -> Decimal:
    if isinstance(value, bool) or value in (None, ""):
        raise EntryError("거리(km)를 숫자로 넣어 주세요.")
    try:
        km = Decimal(str(value).strip())
    except InvalidOperation:
        raise EntryError("거리(km)를 숫자로 넣어 주세요.") from None
    if not km.is_finite() or not 0 <= km <= KM_MAX:
        raise EntryError(f"거리는 0 ~ {int(KM_MAX):,}km 사이로 넣어 주세요.")
    return km.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def set_manual_distance(db, payload: Any, *, actor_user_id: int) -> dict[str, Any]:
    """주문의 현장 주소 거리를 담당자가 직접 넣는다(까닭 필수 · 앞 값은 ``prev_distance_m`` 에 남김). 커밋은 부르는 쪽.

    열쇠는 (본사 좌표 지문, 주문의 주소 지문)이다 — 같은 주소의 다른 주문도 이 값을 같이 쓴다. 밤 재기는 ``MANUAL`` 줄을
    덮지 않는다.
    """
    if not isinstance(payload, dict):
        raise EntryError("입력 모양이 맞지 않아요.")
    reason = _text(payload.get("reason"), "직접 넣는 까닭", max_len=REASON_MAX, required=True)
    km = _parse_km(payload.get("km"))
    order = db.get(Order, _order_id(payload.get("order_id"), required=True))
    if order is None:
        raise EntryError("그 주문을 찾을 수 없습니다.", 404)
    if not getattr(order, "address_hash", None):
        raise EntryError("이 주문은 주소 지문이 없어 거리를 넣을 수 없습니다. 주소를 먼저 확인해 주세요.")
    _version, settings = load_settings_locked(db)
    origin = origin_from_settings(settings)
    if origin is None:
        raise EntryError("본사 주소의 좌표를 설정에 먼저 넣어 주세요.")
    row = (db.query(InstallerPayDistance)
           .filter(InstallerPayDistance.origin_key == origin[0], InstallerPayDistance.address_hash == order.address_hash)
           .with_for_update().first())
    previous = None
    if row is None:
        row = InstallerPayDistance(origin_key=origin[0], address_hash=order.address_hash)
        db.add(row)
    else:
        previous = _previous_meters(row)
    row.status, row.manual_km, row.manual_reason = "MANUAL", km, reason
    row.manual_by_user_id = int(actor_user_id)
    if previous is not None:
        row.prev_distance_m = previous
    row.last_error = None
    try:
        db.flush()
    except IntegrityError:  # 같은 주소를 동시에 처음 넣은 두 사람 — 나중 것은 낡은 화면이다
        raise EntryError(_DUP_MSG, 409) from None
    return {"order_id": int(order.id), "km": str(km), "previous_km": None if previous is None else str(
        (Decimal(previous) / 1000).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))}
