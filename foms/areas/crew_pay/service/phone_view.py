"""기사님 폰 화면에 보일 한 달을 만든다(본인 명세만 읽는다)."""

from __future__ import annotations

import calendar
import copy
from datetime import date
from typing import Any, Callable, Mapping, Optional

from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES, STATUS_PAID
from foms.areas.crew_pay.schemas.month_names import shift_month
from foms.areas.crew_pay.schemas.settings_key import SETTINGS_KEY
from foms.areas.crew_pay.service import live_cache
from foms.areas.crew_pay.service.classify import match_key
from foms.areas.crew_pay.service.days import DEFAULT_MIN_DAY_UNITS
from foms.areas.crew_pay.service.inquiries import OPEN, list_mine
from foms.areas.crew_pay.service.names import aliases_from_settings
from foms.areas.crew_pay.service.phone_branch import measure_rows
from foms.areas.crew_pay.service.phone_daily import MSG_NO_DAY, daily_cells, daily_person
from foms.areas.crew_pay.service.phone_edits import attach_edits
from foms.areas.crew_pay.service.phone_orders import attach_orders
from foms.areas.crew_pay.service.phone_view_lines import (
    build_days,
    digits,
    floor_text,
    hold_text,
    inquiry_cell,
    is_month_wide,
    minus_won,
    order_no,
    signed_won,
    to_int,
    units_text,
    won,
)
from foms.areas.crew_pay.service.settings import load_settings
from foms.areas.crew_pay.service.settings_phone import (
    MSG_PHONE_HIDDEN,
    PHONE_DAILY,
    clean_office_phone,
    clean_pay_day,
    clean_phone_level,
)
from foms.areas.crew_pay.service.statements import add_filled_units
from foms.core.settings import saved_setting
from foms.services.datetime_kst import format_datetime_kst
from models import InstallerPayStatement

RECENT_MONTHS = 6
INQUIRY_API = "/api/installer-pay/my/inquiries"
STATE_LIVE, STATE_CLOSED, STATE_EMPTY, STATE_UNLINKED = "live", "closed", "empty", "unlinked"
STATE_HIDDEN = "hidden"   # 설정에서 기사님 폰을 막아 둔 때
STATE_DAILY = "daily"   # 일 마감한 날만 보이는 때
TAX_WITHHOLD, TAX_VAT, TAX_NONE = "WITHHOLD_3_3", "VAT_10", "NONE"
_TAX_LABELS = {TAX_WITHHOLD: "3.3% 떼고 지급", TAX_VAT: "세금계산서", TAX_NONE: "세금 없음"}
_STEPS = (("셈하는 중", "매일 바뀜"), ("사무실 확인", "금액 맞춤"), ("마감", "숫자 굳음"))

#: 문의 사유 칩. 열쇠는 ``inquiries.REASONS`` 와 같다.
REASON_CHIPS = {"UNITS": "자수가 달라요", "MATE": "같이 간 사람이 달라요", "MISSING_DAY": "빠진 날이 있어요",
                "FREIGHT_EXTRA": "운임 · 추가", "OTHER": "기타"}
_KIND_CARRY = "carry"


# --------------------------------------------------------------------------
# 본인 판정 · 읽기(굳힌 user_id 로 가린다)
# --------------------------------------------------------------------------
def settings_value(db: Any) -> Any:
    """저장된 시공비 설정 값. 줄이 없으면 None 이다."""
    return saved_setting(db, SETTINGS_KEY, fresh=True).value


def linked_keys(db: Any, linked_name: Optional[str]) -> Optional[frozenset[str]]:
    """지금 이 계정이 붙은 기사님의 이름 · 옛 이름 맞춤 열쇠 묶음. 붙은 기사님이 없으면 None."""
    if linked_name is None:
        return None
    value = settings_value(db)
    keys = {match_key(linked_name)}
    keys.update(match_key(old) for old, now in aliases_from_settings(value).items() if match_key(now) == match_key(linked_name))
    return frozenset(keys)


def is_mine(worker_key: Any, worker_name: Any, keys: Optional[frozenset[str]]) -> bool:
    """사본이 지금 붙은 기사님 것인가. 설정에서 떼어진 계정(keys 없음)은 옛 명세서를 그대로 본다."""
    return keys is None or match_key(worker_key) in keys or match_key(worker_name) in keys


