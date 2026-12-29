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
from urllib.parse import quote

from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.remake_state import open_cycle

TYPE_ASSIGNED = "INSTALLER_ASSIGNED"
TYPE_DAYOFF_DECIDED = "INSTALLER_DAYOFF_DECIDED"
TYPE_DAYOFF_CANCELED = "INSTALLER_DAYOFF_CANCELED"
TYPE_DONE = "CONSTRUCTION_DONE"
TYPE_UNDONE = "CONSTRUCTION_UNDONE"
TYPE_CHECKLIST = "INSTALL_CHECKLIST_CHANGED"
#: 시공팀에게 푸시로 가는 세 종류(``muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES`` 와 같다 — 시험이 맞춰 본다).
PUSH_TYPES = frozenset({TYPE_ASSIGNED, TYPE_DAYOFF_DECIDED, TYPE_CHECKLIST})

#: 시공 첫 화면(폰 · 태블릿 같은 주소). ``?date=YYYY-MM-DD`` 면 그날로 열린다.
CONSTRUCTION_HOME = "/erp/construction/dashboard"

#: 시공비 문의 — 기사님이 보내면 회계팀 · 관리자에게(화면 알림만), 회계가 답하면 그 기사님에게(푸시까지).
#: 답 종류만 ``muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES`` 에 든다(``PUSH_TYPES`` 는 시공 첫 화면 글을 쓰는 세 종류라 따로 둔다).
TYPE_PAY_INQUIRY = "INSTALLER_PAY_INQUIRY"
TYPE_PAY_ANSWERED = "INSTALLER_PAY_INQUIRY_ANSWERED"

PAY_INQUIRY_TYPES = frozenset({TYPE_PAY_INQUIRY, TYPE_PAY_ANSWERED})
#: 문의를 받은 회계 화면(정산 → 시공비 탭) · 답을 받은 기사님 화면(내 시공비).
PAY_DESK_URL = "/erp/settlement?tab=installer-pay"
PAY_MINE_URL = "/erp/my-installer-pay"

TITLE_ASSIGNED = "시공 배정"
TITLE_DAYOFF = "휴무 신청 결과"
TITLE_DAYOFF_CANCELED = "휴무 취소"
TITLE_DONE = "시공 완료"
TITLE_UNDONE = "시공 완료 취소"
TITLE_CHECKLIST = "시공 체크리스트"
TITLE_PAY_ANSWERED = "시공비 문의에 답이 왔습니다"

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


def dayoff_canceled_message(worker_name: Any, dates: Iterable[Any]) -> str:
    """``박준호 기사님이 휴무를 취소했습니다: 12/28(월)``."""
    days = ", ".join(label for label in (day_label(d) for d in sorted(str(x) for x in dates or ())) if label)
    return f"{_cut(worker_name, 20)} 기사님이 휴무를 취소했습니다: {days}"


def dayoff_removed_message(dates: Iterable[Any]) -> str:
    """``출고에서 휴무를 취소했습니다: 12/28(월)``."""
    days = ", ".join(label for label in (day_label(d) for d in sorted(str(x) for x in dates or ())) if label)
    return f"출고에서 휴무를 취소했습니다: {days}"


def dayoff_past_url(phone: bool) -> str:
    """취소된 휴무가 보이는 지난 신청 목록. 폰은 출고 화면 위에 목록이 뜨고, PC 는 출고 설정의 시공자 탭이다."""
    return "/erp/shipment?dayoff=past" if phone else "/erp/shipment-settings?tab=workers&dayoff=past"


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


def undone_message(customer: str, who: str, at: datetime.datetime) -> str:
    """``[시공 완료 취소] 홍길동 · 박준호 님이 취소했습니다 · 12/22 15:40``."""
    name = str(who or "").strip()
    parts = [_cut(customer, 20), f"{name} 님이 취소했습니다" if name else "취소했습니다", f"{at.month}/{at.day} {at:%H:%M}"]
    return "[시공 완료 취소] " + " · ".join(p for p in parts if p)


def _pay_line_head(line_ref: Any, with_order: bool = True) -> str:
    """문의가 가리키는 줄 — ``12/16 붙박이장 · 주문 1039``(칸이 없으면 그 칸만 뺀다)."""
    ref = line_ref if isinstance(line_ref, dict) else {}
    day = _parse_day(ref.get("day"))
    when = f"{day.month}/{day.day}" if day else ""
    item = _cut(ref.get("item_name"), 20)
    first = " ".join(p for p in (when, item) if p)
    order = f"주문 {int(ref['order_id'])}" if with_order and str(ref.get("order_id") or "").isdigit() else ""
    return " · ".join(p for p in (first, order) if p)


