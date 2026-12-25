"""네이버에서 취소 · 반품이 들어오면 알리고 연결 줄에 지난 일을 남긴다."""

from __future__ import annotations

import logging

import copy
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.queries.admins import active_admins
from foms.areas.naver.queries.claim_watch import active_sales_holders
from foms.areas.naver.service.axes import extract_place_status
from foms.areas.naver.service.claim_blocks import claim_reason_text
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, extract_claim_holdback
from foms.areas.naver.service.constants import OWNER_USERNAME
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.grouping import resolve_group_key
from foms.areas.naver.service.link_mirror import apply_claim_mirror
from foms.areas.naver.service.order_fields import group_key_text
from foms.core.notify import fan_out_new_notification
from foms.services.notifications.facts import safe_facts
from foms.services.orders.measure_progress import MeasureProgress, judge_measure_progress
from models import ExternalOrderLink, Notification, Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.claim_watch")

#: 알림 종류. ``push_sender._DEFAULT_P1_TYPES`` 에도 있어야 폰으로 나간다. 빠지면 오류 없이 안 나간다.
NOTIFICATION_TYPE = "NAVER_ORDER_CLAIMED"

#: 연결 줄의 ``triage_state`` 안에서 다시 읽은 기록이 든 칸 이름.
STATE_KEY = "claim_sync"


def changed_external_ids(entries: list[dict]) -> list[str]:
    """바뀐 상품주문 목록에서 상품주문번호를 겹치지 않게 뽑는다.

    취소 · 반품도 이 목록으로 오므로 주문 상태로 거르지 않는다.

    Args:
        entries: 네이버 ``last-changed-statuses`` 의 항목들.

    Returns:
        상품주문번호 목록. 들어온 차례 그대로다.
    """
    out: list[str] = []
    seen: set[str] = set()
    for entry in entries or []:
        external_id = str((entry or {}).get("productOrderId") or "").strip()
        if external_id and external_id not in seen:
            seen.add(external_id)
            out.append(external_id)
    return out


def _notify_targets(session: Session, link: ExternalOrderLink) -> tuple[list[int], list[int]]:
    """알림을 받을 담당자와 관리자를 따로 준다.

    담당자가 있어도 관리자에게 함께 알린다. 관리자이기도 한 담당자는 관리자 알림으로 받으므로 담당자에서 뺀다.
    보류함 계정(:data:`constants.OWNER_USERNAME`)은 사람이 아니라서 담당자로 치지 않는다.

    Returns:
        ``(담당자 번호 목록, 관리자 번호 목록)``. 쓰고 있는 계정만 넣는다.
    """
    holders = active_sales_holders(session, int(link.order_id)) if link.order_id else []
    admin_ids = [int(user.id) for user in active_admins(session)]
    admin_set = set(admin_ids)
    holder_ids = [int(user.id) for user in holders
                  if user.username != OWNER_USERNAME and int(user.id) not in admin_set]
    return holder_ids, admin_ids


#: 알림에 싣는 상품 이름의 최대 길이. 이름이 길면 어느 집인지가 묻힌다.
_PRODUCT_NAME_MAX = 24


def _snapshot_customer(link: ExternalOrderLink) -> str:
    """네이버 원본에서 손님 이름을 꺼낸다. 받는 사람이 먼저고, 없으면 주문한 사람이다. 둘 다 없으면 빈 글자."""
    _order, _po, shipping = unwrap_detail(link.raw_snapshot or {})
    order_part = (link.raw_snapshot or {}).get("order") or {}
    return (str(shipping.get("name") or "").strip()
            or str(order_part.get("ordererName") or "").strip())


def _snapshot_product(link: ExternalOrderLink) -> str:
    """네이버 원본의 상품 이름을 알림에 싣게 줄인다. 없으면 빈 글자."""
    _order, product_order, _shipping = unwrap_detail(link.raw_snapshot or {})
    name = str(product_order.get("productName") or "").strip()
    if len(name) > _PRODUCT_NAME_MAX:
        return name[:_PRODUCT_NAME_MAX] + "…"
    return name


