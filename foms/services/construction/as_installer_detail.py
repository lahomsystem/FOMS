"""AS 담당 기사님 폰 AS 탭 — 상세 한 건 값(설계서 2026-12-16-as-installer-as-tab §3-2 · 시안 10판 649~925행).

라우트(``foms/web/cs/as_installer_page.py``)가 주문 한 건과 그 주문의 첨부(쿼리 1번)를 넘기면, 템플릿이 그대로 찍을
값을 만든다. 여기서는 DB 를 더 읽지 않는다(기준 일정 어긋남 한 번만 예외 — :func:`build_schedule_link_drift`).
서비스 레이어라 ``foms.api`` 를 import 하지 않는다(파일 주소 모양은 ``/api/files/view/<key>`` 를 직접 만든다).
"""
from __future__ import annotations

import datetime
from typing import Any

from foms.services.as_content_safety import sanitize_as_content_html
from foms.services.as_dashboard_display import build_schedule_link_drift
from foms.services.construction.as_board import (
    as_visit_time,
    as_worker_names,
    installer_verdict_denial,
    round_verdict,
    round_visit_date,
)
from foms.services.construction.drawing_glance import drawing_glance
from foms.services.construction_dashboard_display import _is_drawing_file_entry
from foms.services.datetime_kst import format_datetime_kst
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.list_thumb import mid_thumb_url
from foms.services.orders import as_drawing
from foms.services.orders.as_assignees import build_history_line
from foms.services.orders.as_availability import as_availability_label
from foms.services.orders.as_log import AS_VERDICT_LABELS, current_as_cycle_id, current_as_round, decorate_entry
from foms.services.shipment.main_installers import main_names

_DONE_TYPES = ("completion", "verdict")
_TL_LIMIT = 30
_AMPM = {"morning": "오전", "afternoon": "오후", "am": "오전", "pm": "오후"}


def _view_url(key: str) -> str:
    return f"/api/files/view/{key}"


def _md(value: Any) -> str:
    """``YYYY-MM-DD…`` → ``MM/DD``(시안 표기). 못 읽으면 빈 글."""
    text = str(value or "").strip()[:10]
    try:
        day = datetime.date.fromisoformat(text)
    except ValueError:
        return ""
    return f"{day.month:02d}/{day.day:02d}"


def _ts_md(ts: Any) -> str:
    return (format_datetime_kst(ts, "%m/%d") or "") if ts else ""


def _kor_md(value: Any) -> str:
    """``YYYY-MM-DD`` → ``12월 1일``."""
    text = str(value or "").strip()[:10]
    try:
        day = datetime.date.fromisoformat(text)
    except ValueError:
        return ""
    return f"{day.month}월 {day.day}일"


def _shipment(sd: dict) -> dict:
    ship = sd.get("shipment")
    return ship if isinstance(ship, dict) else {}


def _log_entries(sd: dict) -> list[dict]:
    items = _shipment(sd).get("as_log")
    return [e for e in items if isinstance(e, dict) and e.get("deleted") is not True] if isinstance(items, list) else []


def _round_of(entry: dict) -> int:
    raw = entry.get("round")
    return raw if isinstance(raw, int) and raw >= 1 else 1


def _availability(sd: dict) -> dict | None:
    sched = sd.get("schedule")
    visit = (sched or {}).get("as_visit") if isinstance(sched, dict) else None
    avail = (visit or {}).get("availability") if isinstance(visit, dict) else None
    return avail if isinstance(avail, dict) and avail else None


def _visit_text(visit: str, time_text: str, avail: dict | None, today: str) -> str:
    """일정 칸 '방문' 글 — 오늘이면 '오늘 10:00', 아니면 '12/18 10:00', 날짜가 없으면 '미정'."""
    if not visit:
        return "미정"
    when = time_text or _AMPM.get(str((avail or {}).get("time") or "").lower(), "")
    head = "오늘" if visit == today else _md(visit)
    return f"{head} {when}".strip()


def _badge(round_no: int, visit: str, done: bool, today: str) -> dict:
    head = f"{round_no}회차 AS · "
    if done:
        return {"kind": "done", "text": head + "끝남"}
    if not visit:
        return {"kind": "plan", "text": head + "날짜 미정"}
    if visit < today:
        return {"kind": "late", "text": head + "방문일 지남"}
    return {"kind": "today", "text": head + "방문 예정"}


