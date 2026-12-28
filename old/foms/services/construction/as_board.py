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

from foms.services.construction.address_region import (  # noqa: F401  (옛 이름 그대로 다시 내보낸다)
    REGION_GWANGJU_METRO,
    REGION_OTHER,
    address_city,
    address_dong,
)
from foms.services.as_dashboard_display import _normalize_construction_worker_names
from foms.services.as_dashboard_helpers import (
    _as_visit_date_expr,
    _erp_as_completed_condition,
    _erp_as_incomplete_condition,
    _json_text_expr,
    _sales_delivery_expr,
    _sales_delivery_true_filter,
    erp_as_scope_condition,
)
from foms.services.erp_permissions import can_edit_erp, can_edit_erp_construction
from foms.services.orders.as_cycle_service import AS_IN_PROGRESS, AS_RECEIVED, cycle_status
from foms.services.orders.as_log import (
    AS_VERDICT_RESOLVED,
    AS_VERDICT_UNRESOLVED,
    current_as_cycle_id,
    current_as_round,
)
from foms.services.orders.as_round_visit import (  # noqa: F401  (옛 이름 그대로 다시 내보낸다)
    as_visit_date,
    round_visit_date,
)
from foms.services.orders.as_round_visit import current_cycle as _current_cycle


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


def as_visit_time(sd: dict | None) -> str:
    """방문 시간(``schedule.as_visit.time``). 없으면 빈 글."""
    schedule = (sd or {}).get("schedule") or {}
    visit = schedule.get("as_visit") if isinstance(schedule, dict) else None
    return str((visit or {}).get("time") or "").strip() if isinstance(visit, dict) else ""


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


class AsCompleteDenied(Exception):
    """담당이 아닌 기사가 AS 를 끝내려 했다 — 부르는 API 가 403 으로 바꾼다(글은 직원에게 그대로 보인다)."""


def as_complete_denial(sd: dict | None, user: Any) -> str:
    """이 사람이 이 AS 를 끝낼 수 없는 까닭(되면 빈 글) — 사장님 2026-12-23 "담당 기사와 사무실만".

    사무실(관리자 · 시공팀이 아닌 팀)은 언제든 된다. 시공팀은 그 건 AS 기사로 정해진 사람만 되고, 기사가 아직
    안 정해졌으면 아무도 안 된다. 방문 날은 보지 않는다(:func:`installer_verdict_denial` 과 다른 점).
    """
    if can_edit_erp(user) or not can_edit_erp_construction(user):
        return ""
    names = as_worker_names(sd)
    if not names:
        return "AS 기사가 아직 정해지지 않아 완료할 수 없습니다. 사무실에 알려 주세요."
    if not is_my_as(sd, user):
        return f"{', '.join(names)} 기사님 담당이라 완료할 수 없습니다. 담당이 바뀌었으면 사무실에 알려 주세요."
    return ""


def require_as_completer(sd: dict, user: Any) -> None:
    """AS 완료 저장 안(잠근 ``sd``)에서 부르는 담당 판정 — 안 되면 :class:`AsCompleteDenied`.

    열린 건일 때만 본다. 이미 끝났거나 AS 가 아닌 주문은 완료 명령이 원래 글(409)로 막는다.
    """
    if cycle_status(_current_cycle(sd)) not in (AS_RECEIVED, AS_IN_PROGRESS):
        return
    reason = as_complete_denial(sd, user)
    if reason:
        raise AsCompleteDenied(reason)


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
    if str(getattr(user, "team", "") or "").strip().upper() == "CONSTRUCTION":  # 기사님은 본인 AS 만(12-17) — 사무실은 모두
        rows = [r for r in rows if r["is_mine"]]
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
