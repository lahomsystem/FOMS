"""ERP 생산 파이프라인 주문 변경 → 생산 담당 팀 벨 알림.

생산(제작대기/제작중/제작완료) 단계 주문의 시공일 변경·도면 재전달/수정요청·취소를
생산 담당 팀 벨에 알린다. 패턴은 ``drawing_order_change`` 미러 — 단순화: debounce 는
order+type+팀 기준(actor 무관)이다. 생산 알림은 팀 공지 성격이라 누가 바꿨든 같은 주문의
같은 종류 변경은 60초 내 한 줄로 합친다.

2026-12-17 받는 사람을 좁혔다(사장님 답 — 설계서 2026-12-17-notification-text-and-link §4-2):

* 도면 종류(바로 반영 · 다시 옴 · 수정 요청 중)는 **생산팀만** 받는다. 영업 · CS 는 같은 일을 도면 도착 알림으로 따로 받는다.
* 시공일 변경 · 품목 취소 · 주문 취소는 **생산팀 + 그 주문 담당 영업 한 사람**이다. 라홈 · 하우드 · 협력사 주문은 CS 팀이 받고,
  담당 이름이 계정과 안 맞으면 영업팀 전체로 되돌린다(도면 알림과 같은 :func:`drawing_notice_target`).
* 관리자(``skip_admins``)와 시공팀(``muted_teams``)은 그대로 받지 않는다. 받는 사람이 0명이면 옛 규칙(CS · 영업)으로 되돌려 무음 알림을 막는다.

아래는 2026-12-14 까지의 옛 수신 규칙 설명이다(맥락 보존).

수신 팀 = :data:`TARGET_TEAMS`\\ ``= ("CS", "SALES", "PRODUCTION")`` — 생산 첫 화면을 보는 팀
(``foms/services/production/home_access.py``) 안에 있다. 2026-11-21 부터 생산 **쓰기**는 관리자 · 생산팀만이지만
(``PRODUCTION_EDIT``), CS · 영업은 손님과 생산을 잇는 쪽이라 생산 변경을 계속 받는다(보기만). 원래는 ``"PRODUCTION"`` 하나였는데 **그 팀 소속 활성
사용자가 0명**이라(운영 DB 실측 2026-08-05) ``fan_out`` 이 0건 = 아무에게도 안 가는 무음
알림이었다(ADMIN 은 팬아웃 대상이 아니다 — ``recipients`` 모듈 docstring). 2026-12-14 부터는 CS · 영업 · 생산팀 소속이어도
관리자(``role == 'ADMIN'``)는 받지 않는다(사장님 "관리자는 생산 관련 알람 안 받게" — ``skip_admins``). 그래서 CS·영업으로
바꿨다가, 2026-10-27 사용자 결정("생산 단계 도면 수정은 생산팀 전원이 알아야 한다", 생산팀
계정은 전원 만든다)으로 생산팀을 다시 넣었다. CS·영업이 늘 함께 받으므로 생산팀 계정이 아직
0명이어도 무음 알림은 아니다.

``Notification.target_team`` 은 단일 문자열 컬럼이라 **팀당 row 1개**를 만든다(row 가
자기 수신 범위를 정직하게 describe 하도록 — 공용 resolver 의 팀 매칭 의미를 바꾸지 않는다).
한 사용자는 팀 하나에만 속하므로 벨에는 여전히 1건만 보인다.

호출 계약(drawing 과 동일):
    커밋 **전** ``apply_production_change_alert`` (Notification 생성/갱신 + fan_out),
    커밋 **후** ``finalize_production_change_alert`` (push enqueue + 배지 무효화 +
    realtime emit). 알림 실패가 본 트랜잭션을 죽이면 안 되므로 호출부는 try/except 로 감싼다.
    **첫 반환값은 Notification 리스트다**(팀 수만큼) — 호출부는 그대로 finalize 에 넘기는
    opaque handle 로만 쓰므로 호출 코드 변경은 없다.
"""
from __future__ import annotations

import datetime as _dt

from foms.services.datetime_kst import get_today_kst, now_utc_naive
import logging
import re
from typing import Any, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from models import Notification, Order
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.drawing_notice_target import drawing_notice_target
from foms.services.notifications.facts import make_facts, read_facts
from foms.services.orders.manager_names import order_manager_label
from foms.services.notifications.type_catalog import production_change_kind
from foms.services.production import floor_alarm
from foms.services.production_change_alerts import PROD_STAGES

logger = logging.getLogger(__name__)

