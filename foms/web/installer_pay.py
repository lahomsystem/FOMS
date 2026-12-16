"""기사님 폰 명세서(``/erp/my-installer-pay``) — 설계서 2026-12-09-installer-pay §5.3 · §5.6.4 ④ · 시안 ⑤.

서버가 다 그린다(스크립트 없음). 마감한 달의 사본(:class:`~models.InstallerPayStatement`)만 읽고, 화면에 보일 칸만
골라 글로 만든다 — 사본 사전을 템플릿에 통째로 넘기지 않는다(굳힌 셈 설정 ``basis`` · 계정 번호 · 지문 · 입력 번호가
새지 않게).

누가 보나(설계서 §5.3 472줄 · 724줄):
- 마감한 달은 사본에 굳힌 ``user_id`` 가 로그인한 계정과 같을 때만 그 사람 명세서가 보인다(§5.2.4 378줄 — 나중에
  설정의 계정을 바꿔도 지난달 명세서가 다른 사람에게 가지 않는다).
- 지금 시공비 설정 기사님 줄에 계정이 붙어 있지도 않고 굳힌 명세서도 없으면 "아직 계정이 기사님과 이어지지
  않았습니다" 만 보인다. 관리자 · 회계도 같다 — 남의 명세서를 대신 여는 길(``?worker=`` · ``?user_id=``)은 없다.
- 마감 전 달은 숫자 없이 "아직 마감 전입니다" 만 보인다.
- 협력사 계정은 403.

화면에 보이는 것: 달 · 지급 방식 · 합계(시공비 · AS · 하루 최소 자수 채움 · 운임 · 추가 · 지난달 조정) · 세금(3.3% 는 소득세 ·
지방소득세, 세금계산서는 부가세) · 받을 돈 · 돈 드림 여부와 날 · 날짜별 줄(주문 번호 · 제품 · 자수 × 1자 단가 · 금액).
보이지 않는 것: 손님 이름 · 주소 · 전화(사본에도 없고 주문도 읽지 않는다), 직접 고침 표시와 자동 값(시안 ⑤ 와 같다).

템플릿 전역 함수 ``is_linked_installer()`` 도 여기서 붙인다 — 모바일 서랍 "내 시공비" 링크를 시공비 설정에 계정이
붙은 사람에게만 보이게 한다. 요청 안에서는 flask ``g`` 에 한 번만 읽고, 서랍은 60초 표를 본다(아래).
"""
from __future__ import annotations

import re
import time
from datetime import date
from typing import Any, Iterable, Mapping, Optional

from flask import Blueprint, abort, g, render_template, request, url_for

from db import get_db
from foms.services import datetime_kst
from foms.services.datetime_kst import format_datetime_kst
from foms.services.installer_pay.classify import match_key
from foms.services.installer_pay.days import DEFAULT_MIN_DAY_UNITS
from foms.services.installer_pay.names import aliases_from_settings
from foms.services.installer_pay.settings import SETTINGS_KEY
from foms.services.installer_pay.statements import CLOSED_STATUSES, STATUS_PAID, add_filled_units, is_month_closed
from foms.web.auth import login_required
from models import InstallerPayStatement, SystemSetting

installer_pay_web_bp = Blueprint("installer_pay_web", __name__, url_prefix="/erp")

RECENT_MONTHS = 6
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_G_LINKED_ATTR = "_installer_pay_linked_worker"
_WEEKDAYS = "월화수목금토일"

TAX_WITHHOLD, TAX_VAT, TAX_NONE = "WITHHOLD_3_3", "VAT_10", "NONE"
_TAX_LABELS = {TAX_WITHHOLD: "3.3% 지급", TAX_VAT: "세금계산서", TAX_NONE: "세금 없음"}   # 시안 ⑤ 머리 띠 글 그대로
_ADJ_WHAT = {"item": "시공", "as": "AS 방문", "day": "그날 최소 자수 채움 · 운임 · 추가"}
_KIND_CARRY = "carry"

NOTICE_UNLINKED = "이 아이디가 아직 기사님 명세서와 연결되지 않았습니다. 사무실에 말씀해 주세요."
NOTICE_OPEN = "아직 마감 전입니다"
NOTICE_OPEN_SUB = "사무실에서 이 달을 마감하면 여기에 명세서가 나옵니다."
NOTICE_EMPTY = "이 달에는 시공비 내역이 없습니다."


# --------------------------------------------------------------------------
# 본인 판정 · 템플릿 전역 함수
# --------------------------------------------------------------------------
def _settings_value(db) -> Any:
    return (db.query(SystemSetting.setting_value)
            .filter(SystemSetting.setting_key == SETTINGS_KEY).scalar())


