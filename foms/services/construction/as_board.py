"""AS 담당 기사님 폰 AS 탭 — 지역 뽑기 · 기사 맞추기 · 판정 가능 여부 · 한 주 목록(ASINST-01).

설계서 ``docs/specs/2026-12-16-as-installer-as-tab_SPEC.md`` §3 · §3-1 · §4.
순수 함수(지역 · 기사 · 판정 가능)는 sd dict 와 사용자만 읽는다. 목록(:func:`build_installer_board`)은
AS 탭과 같은 술어(``as_dashboard_helpers``)로 한 번만 읽고(행 하나에 쿼리 0), ``structured_data`` 는 목록에
필요한 칸만 꺼내 판정 여부를 as_log 로 센다.
"""
from __future__ import annotations

import datetime
import html
import json
import re
from typing import Any

from foms.services.as_dashboard_display import _normalize_construction_worker_names
from foms.services.orders.as_log import (
    AS_VERDICT_RESOLVED,
    AS_VERDICT_UNRESOLVED,
    current_as_cycle_id,
    current_as_round,
)

#: 못 뽑은 지역.
REGION_OTHER = "그 밖"

#: 광역시 · 특별시 · 도 첫 토큰 → 짧은 이름(시 · 군을 못 찾을 때 광역시만 쓴다).
_METRO = {
    "서울": "서울", "서울시": "서울", "서울특별시": "서울",
    "부산": "부산", "부산시": "부산", "부산광역시": "부산",
    "대구": "대구", "대구시": "대구", "대구광역시": "대구",
    "인천": "인천", "인천시": "인천", "인천광역시": "인천",
    "대전": "대전", "대전시": "대전", "대전광역시": "대전",
    "울산": "울산", "울산시": "울산", "울산광역시": "울산",
    "세종": "세종", "세종시": "세종", "세종특별자치시": "세종",
}
#: 광주광역시 — 경기 광주시('광주')와 섞이지 않게 이름을 길게 둔다.
REGION_GWANGJU_METRO = "광주광역시"
_PROVINCES = frozenset({
    "경기", "경기도", "강원", "강원도", "강원특별자치도", "충북", "충청북도", "충남", "충청남도",
    "전북", "전라북도", "전북특별자치도", "전남", "전라남도", "경북", "경상북도", "경남", "경상남도",
    "제주", "제주도", "제주특별자치도",
})
#: 시 · 군 토큰. '성남시분당구' 처럼 구 · 읍 · 면이 붙어 쓴 꼴도 본다.
_CITY_RE = re.compile(r"^([가-힣]{1,4}?)(시|군)(?:[가-힣]{1,4}(?:구|읍|면))?$")
#: 앞머리 우편번호 — '[16677] ' · '(16677)' · '16677 ' · '123-456 '.
_POSTCODE_RE = re.compile(r"^\s*[\[(]?\s*\d{3}-?\d{2,3}\s*[\])]?\s*")
#: 법정동 · 행정동(…동 · …읍 · …면 · …리 · 종로1가). 숫자로 시작하는 아파트 동('101동')은 아니다.
_DONG_RE = re.compile(r"^[가-힣][가-힣0-9]*(동|읍|면|리|가)$")
#: '가동' · '나동' 처럼 한 글자 건물 동.
_BUILDING_DONG_HEADS = frozenset("가나다라마바사아자차카타파하")
_PAREN_RE = re.compile(r"\(([^)]*)\)")
_GWANGJU_DISTRICTS = frozenset({"동구", "서구", "남구", "북구", "광산구"})


def _address_tokens(address: Any) -> list[str]:
    """주소를 낱말로 — 앞머리 우편번호와 쉼표를 떼어 낸다."""
    text = _POSTCODE_RE.sub("", str(address or ""))
    return text.replace(",", " ").split()