def _order_id_of(links: list[ExternalOrderLink]) -> Optional[int]:
    """집의 연결 줄 가운데 처음 만나는 우리 주문 번호. 아직 주문이 없으면 ``None``."""
    return next((int(row.order_id) for row in links if row.order_id), None)


def _compose(session: Session, links: list[ExternalOrderLink],
             claim: dict) -> tuple[str, str]:
    """집 하나의 취소 · 반품 알림 제목과 본문을 만든다.

    실측을 다녀왔는지에 따라 할 일이 달라 함께 적는다. 아직 우리 주문이 아닌 집은 실측을 알 수 없어 적지 않는다.

    Args:
        session: DB 세션. 주문을 읽는 데만 쓴다.
        links: 한 집에서 같은 상태로 바뀐 연결 줄. 하나는 있어야 한다.
        claim: :func:`extract_claim` 결과.

    Returns:
        ``(제목, 본문)``. 제목은 200자까지다.
    """
    order_id = _order_id_of(links)
    order = session.get(Order, order_id) if order_id else None
    # 실측 일정을 따로 읽으므로 연결 줄마다 재지 않고 집마다 한 번만 잰다.
    progress = judge_measure_progress(order) if order is not None else None
    who = getattr(order, "customer_name", None) or _snapshot_customer(links[0])
    title = _claim_title(claim, who, progress)
    return title[:200], _claim_message(claim, _claim_place(links, order_id, who), progress)


def _claim_title(claim: dict, who: str, progress: Optional[MeasureProgress]) -> str:
    """알림 제목. 실측일이 없는 주문도 그렇다고 적어, 주문이 없는 집과 가린다."""
    title = f"네이버 {claim['label']} — {who}".strip(" —")
    return title if progress is None else f"{title} · {progress.label}"


def _claim_place(links: list[ExternalOrderLink], order_id: Optional[int], who: str) -> str:
    """어느 집인지 찾을 수 있게 주문 번호 · 상품 이름 · 상품주문번호를 잇는다. 주문이 없으면 손님 이름도 적는다."""
    parts = [f"FOMS 주문 #{order_id}" if order_id else "아직 주문으로 만들지 않은 수집분"]
    if not order_id and who:
        parts.append(who)
    product = _snapshot_product(links[0])
    if product:
        parts.append(product)
    extra = f" 외 {len(links) - 1}건" if len(links) > 1 else ""
    parts.append(f"상품주문번호 {links[0].external_id}{extra}")
    return " · ".join(parts)


def _claim_message(claim: dict, place: str, progress: Optional[MeasureProgress]) -> str:
    """알림 본문."""
    reason = claim_reason_text(claim["reason"])
    detail = f" · 사유 {reason}" if reason else ""
    notice = f"{progress.notice} " if progress is not None else ""
    return (
        f"네이버에서 {claim['label']} 상태로 바뀐 주문이 있습니다{detail}. "
        f"{notice}"
        f"({place}) "
        "일정·생산이 잡혀 있으면 진행을 멈추고 네이버 판매자센터에서 확인하세요."
    )


#: 클레임 종류마다 우리가 냈다는 표시가 남는 자리 ``(덩이, 칸)``.
#: 교환은 우리가 내보내는 길이 없어 표시도 없다.
OUR_CLAIM_MARKERS = {
    "CANCEL": ("fulfillment", "canceled_at"),
    "RETURN": ("return", "requested_at"),
}


def _is_our_claim(link: ExternalOrderLink, claim: dict) -> bool:
    """이 취소 · 반품을 우리가 냈는지.

    같은 종류의 표시가 있을 때만 참이다. 종류를 안 가리면 반품을 한 번 접수한 건은 뒤에 손님이 취소해도
    알림이 안 간다. 종류를 모르면 거짓이다.

    Args:
        link: 클레임이 걸린 연결 줄.
        claim: :func:`extract_claim` 결과.
    """
    marker = OUR_CLAIM_MARKERS.get(claim_kind(claim))
    if not marker:
        return False
    bucket_name, key = marker
    state = link.triage_state if isinstance(link.triage_state, dict) else {}
    bucket = state.get(bucket_name)
    if not isinstance(bucket, dict):
        return False
    return bool(bucket.get(key))