def _drift_text(sd: dict, db: Any, viewer: Any) -> str:
    """기준 일정(출고)과 AS 방문일이 어긋났을 때 한 줄. 링크가 없으면 조회하지 않는다."""
    drift = build_schedule_link_drift(sd, db, viewer=viewer) if db is not None else {}
    if not isinstance(drift, dict) or drift.get("state") not in ("ref_moved", "both_moved"):
        return ""
    md = drift.get("ref_current_date_md") or ""
    return f"출고 일정에는 {md}로 잡혀 있어요. 어느 날 가는지 사무실에 물어보세요." if md else ""


def _tile(att: Any, kind: str, label: str) -> dict:
    key = str(att.storage_key or "")
    is_video = str(att.file_type or "") == "video"
    thumb = None if is_video else (mid_thumb_url(key) or (_view_url(att.thumbnail_key) if att.thumbnail_key else _view_url(key)))
    return {"kind": kind, "label": "영상" if is_video else label, "video": is_video,
            "href": _view_url(key), "thumb": thumb, "name": att.filename or ""}


def _photo_tabs(sd: dict, attachments: list, log_by_id: dict, round_no: int, cycle_id: Any,
                received_md: str, built_md: str) -> dict:
    """사진 세 칸 — AS 사진(이번 회차 접수) · 지난 AS 완료 사진(기사 완료 · 판정 때) · 시공 사진.

    사무실이 '도면'으로 올린 AS 첨부(``as_kind='drawing'``)는 사진 칸에서 빼 ``office_dw`` 로 따로 돌려준다.
    """
    cust, done, cons, office_dw = [], [], [], []
    done_entry = None
    for att in attachments:
        if not getattr(att, "storage_key", None):
            continue
        if att.category == "as" and getattr(att, "as_kind", None) == "drawing" and str(att.file_type or "image") != "video":
            tile = _tile(att, "dw", "도면")
            office_dw.append({"cap": "사무실이 올린 AS 도면", "href": tile["href"], "src": tile["thumb"] or tile["href"]})
            continue
        if att.category == "construction":
            if str(att.file_type or "image") in ("image", "video"):
                cons.append(_tile(att, "cons", "시공"))
            continue
        entry = log_by_id.get(str(att.as_log_id)) if att.as_log_id else None
        if entry is not None and entry.get("type") in _DONE_TYPES:
            done.append(_tile(att, "done", "완료"))
            done_entry = entry
        elif entry is None or (_round_of(entry) == round_no and entry.get("cycle_id") == cycle_id):
            cust.append(_tile(att, "cust", "고객"))
    if round_no >= 2:
        cust_src = f"이번 AS 사진 · {received_md} 접수" if received_md else "이번 AS 사진"
    else:
        cust_src = f"접수 때 올린 사진 · {received_md} 접수 때 올림" if received_md else "접수 때 올린 사진"
    done_src = ""
    if done_entry is not None:
        who = str(done_entry.get("by") or "").strip()
        done_src = (f"지난 AS({_round_of(done_entry)}회차) 완료 때 기사님이 올린 사진 · "
                    f"{_ts_md(done_entry.get('ts'))} {who}").rstrip()
    return {
        "office_dw": office_dw,
        "cust": {"items": cust, "src": cust_src, "empty": "올린 사진이 없습니다."},
        "done": {"items": done, "src": done_src,
                 "empty": "이번이 첫 AS 라 지난 AS 완료 사진은 없습니다." if round_no <= 1 and not _has_past_as(sd)
                 else "지난 AS 완료 사진이 없습니다."},
        "cons": {"items": cons, "src": f"시공 끝난 날 기사님이 올린 사진 · {built_md}" if built_md
                 else "시공 끝난 날 기사님이 올린 사진", "empty": "시공 사진이 없습니다."},
    }


def _as_drawings(sd: dict, office_items: list | None = None) -> dict:
    """AS 도면 칸 — 사무실이 올린 AS 도면(맨 앞) + 그만두지 않은 차수의 그림 + 가장 최근 부탁 글."""
    items, req = list(office_items or []), None
    for rnd in as_drawing.rounds(sd):
        if rnd.get("status") == as_drawing.STATUS_CANCELLED:
            continue
        no = as_drawing.round_no(sd, rnd)
        confirmed = _ts_md(rnd.get("confirmed_at"))
        cap = f"{no}차 AS 도면 · " + (f"확정 {confirmed}" if confirmed else "아직 확정 전")
        for f in rnd.get("files") or []:
            key = str((f or {}).get("key") or "").strip() if isinstance(f, dict) else ""
            if key:
                items.append({"cap": cap, "href": _view_url(key), "src": mid_thumb_url(key) or _view_url(key)})
        memo = str(rnd.get("memo") or "").strip()
        if memo:
            who = str(rnd.get("opened_by_name") or "").strip()
            req = {"head": f"{who} {_ts_md(rnd.get('opened_at'))}".strip(), "text": memo}
    has_round = any(r.get("status") != as_drawing.STATUS_CANCELLED for r in as_drawing.rounds(sd))
    empty = ("도면팀이 AS 도면을 그리고 있습니다." if has_round
             else "이 AS 는 도면팀에 AS 도면을 부탁하지 않았습니다.")
    return {"items": items, "req": req, "empty": empty,
            "src": "도면팀이 이번 AS 에 맞춰 그린 도면 · 원래 도면과 따로입니다"}