def address_city(address: Any) -> str:
    """주소에서 시 · 군 이름을 뽑는다 — '수원시' → '수원', '양평군' → '양평', 서울 · 광역시는 짧은 이름, 못 뽑으면 '그 밖'.

    광주광역시는 '광주광역시', 경기 광주시는 '광주'로 나눈다.

    Args:
        address: 주소 글(None 허용).

    Returns:
        지역 이름.
    """
    tokens = _address_tokens(address)
    if not tokens:
        return REGION_OTHER
    first = tokens[0]
    second = tokens[1] if len(tokens) > 1 else ""
    if first == "광주광역시" or (first in ("광주", "광주시") and second in _GWANGJU_DISTRICTS):
        return REGION_GWANGJU_METRO
    metro = _METRO.get(first)
    if metro:
        return metro
    rest = tokens[1:] if first in _PROVINCES else tokens
    for token in rest[:2]:
        m = _CITY_RE.match(token)
        if m:
            return m.group(1)
    return REGION_OTHER


def _dong_token(token: str) -> str:
    """낱말이 동 · 읍 · 면 · 리면 그 낱말, 아니면 빈 글."""
    token = token.strip(".·)(")
    if not _DONG_RE.match(token):
        return ""
    if len(token) == 2 and token[0] in _BUILDING_DONG_HEADS and token[1] == "동":
        return ""
    return token


def address_dong(address: Any) -> str:
    """주소에서 동 · 읍 · 면 · 리를 뽑는다(괄호 안 '(영통동)' 을 먼저 본다). 없으면 빈 글."""
    text = _POSTCODE_RE.sub("", str(address or ""))
    for inner in _PAREN_RE.findall(text):
        for token in inner.replace(",", " ").split():
            if _dong_token(token):
                return _dong_token(token)
    for token in _PAREN_RE.sub(" ", text).replace(",", " ").split():
        if _dong_token(token):
            return _dong_token(token)
    return ""


def as_worker_names(sd: dict | None) -> list[str]:
    """그 주문 AS 기사 이름 목록(``shipment.construction_workers``)."""
    shipment = (sd or {}).get("shipment") or {}
    return _normalize_construction_worker_names(shipment.get("construction_workers"))


def is_my_as(sd: dict | None, user: Any) -> bool:
    """그 회차 AS 기사가 본인인지 — 이름 또는 아이디로 맞춘다(AS 탭 '내 것' 거르기와 같은 규칙)."""
    names = set(as_worker_names(sd))
    if not names or user is None:
        return False
    mine = {str(getattr(user, "name", "") or "").strip(), str(getattr(user, "username", "") or "").strip()}
    mine.discard("")
    return bool(names & mine)


def as_visit_date(sd: dict | None) -> str:
    """방문일(``schedule.as_visit.date``, ``YYYY-MM-DD``). 없으면 빈 글."""
    schedule = (sd or {}).get("schedule") or {}
    visit = schedule.get("as_visit") if isinstance(schedule, dict) else None
    return str((visit or {}).get("date") or "").strip() if isinstance(visit, dict) else ""


def as_visit_time(sd: dict | None) -> str:
    """방문 시간(``schedule.as_visit.time``). 없으면 빈 글."""
    schedule = (sd or {}).get("schedule") or {}
    visit = schedule.get("as_visit") if isinstance(schedule, dict) else None
    return str((visit or {}).get("time") or "").strip() if isinstance(visit, dict) else ""


def _kst_date(ts: Any) -> str:
    """UTC naive ISO 시각 → KST 날짜(``YYYY-MM-DD``). 못 읽으면 빈 글."""
    try:
        moment = datetime.datetime.fromisoformat(str(ts or ""))
    except ValueError:
        return ""
    return (moment + datetime.timedelta(hours=9)).date().isoformat()


