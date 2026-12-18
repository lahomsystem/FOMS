"""시공 배정 · 휴무 신청 결과 · 시공 완료 알림의 글과 휴대폰 푸시 글(설계서 2026-12-17 §2 · §3).

글만 만든다(DB 쓰기 없음). 알림을 만들고 보내는 일은 ``installer_notices`` 가 한다 — 그 파일이 ``push_sender`` 를
부르므로, ``push_sender`` 가 이 파일만 가져다 쓰게 글을 따로 둔다(서로 부르는 고리를 막는다).

시공팀은 알림 목록이 보이지 않는다(``muted_teams``). 그래서 배정 · 휴무 결과는 휴대폰 푸시가 유일한 길이고,
코드가 만든 알림 글(날짜 · 고객 이름 · 주소 앞부분 · 안 된 까닭)을 푸시에 그대로 싣는다 — 다른 알림이 잠금 화면에
주소를 싣지 않는 규칙의 예외다(사장님 답 "배정 알림만 푸시로", 설계서 §2 문구).
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional, Tuple

from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.remake_state import open_cycle

TYPE_ASSIGNED = "INSTALLER_ASSIGNED"
TYPE_DAYOFF_DECIDED = "INSTALLER_DAYOFF_DECIDED"
TYPE_DONE = "CONSTRUCTION_DONE"
#: 시공팀에게 푸시로 가는 두 종류(``muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES`` 와 같다 — 시험이 맞춰 본다).
PUSH_TYPES = frozenset({TYPE_ASSIGNED, TYPE_DAYOFF_DECIDED})

#: 시공 첫 화면(폰 · 태블릿 같은 주소). ``?date=YYYY-MM-DD`` 면 그날로 열린다.
CONSTRUCTION_HOME = "/erp/construction/dashboard"

TITLE_ASSIGNED = "시공 배정"
TITLE_DAYOFF = "휴무 신청 결과"
TITLE_DONE = "시공 완료"

_WEEKDAYS = "월화수목금토일"
_ADDRESS_WORDS = 4
_ADDRESS_MAX = 24
_REASON_MAX = 40


def _parse_day(value: Any) -> Optional[datetime.date]:
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    try:
        return datetime.date.fromisoformat(str(value or "").strip()[:10])
    except ValueError:
        return None


def day_label(value: Any) -> str:
    """``2026-12-23`` → ``12/23(수)``(못 읽으면 빈 글)."""
    day = _parse_day(value)
    return f"{day.month}/{day.day}({_WEEKDAYS[day.weekday()]})" if day else ""


def _cut(text: Any, limit: int) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 1] + "…"


def address_head(address: Any) -> str:
    """주소 앞부분 — 앞 네 낱말까지(동 · 호수 같은 뒷부분은 싣지 않는다)."""
    words = str(address or "").split()
    return _cut(" ".join(words[:_ADDRESS_WORDS]), _ADDRESS_MAX)


def _iso_day(raw: Any) -> str:
    """``YYYY-MM-DD`` 로 읽히는 날만 낸다(아니면 빈 글)."""
    text = str(raw or "").strip()[:10]
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return ""
    return text


def assigned_day(sd: Any, today: datetime.date) -> str:
    """배정 알림에 쓸 시공일(``YYYY-MM-DD``, 날짜가 없으면 빈 글).

    열린 재방문 날 → AS 방문일 → 시공일(오늘 이후 가장 이른 날, 없으면 가장 늦은 날) 차례로 본다.
    재방문 · AS 는 처음 시공일이 지난 날이라, 그 날을 쓰면 지난 날 화면이 열린다(판정 #12).
    """
    visit = (open_cycle(sd) or {}).get("visit")
    for raw in ((visit or {}).get("date") if isinstance(visit, dict) else None,
                read_as_visit_date(sd if isinstance(sd, dict) else None)):
        day = _iso_day(raw)
        if day:
            return day
    days = all_construction_dates(sd)
    upcoming = [d for d in days if d >= today.isoformat()]
    return upcoming[0] if upcoming else (days[-1] if days else "")


def assigned_message(day_iso: str, customer: str, address: str) -> str:
    """``[배정] 12/23(수) 홍길동 · 가짜시 가짜구 시공로 1`` — 날짜가 없으면 ``날짜 미정``."""
    head = f"[배정] {day_label(day_iso) or '날짜 미정'}"
    rest = " · ".join(part for part in (_cut(customer, 20), address_head(address)) if part)
    return f"{head} {rest}" if rest else head


def dayoff_message(dates: Iterable[Any], approved: bool, reason: Any = "") -> str:
    """``휴무를 받아 주었습니다: 12/28(월)`` 또는 ``휴무가 안 됐습니다: 12/28(월) · 까닭``."""
    days = ", ".join(label for label in (day_label(d) for d in sorted(str(x) for x in dates or ())) if label)
    if approved:
        return f"휴무를 받아 주었습니다: {days}"
    why = _cut(reason, _REASON_MAX)
    return f"휴무가 안 됐습니다: {days}" + (f" · {why}" if why else "")


def done_message(customer: str, installer_names: Iterable[str], at: datetime.datetime) -> str:
    """``[시공 완료] 홍길동 · 박준호 기사님 · 12/17 15:20``(기사님 이름이 없으면 그 칸을 뺀다)."""
    names = " · ".join(n for n in (str(x or "").strip() for x in installer_names or ()) if n)
    parts = [_cut(customer, 20), f"{names} 기사님" if names else "", f"{at.month}/{at.day} {at:%H:%M}"]
    return "[시공 완료] " + " · ".join(p for p in parts if p)


def construction_home_link(day_iso: str = "", order_id: Any = None) -> str:
    """시공 화면 주소 — 주문 번호를 알면 그 집 현장 상세(``focus_order``), 날짜가 있으면 그날로(``date``).

    폰은 ``focus_order`` 를 읽어 그 집 현장 상세를 띄운다(foms/web/construction/dashboard.py). 주문 번호가 없으면 첫 화면이다.
    """
    try:
        oid = int(order_id) if order_id else 0
    except (TypeError, ValueError):
        oid = 0
    params = [f"focus_order={oid}"] if oid > 0 else []
    if _parse_day(day_iso):
        params.append(f"date={day_iso}")
    return f"{CONSTRUCTION_HOME}?{'&'.join(params)}" if params else CONSTRUCTION_HOME


def push_parts(ntype: str, message: Any, day_iso: str = "", order_id: Any = None) -> Tuple[str, str, str]:
    """시공팀 푸시 (제목, 본문, 누르면 갈 주소). 본문은 코드가 만든 알림 글이다(배정은 앞의 ``[배정]`` 을 뗀다).

    배정은 주문 번호를 알면 그 집 현장 상세로 열린다. 휴무 결과는 늘 시공 첫 화면이다.
    """
    text = str(message or "").strip()
    if ntype == TYPE_ASSIGNED:
        body = text[len("[배정]"):].strip() if text.startswith("[배정]") else text
        return TITLE_ASSIGNED, body or "새 시공이 배정됐어요", construction_home_link(day_iso, order_id)
    return TITLE_DAYOFF, text or "휴무 신청 결과가 나왔어요", CONSTRUCTION_HOME