def pay_inquiry_title(worker_name: Any) -> str:
    """``시공비 문의 · 홍길동 기사님``(이름을 모르면 앞부분만)."""
    name = _cut(worker_name, 20)
    return f"시공비 문의 · {name} 기사님" if name else "시공비 문의"


def pay_inquiry_message(line_ref: Any, reason_label: Any, message: Any = "") -> str:
    """``12/16 붙박이장 · 주문 1039 — 자수가 다릅니다``. 기사님이 직접 쓴 글은 길게 싣지 않고 앞부분만 붙인다."""
    head = _pay_line_head(line_ref)
    why = _cut(reason_label, 30)
    note = _cut(message, 40)
    tail = " — ".join(p for p in (why, note) if p)
    return " — ".join(p for p in (head, tail) if p) or "시공비 문의가 왔습니다"


def pay_answer_message(line_ref: Any) -> str:
    """``12/16 붙박이장 — 회계팀 답을 확인해 주세요``(줄을 못 읽으면 뒷말만)."""
    head = _pay_line_head(line_ref, with_order=False)
    return f"{head} — 회계팀 답을 확인해 주세요" if head else "회계팀 답을 확인해 주세요"


def pay_inquiry_url(ntype: str, facts: Any) -> str:
    """시공비 문의 알림을 누르면 갈 곳 — 사실 칸(달 · 기사님 열쇠 · 문의 번호)만 읽고 표는 읽지 않는다.

    문의는 회계 화면에서 그 달 · 그 기사님 창을 열고 그 문의로, 답은 기사님 내 시공비 화면의 그 달 · 그 문의로 간다.
    칸이 없는 옛 알림이면 그 화면 첫머리로 보낸다.
    """
    data = facts if isinstance(facts, dict) else {}
    month, key, ask = data.get("month"), data.get("worker_key"), data.get("link_id")
    ask = ask if isinstance(ask, int) and not isinstance(ask, bool) and ask > 0 else None
    if ntype == TYPE_PAY_ANSWERED:
        params = [f"month={month}"] if month else []
        params += [f"ask={ask}"] if ask else []
        return f"{PAY_MINE_URL}?{'&'.join(params)}" if params else PAY_MINE_URL
    params = [f"ip_month={month}"] if month else []
    params += [f"ip_open={quote(str(key), safe='')}"] if month and key else []
    params += [f"ip_ask={ask}"] if month and ask else []
    return f"{PAY_DESK_URL}&{'&'.join(params)}" if params else PAY_DESK_URL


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


def checklist_link(order_id: Any = None) -> str:
    """체크리스트가 바뀐 집의 도면 탭. 휴대폰 화면이 ``checklist=1`` 을 보고 목록까지 내려간다."""
    home = construction_home_link("", order_id)
    return home if home == CONSTRUCTION_HOME else f"{home}&tab=drawing&checklist=1"


def dayoff_result_url(title: Any) -> str:
    """휴무 알림을 누르면 갈 곳. 출고에서 취소한 알림이면 취소된 날이 보이는 "내 휴무", 아니면 시공 첫 화면이다."""
    return f"{CONSTRUCTION_HOME}?dayoff=mine" if title == TITLE_DAYOFF_CANCELED else CONSTRUCTION_HOME


def push_parts(ntype: str, message: Any, day_iso: str = "", order_id: Any = None,
               title: Any = TITLE_DAYOFF) -> Tuple[str, str, str]:
    """시공팀 푸시 (제목, 본문, 누르면 갈 주소). 본문은 코드가 만든 알림 글이다(배정은 앞의 ``[배정]`` 을 뗀다).

    배정은 주문 번호를 알면 그 집 현장 상세로 열린다. 휴무는 알림 줄의 제목(``title``)에 따라 갈린다(:func:`dayoff_result_url`).
    """
    text = str(message or "").strip()
    if ntype == TYPE_ASSIGNED:
        body = text[len("[배정]"):].strip() if text.startswith("[배정]") else text
        return TITLE_ASSIGNED, body or "새 시공이 배정됐어요", construction_home_link(day_iso, order_id)
    if ntype == TYPE_CHECKLIST:
        return TITLE_CHECKLIST, text or "확인할 내용이 바뀌었습니다", checklist_link(order_id)
    return str(title or TITLE_DAYOFF), text or "휴무 신청 결과가 나왔어요", dayoff_result_url(title)