def pending_groups(
    session: Session, pending: list[tuple[ExternalOrderLink, dict]],
) -> list[tuple[list[ExternalOrderLink], dict, list[int], list[int]]]:
    """알림을 기다리는 연결 줄을 집 · 상태 · 담당자가 같은 것끼리 묶는다. 묶음마다 알림을 한 번 보낸다.

    한 집이라도 서로 다른 주문에 붙어 담당자가 다르거나 상태가 다르면 알림 글이 달라야 해서 따로 묶는다.

    Args:
        session: DB 세션.
        pending: ``(연결 줄, 클레임)`` 목록.

    Returns:
        ``(연결 줄들, 클레임, 담당자들, 관리자들)`` 목록. 받을 사람이 없는 줄은 빼고, 다음에 다시 읽을 때 또 본다.
    """
    groups: dict[tuple, tuple[list[ExternalOrderLink], dict, list[int], list[int]]] = {}
    for link, claim in pending:
        holders, admins = _notify_targets(session, link)
        if not holders and not admins:
            logger.warning("[NAVER] 클레임 알림 대상이 없다 link=%s", link.id)
            continue
        key = (resolve_group_key(link), claim["status"], tuple(sorted(holders)))
        found = groups.get(key)
        if found is None:
            groups[key] = ([link], claim, list(holders), list(admins))
        else:
            found[0].append(link)
    return list(groups.values())


def notify_claim(session: Session, links: list[ExternalOrderLink], claim: dict,
            holders: list[int], admins: list[int], *, now: datetime) -> int:
    """취소 · 반품을 담당자와 관리자에게 알린다.

    담당자에게는 사람마다 한 줄, 관리자에게는 모두 합쳐 한 줄을 만든다.

    Args:
        session: DB 세션. 커밋은 부르는 쪽이 한다.
        links: :func:`pending_groups` 가 묶은 연결 줄.
        claim: :func:`extract_claim` 결과.
        holders: 담당자 번호 목록. 관리자는 들어 있지 않다.
        admins: 관리자 번호 목록.
        now: 알림에 적을 시각.

    Returns:
        알림을 받는 사람 수. 만든 알림 줄 수가 아니다.
    """
    if not holders and not admins:
        return 0
    title, message = _compose(session, links, claim)
    # 알림을 누르면 이 번호의 집이 펼쳐진다. 집 안의 어느 줄이든 같아서 가장 나중에 모은 줄을 싣는다.
    link_ids = [int(row.id) for row in links if getattr(row, "id", None)]
    facts = safe_facts("naver_order_claimed", link_id=max(link_ids)) if link_ids else None
    common = dict(order_id=_order_id_of(links), notification_type=NOTIFICATION_TYPE,
                  is_urgent=True, title=title, message=message, created_at=now, facts=facts)
    rows = [Notification(target_type="USER", target_user_id=uid, **common)
            for uid in holders]
    if admins:
        rows.append(Notification(target_type="ROLE", target_role="ADMIN", **common))
    for notification in rows:
        session.add(notification)
        session.flush()
        fan_out_new_notification(session, notification)
    return len(holders) + len(admins)


#: 지난 상태를 남기는 최대 건수. 막지 않으면 연결 줄의 ``triage_state`` 가 끝없이 커진다.
_HISTORY_MAX = 20


def _append_history(sync: dict, claim: dict, detail: dict, *, stamp: datetime) -> None:
    """클레임이나 보류 상태가 바뀌었을 때만 ``sync["history"]`` 에 한 줄을 더한다.

    클레임 상태가 그대로여도 보류 상태나 배송비 부담이 바뀌면 남긴다. 클레임이 한 번도 없던 건은 남기지 않는다.

    Args:
        sync: 다시 읽은 기록. ``history`` 만 고친다.
        claim: :func:`extract_claim` 결과.
        detail: 네이버 상세 1건.
        stamp: 다시 읽은 시각.
    """
    history = [row for row in (sync.get("history") or []) if isinstance(row, dict)]
    if not history and not claim["status"]:
        return
    row = _history_row(claim, detail, stamp=stamp)
    if history and all(history[-1].get(key) == row[key] for key in _HISTORY_AXES):
        return
    if not history and sync.get("last_status") is not None:
        # 이력을 남기기 전부터 있던 클레임이라, 이 줄의 시각은 상태가 바뀐 때가 아니라 처음 본 때다.
        row["backfilled"] = True
    history.append(row)
    if len(history) > _HISTORY_MAX:
        # 언제 처음 봤는지 알 수 있게 첫 줄은 남기고 그다음 오래된 것부터 버린다.
        history = history[:1] + history[-(_HISTORY_MAX - 1):]
    sync["history"] = history