NOTIFICATION_TYPE = "PRODUCTION_ORDER_CHANGED"
#: 수신 팀(팀당 Notification row 1개). 위 모듈 docstring 의 근거 참조.
TARGET_TEAMS: Tuple[str, ...] = ("CS", "SALES", "PRODUCTION")
DEBOUNCE_SECONDS = 60

_KIND_LABEL = {
    "construction_date": "시공일 변경",
    "drawing": "도면 변경",
    # 생산·시공 단계에서 도면팀이 보낸 도면이 영업 확인 없이 바로 최종이 된 것(바로 반영).
    "drawing_hotfix": "도면 바뀜",
    "cancelled": "주문 취소",
    # 확정 뒤 품목 하나 취소(F-13, 2026-11-09) — 이미 자른 판을 버리지 않게 생산도 알아야 한다. merge=False 로 보낸다.
    "item_cancel": "품목 취소",
}
#: 호출부가 새 이름(facts 이름)으로 불러도 옛 이름으로 맞춰 라벨 · 현장 알람 표를 그대로 쓴다.
_LEGACY_KIND = {"drawing_resent": "drawing", "drawing_revision_requested": "drawing",
                "order_cancelled": "cancelled", "item_cancelled": "item_cancel"}
#: 호출부 kind → 알림 사실 칸 kind(``facts.PRODUCTION_CHANGE_KINDS``). ``drawing`` 은 본문에 따라 둘로 갈린다(:func:`_fact_kind`).
_FACT_KIND = {"construction_date": "construction_date", "drawing_hotfix": "drawing_hotfix",
              "cancelled": "order_cancelled", "item_cancel": "item_cancelled"}
#: 이 종류는 생산팀만 받는다(도면이 바뀐 일 — 영업 · CS 는 도면 도착 알림을 따로 받는다).
DRAWING_FACT_KINDS = frozenset({"drawing_hotfix", "drawing_resent", "drawing_revision_requested"})
_MOVE_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})\s*→\s*(\d{1,2})\s*/\s*(\d{1,2})")
#: 생산 현장 알람(작업 중인 사람 · 반장만 — 설계서 2026-11-28 §6-3)에 적을 사건. 바로 반영(``drawing_hotfix``)은 옛 key 를 아는 전달 API 가 적는다.
_FLOOR_KIND = {"construction_date": "date_changed", "drawing": "drawing_revising", "cancelled": "cancelled",
               "item_cancel": "item_cancelled"}


