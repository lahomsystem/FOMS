"""요청 서랍의 줄의 규칙."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, Iterable, Mapping, Optional
from urllib.parse import quote

from foms.areas.drawing_as.service import drawing as as_drawing
from foms.areas.drawing_base.service.confirm_drawing_gate import normalize_stage_code
from foms.areas.drawing_base.service.factory import DRAWING_FIX_KEY
from foms.areas.drawing_base.service.fix import REQUEST_OPEN, request_checked
from foms.areas.drawing_confirm.service.revision_files import is_revision_reference_key
from foms.areas.drawing_fix.service.requests import STATE_REJECTED, VIA_STAGE_EXIT, numbers_label
from foms.services.common.business_calendar import business_days_until
from foms.services.datetime_kst import md_hm, parse_datetime_utc
from foms.services.files.list_thumb import list_thumb_url
from foms.services.notifications.type_catalog import DRAWING_DATE_CHANGED as T_DATE
from foms.services.orders import remake_state
from foms.services.orders.erp_policy_permissions import get_assignee_ids

PAIR_WINDOW_SECONDS = 120.0
STAGE_CLOSED_TEXT = "주문 단계 변경으로 수정불가"  # 요청 카드(drawing_fix_requests_view)와 같은 글
T_URGENT = "URGENT_MENTION"
T_FACTORY = "DRAWING_FACTORY_REQUEST"
T_REVISION = "DRAWING_REVISION"
T_CANCELLED = "DRAWING_REVISION_CANCELLED"
T_CONFIRMED = "DRAWING_CUSTOMER_CONFIRMED"
T_ORDER_CHANGED = "ERP_ORDER_CHANGED"
T_AS = ("AS_DRAWING_REQUEST", "AS_DRAWING_REVISION")
T_DEADLINE = ("DRAWING_DEADLINE_DUE", "DRAWING_HANDOFF_DUE")
T_REMAKE = "REMAKE_REGISTERED"  # 재시공 접수("요청 알림에 재시공건도 받을 수 있게")

#: 서랍이 읽는 알림 — 요청만("주문 내용 변경 이런 잡스러운건 다 빼고, 수정 요청 등만" → 긴급 · AS 도 남김).
#: 주문 내용 변경(T_ORDER_CHANGED) · 고객컨펌 완료(T_CONFIRMED) · 마감(T_DEADLINE)은 읽지 않는다.
TYPES: tuple[str, ...] = (T_URGENT, T_FACTORY, T_REVISION, T_CANCELLED, *T_AS, T_REMAKE, T_DATE)

#: 주문 기록에서 읽는 JSONB 조각(쿼리 2 — 통째로 읽지 않는다).
#: 마지막 셋은 AS 방문일을 읽는 데 쓴다(``as_round_visit.round_visit_date``).
SD_PIECES: tuple[Any, ...] = ("drawing_transfer_history", DRAWING_FIX_KEY, "assignments", "drawing_assignees",
                              as_drawing.AS_DRAWING_KEY, "remake", ("schedule", "as_visit"), ("shipment", "as_log"),
                              "as_lifecycle")
PARTNER_TAIL = "(협력사)"
#: 알림 종류만으로 정해지는 갈래. 여기 없는 종류는 영업 요청으로 본다.
_SOURCES = {T_URGENT: "urgent", T_REMAKE: "remake", T_FACTORY: "factory", **dict.fromkeys(T_DEADLINE, "deadline"),
            **dict.fromkeys(T_AS, "as")}
_UNFINISHED = ("open", "new")

#: 재시공에서 도면팀 몫이 남은 상태(작업실 상세의 재시공 카드가 뜨는 상태와 같다 — workbench_board.remake_card_view).
_REMAKE_OPEN = (remake_state.RECEIVED, remake_state.DRAWING_FIX)


def utc_seconds(value: Any) -> Optional[float]:
    """UTC 시각(naive datetime · '...Z' · '%Y-%m-%d %H:%M:%S') → 초. 못 읽으면 None."""
    try:
        dt = parse_datetime_utc(value)
    except (TypeError, ValueError):
        return None
    return dt.timestamp() if dt else None


def int_or_none(value: Any) -> Optional[int]:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def utc_text(value: Any) -> str:
    dt = parse_datetime_utc(value)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ") if dt else ""


def _checked_line(name: Any, at: Any) -> list[str]:
    parts = [str(name or "").strip(), md_hm(at)]
    return ["ok", "✓ " + " · ".join(p for p in parts if p)]


def note_line(*parts: Any) -> list[str]:
    return ["note", " · ".join(str(p).strip() for p in parts if str(p or "").strip())]


# --------------------------------------------------------------------------- 요청 꺼내기
def _factory_requests(oid: int, order: Mapping[str, Any]) -> list[dict[str, Any]]:
    table = order.get("fix") if isinstance(order.get("fix"), dict) else {}
    out = []
    for req in table.get("requests") or []:
        if isinstance(req, dict):
            out.append({"kind": "factory", "order_id": oid, "by": int_or_none(req.get("by_user_id")), "t": utc_seconds(req.get("at")), "req": req})
    return out


def _sales_requests(oid: int, order: Mapping[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(요청 — 살아 있는 것 + 취소된 것, 취소 기록)."""
    requests, cancels = [], []
    for idx, h in enumerate(order.get("history") or []):
        if not isinstance(h, dict):
            continue
        if h.get("action") == "REQUEST_REVISION":
            requests.append({"kind": "sales", "order_id": oid, "by": int_or_none(h.get("by_user_id")), "t": utc_seconds(h.get("at")),
                             "req": h, "cancelled": False, "event_key": _event_key(idx, h)})
        elif h.get("action") == "REVISION_CANCELLED":
            cancel = {"kind": "cancel", "order_id": oid, "by": int_or_none(h.get("by_user_id")), "t": utc_seconds(h.get("at")), "req": h}
            cancels.append(cancel)
            inner = h.get("request")
            if isinstance(inner, dict):
                requests.append({"kind": "sales", "order_id": oid, "by": int_or_none(inner.get("by_user_id")),
                                 "t": utc_seconds(inner.get("at")), "req": inner, "cancelled": True, "cancel": cancel})
    return requests, cancels