#: 앞 줄과 이 칸들이 모두 같으면 바뀐 것이 없다고 본다.
_HISTORY_AXES = ("status", "holdback_status", "fee_pay_method")


def _history_row(claim: dict, detail: dict, *, stamp: datetime) -> dict:
    """지금 상태를 적은 이력 한 줄."""
    holdback = extract_claim_holdback(detail)
    return {
        "at": stamp.isoformat(),
        "status": claim["status"],
        "reason": claim["reason"],
        "holdback_status": holdback["holdback_status"],
        "holdback_block": holdback["holdback_block"],
        "fee_pay_method": holdback["fee_pay_method"],
        "fee_block": holdback["fee_block"],
    }


def refresh_link(link: ExternalOrderLink, detail: dict, *, stamp: datetime,
                  result: dict[str, int]) -> tuple[dict, dict, Optional[dict]]:
    """연결 줄 하나에 상세를 반영하고, 알려야 할 클레임이면 함께 돌려준다.

    Args:
        link: 고칠 연결 줄. 원본과 옮겨 적은 칸은 여기서 바로 고친다.
        detail: 네이버 상세 1건.
        stamp: 다시 읽은 시각.
        result: 건수를 세는 dict. 알림 수를 뺀 셋을 여기서 올린다.

    Returns:
        ``(state, sync, claim)``. ``state`` 와 ``sync`` 는 아직 연결 줄에 되쓰지 않은 사본이다.
        ``claim`` 이 ``None`` 이면 알릴 것이 없다.
    """
    claim = extract_claim(detail)
    _mirror_detail(link, detail)
    state = copy.deepcopy(link.triage_state) if isinstance(link.triage_state, dict) else {}
    sync = dict(state.get(STATE_KEY) or {})
    # 이력보다 먼저 적는다. 그래서 첫 이력 줄에는 늘 ``backfilled`` 가 붙는다.
    sync["last_status"] = claim["status"]
    sync["refreshed_at"] = stamp.isoformat()
    _append_history(sync, claim, detail, stamp=stamp)
    result["refreshed"] += 1
    if not claim["blocking"]:
        return state, sync, None
    result["claimed"] += 1
    return state, sync, claim if _needs_notice(link, claim, sync, result) else None


def _mirror_detail(link: ExternalOrderLink, detail: dict) -> None:
    """네이버 원본을 갈아 끼우고, 목록에서 거르는 데 쓰는 칸에도 새 값을 옮겨 적는다."""
    link.raw_snapshot = copy.deepcopy(detail)
    flag_modified(link, "raw_snapshot")
    place = extract_place_status(detail)
    link.place_order_status = (place["status"] or "")[:20] or None
    # 집 열쇠를 못 만들면 옛 값을 지우지 않는다.
    refreshed_group_key = group_key_text(detail)
    if refreshed_group_key:
        link.group_key = refreshed_group_key
    apply_claim_mirror(link, detail)


def _needs_notice(link: ExternalOrderLink, claim: dict, sync: dict, result: dict[str, int]) -> bool:
    """이 클레임을 알려야 하는지. 우리가 낸 것과 같은 상태로 이미 알린 것은 알리지 않는다.

    우리가 낸 것은 ``sync`` 에 알린 것으로 적고 ``self_claimed`` 를 올린다.
    """
    if _is_our_claim(link, claim):
        logger.info("[NAVER] 우리가 낸 클레임이라 알림을 보내지 않는다 link=%s status=%s",
                    link.id, claim["status"])
        sync["notified_status"] = claim["status"]
        result["self_claimed"] += 1
        return False
    return sync.get("notified_status") != claim["status"]
