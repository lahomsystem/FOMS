"""생산 파이프라인 변경 감지·묘비 수집 (태블릿 칸반 변경 가시성).

생산(제작대기/제작중/제작완료) 단계 주문 중 "생산 파이프라인 진입 이후"에 발생한, 일정에
영향을 주는 변경(시공일 변경·도면 재전달/수정요청)을 감지해 카드/시트에 노출한다. 취소
(soft delete)된 주문은 오늘을 넣어 14일간 묘비 카드로 잔류시킨다('불량' 탭과 같은 기간).

확인(ack) 모델은 **사용자 개인별 + 2단계**다:
    - ``alerts`` (미확인, 시끄러운 표시): 본인 ``PRODUCTION_CHANGE_ACK`` 이후로만 사라진다.
      ``created_by_user_id`` 로 누가 확인했는지 구분(생산 인원 각각 — 미확인자는 계속 표기).
    - ``history`` (상설 이력, 조용한 표시): 생산 진입(entry) 이후 전체 변경. 확인해도 남고
      주문이 생산 보드를 떠날 때까지(단계 밖으로 전이 시 entry 윈도 갱신) 유지된다.
묘비는 예외 — 확인 시 소멸(개인별 마커 방식, 아래).

시간 비교 규약(중요):
    라이브 카드 변경 감지(윈도 vs 도면/시공일 이벤트)는 naive-to-naive 시계 비교다.
    ``OrderEvent.created_at``(기본값 ``now_utc_naive``)·``erp_stage_updated_at``
    (``workflow.stage_updated_at = now_utc_naive().isoformat()`` 에서 파생)·
    ``drawing_transfer_history`` 의 ``at``/``transferred_at``(``now_utc_naive``)은 **전부
    UTC-naive 로 통일**되어 dev·운영 모두 직접 비교가 정확하다(tz-aware 변환·혼입 금지).
    단 dev DB 의 **기존** 행은 옛 서버-로컬(KST) 기록이라 과도기 혼재(신규 행만 UTC);
    운영은 기존·신규 모두 UTC 라 무영향.

    도면 이력 시각은 **초까지만** 적히고 창 시작(이벤트 시각)은 백만분의 1초까지 있다 — 도면 이력 줄은 창을 초까지 잘라
    견주고 같은 초는 '뒤'로 본다(:mod:`foms.services.production.change_entry_time`, 사장님 답 198 · 2026-12-02).

    또한 **묘비 ack 판정은 시계 비교를 쓰지 않는다.** ack API가 payload에 ``deleted_at`` 마커를
    심고, 묘비는 그 마커 문자열 동등성으로만 확인 여부를 판정한다(처음엔 ``deleted_at`` 을 KST
    벽시계로 보고 9h skew 를 피하려 했다 — 지금 ``deleted_at`` 은 UTC 고정폭 **글**(``orders.soft_delete``)
    이고, 14일 판정은 :func:`production_tombstone_criteria` 가 한국 날짜로 센다).
"""
from __future__ import annotations

import datetime
from typing import Any

from models import Order, OrderEvent
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.erp_display import _ensure_dict, _normalize_date_to_yyyymmdd
from foms.services.production_dashboard_display import (
    _production_first_item,
    _production_product_label,
    _production_stage_label_from_stage,
)
from foms.services.production_read_model import fetch_production_current_run_ids
from foms.services.orders.drawing_transfer_plan import changed_detail
from foms.services.production.change_entered_at import (DOWNSTREAM_STAGES, INNER_MOVE_EVENT_TYPES, STAGE_MOVE_EVENT_TYPES,
                                                         entered_by_traces)
from foms.services.production.change_entry_time import before_second, parse_entry_time
from foms.services.production.change_tag import (REVISION_REQUEST_LABEL, factory_targets, fix_line_targets, revision_targets,
                                                  successor_idents, transfer_targets)
from foms.services.production.defect_board import WINDOW_DAYS
from foms.services.production.factory_constants import factory_label
from foms.services.production.item_cancel_tag import ITEM_CANCEL_EVENT, cancel_line
from foms.services.production.separate_rows import drop_unmade_outsource
from foms.services.orders.drawing_fix import numbers_text
from foms.services.orders.drawing_fix_marks import FIX_STARTED_EVENT, FIX_STOPPED_EVENT, written_by_current_stage_move
from foms.services.orders.drawing_fix_requests import REJECT_EVENT, reject_detail

