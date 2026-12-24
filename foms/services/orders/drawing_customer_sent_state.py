"""영업이 도면을 고객에게 보냈는지 읽는 곳 — 발송 기록 · 링크 조회와 셈(쓰기 없음).

시각은 모두 UTC 시각 값으로 돌려준다. 화면에 적는 글은 부르는 쪽에서 만든다.

판정 규칙
* **이번 회차 발송** = 발송 이벤트 payload 의 ``round_at`` 이 지금 회차(``drawing_round_info``)의
  ``round_at`` 과 같음. 표지 없는 옛 이벤트만 ``created_at ≥ round_at`` 시각 비교로 대신한다.
* **같은 회차 앞 발송**(추가 전달 뒤) = 표지 ``round_at`` 이 지금 회차의 앞 전달 시각 중 하나, 또는
  표지 없이 지금 회차 첫 전달 ~ ``round_at`` 사이. '보냄'으로 치지 않고(추가분은 안 보냈다) 따로 보인다.
* **보냄** = ``status == 'sent'``(벤더 접수 — 고객 폰 도착이 아니다). 내 폰 문자·링크 복사·카카오
  공유는 보냄이 아니다(Q1) — **링크만 만듦**: 이번 회차 도착 뒤 직원이 발급했고(``created_by`` 있음)
  회수되지 않았으며 어떤 발송 이벤트와도 짝이 아닌 링크.
* 짝 링크 = 이벤트의 ``share_id`` 와 ``drawing_share_id``(통합 템플릿이 그 자리에서 발급한 도면
  링크). 표지 없는 옛 묶음 알림톡은 ±10초 안에 생긴 ``created_by`` 없는 도면 링크를 짝으로 본다.
* 열림 수 = 이번 회차에 보낸·만든 링크들의 열람 합. 마지막 열림 = 도면이 보이는 모든 링크 중
  가장 늦은 열람(이번 회차 도착 뒤일 때만). 누가 열었는지는 구분되지 않는다(직원 열람 포함).
"""
from __future__ import annotations

import datetime
from collections.abc import Collection, Mapping, Sequence
from typing import Any, NamedTuple

from sqlalchemy import func

from foms.services.datetime_kst import parse_datetime_utc
from foms.services.orders.drawing_customer_send import RoundInfo
from models import OrderEvent, OrderShareToken

#: '상담 먼저' 카톡 실패 때 워커가 보낸 링크 문자(``SHARE_SMS.payload.source``) — 설계서 2026-10-21.
FALLBACK_SMS_LABEL = "카톡 실패 → 문자"
_CHANNEL_LABELS = {"SHARE_ALIMTALK": "알림톡", "SHARE_SMS": "회사 문자"}
_SEND_EVENT_TYPES = ("SHARE_ALIMTALK", "SHARE_SMS")
_DRAWING_KINDS = ("drawing", "bundle")
_EVENT_LIMIT = 30
_TOKEN_LIMIT = 50
_LEGACY_PAIR_WINDOW = datetime.timedelta(seconds=10)


class Send(NamedTuple):
    """발송 한 번."""

    channel: str
    status: str
    error: str
    at: datetime.datetime | None
    this_round: bool
    tagged_round: int | None
    tagged_round_at: str | None
    link_ids: frozenset[int]


class SentState(NamedTuple):
    """주문 하나의 고객 발송 상태."""

    sends: tuple[Send, ...]  # 도면 · 묶음 발송, 최신 순
    round_times: dict[int, list[str]]  # 회차별 전달 시각
    sent: Send | None  # 이번 회차의 마지막 성공
    latest_attempt: Send | None  # 이번 회차의 마지막 시도
    attempt_state: str  # "" | "sent" | "unsure" | "failed"
    earlier: Send | None  # 추가 전달 앞 전달분에 보낸 마지막 성공
    link_only_at: datetime.datetime | None
    views: int
    last_viewed: datetime.datetime | None


def _latest_per_order(db: Any, model: Any, condition: Any, order_ids: list[int], limit: int) -> list[Any]:
    """주문마다 최신 ``limit`` 건을 한 번에 읽는다(최신 순)."""
    newest = (model.created_at.desc(), model.id.desc())
    if len(order_ids) == 1:
        # 주문이 하나면 SQL LIMIT 로 끝낸다.
        return (db.query(model).filter(model.order_id == order_ids[0], condition)
                .order_by(*newest).limit(limit).all())
    rank = func.row_number().over(partition_by=model.order_id, order_by=newest).label("row_rank")
    ranked = (db.query(model.id.label("row_id"), rank)
              .filter(model.order_id.in_(order_ids), condition).subquery())
    return (db.query(model).join(ranked, ranked.c.row_id == model.id)
            .filter(ranked.c.row_rank <= limit).order_by(*newest).all())


