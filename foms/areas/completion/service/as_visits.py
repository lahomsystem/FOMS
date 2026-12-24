"""완료 화면의 AS 방문 줄을 만든다. 판정 기록(as_log 의 verdict) 한 건이 한 줄이다.

판정이 없는 회차는 기사 완료 기록이 한 줄이 된다. 사무실이 완료일만 적어 끝낸 AS 는 as_log 에 남는 것이 없어서,
끝난 차수(``as_lifecycle.cycles``)의 완료일로 줄을 만든다. 날짜는 한국 날짜다. AS 이력이 있는 주문만 색인
(``Order.as_axis_status``)으로 골라 필요한 JSON 경로만 읽는다.
"""
from __future__ import annotations

import datetime
import json
import logging
from typing import Any

from sqlalchemy import literal, or_
from sqlalchemy.dialects.postgresql import JSONB

from foms.areas.completion.service import feed
from foms.core.clock import format_datetime_kst
from foms.services.as_content_safety import as_content_html_to_text, combined_as_content_text
from foms.services.erp_display import _ensure_dict
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_assignees import cycle_assignee_names, last_assigned_names
from foms.services.orders.as_cycle_status import AS_COMPLETED, cycle_status
from foms.services.orders.as_no_visit_policy import NO_VISIT_KEY
from foms.services.orders.manager_names import manager_label_from_parties
from models import Order, OrderAttachment

__all__ = [
    "VERDICT_TYPE",
    "COMPLETION_TYPE",
    "NAME_JOIN",
    "DONE_VERDICT",
    "CYCLE_DONE_TYPE",
    "as_log_entries",
    "kst_parts",
    "visit_installer",
    "completion_ids_for_round",
    "installer_note",
    "can_see_visit",
    "visit_entries",
    "cycle_done_entries",
    "cycle_workers",
    "cycle_content",
    "verdict_visit_day",
    "build_visit_row",
    "photo_fields",
    "attach_photos",
    "in_period",
    "parse_json",
    "load_as_visits",
]

logger = logging.getLogger(__name__)

VERDICT_TYPE = "verdict"
COMPLETION_TYPE = "completion"
NAME_JOIN = " · "  # 한 건에 여럿이 나간 줄의 이름 사이
DONE_VERDICT = "done"  # 판정 없이 기사가 [AS 처리 완료]로 끝낸 방문
CYCLE_DONE_TYPE = "cycle_done"  # 끝난 차수의 완료일로 만든 줄(as_log 에는 없는 종류)
_VERDICT_PROBE = literal([{"type": VERDICT_TYPE}], type_=JSONB)  # as_log 안에 판정 기록이 있는지 묻는 조각
_COMPLETION_PROBE = literal([{"type": COMPLETION_TYPE}], type_=JSONB)  # 기사 완료 기록이 있는지 묻는 조각

# 완료로 넘어간 적이 있는 차수가 든 주문인지 묻는 조각(지금 상태 · 날짜는 파이썬이 다시 본다)
_CYCLE_DONE_PROBE = literal([{"transitions": [{"to": AS_COMPLETED}]}], type_=JSONB)