__all__ = [
    "PROD_STAGES", "PRODUCTION_CHANGE_EVENT_TYPES", "SHEET_FACTORY_CHANGE_EVENT", "collect_production_change_alerts",
    "collect_production_tombstones", "compute_window_start", "production_tombstone_criteria", "production_tombstone_orders",
]

PROD_STAGES: frozenset[str] = frozenset(
    {"고객컨펌", "CONFIRM", "생산", "PRODUCTION", "시공", "CONSTRUCTION"}
)

#: 묘비가 남는 날 수 — '불량' 탭과 같은 값 하나(사장님 답 243 "(나) 둘을 같은 14일로"). 오늘을 넣어 센다(오늘 − 지운 날 ≤ 13).
_TOMBSTONE_DAYS = WINDOW_DAYS
_KST_TZ = datetime.timezone(datetime.timedelta(hours=9))
#: 생산 · 시공 묶음(D22 바닥선 = 이 묶음 밖에서 안으로) · 단계 이동 이벤트 — 넘어온 때 되짚기 모듈과 같은 값(사장님 답 205).
_DOWNSTREAM_STAGES, _STAGE_MOVE_EVENT_TYPES = DOWNSTREAM_STAGES, STAGE_MOVE_EVENT_TYPES
#: 장의 공장 바뀜(설계서 2026-11-23 §11) — 도면팀이 생산에 내려간 도면을 다른 공장으로 옮김. ``drawing_factory.SHEET_FACTORY_EVENT``
#: 와 같은 값(글자로 둔다 — 도면 규칙 모듈이 생산 모듈을 읽어 거꾸로 가져오면 돌고 돈다).
SHEET_FACTORY_CHANGE_EVENT = "DRAWING_SHEET_FACTORY_CHANGED"
#: 도면팀 [수정 시작] · [수정 취소] · 공장 요청 [요청 반려](설계서 2026-11-25 §6 — '바뀐 것' 한 줄). ``drawing_fix_marks`` ·
#: ``drawing_fix_requests`` 의 이벤트와 같은 값.
DRAWING_FIX_LINE_LABELS: dict[str, str] = {FIX_STARTED_EVENT: "도면 수정 중", FIX_STOPPED_EVENT: "도면 수정 취소",
                                           REJECT_EVENT: "도면 수정 요청 반려"}
_RELEVANT_EVENT_TYPES = (
    "PRODUCTION_CHANGE_ACK",
    *_STAGE_MOVE_EVENT_TYPES,
    *INNER_MOVE_EVENT_TYPES,  # 넘어온 기록 없는 옛 주문의 되짚기가 "안쪽 이동이 있었나"를 본다(답 205)
    "CONSTRUCTION_DATE_CHANGED",
    SHEET_FACTORY_CHANGE_EVENT,
    *DRAWING_FIX_LINE_LABELS,
    ITEM_CANCEL_EVENT,  # 확정 뒤 품목 취소 — '품목 취소' 한 줄(사장님 2026-12-02 답 204, item_cancel_tag.cancel_line)
)
#: 변경 감지가 읽는 이벤트 종류(바깥에서 같은 필터를 쓸 때 이 이름으로 읽는다).
PRODUCTION_CHANGE_EVENT_TYPES = _RELEVANT_EVENT_TYPES