def my_months(db: Any, user_id: int, keys: Optional[frozenset[str]] = None) -> list[dict[str, Any]]:
    """내 마감 명세(최근 달 먼저, 6개) — 달 · 상태 · 받을 돈(가불 뺀 값) · 마감 · 돈 드린 때."""
    S = InstallerPayStatement
    rows = (db.query(S.id, S.month, S.status, S.net, S.worker_key, S.worker_name, S.closed_at, S.paid_at)
            .filter(S.user_id == user_id, S.status.in_(CLOSED_STATUSES))
            .order_by(S.month.desc()).all())
    picked = [r for r in rows if is_mine(r.worker_key, r.worker_name, keys)][:RECENT_MONTHS]
    after = {}
    if picked:
        for rid, lines in db.query(S.id, S.lines).filter(S.id.in_([r.id for r in picked])).all():
            if isinstance(lines, Mapping) and lines.get("pay_after_advance") is not None:
                after[rid] = to_int(lines.get("pay_after_advance"))
    return [{"month": r.month, "status": r.status, "net": after.get(r.id, to_int(r.net)),
             "closed_at": r.closed_at, "paid_at": r.paid_at} for r in picked]


def my_statement(db: Any, user_id: int, month: str, keys: Optional[frozenset[str]] = None) -> Any:
    """그 달 내 마감 명세 한 줄(없으면 None)."""
    S = InstallerPayStatement
    rows = (db.query(S).filter(S.month == month, S.user_id == user_id, S.status.in_(CLOSED_STATUSES))
            .order_by(S.id).all())
    return next((r for r in rows if is_mine(r.worker_key, r.worker_name, keys)), None)


def _closed_person(row: Any) -> dict[str, Any]:
    """마감 사본 행 → 열린 달과 같은 꼴의 사람 사전(깊은 사본 — 행의 JSON 을 고치지 않는다)."""
    person = copy.deepcopy(dict(row.lines)) if isinstance(row.lines, Mapping) else {}
    person.pop("basis", None)
    person["days"] = [d for d in person.get("days") or [] if isinstance(d, Mapping) and "day" in d]
    person.update(worker=row.worker_name, total=to_int(row.gross), tax_type=row.tax_type, pay=to_int(row.net),
                  tax={"gross": to_int(row.gross), "tax_income": to_int(row.tax_income),
                       "tax_local": to_int(row.tax_local), "vat": to_int(row.vat), "net": to_int(row.net)},
                  status=row.status, closed_at=row.closed_at, paid_at=row.paid_at)
    person.setdefault("pay_after_advance", person["pay"])
    add_filled_units(person)
    return person


def _live_person(db: Any, month: str, keys: Optional[frozenset[str]]) -> Optional[dict[str, Any]]:
    """마감 전 달 전체 셈에서 나 한 사람. 계정이 붙은 기사님이 없으면 None."""
    if not keys:
        return None
    people = live_cache.month(db, month).get("people") or []
    return next((p for p in people if match_key(p.get("worker_key")) in keys or match_key(p.get("worker")) in keys), None)


# --------------------------------------------------------------------------
# 글 도우미
# --------------------------------------------------------------------------
def month_label(month: str) -> str:
    return f"{month[:4]}년 {int(month[5:7])}월"


def _month_end(month: str) -> str:
    """그 달 말일 ``M/D`` ('12/31 마감' 의 날짜)."""
    year, mon = int(month[:4]), int(month[5:7])
    return f"{mon}/{calendar.monthrange(year, mon)[1]}"


def _kst_md(value: Any) -> str:
    text = format_datetime_kst(value, "%m/%d") if value else ""
    return f"{int(text[:2])}/{int(text[3:5])}" if len(text) == 5 else ""


def badge(kind: str, month: str, paid_at: Any) -> dict[str, str]:
    """홈 칸 · 폰 화면 머리 배지 ``{kind, text}``."""
    if kind == "paid":
        md = _kst_md(paid_at)
        return {"kind": kind, "text": f"돈 드림 · {md}" if md else "돈 드림"}
    if kind == "closed":
        return {"kind": kind, "text": f"{_month_end(month)} 마감"}
    return {"kind": kind, "text": "사무실 확인 끝" if kind == "check" else "셈하는 중"}