def as_log_entries(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """``shipment.as_log`` 에서 지워지지 않은 항목만 돌려준다."""
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    log = shipment.get("as_log") if isinstance(shipment, dict) else None
    if not isinstance(log, list):
        return []
    return [e for e in log if isinstance(e, dict) and not e.get("deleted")]


def _plain(html: Any) -> str:
    """기록 글(정리된 HTML)을 한 줄 글로 바꾼다."""
    text = str(html or "")
    if not text:
        return ""
    try:
        return as_content_html_to_text(text, already_sanitized=True).strip()
    except Exception:  # 글 변환 실패가 목록 전체를 막지 않게
        logger.warning("completion_as_visits: AS 글 변환 실패", exc_info=True)
        return text.strip()


def kst_parts(ts: Any) -> tuple[str, str]:
    """UTC 시각 → (KST 날짜 ``YYYY-MM-DD``, KST 시각 ``HH:MM``). 못 읽으면 빈 글."""
    day = format_datetime_kst(ts, "%Y-%m-%d") or ""
    clock = format_datetime_kst(ts, "%H:%M") or ""
    if day in ("-", "None"):
        return "", ""
    return day, clock


def visit_installer(entries: list[dict[str, Any]], round_no: int, workers: list[str]) -> str:
    """그 회차 기사 이름: 그 회차 completion 항목의 ``by`` → 현재 시공 기사 첫 사람 → 빈 글."""
    for e in entries:
        if e.get("type") == COMPLETION_TYPE and e.get("round") == round_no and e.get("by"):
            return str(e["by"])
    return str(workers[0]) if workers else ""


def completion_ids_for_round(entries: list[dict[str, Any]], round_no: int) -> list[str]:
    """그 회차 기사 완료 기록의 id 들(사진이 ``as_log_id`` 로 묶인다)."""
    return [str(e["id"]) for e in entries
            if e.get("type") == COMPLETION_TYPE and e.get("round") == round_no and e.get("id")]


def installer_note(entries: list[dict[str, Any]], round_no: int, verdict_entry: dict[str, Any]) -> str:
    """기사님이 남긴 말: 그 회차 completion 글 → 없으면 판정 글."""
    for e in reversed(entries):
        if e.get("type") == COMPLETION_TYPE and e.get("round") == round_no:
            text = _plain(e.get("text"))
            if text:
                return text
    return _plain(verdict_entry.get("text"))


def can_see_visit(user: Any, order: Any, installer: str) -> bool:
    """자기 것만 규칙은 시공팀 · 영업에만 있다: 관리자 화면과 AS 담당 계정은 전부, 그 밖은 AS 기사 본인 또는 영업 담당만."""
    if user is None:
        return False
    if getattr(user, "as_installer", None) is True or feed.completion_view_for(user) == feed.VIEW_BOSS:
        return True
    mine = {str(getattr(user, a, "") or "").strip().lower() for a in ("name", "username")} - {""}
    if any(name.strip().lower() in mine for name in installer.split(NAME_JOIN) if name.strip()):
        return True
    return bool(is_order_related_to_user(order, user, scope="sales"))


def visit_entries(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """줄이 될 기록: 판정 기록 전부 + 판정이 없는 회차의 마지막 기사 완료 기록(판정 값 ``done`` 을 단 사본).

    기사가 [AS 처리 완료]로 끝낸 방문은 사무실 판정이 없어도 그날 한 일이다 — 다음 AS 가 접수돼도 줄이 남는다.
    같은 회차에 판정이 있으면 판정 하나만 줄이 된다. 회차 숫자는 미결 판정 때만 오르므로, 완료로 끝난 뒤 새로 접수한
    AS 도 같은 숫자를 쓴다 — 접수 건(``cycle_id``)까지 같아야 같은 방문이다.
    """
    live = [e for e in entries if isinstance(e, dict) and not e.get("deleted")]
    verdicts = [e for e in live if e.get("type") == VERDICT_TYPE]
    last_done: dict[Any, dict[str, Any]] = {}
    for e in live:
        if e.get("type") == COMPLETION_TYPE and not any(
                v.get("round") == e.get("round") and _same_cycle(v, e) for v in verdicts):
            last_done[(e.get("cycle_id"), e.get("round"))] = e
    return verdicts + [dict(e, verdict=DONE_VERDICT) for e in last_done.values()]


def _same_cycle(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """두 기록이 같은 접수 건인가 — 건 번호가 없는 옛 기록은 가릴 수 없어 같다고 본다."""
    return not a.get("cycle_id") or not b.get("cycle_id") or a["cycle_id"] == b["cycle_id"]


def cycle_done_entries(entries: list[dict[str, Any]], cycles: Any, order_status: Any) -> list[dict[str, Any]]:
    """사무실이 완료일만 적어 끝낸 차수 → 줄이 될 기록(판정 값 ``done``).

    빼는 것: 방문 없이 종료한 건 · 같은 건의 완결 판정이나 기사 완료 기록이 이미 줄이 되는 건 · 지금 AS 완료 상태인
    주문의 마지막 건(주문 줄이 그 완료일에 이미 보인다). 취소한 접수는 ``cycles`` 에 없다.
    """
    if not isinstance(cycles, list):
        return []
    shown = [(e, verdict_visit_day(e)) for e in visit_entries(entries) if e.get("verdict") in ("resolved", DONE_VERDICT)]
    out: list[dict[str, Any]] = []
    for index, cycle in enumerate(cycles):
        if not isinstance(cycle, dict) or cycle_status(cycle) != AS_COMPLETED or cycle.get(NO_VISIT_KEY):
            continue
        day = _iso_day(cycle.get("completed_date"))
        if not day or (index == len(cycles) - 1 and str(order_status or "") == "AS_COMPLETED"):
            continue
        cycle_id = cycle.get("cycle_id")
        start = _iso_day(cycle.get("received_date"))
        if any(e.get("cycle_id") == cycle_id if e.get("cycle_id") else start <= seen <= day for e, seen in shown if seen):
            continue
        unresolved = sum(1 for e in visit_entries(entries)
                         if e.get("verdict") == "unresolved" and verdict_visit_day(e) <= day)
        out.append({"id": f"cycle-{cycle_id or index}", "type": CYCLE_DONE_TYPE, "verdict": DONE_VERDICT, "day": day,
                    "cycle_id": cycle_id, "round": 1 + unresolved})
    return out


def _iso_day(value: Any) -> str:
    """``YYYY-MM-DD…`` 글의 날짜. 날짜가 아니면 빈 글."""
    try:
        return datetime.date.fromisoformat(str(value or "")[:10]).isoformat()
    except ValueError:
        return ""


def cycle_workers(sd: dict[str, Any], cycle_id: Any, workers: list[str]) -> list[str]:
    """그 접수 건에 나간 기사 — 지난 건이면 그 건에 적힌 마지막 기사, 지금 건이거나 모르면 지금 시공자 칸."""
    lifecycle = sd.get("as_lifecycle") if isinstance(sd.get("as_lifecycle"), dict) else {}
    cycles = lifecycle.get("cycles") if isinstance(lifecycle.get("cycles"), list) else []
    if not cycle_id or cycle_id == lifecycle.get("current_cycle_id"):
        return workers
    cycle = next((c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == cycle_id), None)
    if cycle is None:
        return workers
    return last_assigned_names(cycle) or cycle_assignee_names(sd, cycle)


def cycle_content(order: Any, sd: dict[str, Any], entries: list[dict[str, Any]], cycle_id: Any) -> str:
    """그 접수 건의 AS 내용 — 지난 건이면 그 건 접수 기록(고친 글) → 접수 때 글, 지금 건이거나 모르면 지금 AS 글.

    ``shipment.as_content`` 는 다시 접수할 때마다 새 글로 덮인다. 지난 건에 적힌 글이 없으면 다음 건 글을 빌리지 않고 비운다.
    """
    lifecycle = sd.get("as_lifecycle") if isinstance(sd.get("as_lifecycle"), dict) else {}
    cycles = lifecycle.get("cycles") if isinstance(lifecycle.get("cycles"), list) else []
    cycle = next((c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == cycle_id), None)
    if not cycle_id or cycle is None or cycle_id == lifecycle.get("current_cycle_id"):
        return str(combined_as_content_text(sd, notes_fallback=getattr(order, "notes", None)) or "").strip()
    for e in reversed(entries):
        if e.get("type") == "reception" and e.get("cycle_id") == cycle_id:
            text = _plain(e.get("text"))
            if text:
                return text
    return _plain(cycle.get("initial_content"))


def verdict_visit_day(verdict_entry: dict[str, Any]) -> str:
    """판정 기록이 줄이 될 수 있으면 그 KST 날짜, 아니면 빈 글(판정 값 · 시각을 본다)."""
    if verdict_entry.get("verdict") not in ("resolved", "unresolved", DONE_VERDICT):
        return ""
    if verdict_entry.get("type") == CYCLE_DONE_TYPE:
        return str(verdict_entry.get("day") or "")
    return kst_parts(verdict_entry.get("ts"))[0]


def build_visit_row(order: Any, sd: dict[str, Any], entries: list[dict[str, Any]], verdict_entry: dict[str, Any],
                    workers: list[str]) -> dict[str, Any] | None:
    """판정 기록 하나 → 완료 탭 한 줄(사진은 나중에 채운다)."""
    if not verdict_visit_day(verdict_entry):
        return None
    verdict = verdict_entry.get("verdict")
    day, clock = verdict_visit_day(verdict_entry), kst_parts(verdict_entry.get("ts"))[1] if verdict_entry.get("ts") else ""
    entries = [e for e in entries if _same_cycle(e, verdict_entry)]
    workers = cycle_workers(sd, verdict_entry.get("cycle_id"), workers)
    try:
        round_no = int(verdict_entry.get("round") or 1)
    except (TypeError, ValueError):
        round_no = 1
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    return {
        "id": f"asv-{order.id}-{verdict_entry.get('id') or day}",
        "order_id": order.id,
        "customer_name": str(customer.get("name") or order.customer_name or ""),
        "order_no": f"#{order.id}",
        "round": round_no,
        "verdict": verdict,
        "visit_date": day,
        "visit_time": clock,
        "installer": (NAME_JOIN.join(workers) if verdict_entry.get("type") == CYCLE_DONE_TYPE
                      else visit_installer(entries, round_no, workers)),
        "installer_note": installer_note(entries, round_no, verdict_entry),
        "as_content": cycle_content(order, sd, entries, verdict_entry.get("cycle_id")),
        "manager_name": manager_label_from_parties(parties) or "",
        "next_round": round_no + 1 if verdict == "unresolved" else None,
        "photo_count": 0,
        "photos": [],
        "_completion_ids": completion_ids_for_round(entries, round_no),
    }


def in_period(day: str, period: str, today: datetime.date) -> bool:
    """recent = 최근 30일, older = 그 이전, 빈 값 = 전부(완료 목록과 같은 기준)."""
    cutoff = feed.recent_cutoff_iso(today)
    if period == "recent":
        return day >= cutoff
    if period == "older":
        return day < cutoff
    return True


def photo_fields(photos: list[Any], view_url: Any) -> dict[str, Any]:
    """줄에 싣는 사진 장수와 사진 목록(크게 보는 주소 · 작은 그림 주소)."""
    return {"photo_count": len(photos),
            "photos": [{"id": a.id, "view_url": view_url(a.storage_key), "small_url": list_thumb_url(a.storage_key)}
                       for a in photos]}


def attach_photos(db: Any, rows: list[dict[str, Any]], view_url: Any) -> None:
    """방문 줄마다 그 회차 기사 완료 기록에 묶인 AS 사진을 채운다(주문 묶음 한 번 조회)."""
    order_ids = sorted({r["order_id"] for r in rows if r["_completion_ids"]})
    if not order_ids:
        return
    atts = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id.in_(order_ids), OrderAttachment.category == "as",
                    OrderAttachment.as_log_id.isnot(None), OrderAttachment.deleted_at.is_(None))
            .order_by(OrderAttachment.id.asc()).all())
    by_log: dict[tuple[int, str], list[Any]] = {}
    for a in atts:
        by_log.setdefault((a.order_id, str(a.as_log_id)), []).append(a)
    for r in rows:
        photos = [a for lid in r["_completion_ids"] for a in by_log.get((r["order_id"], lid), [])]
        r.update(photo_fields(photos, view_url))


def _with_records_only(db: Any, query: Any, prefilter: bool) -> Any:
    """PostgreSQL 에서는 줄이 될 기록이 든 주문만 DB 가 먼저 거른다.

    느슨한 조건이다. 지운 기록 · 판정 값 · 날짜 · 기간은 파이썬 판정이 그대로 맡는다(줄이 되려면 type 이 "verdict" 나
    "completion" 인 기록이나 끝난 차수가 있어야 하므로 더 좁지 않다).
    """
    if not (prefilter and db.get_bind().dialect.name == "postgresql"):
        return query
    log_col = Order.structured_data["shipment"]["as_log"]
    return query.filter(or_(log_col.op("@>")(_VERDICT_PROBE), log_col.op("@>")(_COMPLETION_PROBE),
                            Order.structured_data["as_lifecycle"]["cycles"].op("@>")(_CYCLE_DONE_PROBE)))


def load_as_visits(db: Any, user: Any, *, today: datetime.date, period: str = "", scope_filter: Any = None,
                   focus_order_id: int | None = None, query_text: str = "", view_url: Any = None,
                   prefilter: bool = True) -> list[dict[str, Any]]:
    """기간 안의 AS 판정 기록을 줄로 만든다(날짜 늦은 순). ``scope_filter(query)`` 는 사람 · 협력사 범위."""
    q = db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True), Order.as_axis_status.isnot(None))
    if scope_filter is not None:
        q = scope_filter(q)
    if focus_order_id:
        q = q.filter(Order.id == focus_order_id)
    q = _with_records_only(db, q, prefilter)
    slim = q.with_entities(Order.id, Order.status, Order.structured_data["shipment"]["as_log"],
                           Order.structured_data["as_lifecycle"]["cycles"]).all()
    # 줄이 되는 조건(판정 값 · 완료일 · 기간)은 모두 as_log 와 차수 목록 안에 있다. 기간에 줄이 생길 주문만 통째로 읽어,
    # 판정 기록이 해마다 쌓여도 "최근 30일" 화면이 읽는 양이 늘지 않게 한다.
    hit_ids = [oid for oid, status, log, cycles in slim if _has_line_in_period(log, cycles, status, period, today)]
    if not hit_ids:
        return []
    orders = db.query(Order).filter(Order.id.in_(hit_ids)).all()
    rows: list[dict[str, Any]] = []
    needle = (query_text or "").strip().lower()
    for order in orders:
        sd = _ensure_dict(order.structured_data)
        entries = as_log_entries(sd)
        workers = [str(w) for w in (sd.get("shipment") or {}).get("construction_workers") or [] if w]
        cycles = (sd.get("as_lifecycle") or {}).get("cycles")
        for e in visit_entries(entries) + cycle_done_entries(entries, cycles, order.status):
            row = build_visit_row(order, sd, entries, e, workers)
            if not row or not in_period(row["visit_date"], period, today):
                continue
            if not can_see_visit(user, order, row["installer"]):
                continue
            if needle and needle not in f"{row['customer_name']} {order.id}".lower():
                continue
            rows.append(row)
    attach_photos(db, rows, view_url or (lambda key: key))
    for r in rows:
        r.pop("_completion_ids", None)
    rows.sort(key=lambda r: (r["visit_date"], r["visit_time"], r["id"]), reverse=True)
    return rows


def _has_line_in_period(log: Any, cycles: Any, status: Any, period: str, today: datetime.date) -> bool:
    """JSON 경로 결과에 그 기간의 줄이 될 기록이 있는지(``load_as_visits`` 의 줄 조건과 같다)."""
    log, cycles = (parse_json(v) if isinstance(v, str) else v for v in (log, cycles))
    log = log if isinstance(log, list) else []
    for e in visit_entries(log) + cycle_done_entries(log, cycles, status):
        day = verdict_visit_day(e)
        if day and in_period(day, period, today):
            return True
    return False


def parse_json(raw: str) -> Any:
    """문자열 JSON 을 읽는다. 못 읽으면 None."""
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None