def _event_key(idx: int, h: Mapping[str, Any]) -> str:
    """작업실 상세의 이력 줄 열쇠(``drawing_detail`` 이 줄마다 붙이는 것과 같은 꼴) — ``?event_id=`` 로 그 요청 카드를 강조한다."""
    at = str(h.get("transferred_at") or h.get("at") or h.get("updated_at") or "").strip()
    return f"{idx}:{str(h.get('action') or '').strip()}:{at}:{h.get('by_user_id') or ''}"


def _is_edit_note(note: Mapping[str, Any]) -> bool:
    return note["type"] == T_REVISION and str(note.get("title") or "").rstrip().endswith("고침")


# --------------------------------------------------------------------------- 짝 맞추기
def pair_notes(notes: list[dict[str, Any]], cands: list[dict[str, Any]], *, time_of=lambda c: c["t"],
          by_of=lambda c: c["by"]) -> dict[int, dict[str, Any]]:
    """알림 id → 요청. 같은 주문 · 같은 보낸 사람 번호 · 차이 :data:`PAIR_WINDOW_SECONDS` 안을 모아 가까운 쌍부터 하나씩 정한다."""
    pairs = []
    for n in notes:
        if n["t"] is None or n["by"] is None:
            continue
        for i, c in enumerate(cands):
            t = time_of(c)
            if c["order_id"] != n["order_id"] or t is None or by_of(c) != n["by"]:
                continue
            gap = abs(t - n["t"])
            if gap <= PAIR_WINDOW_SECONDS:
                pairs.append((gap, n["id"], i))
    out: dict[int, dict[str, Any]] = {}
    taken: set[int] = set()
    for _gap, nid, i in sorted(pairs):
        if nid in out or i in taken:
            continue
        out[nid] = cands[i]
        taken.add(i)
    return out