def _steps(now: int, pay_day: Optional[int], paid_md: str = "") -> list[dict[str, str]]:
    """네 단계. 돈을 드린 달이면 마지막 칸 작은 글은 드린 날(배지와 같은 ``M/D``), 아니면 매달 지급일."""
    names = list(_STEPS) + [("돈 드림", paid_md or (f"매달 {pay_day}일" if pay_day else ""))]
    return [{"name": name, "small": small, "state": "done" if i < now else ("now" if i == now else "")}
            for i, (name, small) in enumerate(names)]


# --------------------------------------------------------------------------
# 칸 만들기
# --------------------------------------------------------------------------
def _summary(person: Mapping[str, Any], tally: Mapping[str, Any], *, show_all: bool) -> dict[str, Any]:
    tax_type = person.get("tax_type") if person.get("tax_type") in _TAX_LABELS else TAX_NONE
    tax = person.get("tax") if isinstance(person.get("tax"), Mapping) else None
    gross = to_int(person.get("total"))
    net = to_int(person.get("pay")) if person.get("pay") is not None else gross
    days = person.get("days") or []
    floors = {floor_text(d.get("min_units") or DEFAULT_MIN_DAY_UNITS) for d in days if to_int(d.get("fill"))}
    floor = floors.pop() if len(floors) == 1 else ""
    fill_name = f"{floor}까지 채움" if floor else "최소 자수까지 채움"
    construction = to_int(person.get("construction")) - tally["fill"] - tally["as"] - tally["remake"]
    branch = person.get("branch") if isinstance(person.get("branch"), Mapping) else {}
    measure, monthly = to_int(branch.get("measure_total")), to_int(branch.get("monthly_total"))
    parts = [("시공비", construction - measure - monthly, False), ("실측비", measure, False), ("운영비용", monthly, False), (fill_name, tally["fill"], False), ("AS 방문", tally["as"], False),
             ("재시공", tally["remake"], False), ("운임", to_int(person.get("freight")), False),
             ("추가", to_int(person.get("extras")), False), ("지난달 조정", to_int(person.get("adjustment")), True)]
    label = "세금계산서 금액" if tax_type == TAX_VAT else "받으실 돈"
    out: dict[str, Any] = {
        "tax_label": _TAX_LABELS[tax_type],
        "rows": [{"name": n, "won": signed_won(v) if signed else won(v)} for n, v, signed in parts if v],
        "gross": won(gross), "net_label": label, "net": won(net), "floor": floor,
        "advances": [], "left_label": "", "left": "",
        "carry_out": to_int(person.get("advance_carry_out")),   # 다음 달로 넘기는 가불
    }
    if show_all:
        taxes: list[dict[str, str]] = []
        if tax is not None and gross > 0 and tax_type == TAX_WITHHOLD:
            taxes = [{"name": "소득세 3%", "won": minus_won(tax.get("tax_income"))},
                     {"name": "지방소득세 0.3%", "won": minus_won(tax.get("tax_local"))}]
        elif tax is not None and gross > 0 and tax_type == TAX_VAT:
            taxes = [{"name": "부가세 10%", "won": f"+ {to_int(tax.get('vat')):,}원"}]
        out["taxes"] = taxes
    advances = [{"name": f"가불 · {_md(a.get('date'), pad_day=True)}", "won": minus_won(a.get("amount"))}
                for a in person.get("advances") or [] if isinstance(a, Mapping) and to_int(a.get("amount"))]
    if to_int(person.get("advance_carry_in")):
        advances.insert(0, {"name": "지난달 남은 가불", "won": minus_won(person.get("advance_carry_in"))})
    if advances:   # 가불 메모는 공개 수준과 상관없이 넣지 않는다 — 날짜 · 금액만
        out.update(advances=advances, left_label=f"남은 {label}",
                   left=won(person.get("pay_after_advance") if person.get("pay_after_advance") is not None else net))
    return out


def _md(day: Any, pad_day: bool = False) -> str:
    """'M/D' — 가불 줄은 날을 두 자리로 적는다('12/08')."""
    text = str(day or "")
    if not (len(text) >= 10 and text[5:7].isdigit()):
        return text
    return f"{int(text[5:7])}/{text[8:10] if pad_day else int(text[8:10])}"