def round_visit_date(sd: dict | None) -> str:
    """지금 회차의 방문일. 같은 건에서 미결로 다음 회차가 열렸으면 그 뒤에 다시 잡은 날만 인정한다.

    PC 미결 판정도 폰 미결 판정도 방문일 칸(``schedule.as_visit``)을 비우지 않는다(주문당 한 칸이라 PC 회차 표가
    회차별 방문일을 기록으로 가려 읽는다 — ``as_round_chart._effective_round_visit``). 그래서 미결 뒤 옛 방문일을
    새 회차 방문일로 읽으면 '날짜 미정' 이어야 할 새 회차가 그 자리에서 다시 판정된다. 미결 판정 뒤에
    ① '방문일 확정' 기록이 남았거나 ② 방문 잡기 전이가 있었거나 ③ 방문일이 미결 판정 날보다 뒤면 다시 잡은 것이다.

    Returns:
        ``YYYY-MM-DD`` 또는 빈 글(날짜 미정).
    """
    visit = as_visit_date(sd)
    entries = ((sd or {}).get("shipment") or {}).get("as_log")
    if not visit or not isinstance(entries, list):
        return visit
    cycle_id = current_as_cycle_id(sd)
    cut = next((i for i in range(len(entries) - 1, -1, -1)
                if isinstance(entries[i], dict) and entries[i].get("deleted") is not True
                and entries[i].get("type") == "verdict" and entries[i].get("verdict") == AS_VERDICT_UNRESOLVED
                and entries[i].get("cycle_id") == cycle_id), None)
    if cut is None:
        return visit
    verdict_ts = str(entries[cut].get("ts") or "")
    if visit > _kst_date(verdict_ts):
        return visit
    if any(isinstance(e, dict) and e.get("deleted") is not True and e.get("type") == "system"
           and str(e.get("text") or "").startswith("방문일 확정:") for e in entries[cut + 1:]):
        return visit
    transitions = (_current_cycle(sd or {}) or {}).get("transitions")
    if isinstance(transitions, list) and any(
            isinstance(tr, dict) and tr.get("command") == "AS_SCHEDULE" and str(tr.get("at") or "") > verdict_ts
            for tr in transitions):
        return visit
    return ""


def round_verdict(sd: dict | None) -> dict | None:
    """지금 회차(같은 건 · 같은 회차)에 이미 남은 판정 기록. 없으면 None."""
    entries = ((sd or {}).get("shipment") or {}).get("as_log")
    if not isinstance(entries, list):
        return None
    round_no = current_as_round(sd)
    cycle_id = current_as_cycle_id(sd)
    for entry in reversed(entries):
        if (isinstance(entry, dict) and entry.get("deleted") is not True and entry.get("type") == "verdict"
                and entry.get("verdict") in (AS_VERDICT_RESOLVED, AS_VERDICT_UNRESOLVED)
                and int(entry.get("round") or 1) == round_no and entry.get("cycle_id") == cycle_id):
            return entry
    return None


def installer_verdict_denial(sd: dict | None, user: Any, today: str) -> str:
    """AS 담당 기사님이 이 건을 완결 · 미결로 정할 수 없는 까닭(되면 빈 글) — 설계서 §3-1.

    본인이 그 회차 AS 기사이고 그 회차 방문일(:func:`round_visit_date`)이 오늘이거나 지난 건만 된다.

    Args:
        sd: 주문 structured_data.
        user: 요청한 사용자.
        today: 오늘(KST) ``YYYY-MM-DD``.
    """
    names = as_worker_names(sd)
    if not names:
        return "아직 기사가 정해지지 않은 건입니다."
    if not is_my_as(sd, user):
        return f"{names[0]} 기사님 건입니다."
    visit = round_visit_date(sd)
    if not visit or visit > today:
        return "방문 날에 완결 · 미결 단추가 나옵니다."
    return ""


def _short_content(sd: dict | None, limit: int = 30) -> str:
    """AS 내용 한 마디 — 태그를 지운 첫 줄을 짧게."""
    shipment = (sd or {}).get("shipment") or {}
    raw = re.sub(r"<[^>]+>", " ", str(shipment.get("as_content") or ""))
    line = next((part.strip() for part in html.unescape(raw.replace("&nbsp;", " ")).splitlines() if part.strip()), "")
    line = re.sub(r"\s+", " ", line)
    return line if len(line) <= limit else line[:limit].rstrip() + "…"