def _pair_edits(edits: list[dict[str, Any]], sales: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    """'고침' 알림 → 요청. ``edited_at`` · 고친 사람으로 먼저 맞추고, 못 맞춘 것(앞서 고친 판 — ``edited_at`` 은 마지막만 남는다)은
    같은 주문 · 같은 사람이 낸 요청 가운데 알림보다 앞선 가장 늦은 요청에 붙인다. 고친 적이 있는(``edited_at`` 이 있는) 요청만 후보다."""
    out = pair_notes(edits, sales, time_of=lambda c: utc_seconds(c["req"].get("edited_at")),
                by_of=lambda c: int_or_none(c["req"].get("edited_by_user_id")) or c["by"])
    for n in edits:
        if n["id"] in out or n["t"] is None:
            continue
        best = None
        for c in sales:
            if c["order_id"] != n["order_id"] or c["t"] is None or c["t"] > n["t"] + PAIR_WINDOW_SECONDS:
                continue
            if not c["req"].get("edited_at"):
                continue  # 한 번도 안 고친 요청에 '고침' 알림을 붙이면 처음 알림과 엉뚱하게 합쳐진다
            if n["by"] not in (c["by"], int_or_none(c["req"].get("edited_by_user_id"))):
                continue
            if best is None or c["t"] > best["t"]:
                best = c
        if best is not None:
            out[n["id"]] = best
    return out


# --------------------------------------------------------------------------- 상태
def _factory_state(oid: int, req: Mapping[str, Any]) -> dict[str, Any]:
    pen = req.get("pen") if isinstance(req.get("pen"), dict) else None
    pen_key = pen.get("key") if pen else None
    pen_row = None
    if pen_key and is_revision_reference_key(oid, pen_key):
        pen_row = {"url": f"/api/files/view/{pen_key}", "thumb": list_thumb_url(pen_key),
                   "by": str(pen.get("by") or req.get("by_name") or "").strip()}
    if req.get("state") == STATE_REJECTED:
        status, sub = "", note_line("반려", req.get("rejected_by_name"), md_hm(req.get("rejected_at")),
                                     f"사유: {req.get('reject_note') or ''}")
    elif request_checked(req):
        status, sub = "done", _checked_line(req.get("checked_by_name"), req.get("checked_at"))
    elif req.get("state") == REQUEST_OPEN:
        status, sub = "open", None
    elif req.get("via") == VIA_STAGE_EXIT:
        status, sub = "", note_line(STAGE_CLOSED_TEXT, md_hm(req.get("done_at")))
    else:  # 체크 없이 수정본이 가서 닫힘(state done)
        status, sub = "done", None
    numbers = [n for n in req.get("numbers") or [] if int_or_none(n) is not None]
    return {"status": status, "sub": sub, "pen": pen_row, "text": str(req.get("note") or ""),
            "target": numbers_label(numbers) if numbers else ""}


def _sales_state(cand: Mapping[str, Any]) -> dict[str, Any]:
    req = cand["req"]
    review = req.get("review_check") if isinstance(req.get("review_check"), dict) else {}
    if cand.get("cancelled"):
        c = cand["cancel"]["req"]
        status, sub = "cancel", note_line("취소", c.get("by_user_name"), md_hm(c.get("at")))
    elif review.get("checked"):
        status, sub = "done", _checked_line(review.get("checked_by_name"), review.get("checked_at"))
    else:
        status, sub = "open", None
    numbers = [n for n in req.get("target_drawing_numbers") or [] if int_or_none(n) is not None]
    return {"status": status, "sub": sub, "pen": None, "text": str(req.get("note") or ""),
            "target": numbers_label(numbers) if numbers else ""}


def _seen_status(note: Mapping[str, Any]) -> str:
    return "seen" if note.get("read_at") or note.get("ack_at") else "new"


def _is_partner(note: Mapping[str, Any], req: Optional[Mapping[str, Any]]) -> bool:
    if isinstance(req, Mapping) and req.get("partner_org_id") is not None:
        return True
    return str(note.get("by_name") or "").rstrip().endswith(PARTNER_TAIL)


# --------------------------------------------------------------------------- 줄 만들기
def _mine(order: Optional[Mapping[str, Any]], me_id: Any) -> bool:
    if not order:
        return False
    holder = SimpleNamespace(structured_data={"assignments": order.get("assignments") or {},
                                              "drawing_assignees": order.get("drawing_assignees") or []})
    return int_or_none(me_id) in get_assignee_ids(holder, "DRAWING_DOMAIN")


def _due(order: Optional[Mapping[str, Any]]) -> str:
    raw = (order or {}).get("due")
    if isinstance(raw, (datetime.date, datetime.datetime)):
        return raw.strftime("%Y-%m-%d")
    return str(raw or "").strip()[:10]


def _of_type(notes: list[dict[str, Any]], *types: str) -> list[dict[str, Any]]:
    return [n for n in notes if n["type"] in types]


def pair_requests(notes: list[dict[str, Any]], orders: Mapping[int, Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """알림 id → 그 알림이 알린 요청(취소 알림은 취소 기록). 짝을 못 찾은 알림은 빠진다."""
    factory, sales, cancels = [], [], []
    for oid, order in orders.items():
        factory += _factory_requests(oid, order)
        asked, cancelled = _sales_requests(oid, order)
        sales += asked
        cancels += cancelled
    revisions = _of_type(notes, T_REVISION)
    edits = [n for n in revisions if _is_edit_note(n)]
    firsts = [n for n in revisions if not _is_edit_note(n)]
    return {**pair_notes(_of_type(notes, T_FACTORY), factory), **pair_notes(firsts, sales),
            **pair_notes(_of_type(notes, T_CANCELLED), cancels), **_pair_edits(edits, sales)}


def group_notes(notes: list[dict[str, Any]], paired: Mapping[int, dict[str, Any]]) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    """줄이 될 알림마다 ``(그 알림, 그 줄에 합쳐진 모든 알림)``. 알림의 차례를 지킨다.

    같은 요청은 한 줄이다(처음 알림 + 고침 알림 → 가장 늦은 알림). 취소 알림이 목록에 있으면 그 요청의 처음 알림은 감추고 취소 줄에 합친다.
    """
    shown_cancels = {id(paired[n["id"]]) for n in _of_type(notes, T_CANCELLED) if n["id"] in paired}
    members: dict[int, list[dict[str, Any]]] = {}  # 요청 → 그 요청에 짝지어진 모든 알림(처음 · 고침)
    hidden: dict[int, list[dict[str, Any]]] = {}  # 취소 기록 → 취소로 감춘 처음 알림
    for n in notes:
        cand = paired.get(n["id"])
        if cand is None:
            continue
        members.setdefault(id(cand), []).append(n)
        if cand.get("cancelled"):
            hidden.setdefault(id(cand["cancel"]), []).append(n)
    out = []
    for n in notes:
        cand = paired.get(n["id"])
        if cand is None:
            out.append((n, [n]))
        elif cand["kind"] == "cancel":
            out.append((n, [n, *hidden.get(id(cand), [])]))
        elif _latest(members[id(cand)]) is n and not (cand.get("cancelled") and id(cand["cancel"]) in shown_cancels):
            out.append((n, members[id(cand)]))
    return out


def _latest(group: list[dict[str, Any]]) -> dict[str, Any]:
    return max(group, key=lambda n: (n["t"] or 0, n["id"]))


def _is_past_due(item: Mapping[str, Any], today: datetime.date) -> bool:
    return bool(item["due"]) and item["due"] < today.isoformat()


def _is_put_away(n: Mapping[str, Any], item: Mapping[str, Any], *, past_due: bool) -> bool:
    """목록에서 뺄 줄인지. 안 끝난 요청은 종에서 보관해도 남고, 시공일이 지난 뒤에는 [확인]을 누르면 빠진다."""
    if n.get("archived_at") and item["status"] != "open":
        return True
    if not past_due:
        return False
    return item["status"] not in _UNFINISHED or bool(n.get("archived_at") or n.get("dismissed_at"))


def build_items(notes: Iterable[Mapping[str, Any]], orders: Mapping[int, Mapping[str, Any]], *, me_id: Any,
                today: datetime.date, open_url_of: Callable[[Mapping[str, Any]], str]) -> list[dict[str, Any]]:
    """알림(새것부터) · 주문 조각 → 서랍 줄(새것부터). AS 알림은 건너뛴다(``request_drawer_as.build_as_items`` 몫).

    ``notes`` 한 건 = ``{id, type, title, message, by, by_name, created_at, order_id, read_at, ack_at, archived_at}``.
    ``orders[id]`` = ``{customer, due, stage, history, fix, assignments, drawing_assignees, as_drawing}``(지워진 주문은 빼고 넘긴다).
    ``open_url_of(note)`` = 주문 없는 알림을 열 주소.
    """
    timed = [dict(n, t=utc_seconds(n.get("created_at"))) for n in notes]
    timed = [n for n in timed if n["type"] not in (*T_AS, T_DATE) and (n.get("order_id") is None or n["order_id"] in orders)]
    paired = pair_requests(timed, orders)
    items = []
    for n, group in group_notes(timed, paired):
        item = request_row(n, paired.get(n["id"]), orders.get(n.get("order_id")), me_id=me_id, open_url_of=open_url_of,
                     today=today, group=group)
        past_due = _is_past_due(item, today)
        if _is_put_away(n, item, past_due=past_due):
            continue
        if past_due:
            item["late"] = True
        items.append(item)
    items.sort(key=lambda it: (it["at"], it["id"]), reverse=True)
    return items


def _dday(due: str, today: datetime.date) -> Optional[int]:
    """작업실 목록 · 주문 숫자판과 같은 영업일 D-day(시공일 없음 · 못 읽음 = None)."""
    return business_days_until(due, today=today) if due else None


def row_source(n: Mapping[str, Any], cand: Optional[Mapping[str, Any]]) -> str:
    """줄의 갈래(``urgent`` · ``factory`` · ``sales`` · ``partner`` 들). 요청을 낸 쪽이 협력사면 ``partner`` 다."""
    kind = n["type"]
    if kind == T_CANCELLED:
        inner = cand["req"].get("request") if cand else None
        return "partner" if cand and _is_partner(n, inner if isinstance(inner, dict) else None) else "sales"
    if kind == T_REVISION and _is_partner(n, cand["req"] if cand else None):
        return "partner"
    return _SOURCES.get(kind, "sales")


def row_state(n: Mapping[str, Any], cand: Optional[Mapping[str, Any]], order: Mapping[str, Any]) -> dict[str, Any]:
    """줄의 상태 · 덧붙는 줄 · 펜 그림 · 도면 번호 · 글. AS 줄의 상태는 ``request_drawer_as`` 가 차수에서 정한다."""
    kind = n["type"]
    state: dict[str, Any] = {"status": _seen_status(n), "sub": None, "pen": None, "target": "",
                             "text": str(n.get("message") or "")}
    if kind == T_REMAKE:
        cycle = remake_state.open_cycle({"remake": order.get("remake")}) or {}
        state["status"] = "open" if cycle.get("status") in _REMAKE_OPEN else "done"
    elif kind == T_CONFIRMED:
        state["status"] = "open" if normalize_stage_code(order.get("stage")) == "CONFIRM" else "done"
    elif kind == T_CANCELLED:
        state["status"] = "cancel"
        state["text"] = str((cand["req"].get("reason") if cand else "") or "").strip() or state["text"]
    elif kind == T_FACTORY and cand:
        state.update(_factory_state(n["order_id"], cand["req"]))
    elif kind == T_REVISION and cand:
        state.update(_sales_state(cand))
    return state


def _row_due(src: str, order: Mapping[str, Any]) -> str:
    """줄에 적을 시공일. 재시공은 처음 시공일이 이미 지났으니 재방문 날(없으면 날 없음)로 본다."""
    if src == "remake":
        return remake_state.visit_date(remake_state.open_cycle({"remake": order.get("remake")})) or ""
    return _due(order)


def request_row(n: Mapping[str, Any], cand: Optional[Mapping[str, Any]], order: Optional[Mapping[str, Any]], *, me_id: Any,
          open_url_of: Callable[[Mapping[str, Any]], str], today: datetime.date,
          group: list[Mapping[str, Any]]) -> dict[str, Any]:
    """줄 하나. ``group`` = 이 줄에 합쳐진 모든 알림(자기 자신 포함 — 취소로 감춘 처음 알림도). 안 본 것 = 그 가운데 하나라도 읽음이 없음."""
    src, state = row_source(n, cand), row_state(n, cand, order or {})
    oid = n.get("order_id")
    status = state["status"]
    due = _row_due(src, order or {})
    return {
        "id": n["id"], "src": src, "title": str(n.get("title") or ""), "status": status,
        "note_ids": sorted({int(m["id"]) for m in group} | {int(n["id"])}),
        "unseen": any(not m.get("read_at") for m in group),
        "mine": True if (src == "urgent" and oid is None) else _mine(order, me_id),
        "urgent": (src == "urgent" and status == "new") or (src == "factory" and status == "open"),
        "order_id": oid, "customer": str((order or {}).get("customer") or ""),
        "who": str(n.get("by_name") or "").strip() or "FOMS",
        "at_text": md_hm(n.get("created_at")), "at": utc_text(n.get("created_at")),
        "due": due, "dday": _dday(due, today), "late": False, "target": state["target"], "text": state["text"], "sub": state["sub"],
        "pen": state["pen"],
        "open_url": _open_url(oid, src, cand) if oid is not None else open_url_of(n),
    }


def _open_url(oid: Any, src: str, cand: Optional[Mapping[str, Any]]) -> str:
    """작업실 상세 주소. 공장 요청 줄은 요청 번호를 ``&fix=``, 영업 · 협력사 요청 줄은 이력 열쇠를 ``&event_id=`` 로 실어
    작업실이 그 카드로 스크롤 · 강조하게 한다(못 찾으면 칸만 연다)."""
    if src == "remake":
        return f"/erp/drawing-workbench/{oid}"  # 재시공 카드는 상세 첫 화면에 있다
    url = f"/erp/drawing-workbench/{oid}?tab=requests"
    fix_id = str(cand["req"].get("id") or "").strip() if cand and src == "factory" else ""
    if fix_id:
        return f"{url}&fix={quote(fix_id, safe='')}"
    event_key = (cand or {}).get("event_key") if src in ("sales", "partner") else None
    return f"{url}&event_id={quote(event_key, safe='')}" if event_key else url