def _customer_name(order: Order) -> str:
    """주문 고객명(structured_data.parties.customer.name). 없으면 '-'."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name")
    return (name or "").strip() or "-"


def _title_prefix(label: str) -> str:
    """알림 제목 앞부분 ``[생산] <종류> — `` — row 에 종류 칸이 없어 제목으로 종류를 가른다."""
    return f"[생산] {label} — "


def _fact_kind(kind: str, detail: str) -> Optional[str]:
    """호출부 kind → 사실 칸 kind. 도면 다시 보냄은 본문에 '수정요청' 이 있으면 수정 요청 중, 아니면 도면 다시 옴."""
    if kind == "drawing":
        return "drawing_revision_requested" if "수정요청" in detail.replace(" ", "") else "drawing_resent"
    return _FACT_KIND.get(kind)


def _year_near_today(month: int, day: int, today: _dt.date) -> Optional[str]:
    """연도 없는 ``M/D`` 를 오늘 앞뒤 1년 중 오늘과 가장 가까운 날로 맞춰 ``YYYY-MM-DD`` 로 낸다(없는 날이면 None)."""
    best: Optional[_dt.date] = None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            cand = _dt.date(year, month, day)
        except ValueError:
            continue
        if best is None or abs((cand - today).days) < abs((best - today).days):
            best = cand
    return best.isoformat() if best else None


def _parse_move(detail: str) -> Tuple[Optional[str], Optional[str]]:
    """시공일 변경 본문 ``7/6 → 7/4`` 에서 (옛 날짜, 새 날짜). '미정' 이거나 못 읽는 쪽은 None."""
    match = _MOVE_RE.search(detail or "")
    if not match:
        return None, None

    today = get_today_kst()
    a, b, c, d = (int(x) for x in match.groups())
    return _year_near_today(a, b, today), _year_near_today(c, d, today)


def _sheet_numbers(sheets: Optional[Sequence[Any]]) -> Optional[List[int]]:
    """도면 번호 목록을 양의 정수 · 중복 없는 오름차순으로 다듬는다. 비면 None."""
    out = set()
    for raw in sheets or []:
        try:
            num = int(raw)
        except (TypeError, ValueError):
            continue
        if num > 0:
            out.add(num)
    return sorted(out)[:20] or None


def _build_facts(fact_kind: Optional[str], detail: str, *, sheets: Optional[Sequence[Any]],
                 count: Optional[int], date_from: Optional[str], date_to: Optional[str],
                 date: Optional[str] = None) -> Optional[dict]:
    """알림 사실 칸. 칸을 못 적어도(검사 실패) 알림 만들기는 계속하도록 None 을 낸다."""
    if not fact_kind:
        return None
    try:
        if fact_kind == "construction_date":
            if date_from is None and date_to is None and date is None:
                date_from, date_to = _parse_move(detail)
            return make_facts(fact_kind, **{k: v for k, v in (("date_from", date_from), ("date_to", date_to),
                                                              ("date", date)) if v is not None})
        if fact_kind == "drawing_hotfix":
            return make_facts(fact_kind, sheets=_sheet_numbers(sheets))
        if fact_kind == "item_cancelled":
            return make_facts(fact_kind, count=count)
        return make_facts(fact_kind)
    except ValueError:
        logger.warning("production change facts failed kind=%s", fact_kind, exc_info=True)
        return None


def _targets(db: Session, order: Order, fact_kind: Optional[str]) -> List[Tuple[Optional[str], Optional[str], Optional[str]]]:
    """받는 곳 ``(target_team, target_manager_name, target_role)`` 목록(위 모듈 설명의 규칙).

    도면 종류는 생산팀 하나. 그 밖(시공일 · 품목 취소 · 주문 취소 · 종류를 모를 때)은 생산팀 + 그 주문 담당 영업 쪽
    (:func:`drawing_notice_target`) 이다.
    """
    production = ("PRODUCTION", None, None)
    if fact_kind in DRAWING_FACT_KINDS:
        return [production]

    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    sales = drawing_notice_target(db, order_manager_label(sd), partner=is_partner_sd(sd), order_id=order.id)
    return [production, tuple(sales)]  # type: ignore[list-item]


def _same(col: Any, value: Any) -> Any:
    return col.is_(None) if value is None else col == value


def _find_recent_notification(
    db: Session, order_id: int, target: Tuple[Optional[str], Optional[str], Optional[str]], *,
    now: _dt.datetime, fact_kind: Optional[str], label: str,
) -> Optional[Notification]:
    """동일 order+type+**받는 곳** 60초 내 최근 생산 알림이 **같은 종류**면 돌려준다(actor 무관).

    받는 곳(팀 · 담당 이름 · 역할)을 조건에 넣지 않으면 row 중 id 가 큰 하나만 잡혀 다른 row 가 매번 새로
    생성된다(하나는 merge, 다른 하나는 중복). debounce 는 row 단위 개념이므로 row 를 가르는 축을 그대로 따라간다.

    종류는 가장 최근 row 하나만 본다. 종류를 안 보면 '도면 바뀜' 직후의 '시공일 변경'이
    앞 row 제목을 덮어 벨에서 도면 기록이 사라지고, 합친 것으로 쳐서 폰 알림도 안 나갔다
    (2026-10-27 스테이징 실측). 더 앞의 같은 종류 row 로 거슬러 합치지 않는 것은 최신 변경이
    벨 맨 위에 새 줄로 보이게 하려는 것이다.

    종류 맞추기는 사실 칸(``facts.kind``)이 정본이다. 사실 칸이 없는 옛 줄은 제목 앞머리로 맞춘다
    (:func:`production_change_kind`). 새 줄의 사실 칸을 못 적었을 때(``fact_kind`` 없음)도 제목 앞머리로 맞춘다.
    """
    team, manager, role = target
    prev = (
        db.query(Notification)
        .filter(
            Notification.order_id == order_id,
            Notification.notification_type == NOTIFICATION_TYPE,
            _same(Notification.target_team, team),
            _same(Notification.target_manager_name, manager),
            _same(Notification.target_role, role),
        )
        .order_by(Notification.id.desc())
        .first()
    )
    if prev is None or prev.created_at is None:
        return None
    if (now - prev.created_at).total_seconds() > DEBOUNCE_SECONDS:
        return None
    prev_kind = production_change_kind(prev.title, read_facts(prev))
    new_kind = fact_kind or production_change_kind(f"{_title_prefix(label)}x", None)
    if prev_kind is None or prev_kind != new_kind:
        return None
    return prev


def _alert_text(order: Order, kind: str, detail: str, explicit: Optional[str], *, sheets: Optional[Sequence[Any]],
                count: Optional[int], date_from: Optional[str], date_to: Optional[str], date: Optional[str] = None):
    """알림 글 한 벌 ``(라벨, 제목, 본문, 사실 종류, 사실 칸)``. 사실 칸을 못 적었으면 사실 종류도 None."""
    label = _KIND_LABEL.get(kind, "주문 변경")
    title = f"{_title_prefix(label)}{_customer_name(order)}"
    message = f"주문 #{order.id} — {label}" + (f" ({detail})" if detail else "")
    fact_kind = explicit if explicit in DRAWING_FACT_KINDS else _fact_kind(kind, detail)
    facts = _build_facts(fact_kind, detail, sheets=sheets, count=count, date_from=date_from, date_to=date_to, date=date)
    if facts is None:
        fact_kind = None  # 사실 칸을 못 적었으면 제목 앞머리로 합치기를 가른다
    return label, title, message, fact_kind, facts


def _new_row(db: Session, order: Order, target: Tuple[Optional[str], Optional[str], Optional[str]],
             text: Tuple[str, str, Optional[dict]], actor_user_id: Optional[int], actor_name: str) -> Tuple[Notification, int]:
    """받는 곳 하나에 알림 줄을 새로 만들고 받는 사람에게 퍼뜨린다. ``(알림, 새 받는 사람 수)``."""
    from foms.services.notifications.recipients import fan_out_new_notification

    team, manager, role = target
    title, message, facts = text
    notif = Notification(
        order_id=int(order.id),
        notification_type=NOTIFICATION_TYPE,
        target_type="TEAM" if team and not manager and not role else "ORDER",
        target_team=team,
        target_manager_name=manager,
        target_role=role,
        title=title,
        message=message,
        facts=facts,
        created_by_user_id=actor_user_id,
        created_by_name=actor_name or None,
    )
    db.add(notif)
    db.flush()
    # 관리자는 안 받는다(사장님 2026-12-14). 시공팀도 recipients 가 뺀다.
    states = fan_out_new_notification(db, notif, actor_user_id=actor_user_id, skip_admins=True)
    return notif, len(states or [])


def apply_production_change_alert(
    db: Session,
    order: Order,
    kind: str,
    message_detail: str,
    *,
    actor_user_id: Optional[int],
    actor_name: str,
    merge: bool = True,
    floor_material: Optional[dict] = None,
    sheets: Optional[Sequence[Any]] = None,
    count: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    date: Optional[str] = None,
) -> Tuple[List[Notification], bool]:
    """생산 파이프라인 게이트 통과 시 생산 담당 팀 알림을 생성/갱신한다(커밋 전 호출).

    :data:`TARGET_TEAMS` 의 팀마다 row 1개를 만들고 각 row 를 ``fan_out`` 한다.

    Args:
        db: 활성 세션.
        order: 대상 주문(``is_erp_order``·``erp_stage_code`` 로드 상태).
        kind: 'construction_date' | 'drawing' | 'drawing_hotfix' | 'cancelled' | 'item_cancel'. 사실 칸 이름
            ('drawing_resent' · 'drawing_revision_requested' · 'order_cancelled' · 'item_cancelled')으로도 부를 수 있다 —
            'drawing' 은 본문에 '수정요청' 이 있으면 수정 요청 중, 아니면 도면 다시 옴으로 읽는다.
        message_detail: 메시지 상세(예 '7/6 → 7/4'). 없으면 빈 문자열.
        actor_user_id: 변경자 id(선택).
        actor_name: 변경자 표시명.
        merge: False 면 60초 합치기를 하지 않고 늘 새 row(= 늘 push)를 만든다. 도면 바로
            반영은 1분 안에 두 번 고쳐도 매번 폰 알림이 나가야 생산팀이 놓치지 않는다.
            합치기는 종류가 같을 때만이다(:func:`_find_recent_notification`).
        floor_material: 현장 알람 재료에 더할 칸(약속 4 — 품목 취소는 ``drawing_keys`` = 이번에 확정 도면에서 빠지는 장 ·
            ``stopped`` = 그 장에서 같은 tx 에 '작업 멈춤'으로 몫이 닫힌 사람 id, 답 230 ①).

        sheets: 바뀐 도면 번호(``drawing_hotfix`` 알림의 ``facts.sheets`` — 잠금 화면 글 ``도면 2번``).
        count: 취소된 제품 수(``item_cancel`` 의 ``facts.count``).
        date_from, date_to: 시공일 변경의 옛 · 새 날짜(``YYYY-MM-DD``). 안 주면 본문 ``7/6 → 7/4`` 에서 읽는다
            (연도는 오늘과 가장 가까운 해로 맞춘다).
        date: 늘리기만 했으면 생긴 날, 줄이기만 했으면 남은 날(:func:`~foms.services.notifications.date_change.date_change_fields`).

    Returns:
        ``(notifications, created_any)``. 비생산 단계·비ERP면 ``([], False)``. 리스트는
        merge 된 기존 row 와 새로 만든 row 를 모두 담는다(finalize 가 배지·realtime 을
        전부에게 돌려야 하므로). ``created_any`` 는 **하나라도** 신규면 True — push 는
        신규일 때만 나가야 하는데, 팀별로 debounce 상태가 갈릴 수 있어서 보수적으로
        "새 row 가 생겼으면 push" 로 잡는다(중복 push 보다 무음이 더 나쁘다).
    """
    if not getattr(order, "is_erp_order", False):
        return [], False
    if (getattr(order, "erp_stage_code", None) or "") not in PROD_STAGES:
        return [], False

    explicit = kind if kind in _LEGACY_KIND else None  # 호출부가 사실 칸 이름으로 불렀으면 그 이름이 정본
    kind = _LEGACY_KIND.get(kind, kind)
    detail = (message_detail or "").strip()
    if kind in _FLOOR_KIND:  # 커밋 전 — 세션 주머니에 적기만(쿼리 0 · 스위치 꺼짐이면 바로 돌아옴)
        floor_alarm.note(db, _FLOOR_KIND[kind], order.id, {"id": actor_user_id, "name": actor_name}, detail=message_detail,
                         **(floor_material or {}))
    label, title, message, fact_kind, facts = _alert_text(
        order, kind, detail, explicit, sheets=sheets, count=count, date_from=date_from, date_to=date_to, date=date)
    now = now_utc_naive()
    notifications: List[Notification] = []
    created_any = False
    merged_any = False
    new_recipients = 0

    def _add_row(team: Optional[str], manager: Optional[str], role: Optional[str]) -> None:
        nonlocal created_any, new_recipients
        notif, n_states = _new_row(
            db, order, (team, manager, role), (title, message, facts), actor_user_id, actor_name)
        new_recipients += n_states
        notifications.append(notif)
        created_any = True

    for target in _targets(db, order, fact_kind or production_change_kind(title, None)):
        prev = (
            _find_recent_notification(db, int(order.id), target, now=now, fact_kind=fact_kind, label=label)
            if merge else None
        )
        if prev is not None:
            prev.title = title
            prev.message = message
            prev.facts = facts
            notifications.append(prev)
            merged_any = True
            continue
        _add_row(*target)
    if created_any and not merged_any and new_recipients == 0:
        # 받을 사람이 한 명도 없다 — 무음 알림을 막으려고 옛 규칙(영업 · CS 팀)으로 되돌린다.
        for team in ("SALES", "CS"):
            _add_row(team, None, None)
    return notifications, created_any


def finalize_production_change_alert(
    db: Session,
    notifications: Optional[List[Notification]],
    *,
    created_new: bool,
) -> None:
    """커밋 이후: created_new 면 push enqueue, 항상 배지 무효화 + realtime emit.

    debounce merge(created_new=False)는 OS push 만 생략하고 배지/realtime 은 유지한다.

    Args:
        db: 활성 세션.
        notifications: :func:`apply_production_change_alert` 첫 반환값(팀별 row 리스트).
            빈 리스트·``None`` 이면 no-op — 예전 단일 Notification 을 넘겨도 죽지 않게
            받아 준다(구 호출 계약 잔존 방어).
        created_new: 하나라도 신규 row 였는지.
    """
    floor_alarm.flush(db)  # 생산 현장 알람 — 팀 알림 줄이 없어도 적어 둔 것은 보낸다(그래서 아래 돌아옴보다 앞)
    if not notifications:
        return
    if isinstance(notifications, Notification):  # 구 계약 방어(단일 객체)
        notifications = [notifications]
    from models import NotificationUserState
    from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users

    if created_new:
        from foms.services.notifications.push_sender import enqueue_push_for_notification

        for notif in notifications:
            enqueue_push_for_notification(notif.id, db=db)

    for notif in notifications:
        # 실제 받는 사람 줄(state)만 — 관리자는 펼칠 때 빠졌으므로 소켓 · 배지도 관리자에게 가지 않는다(2026-12-14).
        recipient_user_ids = {int(uid) for (uid,) in db.query(NotificationUserState.user_id)
                              .filter(NotificationUserState.notification_id == notif.id)}
        invalidate_badge_cache_for_user_ids(recipient_user_ids)
        emit_erp_notification_to_users(
            recipient_user_ids,
            {
                "notification_id": notif.id,
                "order_id": notif.order_id,
                "notification_type": NOTIFICATION_TYPE,
                "title": notif.title,
                "message": notif.message,
            },
        )