def week_range(week: str | None, today: datetime.date) -> tuple[datetime.date, datetime.date]:
    """주어진 날이 든 한 주(일 ~ 토). 날 글이 틀리거나 없으면 오늘이 든 주."""
    try:
        base = datetime.date.fromisoformat(str(week or "").strip()[:10])
    except ValueError:
        base = today
    start = base - datetime.timedelta(days=(base.weekday() + 1) % 7)
    return start, start + datetime.timedelta(days=6)


def board_row(fields: dict[str, Any], sd: dict, user: Any, today: str) -> dict[str, Any]:
    """목록 줄 하나(이미 읽은 칸에서 — 쿼리 0).

    Args:
        fields: ``id`` · ``customer_name`` · ``address`` · ``as_completed_date``(주문 칸).
        sd: 목록에 필요한 칸만 담은 structured_data(:func:`_board_sd`).
        user: 요청한 사용자.
        today: 오늘(KST) ``YYYY-MM-DD``.
    """
    parties = sd.get("parties") or {}
    customer = (parties.get("customer") or {}) if isinstance(parties, dict) else {}
    site = sd.get("site") or {}
    address = (site.get("address_full") if isinstance(site, dict) else None) or fields.get("address") or ""
    names = as_worker_names(sd)
    visit = round_visit_date(sd)
    cycle = _current_cycle(sd)
    completed = str(fields.get("as_completed_date") or "").strip()
    return {
        "order_id": fields.get("id"),
        "customer_name": str(customer.get("name") or fields.get("customer_name") or ""),
        "region": address_city(address),
        "dong": address_dong(address),
        "summary": _short_content(sd),
        "visit_date": visit or None,
        "visit_time": (as_visit_time(sd) or None) if visit else None,
        "workers": names,
        "worker_name": names[0] if names else None,
        "is_mine": is_my_as(sd, user),
        "recurrence": bool((cycle or {}).get("recurrence")),
        "round": current_as_round(sd),
        "overdue": bool(visit) and visit < today and not completed,
        "can_verdict": (not completed) and round_verdict(sd) is None and not installer_verdict_denial(sd, user, today),
        "completed_date": completed or None,
    }


def _current_cycle(sd: dict) -> dict | None:
    """현재 건(순환을 피하려 lifecycle 을 직접 읽는다)."""
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return None
    current_id = lifecycle.get("current_cycle_id")
    cycles = lifecycle.get("cycles")
    if not current_id or not isinstance(cycles, list):
        return None
    return next((c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == current_id), None)


#: 목록이 읽는 structured_data 칸(통째로 읽지 않는다) — (결과 이름, JSON 경로).
_BOARD_PATHS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("sd_customer_name", ("parties", "customer", "name")),
    ("address_full", ("site", "address_full")),
    ("workers", ("shipment", "construction_workers")),
    ("as_content", ("shipment", "as_content")),
    ("as_log", ("shipment", "as_log")),
    ("as_visit", ("schedule", "as_visit")),
    ("as_lifecycle", ("as_lifecycle",)),
)


#: 객체 · 배열이 드는 칸(되읽는다). 나머지는 글 그대로 — '[급함] 문 처짐' 같은 AS 내용을 되읽지 않는다.
_JSON_KEYS = frozenset({"workers", "as_log", "as_visit", "as_lifecycle"})


def _json_value(raw: Any) -> Any:
    """JSON 경로로 꺼낸 값 — 객체 · 배열은 글로 오므로 되읽는다(글 · 숫자는 그대로)."""
    if raw is None or isinstance(raw, (dict, list)):
        return raw
    text = str(raw)
    if text[:1] in ("[", "{"):
        try:
            return json.loads(text)
        except ValueError:
            return text
    return raw


