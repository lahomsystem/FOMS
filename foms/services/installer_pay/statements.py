"""설치 시공비 — 사람별 달 명세: 마감 표지 · 확인 끝 지문 · 마감 사본 읽기(설계서 §5.2.4).

- :func:`is_month_closed` — 그 달이 마감됐는가의 **한 곳**. 마감은 달 단위로 모든 기사님 행을 한꺼번에 ``CLOSED`` 로
  바꾸고, 마감 풀기도 한꺼번에 ``OPEN`` 으로 돌린다(돈 드림은 ``CLOSED`` ↔ ``PAID`` 만 오간다). 그래서 행 하나라도
  ``CLOSED``/``PAID`` 면 그 달 전체가 닫힌 것이다. 줄 입력(:mod:`entries`) · 확인 끝 · 마감이 모두 이 함수를 본다.
- :func:`person_fingerprint` — 확인 끝 지문. 사람의 줄(날 · 주문 · 품목 · 자수 · 단가 · 금액) · 하루 값(채움 · 운임 ·
  km) · 추가 금액 · AS 줄 · 지난달 조정 · 지급 방식을 차례대로 늘어놓은 해시. 합계가 같아도 한 줄만 바뀌면 달라진다.
- :func:`apply_state` · :func:`closing_block` — 달 화면 사전에 명세 상태(확인 끝 · 돈 드림)와 마감 가능 여부를 붙인다.
- :func:`snapshot_payload` — 마감된 달은 사본만 읽는다. 마감 때 굳힌 사람 사전을 열린 달과 **같은 모양**으로 돌려준다
  (달 화면 · 엑셀이 같은 입구 :func:`~foms.services.installer_pay.month_view.month_view` 로 받는다).
- :func:`add_filled_units` — 화면의 '자수(최소 자수 포함)' 칸. 하루 · 사람마다 ``units_filled`` 를 붙인다. 지문에는 넣지 않으므로
  열린 달 · 마감 사본 모두 돌려줄 때 이 함수로 다시 채운다(옛 사본에 칸이 없어도 같은 값).

DB 를 읽는 것은 :func:`is_month_closed` 하나뿐이고 나머지는 사전만 다룬다. 쓰기는 :mod:`closing` 이 한다.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.installer_pay.branch_pay import branch_counts
from foms.services.installer_pay.days import DEFAULT_MIN_DAY_UNITS
from foms.services.installer_pay.manual_lines import day_manuals, manual_units
from foms.services.installer_pay.names import norm_name
from models import InstallerPayStatement

__all__ = [
    "CLOSED_STATUSES",
    "STATUS_CLOSED",
    "STATUS_OPEN",
    "STATUS_PAID",
    "add_filled_units",
    "apply_state",
    "closing_block",
    "is_month_closed",
    "month_is_over",
    "person_fingerprint",
    "snapshot_payload",
    "summary_of",
]

STATUS_OPEN, STATUS_CLOSED, STATUS_PAID = "OPEN", "CLOSED", "PAID"
#: 그 달이 닫혔다는 명세 상태.
CLOSED_STATUSES = (STATUS_CLOSED, STATUS_PAID)
_GROUP_UNSET = "UNSET"
_TAX_TYPES = ("WITHHOLD_3_3", "VAT_10", "NONE")

# 마감을 막는 까닭(화면이 ``code`` 로 가르고 ``message`` 를 그대로 보인다).
BLOCK_CLOSED = "CLOSED"
BLOCK_NOT_OVER = "NOT_OVER"
BLOCK_NO_SETTINGS = "NO_SETTINGS"
BLOCK_NO_PEOPLE = "NO_PEOPLE"
BLOCK_CHECKS = "CHECKS_LEFT"
BLOCK_UNCHECKED = "NOT_CHECKED"


# --------------------------------------------------------------------------- #
# 마감 표지
# --------------------------------------------------------------------------- #
def is_month_closed(db, month: str) -> bool:
    """그 달(``YYYY-MM``)에 ``CLOSED``/``PAID`` 명세가 하나라도 있으면 True(마감 · 마감 풀기는 달 단위로 한꺼번에)."""
    row = (db.query(InstallerPayStatement.id)
           .filter(InstallerPayStatement.month == month, InstallerPayStatement.status.in_(CLOSED_STATUSES))
           .first())
    return row is not None


def month_is_over(month: str, today: date) -> bool:
    """그 달이 다 지났는가(마감은 그 달이 다 지난 뒤에만, 설계서 §5.8)."""
    return month < today.strftime("%Y-%m")


# --------------------------------------------------------------------------- #
# 확인 끝 지문
# --------------------------------------------------------------------------- #
def _sorted(rows: Iterable[list]) -> list:
    return sorted(rows, key=lambda r: json.dumps(r, ensure_ascii=False, default=str))


def _day_part(d: Mapping[str, Any]) -> list:
    lines = _sorted([ln.get("order_id"), ln.get("item_ref"), ln.get("item_name"), ln.get("units"),
                     ln.get("unit_price"), ln.get("amount"), list(ln.get("checks") or [])]
                    for ln in d.get("lines") or [])
    as_lines = _sorted([a.get("order_id"), a.get("slot_worker"), a.get("amount"), bool(a.get("absent")),
                        list(a.get("checks") or [])] for a in d.get("as_lines") or [])
    extras = _sorted([x.get("order_id"), x.get("item_ref"), x.get("amount")] for x in d.get("extras") or [])
    part = [d.get("day"), d.get("fill"), d.get("freight"), d.get("far_km"), d.get("extras_total"),
            lines, as_lines, extras]
    remake = _sorted([r.get("order_id"), r.get("cycle_id"), r.get("amount"), bool(r.get("decided"))]
                     for r in d.get("remake_lines") or [])
    if remake:   # 재시공 줄이 있는 날만 — 없는 날 지문은 예전 그대로(이미 확인 끝낸 명세가 흔들리지 않게)
        part.append(remake)
    manuals = _sorted([m.get("order_id"), m.get("item_name"), m.get("units"), m.get("work"), m.get("freight")]
                      for m in day_manuals(d))
    if manuals:   # 직접 넣은 줄도 있는 날만(재시공 묶음과 헷갈리지 않게 이름을 앞에 둔다)
        part.append(["manual", manuals])
    return part


def person_fingerprint(person: Mapping[str, Any]) -> str:
    """사람 사전 → 64자 지문(sha256). 같은 내용이면 늘 같은 값."""
    payload = [
        person.get("worker_key"), person.get("tax_type"),
        sorted((_day_part(d) for d in person.get("days") or []), key=lambda r: str(r[0])),
        _sorted([a.get("source_month"), a.get("day"), a.get("kind"), a.get("order_id"), a.get("item_ref"),
                 a.get("amount")] for a in person.get("adjustments") or []),
    ]
    if person.get("advances") or person.get("advance_carry_in"):   # 가불이 있을 때만 — 옛 지문이 흔들리지 않게
        payload.append([_sorted([a.get("id"), a.get("date"), a.get("amount")] for a in person.get("advances") or []),
                        person.get("advance_carry_in") or 0])
    if isinstance(person.get("branch"), Mapping):   # 지사만 — 다른 분의 지문은 예전 그대로
        cell = person["branch"]
        payload.append(["branch", _sorted([m.get("day"), m.get("order_id"), m.get("amount"), m.get("status")]
                                          for m in cell.get("measures") or [] if m.get("status") != "before"),
                        (cell.get("monthly") or {}).get("amount")])
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# 달 화면에 명세 상태 붙이기
# --------------------------------------------------------------------------- #
def _iso(value: Any) -> Optional[str]:
    return value.isoformat() if value is not None else None


def _statement_fields(st: Optional[InstallerPayStatement]) -> dict[str, Any]:
    return {
        "statement_id": st.id if st is not None else None,
        "status": st.status if st is not None else STATUS_OPEN,
        "checked_at": _iso(st.checked_at) if st is not None else None,
        "checked_by_user_id": st.checked_by_user_id if st is not None else None,
        "closed_at": _iso(st.closed_at) if st is not None else None,
        "paid": bool(st is not None and st.status == STATUS_PAID),
        "paid_at": _iso(st.paid_at) if st is not None else None,
        "paid_by_user_id": st.paid_by_user_id if st is not None else None,
    }


def apply_state(people: list[dict[str, Any]], statements: Iterable[InstallerPayStatement],
                month_checks: Iterable[Mapping[str, Any]], canon: Any = None) -> None:
    """열린 달의 사람 사전마다 지문 · 확인 끝 · 명세 칸을 붙인다(제자리 고침).

    ``checked`` 는 확인 끝을 눌렀고 **지금 지문이 그때 지문과 같을 때만** True. 누른 뒤 내용이 바뀌었으면
    ``check_stale`` 이 True(화면의 '확인한 뒤 내용이 바뀜' 표). ``can_check`` 는 그 사람에게 확인 필요가 없을 때만 True.
    """
    by_key = {s.worker_key: s for s in statements}
    canon = canon or (lambda name: name)
    pending: dict[str, int] = {}
    for c in month_checks:
        key = norm_name(canon(c.get("worker") or ""))
        if key:
            pending[key] = pending.get(key, 0) + 1
    for p in people:
        st = by_key.get(p["worker_key"])
        fp = person_fingerprint(p)
        pressed = bool(st is not None and st.checked_at is not None)
        same = pressed and st.checked_fingerprint == fp
        p.update(_statement_fields(st))
        p.update(fingerprint=fp, checked=same, check_stale=pressed and not same,
                 can_check=not p.get("checks") and not pending.get(p["worker_key"]))


def closing_block(*, month: str, closed: bool, people: list[Mapping[str, Any]], checks_count: int,
                  settings_version: int, today: date, notices: Optional[list] = None) -> dict[str, Any]:
    """마감 칸 — '20명 중 n명 확인 끝' · 마감 가능 여부 · 막힌 까닭 · 돈 드림 수 · 알림."""
    checked = sum(1 for p in people if p.get("checked"))
    paid = sum(1 for p in people if p.get("status") == STATUS_PAID)
    blocked: list[dict[str, str]] = []
    if closed:
        blocked.append({"code": BLOCK_CLOSED, "message": "이미 마감한 달입니다."})
    else:
        if not month_is_over(month, today):
            blocked.append({"code": BLOCK_NOT_OVER, "message": "이 달이 다 지나야 마감할 수 있습니다."})
        if settings_version <= 0:
            blocked.append({"code": BLOCK_NO_SETTINGS, "message": "시공비 설정을 먼저 저장해 주세요."})
        if not people:
            blocked.append({"code": BLOCK_NO_PEOPLE, "message": "이 달에는 드릴 시공비가 없습니다."})
        if checks_count:
            blocked.append({"code": BLOCK_CHECKS, "message": f"확인 필요가 {checks_count}건 남아 있습니다."})
        if people and checked < len(people):
            blocked.append({"code": BLOCK_UNCHECKED,
                            "message": f"확인 끝이 안 된 기사님이 {len(people) - checked}명 있습니다."})
    return {"people": len(people), "checked": checked, "paid": paid, "can_close": not blocked,
            "can_reopen": closed and paid == 0, "blocked": blocked, "notices": list(notices or [])}


def _units(value: Any) -> Decimal:
    return Decimal(str(value)) if value not in (None, "") else Decimal(0)


def _one_decimal(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def add_filled_units(person: dict[str, Any], min_units: Any = DEFAULT_MIN_DAY_UNITS) -> None:
    """'자수(최소 자수 포함)' — 하루마다 ``units_filled`` · 사람에 그 합 ``units_filled`` 를 붙인다(2026-12-09 사장님).

    채움 금액이 실제로 붙은 날(``fill`` > 0)만 그날 자수를 채운 뒤 자수(``units_floor`` — 고객 한 집마다 최소 자수로 올린 합,
    없으면 옛 사본이라 그날 최소 자수)로 세고, 채움이 보류됐거나(``None``) 0원으로 고친
    날은 원래 자수 그대로 센다. 그날 최소 자수는 하루 사전의 ``min_units``(그날 단가표 판 값)이고, 그 칸이 없는 옛 사본은
    ``min_units`` 인자(처음 값 5)를 쓴다. 줄 · 하루의 ``units`` 는 바꾸지 않는다(지문에 들어간다). 하루 사전은 새로 만들어
    바꿔 끼운다 — 마감 사본(명세 행의 JSON)을 제자리에서 고치지 않으려고.
    """
    total = Decimal(0)
    days = []
    for d in person.get("days") or []:
        units = _units(d.get("units"))
        if d.get("units_floor") not in (None, ""):   # 고객 한 집 단위로 채운 뒤 자수(2026-12-14~)
            floor = _units(d.get("units_floor"))
        else:   # 옛 사본 — 기사님 하루 단위 최소 자수
            floor = _units(d.get("min_units")) if d.get("min_units") not in (None, "") else _units(min_units)
        filled = max(units, floor) if int(d.get("fill") or 0) > 0 else units
        filled += _units(manual_units(d))   # 직접 넣은 줄에 적어 둔 자수는 채움과 상관없이 더한다
        total += filled
        days.append({**d, "units_filled": _one_decimal(filled)})
    person["days"] = days
    person["units_filled"] = _one_decimal(total)


def _tax_part(person: Mapping[str, Any], *keys: str) -> int:
    tax = person.get("tax") if isinstance(person.get("tax"), Mapping) else {}
    return sum(int(tax.get(k) or 0) for k in keys)


_SUM_KEYS = ("total", "pay", "construction", "freight", "extras", "adjustment", "advance_total", "pay_after_advance")


def summary_of(people: list[Mapping[str, Any]], checks_count: int) -> dict[str, Any]:
    """숫자 칸 — 합계 · 받을 돈 · 지급 방식 묶음(두 묶음 · 묶음 합계).

    묶음마다 시공비(``construction`` — 채움 · AS 포함) · 운임 · 추가 · 지난달 조정 · 채운 뒤 자수(``units_filled``) ·
    떼는 세금(``tax`` — 소득세 + 지방소득세) · 부가세(``vat``)도 더한다(표의 묶음 소계 · 전체 합계 줄).
    """
    groups = {key: {"people": 0, **{k: 0 for k in _SUM_KEYS}, "tax": 0, "vat": 0, "units_filled": Decimal(0)}
              for key in (*_TAX_TYPES, _GROUP_UNSET)}
    for p in people:
        g = groups[p.get("tax_type") if p.get("tax_type") in _TAX_TYPES else _GROUP_UNSET]
        g["people"] += 1
        for k in _SUM_KEYS:
            g[k] += int(p.get(k) or 0)
        g["tax"] += _tax_part(p, "tax_income", "tax_local")
        g["vat"] += _tax_part(p, "vat")
        g["units_filled"] += _units(p.get("units_filled"))
    out: dict[str, Any] = {k: sum(int(g[k]) for g in groups.values()) for k in _SUM_KEYS}
    out["units_filled"] = _one_decimal(sum((g["units_filled"] for g in groups.values()), Decimal(0)))
    for g in groups.values():
        g["units_filled"] = _one_decimal(g["units_filled"])
    out.update(groups=groups, people=len(people), checks=int(checks_count))
    if branch := branch_counts(people):   # 지사가 있는 달에만
        out["branch"] = branch
    return out


# --------------------------------------------------------------------------- #
# 마감 사본 읽기
# --------------------------------------------------------------------------- #
def _snapshot_person(st: InstallerPayStatement) -> dict[str, Any]:
    """명세 행 → 열린 달과 같은 모양의 사람 사전. 돈 칸은 행에 굳힌 값을 쓴다(사본과 행이 늘 같다)."""
    person = dict(st.lines) if isinstance(st.lines, dict) else {"days": list(st.lines or [])}
    person.pop("basis", None)   # 굳힌 셈 설정은 조정 셈에만 쓴다(화면 · 엑셀에는 내보내지 않는다)
    person.setdefault("days", [])
    person.setdefault("adjustments", [])
    tax = {"gross": int(st.gross or 0), "tax_income": int(st.tax_income or 0), "tax_local": int(st.tax_local or 0),
           "vat": int(st.vat or 0), "net": int(st.net or 0)}
    person.update(worker=st.worker_name, worker_key=st.worker_key, total=int(st.gross or 0), tax_type=st.tax_type,
                  tax=tax, pay=int(st.net or 0), checks=[], checked=True, check_stale=False, can_check=False,
                  fingerprint=st.checked_fingerprint, user_id=st.user_id, settings_version=st.settings_version)
    person.update(_statement_fields(st))
    for key, empty in (("advances", []), ("advance_carry_in", 0), ("advance_total", 0), ("advance_carry_out", 0),
                       ("pay_after_advance", person["pay"])):   # 가불 칸이 없는 옛 사본(2026-12-19 전)
        person.setdefault(key, empty)
    add_filled_units(person)   # 옛 사본에는 이 칸이 없다 — 열린 달과 같은 함수로 다시 채운다
    return person


def snapshot_payload(month: str, statements: Iterable[InstallerPayStatement], settings_version: int, *,
                     today: date, match: Optional[Callable[[Mapping[str, Any]], bool]] = None,
                     day: Optional[str] = None) -> dict[str, Any]:
    """마감된 달 — 사본(명세 행)만으로 열린 달과 같은 모양의 사전(``closed: true``). ``match`` 는 남길 사람 고르기."""
    rows = [s for s in statements if s.status in CLOSED_STATUSES]
    people = [_snapshot_person(s) for s in sorted(rows, key=lambda s: s.worker_name)]
    summary = summary_of(people, 0)
    closing = closing_block(month=month, closed=True, people=people, checks_count=0,
                            settings_version=settings_version, today=today)
    if match is not None:
        people = [p for p in people if match(p)]
    if day:
        for p in people:
            p["days"] = [d for d in p["days"] if d.get("day") == day]
    return {"month": month, "closed": True, "settings_version": settings_version, "summary": summary,
            "closing": closing, "people": people, "checks": [], "distances": {}}