def _orig_drawings(sd: dict, today: datetime.date) -> dict:
    files = [f for f in resolve_final_drawing_files(sd) if _is_drawing_file_entry(f)]
    items = [{"cap": f"{i}번 도면", "href": _view_url(f["key"]), "src": mid_thumb_url(f["key"]) or _view_url(f["key"])}
             for i, f in enumerate(files, start=1)]
    date = str(drawing_glance(sd, today=today).get("date") or "")
    return {"items": items, "src": f"처음 시공 때 최종 도면 · {date} 확정" if date else "처음 시공 때 최종 도면",
            "empty": "원래 도면이 없습니다."}


def _rounds_table(entries: list[dict], round_no: int, cycle_id: Any, received_md: str) -> list[dict]:
    """AS 회차 표 줄(이번 건만) — 접수 · 완료 · 결과."""
    rows = []
    mine = [e for e in entries if e.get("cycle_id") == cycle_id or cycle_id is None]
    for no in range(1, round_no + 1):
        part = [e for e in mine if _round_of(e) == no]
        rec = next((e for e in part if e.get("type") == "reception"), None)
        verdict = next((e for e in reversed(part) if e.get("type") == "verdict"), None)
        finish = verdict or next((e for e in reversed(part) if e.get("type") == "completion"), None)
        label = AS_VERDICT_LABELS.get((verdict or {}).get("verdict"), "")
        kind = "ok" if label == "완결" else ("ng" if label == "미결" else "")
        if not label:
            label, kind = ("지금", "now") if no == round_no else ("-", "")
        rows.append({"no": no, "received": _ts_md((rec or {}).get("ts")) or (received_md if no == 1 else "-"),
                     "done": _ts_md((finish or {}).get("ts")) or "-", "result": label, "kind": kind})
    return rows


def _timeline(entries: list[dict]) -> list[dict]:
    """AS 기록 — 최근 것이 위, 30줄까지."""
    out = []
    for entry in reversed(entries):
        if entry.get("legacy") is True:
            continue
        etype, text = entry.get("type"), str(entry.get("text") or "").strip()
        if etype == "verdict":
            label = AS_VERDICT_LABELS.get(entry.get("verdict"), "판정")
            kind, body = "k-done", f"{label} — {text}" if text else label
        elif etype == "completion":  # 폰 [미결] 기록은 'AS 완료'가 아니라 다녀온 기록(decorate_entry 와 같은 이름)
            head = decorate_entry(entry).get("type_label") or "AS 완료"
            kind, body = "k-done", f"{head} — {text}" if text else head
        elif etype == "reception":
            kind, body = "k-in", f"AS 접수({_round_of(entry)}회차) — {text}" if text else "AS 접수"
        else:
            kind, body = ("k-dw" if "도면" in text else "k-in"), text
        if not body:
            continue
        body = sanitize_as_content_html(body)  # 저장 때 정리된 HTML — 템플릿이 |safe 로 찍는다(사무실 AS 화면과 같은 길)
        out.append({"kind": kind, "when": format_datetime_kst(entry.get("ts"), "%m/%d %H:%M") or "",
                    "who": str(entry.get("by") or "").strip(), "text": body})
        if len(out) >= _TL_LIMIT:
            break
    return out


def _foot(sd: dict, user: Any, today: str, done: bool) -> dict:
    verdict = round_verdict(sd)
    if verdict is not None:
        label = AS_VERDICT_LABELS.get(verdict.get("verdict"), "")
        return {"can_verdict": False, "note": f"이번 회차는 {label}로 정했습니다."}
    if done:
        return {"can_verdict": False, "note": "끝난 AS 입니다."}
    denial = installer_verdict_denial(sd, user, today)
    return {"can_verdict": not denial, "note": denial}


def _billing(sd: dict) -> dict:
    billing = _shipment(sd).get("as_billing")
    kind = str((billing or {}).get("type") or "free").lower() if isinstance(billing, dict) else "free"
    return {"free": {"kind": "free", "text": "무상"}, "paid": {"kind": "paid", "text": "유상"}}.get(
        kind, {"kind": "plan", "text": "미정"})