def _board_sd(values: dict[str, Any]) -> dict[str, Any]:
    """꺼낸 칸들로 목록용 작은 structured_data 를 짓는다(순수 함수들이 그대로 읽는 모양)."""
    v = {key: (_json_value(values.get(key)) if key in _JSON_KEYS else values.get(key)) for key, _path in _BOARD_PATHS}
    return {
        "parties": {"customer": {"name": v["sd_customer_name"]}},
        "site": {"address_full": v["address_full"]},
        "shipment": {"construction_workers": v["workers"], "as_content": v["as_content"],
                     "as_log": v["as_log"] if isinstance(v["as_log"], list) else []},
        "schedule": {"as_visit": v["as_visit"] if isinstance(v["as_visit"], dict) else {}},
        "as_lifecycle": v["as_lifecycle"] if isinstance(v["as_lifecycle"], dict) else None,
    }


def build_installer_board(db: Any, user: Any, *, view: str, week: str | None, state: str,
                          today: datetime.date) -> dict[str, Any]:
    """고른 주(일 ~ 토) AS + 날짜 미정 + 오늘 전에 못 끝낸 것('지남'). 쿼리 1, 필요한 칸만 읽는다.

    Args:
        db: 세션.
        user: 요청한 사용자.
        view: ``date`` | ``region``(줄은 같고 묶는 쪽만 화면이 고른다 — 지역 건수만 더 싣는다).
        week: 그 주에 든 날 ``YYYY-MM-DD``(없으면 이번 주).
        state: ``open``(못 끝낸 것) | ``done``(그 주에 끝낸 것).
        today: 오늘(KST).
    """
    from sqlalchemy import or_

    from foms.services.as_dashboard_helpers import (
        _as_visit_date_expr,
        _erp_as_completed_condition,
        _erp_as_incomplete_condition,
        _json_text_expr,
        _sales_delivery_expr,
        _sales_delivery_true_filter,
        erp_as_scope_condition,
    )
    from models import Order

    start, end = week_range(week, today)
    start_s, end_s, today_s = start.isoformat(), end.isoformat(), today.isoformat()
    dialect = db.get_bind().dialect.name
    columns = [Order.id, Order.customer_name, Order.address, Order.as_completed_date]
    columns += [_json_text_expr(*path, dialect_name=dialect).label(key) for key, path in _BOARD_PATHS]
    query = db.query(*columns).filter(Order.active_filter(), erp_as_scope_condition())
    if state == "done":
        query = query.filter(_erp_as_completed_condition(), Order.as_completed_date >= start_s,
                             Order.as_completed_date <= end_s)
    else:
        visit = _as_visit_date_expr(dialect_name=dialect)
        query = query.filter(
            _erp_as_incomplete_condition(),
            ~_sales_delivery_true_filter(_sales_delivery_expr(dialect_name=dialect)),
            or_(visit == "", visit < today_s, visit.between(start_s, end_s)),
        )
    rows = []
    for record in query.all():
        values = dict(record._mapping)
        fields = {"id": values["id"], "customer_name": values["customer_name"], "address": values["address"],
                  "as_completed_date": values["as_completed_date"]}
        rows.append(board_row(fields, _board_sd(values), user, today_s))
    rows.sort(key=lambda r: (r["visit_date"] is None, r["visit_date"] or "", r["visit_time"] or "", r["order_id"]))
    regions: dict[str, int] = {}
    for row in rows:
        regions[row["region"]] = regions.get(row["region"], 0) + 1
    return {
        "view": "region" if view == "region" else "date",
        "state": "done" if state == "done" else "open",
        "week_start": start_s,
        "week_end": end_s,
        "today": today_s,
        "rows": rows,
        "undated_count": sum(1 for r in rows if not r["visit_date"]),
        "overdue_count": sum(1 for r in rows if r["overdue"]),
        "regions": [{"name": k, "count": v} for k, v in sorted(regions.items(), key=lambda kv: (-kv[1], kv[0]))],
    }