def load_send_records(
    db: Any, order_ids: Collection[int],
) -> dict[int, tuple[list[OrderEvent], list[OrderShareToken]]]:
    """주문들의 발송 기록과 도면 링크를 조회 두 번으로 읽는다.

    Args:
        db: 활성 DB 세션.
        order_ids: 주문 번호들.

    Returns:
        주문 번호 → (발송 이벤트, 링크). 기록이 없는 주문도 빈 목록 둘로 들어 있다.
    """
    ids = list(dict.fromkeys(int(i) for i in order_ids))
    if not ids:
        return {}
    records: dict[int, tuple[list[OrderEvent], list[OrderShareToken]]] = {i: ([], []) for i in ids}
    for event in _latest_per_order(
            db, OrderEvent, OrderEvent.event_type.in_(_SEND_EVENT_TYPES), ids, _EVENT_LIMIT):
        records[event.order_id][0].append(event)
    for token in _latest_per_order(
            db, OrderShareToken, OrderShareToken.kind.in_(_DRAWING_KINDS), ids, _TOKEN_LIMIT):
        records[token.order_id][1].append(token)
    return records


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _link_ids(event: Any, payload: Mapping[str, Any], at: datetime.datetime | None,
              legacy_candidates: list[Any]) -> frozenset[int]:
    """이 발송에 쓰인 링크 번호들."""
    ids = {i for i in (_int_or_none(payload.get("share_id")),
                       _int_or_none(payload.get("drawing_share_id"))) if i is not None}
    if ("round_at" not in payload and payload.get("kind") == "bundle" and event.event_type == "SHARE_ALIMTALK"
            and "drawing_share_id" not in payload and at is not None):
        for token in legacy_candidates:
            token_at = parse_datetime_utc(token.created_at)
            if token_at is not None and abs(token_at - at) <= _LEGACY_PAIR_WINDOW:
                ids.add(int(token.id))
    return frozenset(ids)


def _sends(events: Sequence[Any], tokens: Sequence[Any], info: RoundInfo,
           round_dt: datetime.datetime | None, whole: bool) -> tuple[Send, ...]:
    """발송 이벤트를 최신 순으로 해석한다(도면 · 묶음만)."""
    out: list[Send] = []
    legacy_candidates = [t for t in tokens if t.kind == "drawing" and t.created_by_user_id is None]
    for event in events:
        payload = event.payload if isinstance(event.payload, Mapping) else {}
        if payload.get("kind") not in _DRAWING_KINDS:
            continue
        at = parse_datetime_utc(event.created_at)
        tagged = "round_at" in payload
        if whole:
            this_round = True
        elif tagged:
            this_round = payload.get("round_at") == info.round_at
        else:
            this_round = bool(round_dt and at and at >= round_dt)
        out.append(Send(
            channel=(FALLBACK_SMS_LABEL if payload.get("source") == "consult_fallback"
                     else _CHANNEL_LABELS.get(event.event_type, "알림톡")),
            status=str(payload.get("status") or ""),
            error=str(payload.get("error") or ""),
            at=at, this_round=this_round,
            tagged_round=_int_or_none(payload.get("round")) if tagged else None,
            tagged_round_at=str(payload.get("round_at") or "") if tagged else None,
            link_ids=_link_ids(event, payload, at, legacy_candidates),
        ))
    return tuple(out)


def _attempt_state(attempt: Send | None) -> str:
    """화면이 기계적으로 읽는 마지막 시도 결과(두 통 방지 경고용)."""
    if attempt is None:
        return ""
    if attempt.status == "sent":
        return "sent"
    return "unsure" if attempt.status == "in_flight" or attempt.error == "network" else "failed"


def _round_transfer_times(sd: Mapping[str, Any]) -> dict[int, list[str]]:
    """회차 → 그 회차 전달 시각들(이력 순서). 회차 규칙은 ``drawing_round_info`` 와 같다."""
    out: dict[int, list[str]] = {}
    requests_seen = 0
    for h in sd.get("drawing_transfer_history") or []:
        if not isinstance(h, Mapping):
            continue
        if h.get("action") == "REQUEST_REVISION":
            requests_seen += 1
        elif h.get("action") == "TRANSFER":
            out.setdefault(1 + requests_seen, []).append(
                str(h.get("transferred_at") or h.get("at") or "").strip())
    return out


