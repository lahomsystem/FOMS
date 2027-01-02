"""사용자마다 받을 알림 고르기 — 묶음 · 고를 줄 정본(설계서 2026-12-18-user-notification-choice §4).

관리자가 사용자 수정 화면에서 사람마다 받을 알림을 고른다. 끈 줄 이름(``ChoiceItem.key``) 목록은
``users.notification_off`` 에 담는다. 비어 있으면 다 받는다 — 켠 목록이 아니라 끈 목록이라 새 알림 종류가 생겨도
손대지 않으면 켜진 채로 간다.

끈 알림은 그 사람에게 아예 가지 않는다. 막는 자리(설계서 §6)는 모두 :func:`users_who_turned_off` 하나를 부른다:

- 받는 사람 줄 만들기 ``recipients.ensure_user_states``
- 받는 사람 줄을 직접 만드는 네 곳(긴급 호출 · 하우드 상담 · 지방 주문 빠짐 · 공장 현장 알람)
- 폰 푸시 ``push_sender._send_push_impl``
- 화면에 바로 뜨는 창 ``realtime_notifications.emit_erp_notification_to_users``
- 사내 공지 팝업 · 안 읽은 수(``notices``)

이미 쌓인 알림은 건드리지 않는다. 화면 글은 이 파일이 정본이다(시험이 설계서 표와 맞춰 본다).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Iterable, Optional

from sqlalchemy import func, select

from foms.services.feature_flags import env_bool
from models import User

URGENT_NOTE = "끄면 빨간 긴급 창도 뜨지 않습니다."
LAST_ADMIN_MESSAGE = "'{label}' 알림을 받는 관리자가 한 명은 있어야 합니다. 다른 관리자가 이 알림을 켜 둔 뒤에 끌 수 있습니다."


@dataclass(frozen=True)
class ChoiceItem:
    """고를 줄 하나 — 켜고 끄는 단위. 한 줄이 알림 종류 여러 개를 묶을 수 있다."""

    key: str
    label: str
    types: tuple[str, ...]
    prefixes: tuple[str, ...] = ()
    note: str = ""
    switch: str = ""  # 이 환경 변수를 켜야 쓰는 기능의 알림이면 그 이름


@dataclass(frozen=True)
class ChoiceGroup:
    """묶음 하나 — 화면에서 펼치면 고를 줄이 나온다."""

    key: str
    label: str
    items: tuple[ChoiceItem, ...]


def _item(key: str, label: str, *types: str, prefixes: tuple[str, ...] = (), note: str = "", switch: str = "") -> ChoiceItem:
    return ChoiceItem(key=key, label=label, types=tuple(types), prefixes=prefixes, note=note, switch=switch)


GROUPS: tuple[ChoiceGroup, ...] = (
    ChoiceGroup("urgent", "긴급", (
        _item("urgent_mention", "긴급 호출", "URGENT_MENTION", note=URGENT_NOTE),
        _item("urgent_announcement", "긴급 전체 알림", "URGENT_ANNOUNCEMENT", note=URGENT_NOTE),
        _item("urgent_escalation", "긴급 알림 미확인 다시 알림", "URGENT_ESCALATION", note=URGENT_NOTE),
    )),
    ChoiceGroup("drawing", "도면", (
        _item("drawing_transferred", "도면 도착 · 전달 취소", "DRAWING_TRANSFERRED", "DRAWING_TRANSFER_CANCELLED"),
        _item("drawing_revision", "도면 수정 요청 · 요청 취소", "DRAWING_REVISION", "DRAWING_REVISION_CANCELLED"),
        _item("drawing_factory_request", "공장 도면 수정 요청 · 반려",
              "DRAWING_FACTORY_REQUEST", "DRAWING_FACTORY_REQUEST_REJECTED"),
        _item("drawing_customer_confirmed", "고객 도면 확정", "DRAWING_CUSTOMER_CONFIRMED"),
        _item("drawing_file_removed", "도면 한 장 빠짐", "DRAWING_FILE_REMOVED"),
        _item("drawing_handed_to_production", "생산으로 넘김 · 넘김 늦음",
              "DRAWING_HANDED_TO_PRODUCTION", "DRAWING_HANDOFF_DUE"),
        _item("drawing_date_changed", "시공일 변경(파란 전체 화면)", "DRAWING_DATE_CHANGED"),
        _item("drawing_deadline_due", "도면 마감", "DRAWING_DEADLINE_DUE"),
        _item("erp_order_changed", "도면 있는 주문 내용 바뀜", "ERP_ORDER_CHANGED"),
        _item("drawing_agent_note", "AI 도면팀원 노트", "DRAWING_AGENT_NOTE"),
    )),
    ChoiceGroup("production", "생산", (
        _item("production_order_changed", "생산 주문 변경(시공일 · 품목 취소 · 주문 취소 · 도면 바뀜)",
              "PRODUCTION_ORDER_CHANGED"),
        _item("production_defect_alert", "생산 불량", "PRODUCTION_DEFECT_ALERT"),
        _item("production_floor_stop", "공장 작업 멈춤 알람(빨간 전체 화면)", "PRODUCTION_FLOOR_NEW_GIVEN",
              prefixes=("PRODUCTION_FLOOR_STOP_",)),
        _item("production_floor_notice", "공장 작업 안내 띠", prefixes=("PRODUCTION_FLOOR_NOTICE_",)),
    )),
    ChoiceGroup("shipment", "출고 · 시공", (
        _item("shipment_order_changed", "출고 시공일 변경", "SHIPMENT_ORDER_CHANGED"),
        _item("shipment_load_changed", "상차 공장 바뀜", "SHIPMENT_LOAD_CHANGED"),
        _item("construction_done", "시공 완료 · 취소", "CONSTRUCTION_DONE", "CONSTRUCTION_UNDONE"),
        _item("installer_notices", "시공 배정 · 휴무 결과", "INSTALLER_ASSIGNED", "INSTALLER_DAYOFF_DECIDED"),
        _item("installer_dayoff_canceled", "기사님 휴무 취소", "INSTALLER_DAYOFF_CANCELED"),
        _item("install_checklist", "시공 체크리스트 바뀜(시공 당일)", "INSTALL_CHECKLIST_CHANGED"),
        _item("installer_pay_answer", "시공비 문의 답(회계팀 답이 왔을 때)", "INSTALLER_PAY_INQUIRY_ANSWERED"),
        _item("partner_construction_requested", "협력사 희망 시공일", "PARTNER_CONSTRUCTION_REQUESTED"),
    )),
    ChoiceGroup("remake_as", "재시공 · AS", (
        _item("remake", "재시공 접수 · 공장 전달 · 제작 끝", "REMAKE_REGISTERED", "REMAKE_TO_FACTORY", "REMAKE_MADE"),
        _item("as_drawing", "AS 도면(요청 · 도착 · 수정 · 확인)",
              "AS_DRAWING", "AS_DRAWING_REQUEST", "AS_DRAWING_TRANSFERRED", "AS_DRAWING_REVISION"),
        _item("partner_as_registered", "협력사 AS 접수", "PARTNER_AS_REGISTERED"),
    )),
    ChoiceGroup("sales", "영업 · 실측", (
        _item("measure_same_day_added", "오늘 실측 추가", "MEASURE_SAME_DAY_ADDED"),
        _item("sales_order_assigned", "새 주문 배정", "SALES_ORDER_ASSIGNED"),
        _item("order_hold", "주문 보류 · 보류 풀림 · 보류 확인하는 날", "ORDER_HOLD_ON", "ORDER_HOLD_OFF", "ORDER_HOLD_CHECK",
              switch="FOMS_ORDER_HOLD"),
        _item("sales_commission_deduction", "수수료 차감", "SALES_COMMISSION_DEDUCTION"),
        _item("draft_not_registered", "주문 등록 안 된 초안", "DRAFT_NOT_REGISTERED", "DRAFT_SENT_NOT_REGISTERED"),
        _item("regional_order", "지방 주문 도면 다시 보낼까요 · 지방 주문 빠짐",
              "REGIONAL_SHARE_ASK", "REGIONAL_ORDER_MISSING"),
    )),
    ChoiceGroup("consult", "상담", (
        _item("haud_consult_message", "하우드 상담 새 글", "HAUD_CONSULT_MESSAGE"),
        _item("cs_draft_ready", "AI 상담 초안", "CS_DRAFT_READY"),
        _item("cs_report", "상담 아침 보고 · 약속 기한 넘김", "CS_MORNING_REPORT", "CS_PROMISE_OVERDUE"),
        _item("cs_collect_check", "상담 수집 점검(웹훅 밀림 · 빠진 글)", "CS_WEBHOOK_PENDING", "CS_INBOUND_MISSING"),
        _item("cs_memo", "상담 메모 확인", "CS_MEMO_PUBLIC", "CS_MEMO_UNVERIFIED"),
        _item("cs_model_changed", "상담 AI 모델 바뀜", "CS_MODEL_CHANGED"),
    )),
    ChoiceGroup("naver", "네이버", (
        _item("naver_order_claimed", "네이버 취소 · 반품", "NAVER_ORDER_CLAIMED"),
        _item("naver_auto_dispatch", "네이버 자동 발송", "NAVER_AUTO_DISPATCH"),
        _item("naver_app_expiry", "네이버 앱 인증 만료", "NAVER_APP_EXPIRY"),
    )),
    ChoiceGroup("partner_order", "협력사 주문", (
        _item("partner_order", "협력사 새 주문 · 고침 · 지움", "PARTNER_ORDER_CREATED", "PARTNER_ORDER_INFO_EDITED",
              "PARTNER_ORDER_ITEMS_EDITED", "PARTNER_ORDER_DELETED"),
        _item("partner_statement_due", "협력사 명세서 발행 대기", "PARTNER_STATEMENT_DUE"),
    )),
    ChoiceGroup("notice", "공지 · 물어보기", (
        _item("foms_notice", "사내 공지", "FOMS_NOTICE"),
        _item("announcement", "전체 알림", "ANNOUNCEMENT"),
        _item("brain_ask_team", "팀에 묻기", "BRAIN_ASK_TEAM"),
        _item("brain_change_request", "회사 지식 고침 요청 결과", "BRAIN_CHANGE_REQUEST"),
        _item("erp_action_proposal", "AI 할 일 제안", "ERP_ACTION_PROPOSAL"),
    )),
    ChoiceGroup("admin", "관리", (
        _item("account_requests", "가입 신청 · 비밀번호 재설정 요청", "ACCOUNT_SIGNUP", "ACCOUNT_RESET_REQUEST"),
        _item("worker_status", "서버 작업 멈춤 · 복구", "WORKER_STALLED", "WORKER_RECOVERED"),
        _item("area_returned", "새 화면에 오류가 이어져 옛 화면으로 되돌림", "AREA_RETURNED"),
        _item("installer_pay_inquiry", "시공비 문의(기사님이 보냈을 때)", "INSTALLER_PAY_INQUIRY"),
    )),
)

#: 협력사 직원만 받는 알림 — 이 화면에서 고르지 않는다(협력사 관리 화면 몫, 설계서 §4 '빠지는 것').
PARTNER_ONLY_TYPES = frozenset({
    "PARTNER_NOTICE", "PARTNER_DRAWING_READY", "PARTNER_CONSTRUCTION_DATE", "PARTNER_AS_VISIT",
    "PARTNER_CONSTRUCTION_DONE", "PARTNER_CONSTRUCTION_UNDONE", "PARTNER_HOLD_CHECK",
})

#: 마지막 한 명은 끌 수 없는 관리 줄(사장님 답 2026-12-18 #2) — 켜 둔 활성 관리자가 한 명은 남아야 한다.
ADMIN_GUARDED_KEYS: tuple[str, ...] = ("account_requests", "worker_status", "area_returned")

ITEMS: tuple[ChoiceItem, ...] = tuple(item for group in GROUPS for item in group.items)
ALL_ITEM_KEYS: frozenset[str] = frozenset(item.key for item in ITEMS)
_BY_KEY = {item.key: item for item in ITEMS}
_BY_TYPE = {ntype: item.key for item in ITEMS for ntype in item.types}
_BY_PREFIX = tuple((prefix, item.key) for item in ITEMS for prefix in item.prefixes)


def shown_groups() -> tuple[ChoiceGroup, ...]:
    """화면에 보일 묶음. 아직 켜지 않은 기능의 줄은 뺀다."""
    return tuple(replace(group, items=tuple(item for item in group.items if not item.switch or env_bool(item.switch, False)))
                 for group in GROUPS)


def shown_keys() -> list[str]:
    """화면에 보인 줄 이름. 보이지 않은 줄까지 저장하면 고르지도 않은 알림이 꺼지므로, 저장할 때는 이 줄만 본다."""
    return [item.key for group in shown_groups() for item in group.items]


def item_key_for_type(notification_type: Any) -> Optional[str]:
    """알림 종류가 들어 있는 고를 줄 이름 — 어느 줄에도 없으면 ``None``(그 종류는 거르지 않는다)."""
    ntype = str(notification_type or "").strip().upper()
    if not ntype:
        return None
    if ntype in _BY_TYPE:
        return _BY_TYPE[ntype]
    for prefix, key in _BY_PREFIX:
        if ntype.startswith(prefix):
            return key
    return None


def _clean(value: Any) -> frozenset[str]:
    """칸 값(목록)에서 아는 줄 이름만 — 목록이 아니면 빈 집합."""
    if not isinstance(value, (list, tuple, set, frozenset)):
        return frozenset()
    return frozenset(str(v) for v in value if isinstance(v, str) and v in ALL_ITEM_KEYS)


def read_off(user: Any) -> frozenset[str]:
    """이 사람이 끈 줄 이름 — 칸이 비었거나 꼴이 이상하면 빈 집합, 모르는 이름은 버린다."""
    return _clean(getattr(user, "notification_off", None))


def normalize_off(keys: Iterable[Any]) -> Optional[list[str]]:
    """저장할 값 — 아는 줄 이름만 겹침 없이 정렬해서. 남는 게 없으면 ``None``(칸을 비운다 = 다 받음)."""
    picked = sorted({str(k) for k in (keys or ()) if isinstance(k, str) and k in ALL_ITEM_KEYS})
    return picked or None


def off_keys_by_user(db: Any, user_ids: Iterable[Any]) -> dict[int, frozenset[str]]:
    """주어진 사람 가운데 끈 줄이 하나라도 있는 사람 → 끈 줄 이름. 한 번의 조회.

    ``db`` 는 세션이어도 되고 엔진 연결이어도 된다(커밋 뒤 훅처럼 세션을 못 쓰는 자리 — realtime_notifications).
    """
    ids = {int(uid) for uid in user_ids if uid is not None}
    if not ids:
        return {}
    rows = db.execute(  # perf-ok: bounded by recipient ids
        select(User.id, User.notification_off).where(User.id.in_(ids), User.notification_off.isnot(None))).all()
    out: dict[int, frozenset[str]] = {}
    for uid, value in rows:
        off = _clean(value)
        if off:
            out[int(uid)] = off
    return out


def users_who_turned_off(db: Any, user_ids: Iterable[Any], notification_type: Any) -> set[int]:
    """주어진 사람 가운데 이 알림 종류의 줄을 끈 사람 id — 한 번의 조회. 종류가 어느 줄에도 없으면 빈 집합."""
    key = item_key_for_type(notification_type)
    if key is None:
        return set()
    return {uid for uid, off in off_keys_by_user(db, user_ids).items() if key in off}


def _is_active_admin(user: Any) -> bool:
    return bool(getattr(user, "is_active", False)) and str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"


def validate_off(db: Any, user: Any, off_keys: Optional[list[str]]) -> Optional[str]:
    """이 저장 때문에 관리 줄을 켠 활성 관리자가 0명이 되면 막는 한글 문장, 괜찮으면 ``None``.

    저장 전에 한 명 이상이던 줄이 저장 뒤 0명이 될 때만 막는다(설계서 §7-2 "한 명도 남지 않게 되는 저장").
    이미 0명인 줄은 이 저장 탓이 아니니 막지 않는다 — 직원 저장까지 막히지 않게.

    Args:
        db: 세션.
        user: 저장하려는 사람(역할 · 활성은 저장할 값으로 채워 넘긴다). 저장 뒤 활성 관리자가 아니면 세지 않는다.
        off_keys: 저장할 끈 줄 이름 목록(:func:`normalize_off` 결과).
    """
    new_off = _clean(off_keys or [])
    me = getattr(user, "id", None)
    me = int(me) if me is not None else None
    with db.no_autoflush:  # 저장 전 값(DB 에 있는 그대로)을 센다 — 세션에서 고친 칸이 먼저 써지지 않게
        rows = (db.query(User.id, User.notification_off)
                .filter(func.upper(User.role) == "ADMIN", User.is_active == True)  # noqa: E712
                .all())  # perf-ok: 관리자 수만큼(수 명)
    before = [_clean(value) for (uid, value) in rows]
    after = [_clean(value) for (uid, value) in rows if uid != me]
    if _is_active_admin(user):
        after.append(new_off)
    for key in ADMIN_GUARDED_KEYS:
        had = sum(1 for off in before if key not in off)
        has = sum(1 for off in after if key not in off)
        if has == 0 and had > 0:
            return LAST_ADMIN_MESSAGE.format(label=_BY_KEY[key].label)
    return None


__all__ = [
    "ADMIN_GUARDED_KEYS", "ALL_ITEM_KEYS", "ChoiceGroup", "ChoiceItem", "GROUPS", "ITEMS", "PARTNER_ONLY_TYPES",
    "URGENT_NOTE", "item_key_for_type", "normalize_off", "off_keys_by_user", "read_off", "shown_groups", "shown_keys",
    "users_who_turned_off", "validate_off",
]
