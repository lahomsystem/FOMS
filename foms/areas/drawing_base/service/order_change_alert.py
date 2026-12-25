"""주문이 바뀌었다는 도면 알림의 규칙."""

from __future__ import annotations

import copy
import datetime as _dt
import logging
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.queries.notices import add_notices
from foms.areas.drawing_base.queries.order_change_alert import (
    DEBOUNCE_SECONDS,
    NOTIFICATION_TYPE,
    _find_mergeable_notification,
)
from foms.areas.drawing_base.service.order_change_diff import (
    _ACTIVE_DRAWING_STATUSES,
    _STAGE_RANK,
    _drawing_status,
    _stage_code,
    compute_drawing_relevant_changes,
    drawing_impacting_changes,
)
from foms.areas.drawing_base.service.order_change_text import _ITEM_ROOT_PATH_RE, _party_name, summarize_changes
from foms.core.notify import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_policy import get_assignee_ids
from foms.services.notifications.facts import make_facts
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, Order

logger = logging.getLogger(__name__)

HISTORY_ACTION = "ERP_ORDER_CHANGED"


def _now_str() -> str:
    """타임라인 at 필드용 naive UTC 시각 문자열(프로젝트 naive=UTC 규약)."""
    return now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")


def _parse_history_at(raw: Any) -> Optional[_dt.datetime]:
    """history.at 파싱. 실패 시 None."""
    text = str(raw or "").strip()
    if not text:
        return None
    cleaned = text.replace("Z", "").split(".")[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return _dt.datetime.strptime(cleaned[:19] if "T" in cleaned or " " in cleaned else cleaned[:10], fmt)
        except ValueError:
            continue
    try:
        return _dt.datetime.fromisoformat(cleaned)
    except ValueError:
        return None


def should_alert_drawing_team(order: Order, sd: dict) -> bool:
    """도면팀 알림 게이트. 미충족이면 history/Notification/목록 배지 전부 생략."""
    if _drawing_status(sd) in _ACTIVE_DRAWING_STATUSES:
        return True
    try:
        if get_assignee_ids(order, "DRAWING_DOMAIN"):
            return True
    except Exception:
        logger.warning("get_assignee_ids failed order=%s", getattr(order, "id", None), exc_info=True)
    rank = _STAGE_RANK.get(_stage_code(sd), -1)
    return rank >= _STAGE_RANK["DRAWING"]


_TITLE_HEAD = "주문 내용 변경"

#: 변경 경로의 끝 칸 → 폰 글에 적을 낱말(``facts.ALLOWED_FIELD_WORDS`` 안에서만). 여기 없는 칸(자재 · 내부재 · 메모 …)은 뺀다.
_FIELD_WORD_BY_KEY = {
    "width": "치수", "depth": "치수", "height": "치수", "w": "치수", "d": "치수", "h": "치수",
    "spec": "치수", "spec_rows": "치수", "spec_width": "치수", "spec_depth": "치수", "spec_height": "치수",
    "color": "색상",
    "product_name": "품목",
    "option": "옵션", "options": "옵션", "handle": "옵션",
}
_FIELD_WORD_ORDER = ("치수", "색상", "품목", "옵션", "시공일")


def _alert_title(sd: dict) -> str:
    """종 목록 제목 ``주문 내용 변경 — 고객이름``(고객 이름이 없으면 앞머리만)."""
    name = _party_name(sd, "customer")
    return f"{_TITLE_HEAD} — {name}" if name else _TITLE_HEAD


def _changed_field_words(changes: Sequence[Dict[str, str]]) -> List[str]:
    """변경 줄에서 허용 낱말(치수 · 색상 · 품목 · 옵션 · 시공일)만 뽑는다. 매핑 안 되는 줄은 뺀다."""
    found = set()
    for ch in changes or []:
        path = str(ch.get("path") or "") if isinstance(ch, dict) else ""
        if path == "schedule.construction.date":
            found.add("시공일")
        elif path == "spec_rows":
            found.add("치수")
        elif _ITEM_ROOT_PATH_RE.match(path):
            found.add("품목")  # 항목 추가 · 삭제
        else:
            word = _FIELD_WORD_BY_KEY.get(path.rsplit(".", 1)[-1]) if path.startswith("items.") else None
            if word:
                found.add(word)
    return [w for w in _FIELD_WORD_ORDER if w in found]


def _alert_facts(changes: Sequence[Dict[str, str]]) -> Optional[dict]:
    """알림 사실 칸(``order_content_changed`` + ``fields``). 못 적어도 알림은 만든다(None)."""
    try:
        return make_facts("order_content_changed", fields=_changed_field_words(changes) or None)
    except ValueError:
        logger.warning("order change facts failed", exc_info=True)
        return None


def is_order_change_pending(sd: dict) -> bool:
    """목록/상세 배지용 pending 플래그."""
    drawing = (sd or {}).get("drawing") if isinstance((sd or {}).get("drawing"), dict) else {}
    if bool(drawing.get("order_change_pending")):
        return True
    history = list((sd or {}).get("drawing_transfer_history") or [])
    for entry in reversed(history):
        if not isinstance(entry, dict):
            continue
        if entry.get("action") != HISTORY_ACTION:
            continue
        if bool(entry.get("acked")):
            # 확인은 미확인 항목을 한꺼번에 닫는다(ack_drawing_order_change) — 여기서 끝.
            return False
        changes = entry.get("changes")
        if not isinstance(changes, list) or not changes:
            # changes 를 안 담던 옛 항목은 판정 근거가 없다 — 종전대로 pending.
            return True
        if drawing_impacting_changes(changes):
            return True
        # 도면과 무관한 변경(결제·시공일 등)은 배지 근거가 아니다 — 앞 항목을 더 본다.
    return False


def _set_pending_flag(sd: dict, pending: bool) -> None:
    """structured_data.drawing.order_change_pending 설정."""
    drawing = sd.get("drawing")
    if not isinstance(drawing, dict):
        drawing = {}
        sd["drawing"] = drawing
    drawing["order_change_pending"] = bool(pending)


def _merge_change_lists(
    existing: Sequence[Dict[str, str]],
    incoming: Sequence[Dict[str, str]],
) -> List[Dict[str, str]]:
    """path 기준 최신 to로 merge (from은 최초 유지)."""
    by_path: Dict[str, Dict[str, str]] = {}
    for ch in list(existing) + list(incoming):
        if not isinstance(ch, dict):
            continue
        path = str(ch.get("path") or "")
        if not path:
            continue
        prev = by_path.get(path)
        if prev is None:
            by_path[path] = dict(ch)
        else:
            by_path[path] = {
                **prev,
                "to": ch.get("to"),
                "label": ch.get("label") or prev.get("label"),
            }
    return list(by_path.values())


def _find_mergeable_history(
    history: List[Any],
    *,
    actor_user_id: Optional[int],
    now: _dt.datetime,
) -> Optional[int]:
    """60초 debounce merge 대상 history 인덱스. 없으면 None."""
    if not history:
        return None
    idx = len(history) - 1
    last = history[idx]
    if not isinstance(last, dict) or last.get("action") != HISTORY_ACTION:
        return None
    if actor_user_id is not None and last.get("by_user_id") != actor_user_id:
        return None
    last_at = _parse_history_at(last.get("at"))
    if not last_at:
        return None
    if (now - last_at).total_seconds() > DEBOUNCE_SECONDS:
        return None
    return idx


#: 앞 줄에 합칠 때 다시 쓰는 칸.
_MERGED_FIELDS = ("changes", "changed_fields", "note", "at", "acked", "by_user_id", "by_user_name")


def _record_change(
    old_sd: dict,
    new_sd: dict,
    changes: List[Dict[str, str]],
    *,
    actor_user_id: Optional[int],
    actor_name: str,
    now: _dt.datetime,
) -> Tuple[Dict[str, Any], bool]:
    """변경을 ``new_sd`` 의 이력에 적는다. 같은 사람이 곧바로 또 고쳤으면 앞 줄에 합친다.

    Returns:
        (적은 이력 한 줄, 앞 줄에 합쳤는지).
    """
    # Form PUT may send a stale drawing_transfer_history snapshot — always base on DB old_sd.
    history = list(copy.deepcopy((old_sd or {}).get("drawing_transfer_history") or []))
    merge_idx = _find_mergeable_history(history, actor_user_id=actor_user_id, now=now)
    merged = merge_idx is not None
    # 칸이 빠진 옛 줄에 합칠 때 새 칸이 붙는 차례도 정해 둔다.
    entry: Dict[str, Any] = (
        {**dict.fromkeys(history[merge_idx]), **dict.fromkeys(_MERGED_FIELDS), **history[merge_idx]}
        if merged else {"action": HISTORY_ACTION})
    rows = _merge_change_lists(entry.get("changes") or [], changes) if merged else list(changes)
    entry.update({
        "by_user_id": actor_user_id,
        "by_user_name": actor_name,
        "at": _now_str(),
        "note": summarize_changes(rows),
        "changed_fields": [c.get("path") for c in rows if c.get("path")],
        "changes": rows,
        "acked": False,
    })
    if merged:
        history[merge_idx] = entry
    else:
        history.append(entry)
    new_sd["drawing_transfer_history"] = history
    return entry, merged


def apply_drawing_order_change_alert(
    db: Session, order: Order, old_sd: dict, new_sd: dict,
    *, actor_user_id: Optional[int], actor_name: str,
    old_notes: Any = None, new_notes: Any = None,
    old_is_regional: Any = None, new_is_regional: Any = None,
    old_construction_type: Any = None, new_construction_type: Any = None,
) -> Tuple[Optional[Notification], bool]:
    """diff·게이트 후 history/pending/Notification 반영.

    ``new_sd`` 를 in-place 수정한다. 부르는 쪽이 commit 후
    ``finalize_drawing_order_change_alert`` 를 호출해야 한다.

    Returns:
        (notification_or_None, created_new_bool)
        created_new_bool=False 이면 debounce merge(푸시 재발송 생략 권장).
    """
    if not isinstance(new_sd, dict):
        return None, False

    changes = compute_drawing_relevant_changes(
        old_sd, new_sd, old_notes=old_notes, new_notes=new_notes,
        old_is_regional=old_is_regional, new_is_regional=new_is_regional,
        old_construction_type=old_construction_type, new_construction_type=new_construction_type,
    )
    if not changes or not should_alert_drawing_team(order, new_sd):
        return None, False

    now = now_utc_naive()
    entry, merged = _record_change(
        old_sd, new_sd, changes, actor_user_id=actor_user_id, actor_name=actor_name, now=now)
    # 합쳤으면 누적분으로 판정한다 — 앞선 변경에 도면 항목이 있었으면 배지·알림을 유지한다.
    if not drawing_impacting_changes(entry["changes"]):
        # 도면과 무관한 변경 — 작업실 타임라인에만 남기고 알림·배지는 만들지 않는다.
        # 기존 플래그는 건드리지 않는다(앞선 미확인 도면 변경이 지워지면 안 된다).
        return None, False
    _set_pending_flag(new_sd, True)

    title, facts = _alert_title(new_sd), _alert_facts(entry["changes"])
    message = f"주문 #{order.id} — {entry['note']} (변경: {actor_name})"
    # 이력만 합쳐지고 알림 줄이 없으면 새로 만든다.
    notif = _find_mergeable_notification(
        db, int(order.id), actor_user_id=actor_user_id, now=now) if merged else None
    if notif is not None:
        notif.title, notif.message, notif.facts = title, message, facts
        return notif, False
    return _add_notification(
        db, order, title=title, message=message, facts=facts,
        actor_user_id=actor_user_id, actor_name=actor_name), True


def _add_notification(
    db: Session, order: Order, *, title: str, message: str, facts: Optional[dict],
    actor_user_id: Optional[int], actor_name: str,
) -> Notification:
    """도면팀 알림 줄을 만들고 받을 사람마다 나눠 적는다."""
    notif = add_notices(db, [dict(
        order_id=int(order.id),
        notification_type=NOTIFICATION_TYPE,
        target_team="DRAWING",
        title=title,
        facts=facts,
        message=message,
        created_by_user_id=actor_user_id,
        created_by_name=actor_name,
    )])[0]
    fan_out_new_notification(db, notif, actor_user_id=actor_user_id)
    return notif


def finalize_drawing_order_change_alert(
    db: Session,
    notification: Optional[Notification],
    *,
    created_new: bool,
) -> None:
    """commit 이후 push enqueue + realtime emit.

    debounce merge(created_new=False)는 OS push만 생략하고, 배지 invalidate +
    realtime은 유지해 인박스가 즉시 갱신되게 한다.
    """
    if notification is None:
        return

    if created_new:
        enqueue_push_for_notification(notification.id, db=db)

    recipient_user_ids = resolve_notification_recipient_user_ids(
        db,
        target_team="DRAWING",
        target_manager_name=None,
        include_admin=True,
    )
    invalidate_badge_cache_for_user_ids(recipient_user_ids)
    emit_erp_notification_to_users(
        recipient_user_ids,
        {
            "notification_id": notification.id,
            "order_id": notification.order_id,
            "notification_type": NOTIFICATION_TYPE,
            "title": notification.title,
            "message": notification.message,
        },
    )


def order_change_ack_needed(sd: object) -> bool:
    """확인(ack)하면 바뀌는 것이 있는가 — pending 플래그가 켜졌거나 미확인 변경 이력이 있다.

    라우트가 행 잠금 뒤 이것으로 먼저 가려, 바꿀 것이 없으면 버전을 올리지 않는다.
    :func:`ack_drawing_order_change` 의 쓰기 조건과 같다.
    """
    if not isinstance(sd, dict):
        return False
    if is_order_change_pending(sd):
        return True
    return any(
        isinstance(entry, dict)
        and entry.get("action") == HISTORY_ACTION
        and not bool(entry.get("acked"))
        for entry in (sd.get("drawing_transfer_history") or [])
    )


def ack_drawing_order_change(
    db: Session,
    order: Order,
    *,
    actor_user_id: Optional[int] = None,
    actor_name: str = "",
) -> bool:
    """목록/상세 '확인' — pending 해제 + history acked.

    Returns:
        True if structured_data mutated.
    """
    sd_raw = order.structured_data
    if not isinstance(sd_raw, dict):
        return False
    sd = copy.deepcopy(sd_raw)
    history = list(sd.get("drawing_transfer_history") or [])
    changed = False
    for idx, entry in enumerate(history):
        if not isinstance(entry, dict):
            continue
        if entry.get("action") != HISTORY_ACTION:
            continue
        if bool(entry.get("acked")):
            continue
        updated = dict(entry)
        updated["acked"] = True
        updated["acked_at"] = _now_str()
        if actor_user_id is not None:
            updated["acked_by_user_id"] = actor_user_id
        if actor_name:
            updated["acked_by_name"] = actor_name
        history[idx] = updated
        changed = True
    if is_order_change_pending(sd) or changed:
        sd["drawing_transfer_history"] = history
        _set_pending_flag(sd, False)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        return True
    return False