def _linked_keys(db, user_id: int, linked_name: Optional[str]) -> Optional[frozenset[str]]:
    """지금 이 계정이 붙은 기사님의 이름 · 옛 이름 맞춤 열쇠 묶음. 붙은 기사님이 없으면 None."""
    if linked_name is None:
        return None
    value = _settings_value(db)
    keys = {match_key(linked_name)}
    keys.update(match_key(old) for old, now in aliases_from_settings(value).items() if match_key(now) == match_key(linked_name))
    return frozenset(keys)


def _is_mine(worker_key: Any, worker_name: Any, keys: Optional[frozenset[str]]) -> bool:
    """사본이 지금 붙은 기사님 것인가. 설정에서 떼어진 계정(keys 없음)은 옛 명세서를 그대로 본다(§5.2.4)."""
    return keys is None or match_key(worker_key) in keys or match_key(worker_name) in keys


def _linked_names(db) -> dict[int, str]:
    """지금 시공비 설정에서 계정이 붙은 기사님 — {계정 번호: 이름}. 설정 값 한 칸만 읽는다."""
    value = _settings_value(db)
    workers = value.get("workers") if isinstance(value, Mapping) else None
    names: dict[int, str] = {}
    for worker in workers if isinstance(workers, list) else []:
        if not isinstance(worker, Mapping) or worker.get("user_id") in (None, ""):
            continue
        name = str(worker.get("name") or "").strip()
        try:
            user_id = int(worker.get("user_id"))
        except (TypeError, ValueError):
            continue
        if name:
            names.setdefault(user_id, name)
    return names


# 서랍 링크는 모든 화면 · 모든 사람에게 그려지므로 화면마다 설정을 읽으면 쿼리가 하나씩 는다(생산 · 시공 화면 쿼리 수
# 시험이 막는다). 그래서 서랍은 프로세스 안에 60초 담아 둔 표를 본다 — 사무실에서 계정을 붙이면 길어야 1분 뒤 보인다.
# 명세서 화면 자체는 이 표를 쓰지 않고 바로 읽는다. 시험은 DB 를 비울 때 ``reset_linked_cache_for_tests`` 로 같이 비운다.
_LINKED_CACHE_TTL_SEC = 60.0
_LINKED_CACHE: dict[str, Any] = {"ts": 0.0, "names": {}}


def reset_linked_cache_for_tests() -> None:
    _LINKED_CACHE.update(ts=0.0, names={})


def _cached_linked_names() -> dict[int, str]:
    now = time.monotonic()
    if _LINKED_CACHE["ts"] <= 0.0 or now - _LINKED_CACHE["ts"] > _LINKED_CACHE_TTL_SEC:
        _LINKED_CACHE.update(ts=now, names=_linked_names(get_db()))
    return _LINKED_CACHE["names"]


def _current_linked_name(fresh: bool = False) -> Optional[str]:
    """로그인한 계정이 붙은 기사님 이름(요청당 한 번). ``fresh`` 면 설정을 바로 읽고, 아니면 60초 표를 본다.

    협력사 계정 · 비로그인은 읽지 않고 None.
    """
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        return None
    cached = getattr(g, _G_LINKED_ATTR, None)
    if cached is None:
        names = _linked_names(get_db()) if fresh else _cached_linked_names()
        cached = (names.get(int(user.id)),)
        setattr(g, _G_LINKED_ATTR, cached)
    return cached[0]


def is_linked_installer() -> bool:
    """지금 로그인한 계정이 시공비 설정 기사님 줄에 붙어 있는지(모바일 서랍 "내 시공비" 링크)."""
    return _current_linked_name() is not None


installer_pay_web_bp.add_app_template_global(is_linked_installer, "is_linked_installer")


# --------------------------------------------------------------------------
# 화면 글 도우미
# --------------------------------------------------------------------------
def _shift_month(month: str, delta: int) -> str:
    index = int(month[:4]) * 12 + int(month[5:7]) - 1 + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _won(value: Any) -> str:
    number = _int(value)
    return f"{'−' if number < 0 else ''}{abs(number):,}원"


def _signed_won(value: Any) -> str:
    number = _int(value)
    sign = "+" if number > 0 else ("−" if number < 0 else "")
    return f"{sign}{abs(number):,}원"


def _month_label(month: str) -> str:
    return f"{month[:4]}년 {int(month[5:7])}월"


