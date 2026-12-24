"""도면팀 받은 요청 서랍 — AS 칸의 줄 만들기(순수 계산, 조회 없음. 설계서 2026-12-24-as-request-drawer-flow §2).

* 주문의 AS 도면 차수 하나가 줄 하나다. 처음 부탁(``AS_DRAWING_REQUEST``)과 고쳐 달라는 요청(``AS_DRAWING_REVISION``) 알림을
  차수를 연 시각 · 고쳐 달라고 한 시각으로 짝지어 한 줄로 합치고, 상태는 **자기 차수**의 것을 쓴다.
* 짝을 못 찾은 옛 알림은 가장 가까운 앞선 차수에 붙인다. 붙일 차수가 없으면 상태를 지어내지 않고 '확인 전 / 확인함'으로 둔다.
* 날짜는 원래 시공일이 아니라 AS 방문일(``visit``)이다. AS 줄에는 '시공일 지남'이 붙지 않는다.
* 도면을 보낸 줄은 받은 사람이 [확인]을 누르거나 보낸 지 :data:`KEEP_DAYS` 일이 지날 때까지 AS 칸에 남는다(``as_box`` 참).
  그 뒤에는 '끝남' 칩에서만 보인다. 끝난 줄도 서랍의 알림 상한(최근 45일 · 200건)을 넘으면 사라진다.
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable, Mapping, Optional

from foms.services.datetime_kst import md_hm
from foms.services.drawing.request_drawer_rows import (
    PAIR_WINDOW_SECONDS, T_AS, _int, _item, _iso_z, _note_line, _pair, _ts,
)
from foms.services.orders import as_drawing
from foms.services.orders.as_drawing_sent import SENT_STATUSES, last_transfer
from foms.services.orders.as_round_visit import round_visit_date
from foms.services.production.part_mark_rules import subject_particle

KEEP_DAYS = 7
T_AS_REQUEST, T_AS_REVISION = T_AS
TITLE_REQUEST = "AS 도면 요청"
TITLE_REVISION = "AS 도면 고쳐 달라는 요청"
_WORKING = (as_drawing.STATUS_WAITING, as_drawing.STATUS_IN_PROGRESS, as_drawing.STATUS_RETURNED)


def _last(rnd: Mapping[str, Any], action: str) -> dict[str, Any]:
    """차수 이력에서 ``action`` 의 마지막 기록. 없으면 빈 dict."""
    history = rnd.get("history")
    found = [h for h in (history if isinstance(history, list) else []) if isinstance(h, dict) and h.get("action") == action]
    return found[-1] if found else {}


def _round_status(rnd: Mapping[str, Any]) -> Optional[str]:
    """차수 상태 → 줄 상태(``open`` · ``done`` · ``cancel``). 모르는 상태는 None."""
    status = rnd.get("status")
    if status in _WORKING:
        return "open"
    if status in SENT_STATUSES:
        return "done"
    return "cancel" if status == as_drawing.STATUS_CANCELLED else None


# --------------------------------------------------------------------------- 알림 → 차수
def _nearest_before(note: Mapping[str, Any], opened: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """같은 주문에서 알림보다 앞서 연 차수 가운데 가장 늦은 것. 연 시각이 없는 옛 차수는 가장 앞선 것으로 친다."""
    best = None
    for cand in opened:
        start = cand["t"] if cand["t"] is not None else float("-inf")
        if cand["order_id"] != note["order_id"] or note["t"] is None or start > note["t"] + PAIR_WINDOW_SECONDS:
            continue
        if best is None or start >= best[0]:
            best = (start, cand)
    return best[1] if best else None


def _rounds_of_notes(notes: list[dict[str, Any]], orders: Mapping[int, Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """알림 id → 차수. 시각으로 짝을 짓고(:func:`_pair`), 남은 알림은 가장 가까운 앞선 차수에 붙인다."""
    opened, revised = [], []
    for oid, order in orders.items():
        for rnd in as_drawing.rounds({as_drawing.AS_DRAWING_KEY: order.get("as_drawing")}):
            if _round_status(rnd) is None:
                continue
            opened.append({"order_id": oid, "by": _int(rnd.get("opened_by")), "t": _ts(rnd.get("opened_at")), "round": rnd})
            for h in rnd.get("history") or []:
                if isinstance(h, dict) and h.get("action") == "REQUEST_REVISION":
                    revised.append({"order_id": oid, "by": _int(h.get("by")), "t": _ts(h.get("at")), "round": rnd})
    paired = {**_pair([n for n in notes if n["type"] == T_AS_REQUEST], opened),
              **_pair([n for n in notes if n["type"] == T_AS_REVISION], revised)}
    out = {}
    for note in notes:
        cand = paired.get(note["id"]) or _nearest_before(note, opened)
        if cand is not None:
            out[note["id"]] = cand["round"]
    return out


# --------------------------------------------------------------------------- 방문일
def _day(value: Any) -> str:
    try:
        return datetime.date.fromisoformat(str(value or "").strip()[:10]).isoformat()
    except ValueError:
        return ""


def _visit_day(order: Mapping[str, Any], rnd: Optional[Mapping[str, Any]]) -> str:
    """AS 방문일(``YYYY-MM-DD``, 미정이면 빈 글). 지금 AS 건은 AS 목록과 같은 규칙(:func:`round_visit_date`)으로 읽는다.

    방문일 칸은 주문에 하나뿐이라, 지난 AS 건의 차수는 그 건에 남은 방문 잡기 기록에서 읽는다(새 건의 날짜를 붙이지 않는다).
    """
    sd = {"schedule": {"as_visit": order.get("as_visit")}, "shipment": {"as_log": order.get("as_log")},
          "as_lifecycle": order.get("as_lifecycle")}
    lifecycle = sd["as_lifecycle"] if isinstance(sd["as_lifecycle"], dict) else {}
    mine, current = (rnd or {}).get("cycle_id"), lifecycle.get("current_cycle_id")
    if not mine or not current or mine == current:
        return _day(round_visit_date(sd))
    cycles = lifecycle.get("cycles")
    cycle = next((c for c in (cycles if isinstance(cycles, list) else [])
                  if isinstance(c, dict) and c.get("cycle_id") == mine), {})
    for tr in reversed(cycle.get("transitions") or []):
        if isinstance(tr, dict) and tr.get("command") in ("AS_SCHEDULE", "AS_UNSCHEDULE"):
            return _day((tr.get("payload") or {}).get("visit_date"))
    return ""


# --------------------------------------------------------------------------- 줄 만들기
def _sent_line(sent: Mapping[str, Any]) -> list[str]:
    """완료 줄 글 — "이도면이 12/24 14:10에 AS 도면 1장을 보냈습니다."(마지막으로 보낸 것)."""
    files = sent.get("files")
    count = len(files) if isinstance(files, list) else 0
    at = md_hm(sent.get("at"))
    words = [subject_particle(str(sent.get("by_name") or "")) or "도면팀이", f"{at}에" if at else "",
             f"AS 도면 {count}장을" if count else "AS 도면을", "보냈습니다."]
    return ["ok", " ".join(w for w in words if w)]


def _checked_since(group: list[Mapping[str, Any]], sent_at: float) -> bool:
    """합친 알림을 모두 확인했고, 그 확인이 마지막으로 보낸 뒤인가(그 전에 누른 [확인]은 다시 보낸 줄을 숨기지 않는다)."""
    for note in group:
        times = [t for t in (_ts(note.get("archived_at")), _ts(note.get("dismissed_at"))) if t is not None]
        if not times or max(times) < sent_at:
            return False
    return True


def _round_fields(rnd: Mapping[str, Any], latest: Mapping[str, Any], group: list[Mapping[str, Any]],
                  now: datetime.datetime) -> dict[str, Any]:
    """차수에서 정하는 칸 — 상태 · 제목 · 부탁 글 · 부탁한 사람과 시각 · 완료(취소) 줄 · AS 칸에 남는지."""
    revision = _last(rnd, "REQUEST_REVISION")
    asked_at = revision.get("at") or (None if revision else rnd.get("opened_at")) or latest.get("created_at")
    who = revision.get("by_name") if revision else rnd.get("opened_by_name")
    fields: dict[str, Any] = {
        "status": _round_status(rnd), "sub": None, "as_box": False, "sent_at": "",
        "title": TITLE_REVISION if revision or latest["type"] == T_AS_REVISION else TITLE_REQUEST,
        "text": str(revision.get("note") or rnd.get("memo") or latest.get("message") or ""),
        "at": _iso_z(asked_at), "at_text": md_hm(asked_at)}
    if str(who or "").strip():
        fields["who"] = str(who).strip()
    if fields["status"] == "cancel":
        cancel = _last(rnd, "CANCEL")
        fields["sub"] = _note_line("취소", cancel.get("by_name"), md_hm(cancel.get("at")))
    sent = last_transfer(rnd) if fields["status"] == "done" else None
    sent_ts = _ts(sent.get("at")) if sent else None
    if sent:
        fields.update(sub=_sent_line(sent), sent_at=_iso_z(sent.get("at")))
    if sent_ts is not None:
        aged = (_ts(now) or 0) - sent_ts >= KEEP_DAYS * 86400
        fields["as_box"] = not aged and not _checked_since(group, sent_ts)
    return fields


def build_as_items(notes: Iterable[Mapping[str, Any]], orders: Mapping[int, Mapping[str, Any]], *, me_id: Any,
                   today: datetime.date, now: datetime.datetime, open_url_of: Any) -> list[dict[str, Any]]:
    """AS 알림 · 주문 조각 → AS 줄. 줄 꼴은 서랍의 다른 줄과 같고 ``visit`` · ``as_box`` · ``sent_at`` 이 더 있다.

    Args:
        notes: 서랍 알림(AS 가 아닌 것은 건너뛴다). 꼴은 :func:`~foms.services.drawing.request_drawer_rows.build_items` 와 같다.
        orders: 주문 번호 → 조각(``as_drawing`` · ``as_visit`` · ``as_log`` · ``as_lifecycle`` 포함, 지워진 주문은 빠져 있다).
        me_id: 보는 사람(내 주문 표시).
        today: 오늘(KST).
        now: 지금(UTC naive) — 보낸 지 :data:`KEEP_DAYS` 일이 지났는지 센다.
        open_url_of: 주문 없는 알림을 열 주소(AS 알림은 늘 주문이 있어 쓰이지 않는다).
    """
    mine = [dict(n, t=_ts(n.get("created_at"))) for n in notes if n["type"] in T_AS and n.get("order_id") in orders]
    round_of = _rounds_of_notes(mine, orders)
    groups: dict[Any, list[dict[str, Any]]] = {}
    for note in mine:
        rnd = round_of.get(note["id"])
        groups.setdefault(("round", id(rnd)) if rnd is not None else ("note", note["id"]), []).append(note)
    items = []
    for group in groups.values():
        latest = max(group, key=lambda n: (n["t"] or 0, n["id"]))
        rnd, order = round_of.get(latest["id"]), orders[latest["order_id"]]
        item = _item(latest, None, order, me_id=me_id, open_url_of=open_url_of, today=today, group=group)
        item.update(due="", dday=None, visit=_visit_day(order, rnd), as_box=False, sent_at="",
                    title=TITLE_REVISION if latest["type"] == T_AS_REVISION else TITLE_REQUEST)
        if rnd is not None:
            item.update(_round_fields(rnd, latest, group, now))
        if item["status"] not in ("open", "done") and all(n.get("archived_at") or n.get("dismissed_at") for n in group):
            continue  # 종에서 보관했거나 [확인]을 누른 줄 — 안 끝난 것과 도면을 보낸 것만 남긴다
        items.append(item)
    return items


__all__ = ["KEEP_DAYS", "TITLE_REQUEST", "TITLE_REVISION", "build_as_items"]