def _has_past_as(sd: dict) -> bool:
    """지금 건 말고 지난 AS 접수가 있는가 — 회차 숫자는 새로 접수하면 1 부터라 회차만 봐서는 모른다."""
    lifecycle = sd.get("as_lifecycle")
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    return isinstance(cycles, list) and sum(isinstance(c, dict) for c in cycles) > 1


def _main_and_history(sd: dict) -> dict:
    """본 시공자와 시공자 이력 한 줄 — AS 차수가 하나도 없으면 빈 값(화면이 아무것도 더하지 않는다)."""
    lifecycle = sd.get("as_lifecycle")
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    if not isinstance(cycles, list) or not any(isinstance(c, dict) for c in cycles):
        return {"main": "", "history": ""}
    return {"main": ", ".join(main_names(sd)) or "미정", "history": build_history_line(sd)}


def build_installer_detail(order: Any, user: Any, today: datetime.date, attachments: list | None = None, *,
                           db: Any = None) -> dict:
    """상세 한 건 값.

    Args:
        order: AS 주문(``apply_erp_display_fields_to_orders`` 를 거친 것 — 전화 · 주소 · 발주처 · 영업 담당 · 제품).
        user: 보는 사람(완결 · 미결 단추 판정).
        today: 오늘(KST).
        attachments: 그 주문의 ``category in ('as', 'construction')`` 첨부(정렬된 것).
        db: 기준 일정 어긋남 한 줄을 읽을 세션(없으면 그 줄을 뺀다).
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    today_s = today.isoformat()
    round_no, cycle_id = current_as_round(sd), current_as_cycle_id(sd)
    entries = _log_entries(sd)
    visit, time_text, avail = round_visit_date(sd), as_visit_time(sd), _availability(sd)
    done = bool(str(getattr(order, "as_completed_date", "") or "").strip())
    received_md = _md(getattr(order, "as_received_date", None))
    built = getattr(order, "scheduled_date", None)
    workers = as_worker_names(sd)
    photos = _photo_tabs(sd, attachments or [], {str(e.get("id")): e for e in entries if e.get("id")},
                         round_no, cycle_id, received_md, _md(built))
    asdw, orig = _as_drawings(sd, photos["office_dw"]), _orig_drawings(sd, today)
    tabs = [("cust", "AS 사진", len(photos["cust"]["items"])), ("asdw", "AS 도면", len(asdw["items"])),
            ("done", "지난 AS 완료 사진", len(photos["done"]["items"])), ("orig", "원래 도면", len(orig["items"])),
            ("cons", "시공 사진", len(photos["cons"]["items"]))]
    address = str(getattr(order, "address", "") or "").strip()
    return {
        "order_id": order.id,
        "name": str(getattr(order, "customer_name", "") or "").strip() or "이름 없음",
        "round": round_no,
        "badge": _badge(round_no, visit, done, today_s),
        "received_md": received_md or "-",
        "visit_text": _visit_text(visit, time_text, avail, today_s),
        "done_md": _md(getattr(order, "as_completed_date", None)) or "-",
        "avail": as_availability_label(avail).replace("·", " · "),
        "workers": ", ".join(workers) or "미정",
        "as_main": _main_and_history(sd),
        "drift": _drift_text(sd, db, user),
        "content_html": sanitize_as_content_html(_shipment(sd).get("as_content")),
        "tabs": [{"key": k, "label": label, "count": n} for k, label, n in tabs],
        "first_tab": "asdw" if asdw["items"] else "cust",
        "photos": photos, "asdw": asdw, "orig": orig,
        "built": {"date": _kor_md(built) or "-", "workers": ", ".join(main_names(sd)) or "-",
                  "product": str(getattr(order, "product", "") or "").strip() or "-"},
        "rounds": _rounds_table(entries, round_no, cycle_id, received_md) if round_no >= 2 else [],
        "first_as": not _has_past_as(sd),
        "timeline": _timeline(entries),
        "customer": {"phone": str(getattr(order, "phone", "") or "").strip(), "address": address,
                     "orderer": str(getattr(order, "orderer_name", "") or "").strip() or "-",
                     "manager": str(getattr(order, "manager_name", "") or "").strip() or "-",
                     "visit_way": "영업 담당이 전달" if _shipment(sd).get("sales_delivery") is True else "기사님이 방문",
                     "billing": _billing(sd)},
        "foot": _foot(sd, user, today_s, done),
        "map_query": address,
    }
