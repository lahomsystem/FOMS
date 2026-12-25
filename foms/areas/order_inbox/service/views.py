"""제안함에 보일 줄과 숫자를 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional
from urllib.parse import quote

from sqlalchemy import and_, func, or_, select

from foms.areas.order_inbox.queries.views import _card_seconds, _visible_brain_keys, approval_rate, narrowed
from foms.areas.order_inbox.service.access import can_run, runnable_actions, scoped_reader
from foms.areas.order_inbox.service.construction_notice import param_shown
from foms.areas.order_inbox.service.registry import ACTIONS, REJECT_CODES, REJECT_LABELS, TIME_SLOTS
from foms.persistence.graft.models import ErpActionProposal
from foms.services.ai_staff.registry import agent_of
from foms.services.brain.access import screen_viewer
from foms.services.brain.inbox import inbox_counts
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.areas.order_inbox.service import preview as fns
from foms.services.erp_actions.lifecycle import DECIDED_LINK
from foms.services.erp_actions.registry import (
    KIND_DATE,
    KIND_TIME_SLOT,
    MODE_RUN,
    STATUS_EXECUTED,
    STATUS_EXECUTING,
    STATUS_EXPIRED,
    STATUS_FAILED,
    STATUS_OPEN,
    STATUS_REJECTED,
    STATUS_SUPERSEDED,
)
from foms.services.erp_ontology.read import order_id_of
from foms.services.graft_flags import enabled
from foms.services.orders.change_reason import REASON_CODES, REASON_LABELS
from models import Order, User

MAX_ORDER_IDS = 100
INBOX_LIMIT = 200
AGENT_KEYS: tuple[str, ...] = ("cs", "schedule", "ops")
_ACTIONABLE = (STATUS_OPEN, STATUS_FAILED)
_TITLE_LIMIT = 80
_SOURCE_LABELS = {"cs_turn": "고객 상담에서 나온 제안", "sweep": "주문 확인 규칙에서 나온 제안"}

#: 이미 처리된 제안의 결과 글(점검 2차 w1-03 — 옆 창이 단추 대신 보인다). 열림 · 실패는 결정할 수 있어 없다.
_DONE_LABELS = {STATUS_EXECUTED: "승인되어 처리 완료", STATUS_EXECUTING: "승인되어 처리 중",
                STATUS_REJECTED: "거절", STATUS_EXPIRED: "기한이 지나 닫힘",
                STATUS_SUPERSEDED: "같은 주문의 새 제안으로 대체됨"}

#: 손님에게 나가는 알림톡 줄의 머리 — '승인하면 차례로'(:func:`.preview.steps`)의 손님 알림톡 줄은 모두 이 말로 시작한다.
#: 승인 대기 카드 스크립트(``ds-inbox-erp-aside.js`` 의 ``notice``)도 같은 머리로 가른다.
NOTICE_HEAD = "손님 알림톡"


def _scoped(query: Any, user: Any, statuses: Iterable[str]) -> Any:
    """볼 수 있는 제안만 — 실행할 수 있는 할 일 · 지워지지 않은 주문 · (프리랜서면) 자기 주문."""
    return narrowed(query, runnable_actions(user), statuses, scoped_reader(user))


def _now(now: Optional[datetime.datetime]) -> datetime.datetime:
    return now if now is not None else now_utc_naive()


def _awake(now: datetime.datetime) -> Any:
    """'나중에'로 접히지 않았고 기간이 남은 제안 조건(기간이 지난 것은 밤 정리 전이라도 뺀다 — 누르면 막히는 카드가 보이지 않게)."""
    return and_(or_(ErpActionProposal.snoozed_until.is_(None), ErpActionProposal.snoozed_until <= now),
                or_(ErpActionProposal.expires_at.is_(None), ErpActionProposal.expires_at > now))


def _rows_label(rows: list[dict[str, Any]]) -> list[tuple[Any, Any]]:
    return [(item.get("field"), item.get("before")) for item in rows or []]


def title_of(row: ErpActionProposal) -> str:
    """카드 제목 — '<할 일> — #<주문> <지금> → <승인하면>'(지금이 없으면 승인하면 값만)."""
    spec = ACTIONS.get(row.action)
    first = (row.preview or [{}])[0] if row.preview else {}
    head = f"{spec.label if spec else row.action} — #{row.order_id}"
    before, after = str(first.get("before") or ""), str(first.get("after") or "")
    if before and before != fns.NONE_LABEL and after:
        text = f"{head} {before} → {after}"
    else:
        text = f"{head} {after}".strip()
    return text[:_TITLE_LIMIT]


def _chip(item: dict[str, Any], order_id: Optional[int]) -> dict[str, Any]:
    """근거 칩 — 종류 · 이름 · 여는 주소(회사 지식 카드 · 주문 화면 — 상담 차례는 주소 없음)."""
    kind, ref = item.get("kind"), str(item.get("ref") or "")
    href = None
    if kind == "brain":
        href = "/brain/items/" + quote(ref, safe="/")
    elif kind in ("order", "visit"):
        target = (order_id_of(ref) or (int(ref) if ref.isdigit() else None)) if kind == "order" else order_id
        href = f"/erp/orders/{target}" if target else None
    return {"kind": kind, "label": str(item.get("label") or ""), "href": href}


def card(row: ErpActionProposal, order: Any, now: datetime.datetime,
         brain_keys: Optional[set[str]] = None) -> dict[str, Any]:
    """카드 하나(설계서 3.6 카드 칸 + ``status`` · ``snoozed``). ``brain_keys`` 밖의 회사 지식 근거는 뺀다."""
    spec, agent = ACTIONS[row.action], agent_of(row.proposed_by)
    stored = list(row.preview or [])
    first = stored[0] if stored else {}
    fresh = fns.preview(row.action, order, row.params or {}) if order is not None else stored
    shown = brain_keys if brain_keys is not None else set()
    evidence = [item for item in (row.evidence or []) if isinstance(item, dict)
                and (item.get("kind") != "brain" or str(item.get("ref")) in shown)]
    return {
        "id": row.id, "action": row.action, "action_label": spec.label, "agent": agent.key if agent else "",
        "agent_label": agent.label if agent else "", "title": title_of(row),
        "created_at": format_datetime_kst(row.created_at, "%Y-%m-%d %H:%M") if row.created_at else None,
        "order_id": row.order_id, "order_href": f"/erp/orders/{row.order_id}" if row.order_id else None,
        "field": str(first.get("field") or ""), "before": str(first.get("before") or ""),
        "after": str(first.get("after") or ""), "evidence": [_chip(item, row.order_id) for item in evidence],
        "level": row.level, "mode": spec.mode, "phone_ok": spec.phone_ok,
        "base_changed": _rows_label(fresh) != _rows_label(stored), "status": row.status,
        "snoozed": bool(row.snoozed_until and row.snoozed_until > now),
    }


def badge(session: Any, user: Any, *, now: Optional[datetime.datetime] = None) -> dict[str, Any]:
    """위 아이콘 · 레일 · 폰 칸 수 — ``{"on", "actions", "knowledge", "total", "labels"}``(이 사람 기준).

    ERP 수는 질의 하나(할 일별 수 — 접히지 않은 열림 · 실패). 회사 지식 수는 지식 화면을 여는 사람만 지금 제안함 카드 수.
    """
    moment = _now(now)
    rows = session.execute(_scoped(
        select(ErpActionProposal.action, func.count(ErpActionProposal.id)), user, _ACTIONABLE)
        .where(_awake(moment)).group_by(ErpActionProposal.action)).all() if runnable_actions(user) else []
    counts = {action: int(n) for action, n in rows}
    ranked = sorted(counts, key=lambda name: (-counts[name], list(ACTIONS).index(name)))
    viewer = screen_viewer(user)
    knowledge = int(inbox_counts(session, viewer, moment)["cards"]) if viewer is not None else 0
    actions = sum(counts.values())
    return {"on": {"actions": enabled("actions", user), "pc": enabled("cell_pc", user),
                   "tablet": enabled("cell_tablet", user), "mobile": enabled("cell_mobile", user)},
            "actions": actions, "knowledge": knowledge, "total": actions + knowledge,
            "labels": [ACTIONS[name].label for name in ranked[:3]]}


def badge_off() -> dict[str, Any]:
    """볼 수 없는 사람의 수 — :func:`badge` 와 같은 꼴, 칸 모두 꺼짐 · 수 0(DB 를 읽지 않는다).

    칸 빈 자리는 전역 스위치로 모든 화면에 그려져 화면마다 이 길을 부른다 — 볼 수 없는 직원에게 404 면 화면을 열 때마다 콘솔
    오류 · 404 기록이 남았다(점검 2차 w4-03). 이 길은 물건을 찾는 길이 아니라 '없음 = 볼 수 없음' 원칙과 부딪히지 않는다.
    """
    return {"on": {"actions": False, "pc": False, "tablet": False, "mobile": False},
            "actions": 0, "knowledge": 0, "total": 0, "labels": []}


def _ro(word: str) -> str:
    """'로' · '으로' — 끝 글자 받침이 없거나 ㄹ 이면 '로'(닫는 괄호는 건너 읽는다 — '11-21(토)' → '토')."""
    tail = word.rstrip(")").strip()
    last = tail[-1:] if tail else ""
    if not ("가" <= last <= "힣"):
        return "로"
    jong = (ord(last) - ord("가")) % 28
    return "로" if jong in (0, 8) else "으로"


def value_label(row: ErpActionProposal) -> str:
    """PC 칩 값 글(판 NowPC ① — 'AI 제안 · 토 11-21 로 옮기기') — 날짜를 넣는 할 일이면 '<날(요일)> <시간대>로 <할 일 끝말>'.

    날짜를 넣지 않는 할 일 · 날짜가 비었거나 못 읽는 제안은 빈 글(칩은 할 일 이름을 보인다). 글은 날짜 + 시간대만(D211 —
    시공 팀 · 인원 없음). 시간대는 정한 고를 값일 때만 붙인다.

    Returns:
        예: '11-21(토) 오전으로 옮기기' · '11-20(금)으로 잡기' · '11-24(월)로 옮기기'(시간대 없음) · ''.
    """
    spec = ACTIONS.get(row.action)
    params = row.params or {}
    date_param = next((p.name for p in spec.params if p.kind == KIND_DATE), None) if spec else None
    day = fns.date_label(params.get(date_param)) if date_param else ""
    if not day:
        return ""
    slot_param = next((p.name for p in spec.params if p.kind == KIND_TIME_SLOT), None)
    slot = str(params.get(slot_param) or "") if slot_param else ""
    when = f"{day} {slot}" if slot and slot in TIME_SLOTS else day
    verb = spec.label.split("(")[0].split()[-1]
    return f"{when}{_ro(when)} {verb}"


def open_for_orders(session: Any, user: Any, order_ids: Iterable[int], *,
                    now: Optional[datetime.datetime] = None) -> dict[int, dict[str, Any]]:
    """주문마다 가장 새 제안 하나(접히지 않은 열림 · 실패) — 주문 번호 :data:`MAX_ORDER_IDS` 개까지 질의 하나.

    Returns:
        ``{주문 번호: {"id", "action", "label", "agent_label", "can_decide", "value_label"}}`` — ``can_decide`` 는 승인 길로
        실행되는 할 일인가 · ``value_label`` 은 PC 칩 값 글(:func:`value_label` — 없으면 빈 글).
    """
    ids = sorted({int(oid) for oid in order_ids if isinstance(oid, int) and not isinstance(oid, bool) and oid > 0})
    if not ids or not runnable_actions(user):
        return {}
    query = _scoped(select(ErpActionProposal), user, _ACTIONABLE).where(
        ErpActionProposal.order_id.in_(ids[:MAX_ORDER_IDS]), _awake(_now(now)))
    out: dict[int, dict[str, Any]] = {}
    for row in session.execute(query.order_by(ErpActionProposal.created_at.desc(), ErpActionProposal.id.desc())).scalars():
        if row.order_id in out:
            continue
        spec, agent = ACTIONS[row.action], agent_of(row.proposed_by)
        out[row.order_id] = {"id": row.id, "action": row.action, "label": spec.label,
                             "agent_label": agent.label if agent else "", "can_decide": spec.mode == MODE_RUN,
                             "value_label": value_label(row)}
    return out


def decidable_count(session: Any, user: Any, now: Optional[datetime.datetime] = None) -> int:
    """이 사람이 지금 결정할 AI 할 일 제안 수(접히지 않은 열림 · 실패 — 승인 대기 칸 ``counts.total`` 과 같은 조건, 질의 하나).

    ``/brain`` 첫 화면 고르기(설계서 7.9 — 결정할 제안이 있으면 승인 대기, 점검 2차 w1-02)가 지식 제안 수와 더한다.
    할 일 스위치가 꺼진 사람 · 실행할 수 있는 할 일이 없는 사람은 0(질의 없음)."""
    if not enabled("actions", user) or not runnable_actions(user):
        return 0
    query = _scoped(select(func.count(ErpActionProposal.id)), user, _ACTIONABLE).where(_awake(_now(now)))
    return int(session.execute(query).scalar_one())


def inbox(session: Any, user: Any, now: datetime.datetime) -> dict[str, Any]:
    """승인 대기 'AI 할 일 제안' 칸 — 카드(열림 · 실패, 새것 먼저) · 수 · 거절 까닭 · 어림 초."""
    if not runnable_actions(user):
        rows: list[Any] = []
    else:
        query = _scoped(select(ErpActionProposal, Order), user, _ACTIONABLE)
        rows = session.execute(query.order_by(ErpActionProposal.created_at.desc(), ErpActionProposal.id.desc())
                               .limit(INBOX_LIMIT)).all()
    keys = _visible_brain_keys(session, user, [row for row, _order in rows])
    cards = [card(row, order, now, keys) for row, order in rows]
    awake = [item for item in cards if not item["snoozed"]]
    by_agent = {key: sum(1 for item in awake if item["agent"] == key) for key in AGENT_KEYS}
    return {"cards": cards, "counts": {"total": len(awake), "by_agent": by_agent, "snoozed": len(cards) - len(awake)},
            "reject_codes": [{"value": code, "label": REJECT_LABELS[code]} for code in REJECT_CODES],
            "est_seconds": _card_seconds(session, now) * len(awake) if awake else 0}


def hidden_notice(row: ErpActionProposal, order: Any) -> str:
    """승인하면 손님에게 나가는데 카드 첫 칸에는 안 보이는 알림톡 줄(검수 R-02 — 시공일 두 할 일의 ``notify_customer`` 등).

    알림톡 보내기 할 일은 카드 첫 칸이 곧 손님 알림톡이라 빈 글이다. 쓸 수 없는 상태(스위치 끔 등)면 '승인하면 차례로'(지금
    주문으로 계산)에 그 줄이 없어 빈 글이다(지금과 같다).

    Args:
        row: 제안 줄. order: 지금 주문(없으면 빈 글).

    Returns:
        '손님 알림톡 1건 — …' 한 줄, 없으면 빈 글.
    """
    first = (row.preview or [{}])[0] if row.preview else {}
    if order is None or str(first.get("field") or "").startswith(NOTICE_HEAD):
        return ""
    lines = fns.steps(row.action, order, dict(row.params or {}))
    return next((line for line in lines if line.startswith(NOTICE_HEAD)), "")


def quick_view(row: ErpActionProposal, order: Any) -> dict[str, Any]:
    """빠른 승인 자리(태블릿 상세 'AI 제안' 상자)의 판정 — 승인 길(``run``) 할 일만 본다.

    Returns:
        ``{"needs_input", "notice"}`` — ``needs_input`` 은 꼭 넣을 값이 비었거나 사유를 물을 변경(검수 R-01 — [승인] 대신
        [고쳐서]만) · ``notice`` 는 :func:`hidden_notice`(상자에 그 한 줄을 보인다).
    """
    spec = ACTIONS.get(row.action)
    if spec is None or spec.mode != MODE_RUN or order is None:
        return {"needs_input": False, "notice": ""}
    params = dict(row.params or {})
    empty = any(p.required and params.get(p.name) in (None, "", []) for p in spec.params)
    return {"needs_input": empty or fns.reason_required(row.action, order, params), "notice": hidden_notice(row, order)}


def detail(session: Any, user: Any, proposal_id: Any, now: datetime.datetime) -> Optional[dict[str, Any]]:
    """제안 자세히 — 카드 + 이유 · 바뀌는 칸 · 승인하면 차례로 · 2주 승인율 · 넣을 값 · 기준 판. 볼 수 없으면 ``None``."""
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int):
        return None
    row = session.get(ErpActionProposal, proposal_id)
    spec = ACTIONS.get(row.action) if row is not None else None
    order = session.get(Order, row.order_id) if row is not None and row.order_id is not None else None
    if row is None or spec is None or not can_run(user, spec, order):
        return None
    params = dict(row.params or {})
    out = card(row, order, now, _visible_brain_keys(session, user, [row]))
    out.update({
        "reason": row.reason or "", "changes": list(row.preview or []),
        "steps": fns.steps(row.action, order, params), "rate": approval_rate(session, row.proposed_by, row.action, now),
        "params": [{"name": p.name, "label": p.label, "kind": p.kind, "value": params.get(p.name, ""),
                    "required": bool(p.required), "choices": fns.param_choices(row.action, p.name, order)}
                   for p in spec.params if param_shown(row.action, p.name, order)],
        "base_version": row.base_version, "source_label": _SOURCE_LABELS.get(row.source_kind or "", ""),
        "change_reason": {"required": fns.reason_required(row.action, order, params),
                          "codes": [{"value": code, "label": REASON_LABELS[code]} for code in REASON_CODES]},
        "result": row.result if row.status != STATUS_OPEN else None, "error_code": row.error_code,
        "done": _done(session, row),
    })
    return out


def _done(session: Any, row: ErpActionProposal) -> Optional[dict[str, Any]]:
    """이미 처리된 제안(열림 · 실패 밖)의 누가 · 언제 · 결과 — 결정할 수 있으면 ``None``(점검 2차 w1-03).

    누구는 결정한 사람의 FOMS 계정 이름(사람 결정이 없으면 — 기한 지남 · 새 제안으로 바뀜 · 주문 화면에서 처리 — 빈 글)."""
    if row.status in _ACTIONABLE:
        return None
    label = _DONE_LABELS.get(row.status, "이미 처리됨")
    if row.decided_action == DECIDED_LINK:
        label = "주문 화면에서 처리됨"
    elif row.status == STATUS_REJECTED and row.reject_code in REJECT_LABELS:
        label = f"거절(사유: {REJECT_LABELS[row.reject_code]})"
    who = session.get(User, row.decided_by) if row.decided_by is not None else None
    when = format_datetime_kst(row.decided_at, "%Y-%m-%d %H:%M") if row.decided_at else None
    return {"status": row.status, "label": label, "by": who.name if who is not None else "", "at": when}