def _adjustments(person: Mapping[str, Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for adj in person.get("adjustments") or []:
        if not isinstance(adj, Mapping) or not to_int(adj.get("amount")):
            continue
        src = str(adj.get("source_month") or "")
        source = f"{int(src[5:7])}월" if len(src) == 7 and src[5:7].isdigit() else ""
        if adj.get("kind") == _KIND_CARRY:
            out.append({"name": "지난달 남은 금액", "meta": f"{source}에 모자랐던 돈" if source else "",
                        "won": signed_won(adj.get("amount"))})
            continue
        name = " · ".join(p for p in (f"{source} 조정" if source else "지난달 조정", order_no(adj.get("order_id"))) if p)
        meta = (f"전에 {won(adj.get('before'))} → 지금 {won(adj.get('after'))}"
                if adj.get("before") is not None and adj.get("after") is not None else "")
        out.append({"name": name, "meta": meta, "won": signed_won(adj.get("amount"))})
    return out


def _past(months: list[Mapping[str, Any]], month: str, link: Callable[[str], str]) -> list[dict[str, Any]]:
    return [{"label": f"{int(m['month'][5:7])}월",
             "badge": badge("paid" if m["status"] == STATUS_PAID else "closed", m["month"], m.get("paid_at")),
             "net": won(m["net"]), "url": link(m["month"]), "active": m["month"] == month} for m in months]


def _hero(person: Mapping[str, Any], state: str, kind: str, month: str, summary: Mapping[str, Any],
          show_all: bool, past: bool = False) -> dict[str, Any]:
    """맨 위 큰 숫자 칸. ``past`` = 마감 전인데 이미 지난 달 — '지금까지'가 아니라 그 달 받으실 돈이고, 더해질 날이 없다."""
    mon = int(month[5:7])
    after = person.get("pay_after_advance")
    big = after if after is not None else (person.get("pay") if person.get("pay") is not None else person.get("total"))
    if state == STATE_LIVE and not past:
        label = "지금까지 받으실 돈"
    else:
        label = f"{mon}월 받으신 돈" if kind == "paid" else f"{mon}월 받으실 돈"
    advance = sum(to_int(a.get("amount")) for a in person.get("advances") or [] if isinstance(a, Mapping))
    advance += to_int(person.get("advance_carry_in"))
    sub = [f"합계 {summary['gross']}"]
    # 지급 방식 한 줄은 두 공개 수준 모두 보인다. 세금 줄만 '전부'에서.
    if summary.get("taxes") or (not show_all and summary["tax_label"] != _TAX_LABELS[TAX_NONE]):
        sub.append(summary["tax_label"])
    if advance and after is not None:   # 큰 숫자가 가불을 뺀 값일 때만 "뺌" 을 붙인다(큰 숫자와 안내가 늘 맞게)
        sub.append(f"가불 {won(advance)} 뺌")
    if state != STATE_LIVE:
        sub.append(f"{_month_end(month)} 마감")
    warn = ""
    if state == STATE_LIVE:
        warn = ("아직 마감 전이라 숫자가 바뀔 수 있습니다." if past else
                f"{_month_end(month)} 마감 전이라 숫자가 바뀔 수 있습니다. 시공이 끝나면 다음 날 더해집니다.")
    return {"label": label, "badge": badge(kind, month, person.get("paid_at")), "net": digits(big),
            "sub": " · ".join(sub), "warn": warn}


def _phone_settings(db: Any) -> tuple[str, str, Optional[int]]:
    _version, value = load_settings(db)
    try:
        phone = clean_office_phone(value.get("office_phone"))
    except ValueError:
        phone = ""
    return clean_phone_level(value.get("phone_level")), phone, clean_pay_day(value.get("pay_day"))


def hidden_view() -> dict[str, Any]:
    """설정에서 기사님 폰을 막아 둔 때의 화면 자료 — 금액 · 달 · 문의 없이 안내 글만."""
    return {"state": STATE_HIDDEN, "notice": MSG_PHONE_HIDDEN, "month": "", "inquiry_api": "", "focus_ask": None,
            "reasons": []}


def _blank_view(*, level: str, office_phone: str, month: str, this_month: str, months: list[Mapping[str, Any]],
                link: Callable[[str], str]) -> dict[str, Any]:
    """달 이동과 문의 단추만 있고 내역은 빈 화면 자료."""
    next_month = shift_month(month, 1)
    return {
        "state": STATE_UNLINKED, "level": level, "month": month, "month_label": month_label(month),
        "prev_url": link(shift_month(month, -1)), "next_url": link(next_month) if next_month <= this_month else "",
        "office_phone": office_phone, "inquiry_api": INQUIRY_API, "focus_ask": None, "month_asks": [], "month_waiting": False,
        "reasons": [{"code": c, "label": t} for c, t in REASON_CHIPS.items()],
        "hero": None, "steps": [], "stats": None, "hold": {"count": 0, "text": ""}, "summary": None, "days": [],
        "adjustments": [], "past": _past(months, month, link), "notice": "",
    }


def _month_person(db: Any, row: Any, month: str, keys: Optional[frozenset[str]],
                  month_closed: bool) -> tuple[Optional[dict[str, Any]], str]:
    """그 달 이 기사님의 자료와 화면 상태. 마감한 달은 굳힌 명세서에서, 아니면 지금 셈에서 읽는다."""
    if row is not None:
        return _closed_person(row), STATE_CLOSED
    person = None if month_closed else _live_person(db, month, keys)
    return person, STATE_EMPTY if person is None else STATE_LIVE


def _asked_focus(ask: Any, inquiries: list[Mapping[str, Any]]) -> Optional[dict[str, Any]]:
    """알림에서 누르고 들어온 문의와 그 문의가 가리키는 날. 내 문의가 아니면 None."""
    if not str(ask or "").isdigit():
        return None
    hit = next((q for q in inquiries if int(q["id"]) == int(ask)), None)
    return None if hit is None else {"id": hit["id"], "day": (hit.get("line_ref") or {}).get("day")}


def _progress(person: Mapping[str, Any], state: str) -> tuple[str, int]:
    """딱지 종류와 지금 몇 번째 단계인지."""
    if state == STATE_LIVE:
        return ("check", 1) if person.get("checked") and not person.get("check_stale") else ("wait", 0)
    return ("paid", 4) if person.get("status") == STATUS_PAID else ("closed", 2)


def build(db: Any, *, user_id: int, keys: Optional[frozenset[str]], month: str, this_month: str,
          months: list[Mapping[str, Any]], row: Any, month_closed: bool, ask: Any, today: date,
          link: Callable[[str], str], unlinked: bool = False) -> dict[str, Any]:
    """폰 화면 자료 한 벌. 칸 목록은 모듈 머리글에 있다."""
    level, office_phone, pay_day = _phone_settings(db)
    show_all, daily = level == "all", level == PHONE_DAILY
    view = _blank_view(level=level, office_phone=office_phone, month=month, this_month=this_month, months=months, link=link)
    if daily:
        view.update(past=[], notice=MSG_NO_DAY)
    if unlinked or (daily and not keys):
        view.update(prev_url="", next_url="")
        return view
    if daily:
        person, state = daily_person(db, month, keys), STATE_DAILY
    else:
        person, state = _month_person(db, row, month, keys, month_closed)
    inquiries = list_mine(db, user_id=user_id, month=month)
    # 달 전체 문의는 줄이 없으니 날짜 줄에 못 붙는다 — 내역이 없는 달이어도 달 화면 아래에 따로 보인다
    month_wide = [q for q in inquiries if is_month_wide(q.get("line_ref") or {})]
    focus = _asked_focus(ask, inquiries)
    view.update(state=state, focus_ask=focus, month_asks=[inquiry_cell(q, REASON_CHIPS, today) for q in month_wide],
                month_waiting=any(q.get("status") == OPEN for q in month_wide))
    if person is None:
        return view
    person = attach_edits(db, month, person, keys)
    days, tally = build_days(person, show_all=show_all, inquiries=inquiries, reasons=REASON_CHIPS, today=today,
                             focus_day=focus["day"] if focus else None)
    attach_orders(db, days, person.get("worker"))
    if daily:
        view.update(days=days, **daily_cells(month, days, tally))
        return view
    kind, now = _progress(person, state)
    summary = _summary(person, tally, show_all=show_all)
    past = state == STATE_LIVE and month < today.strftime("%Y-%m")   # 마감 전인데 달이 이미 지났다
    view.update(
        hero=_hero(person, state, kind, month, summary, show_all, past=past),
        steps=_steps(now, pay_day, _kst_md(person.get("paid_at")) if kind == "paid" else ""),
        stats={"days": len(days), "units": units_text(person.get("units_filled")) or "0.0자",
               "as_count": tally["as_count"]},
        hold={"count": len(tally["hold"]), "text": hold_text(tally["hold"])},
        summary=summary, days=days, adjustments=_adjustments(person), measures=measure_rows(person),
    )
    return view
