"""고객에게 보낸 상태의 규칙.

* 이번 회차에 보낸 것은 발송 기록의 회차 표지로 가린다. 표지가 없는 옛 기록만 시각으로 견준다.
* '보냄'은 문자 · 알림톡 회사가 받아 준 것까지다. 고객 휴대폰에 닿았는지는 알 수 없다.
* 직원이 링크를 만들었는데 짝이 되는 발송이 없으면 '링크만 만듦'이다. 직접 보냈는지는 알 수 없다.
* 표지가 없는 옛 묶음 알림톡은 10초 안에 생긴, 만든 사람이 없는 도면 링크를 짝으로 본다.
"""

from __future__ import annotations

import datetime
from collections.abc import Collection, Mapping, Sequence
from typing import Any, NamedTuple

from foms.areas.drawing_confirm.queries.customer_sent_state import _latest_per_order
from foms.areas.drawing_confirm.service.customer_send import RoundInfo
from foms.services.datetime_kst import parse_datetime_utc
from models import OrderEvent, OrderShareToken

#: '상담 먼저' 카톡이 실패해 서버가 대신 보낸 링크 문자의 이름.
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


def load_send_records(
    db: Any, order_ids: Collection[int],
) -> dict[int, tuple[list[OrderEvent], list[OrderShareToken]]]:
    """주문들의 발송 기록과 도면 링크를 조회 두 번으로 읽는다.

    Args:
        db: DB 세션.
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
    """마지막 시도의 결과. 화면은 이것을 보고 같은 문자가 두 번 가지 않게 알린다."""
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