def in_window(at: datetime.datetime | None, lo: str, hi: datetime.datetime | None) -> bool:
    """``at`` 이 ``lo``(전달 시각 글자) 이상 ``hi`` 미만인가."""
    lo_dt = parse_datetime_utc(lo) if lo else None
    return bool(at and lo_dt and hi and lo_dt <= at < hi)


def _earlier_send(sends: Sequence[Send], times: list[str],
                  round_dt: datetime.datetime | None) -> Send | None:
    """추가 전달 뒤 같은 회차의 앞 전달분에 보낸 가장 최근 성공 발송."""
    earlier = set(times[:-1])
    if not earlier:
        return None
    for s in sends:
        if s.status != "sent" or s.this_round:
            continue
        if (s.tagged_round_at in earlier) if s.tagged_round_at is not None else in_window(s.at, times[0], round_dt):
            return s
    return None


def _link_only_tokens(tokens: Sequence[Any], sends: Sequence[Send],
                      round_dt: datetime.datetime | None, whole: bool) -> list[Any]:
    """직원이 만들었고 회수하지 않았으며 어떤 발송과도 짝이 아닌 이번 회차 링크(최신 순)."""
    paired: set[int] = set().union(*(s.link_ids for s in sends))
    made = [t for t in tokens
            if t.created_by_user_id is not None and t.revoked_at is None and int(t.id) not in paired]
    if whole:
        return made
    if round_dt is None:
        return []
    return [t for t in made if (parse_datetime_utc(t.created_at) or round_dt) >= round_dt]


def _last_viewed(tokens: Sequence[Any], round_dt: datetime.datetime | None,
                 whole: bool) -> datetime.datetime | None:
    """가장 늦은 열람 시각. 이번 회차 도착 앞의 열람은 치지 않는다."""
    viewed = [parse_datetime_utc(t.last_viewed_at) for t in tokens if t.last_viewed_at is not None]
    latest = max((v for v in viewed if v is not None), default=None)
    if whole or latest is None:
        return latest
    return None if round_dt is None or latest < round_dt else latest


def read_sent_state(
    s_data: Mapping[str, Any] | None, info: RoundInfo,
    events: Sequence[Any], tokens: Sequence[Any], *, whole_history: bool = False,
) -> SentState:
    """읽어 둔 발송 기록과 링크로 지금 회차의 발송 상태를 셈한다.

    Args:
        s_data: 주문 structured_data(읽기만 한다).
        info: ``drawing_round_info(s_data)``.
        events: ``load_send_records`` 가 준 발송 이벤트(최신 순).
        tokens: ``load_send_records`` 가 준 링크(최신 순).
        whole_history: 전달 이력이 없는 옛 주문(회차 0)에서 보낸 기록과 직원이 만든 링크를
            모두 이번 회차로 친다. 회차가 1 이상이면 아무 영향이 없다.

    Returns:
        발송 상태. 회차 0 이고 ``whole_history`` 가 아니면 모두 빈 값이다.
    """
    whole = bool(whole_history and info.round == 0)
    if info.round <= 0 and not whole:
        return SentState((), {}, None, None, "", None, None, 0, None)
    sd = s_data if isinstance(s_data, Mapping) else {}
    round_dt = parse_datetime_utc(info.round_at) if info.round_at else None
    sends = _sends(events, tokens, info, round_dt, whole)
    this_round = [s for s in sends if s.this_round]
    sent = next((s for s in this_round if s.status == "sent"), None)
    latest_attempt = this_round[0] if this_round else None
    link_only = _link_only_tokens(tokens, sends, round_dt, whole)
    counted: set[int] = set().union(*(s.link_ids for s in this_round if s.status == "sent"))
    counted |= {int(t.id) for t in link_only}
    times = _round_transfer_times(sd)
    return SentState(
        sends=sends, round_times=times, sent=sent, latest_attempt=latest_attempt,
        attempt_state=_attempt_state(latest_attempt),
        earlier=None if sent is not None else _earlier_send(sends, times.get(info.round) or [], round_dt),
        link_only_at=parse_datetime_utc(link_only[0].created_at) if link_only else None,
        views=sum(int(t.view_count or 0) for t in tokens if int(t.id) in counted),
        last_viewed=_last_viewed(tokens, round_dt, whole),
    )


__all__ = [
    "FALLBACK_SMS_LABEL", "Send", "SentState", "in_window", "load_send_records", "read_sent_state",
]