def _date_to_md(value: Any) -> str:
    """YYYY-MM-DD(또는 정규화 가능한 날짜) → 'M/D'. 비거나 파싱 실패 시 '미정'."""
    norm = _normalize_date_to_yyyymmdd(value)
    if not norm:
        return "미정"
    try:
        d = datetime.datetime.strptime(norm, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return "미정"
    return f"{d.month}/{d.day}"


def compute_window_start(
    order: Order, events: list[OrderEvent], user_id: int | None
) -> datetime.datetime | None:
    """주문의 변경 감지 윈도 시작 시각(naive) 계산(사용자 개인별) — 창 시작을 셈하는 곳은 여기 한 곳이다.

    지금 생산·시공 단계면 **생산으로 넘어온 때**와 ``user_id`` 본인의 마지막 ``PRODUCTION_CHANGE_ACK`` 가운데 늦은 쪽(D22 11-11 — 컨펌
    기다림 동안의 변경은 띄우지 않는다). 넘어온 때 = 마지막 생산 진입 사건(:func:`_production_entry_floor`), 없으면 남은 흔적으로 짐작
    (:func:`~foms.services.production.change_entered_at.entered_by_traces`). 마지막 단계 쓰기 시각(``erp_stage_updated_at``)은 제작 완료 ·
    완료 취소 · 수정 제작도 밀어서 여기서 견주지 않는다(사장님 답 205, 2026-12-02 — 예전엔 그 값이 창을 밀어 그 전 변경이 사라졌다).
    그 밖 단계(컨펌 등)는 전과 같다: 본인 ack → 최근 파이프라인 진입 ``STAGE_CHANGED`` → ``erp_stage_updated_at`` → ``created_at``.
    ``user_id`` 가 None 이면 개인 ack 가 없는 것으로 본다(모든 변경 표시).

    Args:
        order: 대상 주문(ORM). 단계 · ``erp_stage_updated_at`` · ``created_at`` · ``structured_data`` 를 읽는다.
        events: 해당 주문의 ``OrderEvent`` 리스트(정렬 무관, :data:`PRODUCTION_CHANGE_EVENT_TYPES`).
        user_id: 현재 사용자 id(개인별 ack 판정). None 이면 개인 ack 없음.

    Returns:
        윈도 시작 naive ``datetime`` 또는 폴백도 없으면 ``None``.
    """
    if getattr(order, "erp_stage_code", None) not in _DOWNSTREAM_STAGES:
        return _window_before_floor(order, events, user_id)
    entered = _production_entry_floor(order, events) or entered_by_traces(order, events)
    return max((t for t in (entered, _last_ack_time(events, user_id)) if t is not None), default=None)


def _production_entry_floor(order: Order, events: list[OrderEvent]) -> datetime.datetime | None:
    """D22(사용자 11-11 "제작 대기 뒤 바뀐 것만"): 지금 생산·시공 단계인 주문의 마지막 생산 진입 시각.

    진입 = 단계 이동 이벤트 중 ``to`` 가 생산·시공이고 ``from`` 이 그 밖(고객컨펌 등)인 것. 지금 컨펌 단계인 주문
    (생산에서 되돌린 것 포함)은 바닥선이 없다 — 컨펌 기다림 알림은 전과 같다.
    """
    if getattr(order, "erp_stage_code", None) not in _DOWNSTREAM_STAGES:
        return None
    times = []
    for e in events:
        if e.event_type not in _STAGE_MOVE_EVENT_TYPES or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        if payload.get("to") in _DOWNSTREAM_STAGES and payload.get("from") not in _DOWNSTREAM_STAGES:
            times.append(e.created_at)
    return max(times) if times else None


def _last_ack_time(events: list[OrderEvent], user_id: int | None) -> datetime.datetime | None:
    """``user_id`` 본인이 낸 마지막 ``PRODUCTION_CHANGE_ACK`` 시각(naive UTC). 없거나 ``user_id`` 가 None 이면 None."""
    ack_times = [
        e.created_at
        for e in events
        if e.event_type == "PRODUCTION_CHANGE_ACK"
        and e.created_at is not None
        and user_id is not None
        and e.created_by_user_id == user_id
    ]
    return max(ack_times) if ack_times else None


def _window_before_floor(
    order: Order, events: list[OrderEvent], user_id: int | None
) -> datetime.datetime | None:
    """생산 · 시공이 아닌 단계(컨펌 등)의 창 — 본인 ack → 파이프라인 진입 → ``erp_stage_updated_at`` → ``created_at``."""
    acked_at = _last_ack_time(events, user_id)
    if acked_at is not None:
        return acked_at

    entry_times: list[datetime.datetime] = []
    for e in events:
        if e.event_type != "STAGE_CHANGED" or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        if payload.get("to") in PROD_STAGES and payload.get("from") not in PROD_STAGES:
            entry_times.append(e.created_at)
    if entry_times:
        return max(entry_times)

    if getattr(order, "erp_stage_updated_at", None) is not None:
        return order.erp_stage_updated_at
    return getattr(order, "created_at", None)


def _build_change_lists(
    events: list[OrderEvent],
    sd: dict[str, Any],
    entry_window: datetime.datetime | None,
    ack_window: datetime.datetime | None,
    acked_at: datetime.datetime | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """단일 주문의 변경을 한 번만 파싱해 두 윈도로 분류한다.

    - ``history``: ``entry_window``(생산 진입) 이후 전체 변경(ack 무관, 상설 이력).
    - ``alerts``: ``ack_window``(본인 확인) 이후 미확인 변경. ``ack_window >= entry_window``
      이므로 alerts ⊆ history. 같은 dict 를 두 리스트에 공유한다(읽기 전용).
    - 창 시작과 **같은 때**는 '앞'이다(빠짐). 단 주문의 지금 단계를 만든 단계 쓰기가 같이 남긴 줄(``same_write`` — 표지로 읽는다)은
      같은 때여도 '뒤'이고, 본인이 실제로 확인한 때(``acked_at``)로만 조용해진다 — 창이 그 쓰기의 단계 시각일 수 있어서다.
    - 도면 이력 줄(초까지만 적힘, ``whole_second``)은 두 창을 초까지 잘라 견주고 같은 초는 '뒤'다 — 들어온 그 초 · 확인한
      그 초에 들어온 줄도 보인다(``change_entry_time.before_second``, 사장님 답 198).

    항목마다 ``at``(바뀐 시각, naive UTC) · ``by_id``(바꾼 사람 id, 모르면 None) · ``by_name``(도면 이력에 적힌
    이름, 없으면 '')을 싣는다 — 생산 첫 화면 '바뀐 것'의 '누가 · 언제'(11-21). 시공일은 이벤트의
    ``created_by_user_id``, 도면은 이력의 ``by_user_id`` · ``by_user_name`` 이다. 쿼리는 늘리지 않는다.

    Returns:
        ``(alerts, history)``.
    """
    alerts: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []

    def _classify(ts: datetime.datetime, item: dict[str, Any], same_write: bool = False, whole_second: bool = False) -> None:
        if whole_second:  # 도면 이력 — 초 단위로 견준다(같은 초 = 뒤)
            before, seen = before_second(ts, entry_window), before_second(ts, ack_window)
        else:
            before = entry_window is not None and (ts < entry_window or (ts == entry_window and not same_write))
            seen_until = acked_at if same_write else ack_window
            seen = seen_until is not None and ts <= seen_until
        if before:
            return
        item["at"] = ts
        history.append(item)
        if not seen:
            alerts.append(item)

    for e in events:
        if e.event_type != "CONSTRUCTION_DATE_CHANGED" or e.created_at is None:
            continue
        payload = e.payload if isinstance(e.payload, dict) else {}
        _from_md = _date_to_md(payload.get("from"))
        _to_md = _date_to_md(payload.get("to"))
        _classify(
            e.created_at,
            {
                "kind": "construction_date",
                "label": "시공일 변경",
                "detail": f"{_from_md} → {_to_md}",
                "from_md": _from_md,
                "to_md": _to_md,
                "by_id": e.created_by_user_id,
                "by_name": "",
            },
        )

    moved = successor_idents(sd)  # 직접 올린 파일이 바꾼 장 — 옛 장 열쇠 → 지금 열쇠(답 99, 쿼리 0)
    for e in events:
        fix_item = _drawing_fix_item(e, moved) if e.created_at is not None else None
        if fix_item is not None:
            _classify(e.created_at, fix_item, written_by_current_stage_move(e.payload, (sd.get("workflow") or {}).get("stage")))

    for e in events:
        if e.event_type != SHEET_FACTORY_CHANGE_EVENT or e.created_at is None:
            continue
        factory_item = _factory_change_item(e)
        if factory_item is not None:
            _classify(e.created_at, factory_item)

    for e in events:  # 확정 뒤 품목 취소 — 이벤트 줄(초 자르기 없음 · 생산 진입 뒤 것만, D22 그대로)
        cancel_item = cancel_line(e.payload, sd, e.created_by_user_id) if e.event_type == ITEM_CANCEL_EVENT and e.created_at else None
        if cancel_item is not None:
            _classify(e.created_at, cancel_item)

    dth = sd.get("drawing_transfer_history")
    for entry in dth if isinstance(dth, list) else []:
        ts = parse_entry_time(entry)
        if ts is None:
            continue
        action = str((entry.get("action") or "")).strip().upper()
        if action == "TRANSFER":
            # 생산·시공 단계 도면팀 바로 반영은 영업 확인 없이 최종이 된다 — 생산이 따로 알아보게.
            label = "도면 바뀜(바로 반영)" if entry.get("hotfix") else "도면 재전달"
        elif action == "REQUEST_REVISION":
            label = REVISION_REQUEST_LABEL  # 카드 표는 이 줄만 오면 "도면 수정 중"(change_tag, UI 평가 G12)
        else:
            continue
        note = entry.get("note")
        by_id = entry.get("by_user_id")
        by_name = entry.get("by_user_name")
        # 생산·시공 단계 수정본은 바뀐 도면 번호 + 메모 "도면 2 바뀜 · 메모: …"(설계서 2026-11-25 §2-4 · §10). 번호가 없는 옛 줄은 메모만.
        changed = entry.get("changed") if action == "TRANSFER" and isinstance(entry.get("changed"), dict) else None
        # 카드 표는 영업 요청이 고른 장(답 66) · 재전달이 새로 들인 장(답 99)에만 — 재전달이 장을 모르면(옛 줄) 키 없음 = 모든 장
        targets = revision_targets(entry, sd, moved) if action == "REQUEST_REVISION" else transfer_targets(entry, moved)
        _classify(
            ts,
            {
                "kind": "drawing",
                "label": label,
                "detail": changed_detail(changed, note) if changed is not None
                else (note.strip() if isinstance(note, str) and note.strip() else ""),
                "by_id": by_id if isinstance(by_id, int) else None,
                "by_name": by_name.strip() if isinstance(by_name, str) else "",
                **({"targets": targets} if action == "REQUEST_REVISION" or targets else {}),
            },
            whole_second=True,
        )
    return alerts, history


def _factory_change_item(event: OrderEvent) -> dict[str, Any] | None:
    """장의 공장 바뀜 한 건 → '바뀜' 항목 "공장 바뀜" · "도면 2/2 1공장 → 2공장"(설계서 2026-11-23 §11, 쿼리 0).

    생산에 내려간 장(도면 번호가 있는 줄)만 싣는다 — 아직 안 보낸 시트만 옮긴 것은 생산 일이 아니라 None. 바꾼 사람은 이벤트의
    ``created_by_user_id``(팀 글은 화면이 붙인다) · payload ``by_name``.
    """
    payload = event.payload if isinstance(event.payload, dict) else {}
    rows = [r for r in payload.get("changes") or [] if isinstance(r, dict) and isinstance(r.get("index"), int)]
    if not rows:
        return None
    detail = ", ".join(
        f"도면 {r['index']}/{r.get('total') or r['index']} {factory_label(r.get('from'))} → {factory_label(r.get('to'))}"
        for r in rows
    )
    by_name = payload.get("by_name")
    return {
        "kind": "factory",
        "label": "공장 바뀜",
        "detail": detail,
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        "targets": factory_targets(rows),  # 옮긴 장(카드 표는 그 장에만 — 답 66)
    }


def _drawing_fix_item(event: OrderEvent, moved: dict[str, str] | None = None) -> dict[str, Any] | None:
    """도면팀 [수정 시작] · [수정 취소] · 공장 요청 [요청 반려] 한 건 → '바뀐 것' 항목 "도면 고치는 중" · "도면 2"(반려는
    "도면 수정 요청 반려" · "도면 3 · 사유: …")(설계서 2026-11-25 §2-4 · §6 · §10, 쿼리 0).

    그 밖 이벤트 · 번호 없는 줄은 None. 누른 사람은 이벤트의 ``created_by_user_id``(팀 글은 화면이 붙인다) · payload ``by_name``.
    ``targets`` = 적힌 장 열쇠(+ 이어받은 열쇠 ``moved``, 답 99 — change_tag.fix_line_targets). 열쇠 없는 옛 줄은 키 없음(= 모든 장).
    """
    label = DRAWING_FIX_LINE_LABELS.get(event.event_type)
    payload = event.payload if isinstance(event.payload, dict) else {}
    numbers = [n for n in payload.get("numbers") or [] if isinstance(n, int) and not isinstance(n, bool)]
    if label is None or not numbers:
        return None
    by_name = payload.get("by_name")
    targets = fix_line_targets(payload, moved)
    return {
        "kind": "drawing",
        "label": label,
        "detail": reject_detail(numbers, str(payload.get("note") or "").strip()) if event.event_type == REJECT_EVENT
        else f"도면 {numbers_text(numbers)}",
        "by_id": event.created_by_user_id,
        "by_name": by_name.strip() if isinstance(by_name, str) else "",
        **({"targets": targets} if targets else {}),
    }


def collect_production_change_alerts(
    db: Any, orders: list[Order], user_id: int | None, *, with_ack_time: bool = False
) -> dict[int, dict[str, Any]]:
    """페이지 주문들의 변경을 2윈도로 배치 계산한다(개인별).

    ``OrderEvent`` 는 ``order_id.in_(ids)`` 단일 쿼리로 로드하고(N+1 금지), 도면 이력은
    이미 로드된 ``structured_data`` 에서 파생한다. 주문별로 변경을 한 번만 파싱해:

    - ``alerts``: 본인 ack 이후 미확인 변경(시끄러운 상태 — 현행 의미).
    - ``history``: 생산 진입 이후 전체 변경(ack 무관, 확인 후에도 남는 상설 이력).
    - ``acked_at``(``with_ack_time`` 일 때만): 본인 마지막 ack 시각(naive UTC, 없으면 None) — 생산 첫 화면
      '확인한 것'의 '확인 시각'(11-21). 같은 이벤트 목록에서 셈해 쿼리는 늘지 않는다.

    Args:
        db: 활성 DB 세션.
        orders: 대상 주문 ORM 리스트(``id``·``structured_data`` 로드 상태여야 함).
        user_id: 현재 사용자 id(개인별 ack 판정). None 이면 개인 ack 없음(alerts==history).
        with_ack_time: True 면 주문마다 ``acked_at`` 을 더한다(기본 꼴은 두 열쇠 그대로).

    Returns:
        ``{order_id: {'alerts': [...], 'history': [...]}}`` (+ ``'acked_at'``).
    """
    result: dict[int, dict[str, Any]] = {}
    ids = [o.id for o in orders if getattr(o, "id", None) is not None]
    if not ids:
        return result

    events_by_order: dict[int, list[OrderEvent]] = {}
    rows = (
        db.query(OrderEvent)
        .filter(
            OrderEvent.order_id.in_(ids),
            OrderEvent.event_type.in_(_RELEVANT_EVENT_TYPES),
        )
        .all()
    )
    for ev in rows:
        events_by_order.setdefault(ev.order_id, []).append(ev)

    for o in orders:
        if getattr(o, "id", None) is None:
            continue
        events = events_by_order.get(o.id, [])
        # entry 윈도(생산 진입, ack 무관) vs ack 윈도(본인 확인). 후자는 전자 이상.
        entry_window = compute_window_start(o, events, None)
        ack_window = compute_window_start(o, events, user_id)
        sd = _ensure_dict(getattr(o, "structured_data", None))
        acked_at = _last_ack_time(events, user_id)
        alerts, history = _build_change_lists(events, sd, entry_window, ack_window, acked_at)
        result[o.id] = {"alerts": alerts, "history": history}
        if with_ack_time:
            result[o.id]["acked_at"] = acked_at
    return result


def production_tombstone_criteria() -> list[Any]:
    """묘비 후보 조건 — 오늘을 넣어 14일 안에 취소(soft delete)된 생산 파이프라인 ERP 주문.

    14일은 **한국 날짜**로 오늘을 넣어 센다(오늘 − 지운 날 ≤ 13) — '불량' 탭(``defect_board_read.window_start_utc``)과 같은 셈(사장님
    답 243, 예전엔 ≤ 14 라 하루 더 남았다). ``deleted_at`` 은 UTC 고정폭 글(``orders.soft_delete``)이라 하한도 같은 꼴 — 한국 시각
    '오늘 − 13일' 0시의 UTC 글 — 로 만들어 칸을 그대로 견준다(칸에 함수를 씌우지 않는다). 예전엔 한국 날짜 글과 견줘 한국 0 ~ 9시에
    지운 주문(UTC 로는 전날)이 하루 일찍 빠졌다(2026-12-01). 렌더와 렌더 전 304 키의 지문이 **같은 조건**을 쓴다.
    """
    first_day = get_today_kst() - datetime.timedelta(days=_TOMBSTONE_DAYS - 1)
    start = datetime.datetime.combine(first_day, datetime.time(0), tzinfo=_KST_TZ)
    cutoff = start.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return [
        Order.status == "DELETED",
        Order.deleted_at.isnot(None),
        Order.deleted_at >= cutoff,
        Order.is_erp_order.is_(True),
        Order.erp_stage_code.in_(sorted(PROD_STAGES)),
    ]


def production_tombstone_orders(db: Any, user: Any, erp_mine_only: bool, partner_org: str = '') -> list[Any]:
    """묘비 후보 주문(ORM, 쿼리 1) — :func:`production_tombstone_criteria` + 협력사 거르기 + ``erp_mine_only`` 면 내 주문만.

    '바뀐 것' 묘비(:func:`collect_production_tombstones` — 본인이 확인한 것은 뺀다)와 날짜 탭 '취소' 묶음(확인과 무관하게 14일,
    ``foms/services/production/cancel_rows.py``)이 같은 한 번을 같이 쓴다(첫 화면 라우트가 읽어 둘에 넘긴다).
    """
    found = db.query(Order).filter(*production_tombstone_criteria()).filter(partner_order_clause(partner_org)).all()
    found = drop_unmade_outsource(db, found)  # 별도 시공 ④ — 시작 전 외주 시공 주문은 안 만든 주문이라 뺀다(외주가 있을 때만 회차 읽기 1)
    if erp_mine_only and user:
        from foms.services.erp_permissions import is_order_related_to_user

        found = [o for o in found if is_order_related_to_user(o, user)]
    return found


def collect_production_tombstones(
    db: Any, user: Any, erp_mine_only: bool, partner_org: str = '', orders: list[Any] | None = None
) -> list[dict[str, Any]]:
    """오늘을 넣어 14일 안에 취소(soft delete)된 생산 파이프라인 주문의 묘비 카드 목록.

    조건: :func:`production_tombstone_orders`(``orders`` 로 이미 읽은 후보를 받으면 다시 안 읽는다). 단, **본인
    (``user.id``)**이 이 삭제 시점 마커(payload.deleted_at 동등)로 확인한 묘비는 제외한다
    (개인별 — 남이 확인해도 내 화면엔 남는다).

    Returns:
        ``[{'id','customer_name','bucket','deleted_md','product_label'}, ...]``.
    """
    candidates = orders if orders is not None else production_tombstone_orders(db, user, erp_mine_only, partner_org)
    if not candidates:
        return []

    user_id = getattr(user, "id", None)
    ids = [o.id for o in candidates]
    ack_markers_by_order: dict[int, set[str]] = {}
    if user_id is not None:
        ack_rows = (
            db.query(OrderEvent)
            .filter(
                OrderEvent.order_id.in_(ids),
                OrderEvent.event_type == "PRODUCTION_CHANGE_ACK",
                OrderEvent.created_by_user_id == user_id,
            )
            .all()
        )
        for ev in ack_rows:
            payload = ev.payload if isinstance(ev.payload, dict) else {}
            marker = payload.get("deleted_at")
            if isinstance(marker, str):
                ack_markers_by_order.setdefault(ev.order_id, set()).add(marker)

    # 묘비 버킷 = 단계 + current run(삭제 시점의 run 은 남아 있다 — 쿼리 1회).
    run_ids = fetch_production_current_run_ids(db, candidates)
    tombstones: list[dict[str, Any]] = []
    for o in candidates:
        # 본인이 이 삭제 시점을 확인한 마커가 있으면 제외(개인별, 시계 비교 없음).
        if str(o.deleted_at) in ack_markers_by_order.get(o.id, ()):
            continue
        sd = _ensure_dict(o.structured_data)
        _first, items = _production_first_item(sd)
        tombstones.append(
            {
                "id": o.id,
                "customer_name": (((sd.get("parties") or {}).get("customer") or {}).get("name")) or "-",
                "bucket": _production_stage_label_from_stage(
                    o.erp_stage_code or "", o.id in run_ids
                ),
                # 지운 때(UTC 글)의 한국 시각 날 — 날짜 장 '취소' 줄(cancel_rows._cancel_md)과 같은 날(2026-12-01: UTC 날을 그대로
                # 써서 한국 0 ~ 9시에 지운 주문이 하루 앞으로 보였다). 14일 판정(production_tombstone_criteria)도 한국 날짜로 센다.
                "deleted_md": _date_to_md(format_datetime_kst(o.deleted_at, "%Y-%m-%d") or ""),
                "product_label": _production_product_label(items),
            }
        )
    return tombstones