def _month_word(month: Any) -> str:
    text = str(month or "")
    return f"{int(text[5:7])}월" if _MONTH_RE.match(text) else ""


def _day_label(day: Any) -> str:
    """``"2031-03-05"`` → ``"03/05(수)"`` (시안 ⑤ 날짜 꼴). 못 읽으면 글 그대로."""
    text = str(day or "")
    found = _DAY_RE.match(text)
    if not found:
        return text
    try:
        weekday = _WEEKDAYS[date(int(found.group(1)), int(found.group(2)), int(found.group(3))).weekday()]
    except ValueError:
        return text
    return f"{found.group(2)}/{found.group(3)}({weekday})"


def _units(value: Any) -> str:
    """자수 글 — ``2.5`` → ``"2.5자"``, ``3.0`` → ``"3자"``."""
    if value in (None, ""):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{text}자"


def _positive(value: Any) -> bool:
    try:
        return float(value or 0) > 0
    except (TypeError, ValueError):
        return False


def _order_no(order_id: Any) -> str:
    return f"주문 {order_id}" if order_id not in (None, "") else ""


def _kst_md(value: Any) -> str:
    """UTC 시각 → KST "03/05" (시안 ⑤ "12/01 마감함" 꼴). 없으면 빈 글."""
    text = format_datetime_kst(value, "%m-%d") if value else None
    if not text:
        return ""
    month, day = text.split("-")
    return f"{month}/{day}"


def _counted(line: Mapping[str, Any]) -> bool:
    """합계에 든 줄인가(확인 필요가 걸렸거나 금액이 없는 줄은 사본에 남아도 돈에 들지 않는다)."""
    return line.get("amount") is not None and not line.get("checks")


# --------------------------------------------------------------------------
# 사본 → 화면 칸(보일 칸만 골라 낸다)
# --------------------------------------------------------------------------
def _product_row(line: Mapping[str, Any]) -> dict[str, str]:
    units = _units(line.get("units"))
    parts = [p for p in (_order_no(line.get("order_id")), units) if p]
    edited = line.get("overridden") or line.get("units_overridden")
    if units and line.get("unit_price") is not None and not edited:
        parts[-1] = f"{units} × {_int(line.get('unit_price')):,}원"   # 시안 ⑤ "3자 × 단가" — 고친 줄은 금액만(시안 그대로)
    return {"name": str(line.get("item_name") or "시공"), "meta": " · ".join(parts), "won": _won(line.get("amount"))}


def _decided_remake(day: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [r for r in day.get("remake_lines") or [] if isinstance(r, Mapping) and r.get("decided") and _int(r.get("amount"))]


def _day_view(day: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    rows: list[dict[str, str]] = []
    total = 0
    for line in day.get("lines") or []:
        if isinstance(line, Mapping) and _counted(line):
            rows.append(_product_row(line))
            total += _int(line.get("amount"))
    for line in day.get("as_lines") or []:
        if isinstance(line, Mapping) and _counted(line) and not line.get("absent") and line.get("worker"):
            rows.append({"name": "AS 방문", "meta": _order_no(line.get("order_id")), "won": _won(line.get("amount"))})
            total += _int(line.get("amount"))
    for line in _decided_remake(day):   # 재시공 재방문 — 금액을 정한 줄만 돈에 든다
        names = ", ".join(str(i) for i in line.get("items") or [])
        rows.append({"name": "재시공", "meta": " · ".join(p for p in (_order_no(line.get("order_id")), names) if p),
                     "won": _won(line.get("amount"))})
        total += _int(line.get("amount"))
    jobs = len(rows)   # 시안 ⑤ 날짜 줄 "2건 · 12.6자" — 건수는 제품 · AS 방문 줄만(채움 · 운임 · 추가 금액 줄은 뺀다)
    if _int(day.get("fill")):
        floor = _units(day.get("min_units") or DEFAULT_MIN_DAY_UNITS)   # 그날 단가표 판의 최소 자수(옛 사본은 5자)
        rows.append({"name": f"{floor}까지 채움", "meta": f"{floor}에 모자란 만큼", "won": _won(day.get("fill"))})
        total += _int(day.get("fill"))
    if _int(day.get("freight")):
        km = day.get("far_km")
        rows.append({"name": "운임", "meta": f"가장 먼 곳 {km}km" if km else "", "won": _won(day.get("freight"))})
        total += _int(day.get("freight"))
    for extra in day.get("extras") or []:
        if isinstance(extra, Mapping) and _int(extra.get("amount")):
            rows.append({"name": "추가", "meta": _order_no(extra.get("order_id")), "won": _won(extra.get("amount"))})
            total += _int(extra.get("amount"))
    if not rows:
        return None
    # 하루 자수는 "최소 자수 포함" 값(채움이 붙은 날만 그날 최소 자수, 2026-12-09 사장님) — AS 방문만 있는 날은 자수 칸 없음
    filled = day.get("units_filled", day.get("units"))
    units = _units(filled) if _positive(filled) else ""
    return {"label": _day_label(day.get("day")), "jobs": f"{jobs}건" if jobs else "", "units": units,
            "won": _won(total), "rows": rows}


def _adjust_view(adjustments: Iterable[Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for adj in adjustments or []:
        if not isinstance(adj, Mapping) or not _int(adj.get("amount")):
            continue
        source = _month_word(adj.get("source_month"))
        if adj.get("kind") == _KIND_CARRY:
            out.append({"name": "지난달 남은 금액", "meta": f"{source}에 모자랐던 돈" if source else "",
                        "won": _signed_won(adj.get("amount"))})
            continue
        what = str(adj.get("item_name") or _ADJ_WHAT.get(str(adj.get("kind") or ""), ""))
        parts = [p for p in (f"{source} 몫" if source else "", _order_no(adj.get("order_id")),
                             f"전에 {_won(adj.get('before'))} → 지금 {_won(adj.get('after'))}"
                             if adj.get("before") is not None and adj.get("after") is not None else "") if p]
        out.append({"name": f"지난달 조정 · {what}" if what else "지난달 조정", "meta": " · ".join(parts),
                    "won": _signed_won(adj.get("amount"))})
    return out


def _statement_view(row: Any) -> dict[str, Any]:
    """명세 행 하나 → 화면 칸. 돈 칸(합계 · 세금 · 받을 돈)은 행에 굳힌 값을 그대로 쓴다(엑셀 · PC 탭과 같은 숫자)."""
    person = dict(row.lines) if isinstance(row.lines, Mapping) else {}   # 얕은 사본 — 행의 JSON 을 고치지 않는다
    person["days"] = [d for d in person.get("days") or [] if isinstance(d, Mapping) and "day" in d]
    add_filled_units(person)   # 옛 사본에는 units_filled 가 없다 — PC 탭과 같은 함수로 다시 센다
    days = person["days"]
    gross, net = _int(row.gross), _int(row.net)
    tax_type = row.tax_type if row.tax_type in _TAX_LABELS else TAX_NONE

    fill = sum(_int(d.get("fill")) for d in days)
    as_total = sum(_int(a.get("amount")) for d in days for a in d.get("as_lines") or []
                   if isinstance(a, Mapping) and _counted(a) and not a.get("absent") and a.get("worker"))
    remake_total = sum(_int(r.get("amount")) for d in days for r in _decided_remake(d))
    construction = _int(person.get("construction"))
    floors = {_units(d.get("min_units") or DEFAULT_MIN_DAY_UNITS) for d in days if _int(d.get("fill"))}
    fill_name = f"{floors.pop()}까지 채움" if len(floors) == 1 else "최소 자수까지 채움"   # 판마다 다르면 숫자 없이
    parts = [("시공비", construction - fill - as_total - remake_total, False), ("AS 방문", as_total, False),
             ("재시공", remake_total, False),
             (fill_name, fill, False), ("운임", _int(person.get("freight")), False),
             ("추가", _int(person.get("extras")), False), ("지난달 조정", _int(person.get("adjustment")), True)]
    summary = [{"name": name, "won": _signed_won(value) if signed else _won(value)}
               for index, (name, value, signed) in enumerate(parts) if value or index == 0]

    taxes: list[dict[str, str]] = []
    if gross <= 0:
        taxes = []   # 합계가 0 이하면 뗄 세금이 없다 — "소득세 −0원" 줄을 만들지 않는다
    elif tax_type == TAX_WITHHOLD:
        taxes = [{"name": "소득세 3%", "won": f"− {_int(row.tax_income):,}원"},   # 시안 ⑤ "− 30,480원" — 기호 뒤 한 칸
                 {"name": "지방소득세 0.3%", "won": f"− {_int(row.tax_local):,}원"}]
    elif tax_type == TAX_VAT:
        taxes = [{"name": "부가세 10%", "won": f"+ {_int(row.vat):,}원"}]

    paid = row.status == STATUS_PAID
    paid_day = _kst_md(row.paid_at) if paid else ""
    return {
        "tax_label": _TAX_LABELS[tax_type],
        "closed_text": f"{_kst_md(row.closed_at)} 마감함" if row.closed_at else "마감함",
        "paid": paid,
        "paid_text": f"돈 드림 · {paid_day}" if paid_day else ("돈 드림" if paid else "돈 드리기 전"),
        "summary": summary,
        "gross": _won(gross),
        "taxes": taxes,
        "net_label": "세금계산서 금액" if tax_type == TAX_VAT else "받을 금액",
        "net": _won(net),
        "short_note": (f"이번 달은 받을 금액이 없습니다. 모자란 {abs(gross):,}원은 다음 달 시공비에서 뺍니다."
                       if gross < 0 else ""),
        "day_count": len(days),
        "unit_total": _units(person.get("units_filled")) or "0자",
        "days": [v for v in (_day_view(d) for d in days) if v],
        "adjustments": _adjust_view(person.get("adjustments") or []),
    }


# --------------------------------------------------------------------------
# 읽기(본인 것만 — 굳힌 user_id 로 가린다)
# --------------------------------------------------------------------------
def _my_months(db, user_id: int, keys: Optional[frozenset[str]] = None) -> list[Any]:
    """내 마감 명세(최근 달 먼저) — 달 고르기 칸용으로 달 · 상태 · 받을 돈만. 지금 다른 기사님 줄에 붙었으면 옛 줄 사본은 뺀다."""
    S = InstallerPayStatement
    rows = (db.query(S.month, S.status, S.net, S.worker_key, S.worker_name)
            .filter(S.user_id == user_id, S.status.in_(CLOSED_STATUSES))
            .order_by(S.month.desc()).all())
    return [r for r in rows if _is_mine(r.worker_key, r.worker_name, keys)][:RECENT_MONTHS]


def _my_statement(db, user_id: int, month: str, keys: Optional[frozenset[str]] = None) -> Any:
    """그 달 내 마감 명세 한 줄(없으면 None). 화면에 쓰는 칸만 읽는다."""
    S = InstallerPayStatement
    rows = (db.query(S.worker_name, S.status, S.closed_at, S.paid_at, S.gross, S.tax_income, S.tax_local, S.vat,
                     S.net, S.tax_type, S.lines, S.worker_key)
            .filter(S.month == month, S.user_id == user_id, S.status.in_(CLOSED_STATUSES))
            .order_by(S.id).all())
    return next((r for r in rows if _is_mine(r.worker_key, r.worker_name, keys)), None)


# --------------------------------------------------------------------------
# 화면
# --------------------------------------------------------------------------
@installer_pay_web_bp.route("/my-installer-pay")
@login_required
def my_installer_pay():
    """기사님 한 사람 · 달 하나의 시공비 명세서(기본: 내 마지막 마감 달, 없으면 지난달)."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        abort(403)
    db = get_db()
    user_id = int(user.id)
    linked_name = _current_linked_name(fresh=True)
    keys = _linked_keys(db, user_id, linked_name)
    months = _my_months(db, user_id, keys)
    this_month = datetime_kst.get_today_kst().strftime("%Y-%m")

    if linked_name is None and not months:
        return render_template("installer_pay/my_statement.html", state="unlinked", notice=NOTICE_UNLINKED,
                               worker_name="", month_label="", prev_url="", next_url="", recent=[], sheet=None)

    asked = request.args.get("month", "")
    month = asked if _MONTH_RE.match(asked) and asked <= this_month else (
        months[0].month if months else _shift_month(this_month, -1))

    row = _my_statement(db, user_id, month, keys)
    if row is not None:
        state, notice, sheet = "closed", "", _statement_view(row)
        worker_name = row.worker_name
    else:
        sheet, worker_name = None, linked_name or ""
        if is_month_closed(db, month):
            state, notice = "empty", NOTICE_EMPTY
        else:
            state, notice = "open", NOTICE_OPEN

    def link(target: str) -> str:
        return url_for("installer_pay_web.my_installer_pay", month=target)

    next_month = _shift_month(month, 1)
    return render_template(
        "installer_pay/my_statement.html",
        state=state,
        notice=notice,
        notice_sub=NOTICE_OPEN_SUB if state == "open" else "",
        worker_name=worker_name,
        month_label=_month_label(month),
        prev_url=link(_shift_month(month, -1)),
        next_url=link(next_month) if next_month <= this_month else "",
        recent=[{"label": _month_label(m.month), "net": _won(m.net), "paid": m.status == STATUS_PAID,
                 "status": "돈 드림" if m.status == STATUS_PAID else "돈 드리기 전", "url": link(m.month),
                 "active": m.month == month} for m in months],
        sheet=sheet,
    )
