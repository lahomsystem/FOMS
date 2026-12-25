"""네이버에서 취소 · 반품이 들어오면 알리고 연결 줄에 지난 일을 남긴다."""

from __future__ import annotations

import logging

import copy
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.axes import extract_place_status
from foms.areas.naver.service.claim_blocks import claim_reason_text
from foms.areas.naver.service.claim_phase import claim_kind, extract_claim, extract_claim_holdback
from foms.areas.naver.service.constants import OWNER_USERNAME
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.grouping import resolve_group_key
from foms.areas.naver.service.link_mirror import apply_claim_mirror
from foms.areas.naver.service.order_fields import group_key_text
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.orders.measure_progress import judge_measure_progress
from models import ExternalOrderLink, Notification, Order, OrderAssignment, User

logger = logging.getLogger("foms.services.integrations.naver_commerce.claim_watch")

#: 알림 타입. push 를 받으려면 ``push_sender._DEFAULT_P1_TYPES`` 에도 등재돼 있어야 한다
#: (미등재면 enqueue 해도 조용히 no-op — 무음 알림의 유일한 기전).
NOTIFICATION_TYPE = "NAVER_ORDER_CLAIMED"

#: ``triage_state`` 안에서 이 기능이 쓰는 키. 도크 체크(checked·assigned_main)와 다른 축이다.
STATE_KEY = "claim_sync"


def changed_external_ids(entries: list[dict]) -> list[str]:
    """변경 이벤트 목록에서 상품주문번호를 중복 없이 뽑는다(상태 불문).

    수집 후보(``mapping.COLLECTIBLE_STATUS``)와 달리 **상태로 거르지 않는다** — 취소·반품도
    변경 이벤트로 오기 때문이다.

    Args:
        entries: ``last-changed-statuses`` 항목 목록.

    Returns:
        상품주문번호 목록(입력 순서 보존).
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
    """알림 받을 **담당자**와 **관리자**를 따로 준다.

    2026-08-26 사용자 확정: 취소는 담당자만 알아서 되는 사건이 아니다(환불·재고·이미 나간
    생산 지시가 걸린다). 담당자가 있어도 관리자에게 함께 올리고, 담당자가 없으면 관리자만
    받는다. 두 목록을 나눠 주는 이유는 알림 row 종류가 다르기 때문이다 — 담당자는
    ``USER`` 알림, 관리자는 ``ROLE`` 알림 **1건**(NOTIF-ROLE-01, 관리자 수만큼 복제 금지).

    보류함 계정(:data:`constants.OWNER_USERNAME`)이 owner 면 사람이 아니므로 담당자가
    없는 것으로 친다.

    Args:
        session: DB 세션.
        link: 클레임이 감지된 외부 주문 링크.

    Returns:
        ``(holder_ids, admin_ids)`` — 활성 담당자 id 목록과 활성 ADMIN id 목록.
        둘 다 비면 알림 대상이 없다는 뜻이다.
    """
    holder_ids: list[int] = []
    if link.order_id:
        rows = (
            session.query(OrderAssignment)
            .filter(
                OrderAssignment.order_id == int(link.order_id),
                OrderAssignment.domain == "SALES",
                OrderAssignment.active.is_(True),
            )
            .all()
        )
        assigned_ids = [int(row.user_id) for row in rows]
        if assigned_ids:
            holders = (
                session.query(User)
                .filter(User.id.in_(assigned_ids), User.is_active.is_(True))
                .all()
            )
            # 미배정 보류함 계정이 owner 면 사람이 아니다 — 담당자 없음으로 친다.

            holder_ids = [int(u.id) for u in holders if u.username != OWNER_USERNAME]
    admins = (
        session.query(User)
        .filter(User.role == "ADMIN", User.is_active.is_(True))
        .all()
    )
    admin_ids = [int(u.id) for u in admins]
    # 담당자가 관리자이기도 하면 ROLE 알림으로 이미 받는다 — 같은 사건을 두 번 주지 않는다.
    admin_set = set(admin_ids)
    holder_ids = [uid for uid in holder_ids if uid not in admin_set]
    return holder_ids, admin_ids


#: 알림 본문에 싣는 상품명 최대 길이. 네이버 상품명은 길다("라홈 무몰딩 붙박이장 로라
#: 시리즈 30cm 푸쉬타입 친환경 E0" — 실물 41자). 통째로 실으면 어느 집인지가 이름에 묻힌다.
_PRODUCT_NAME_MAX = 24


def _snapshot_customer(link: ExternalOrderLink) -> str:
    """원본 스냅샷에서 사람 이름을 꺼낸다(수취인 우선, 없으면 주문자).

    주문으로 만들기 전 수집분은 FOMS 쪽에 이름이 없어 알림이 번호만 남는다.
    :func:`mapping.build_order_kwargs` 와 같은 우선순위를 쓴다(수취인 = 시공 받는 사람).

    Args:
        link: 클레임이 감지된 링크.

    Returns:
        이름(없으면 빈 문자열).
    """
    _order, _po, shipping = unwrap_detail(link.raw_snapshot or {})
    order_part = (link.raw_snapshot or {}).get("order") or {}
    return (str(shipping.get("name") or "").strip()
            or str(order_part.get("ordererName") or "").strip())


def _snapshot_product(link: ExternalOrderLink) -> str:
    """원본 스냅샷의 상품명을 알림용으로 줄인다(없으면 빈 문자열)."""
    _order, product_order, _shipping = unwrap_detail(link.raw_snapshot or {})
    name = str(product_order.get("productName") or "").strip()
    if len(name) > _PRODUCT_NAME_MAX:
        return name[:_PRODUCT_NAME_MAX] + "…"
    return name


def _compose(session: Session, links: list[ExternalOrderLink],
             claim: dict) -> tuple[str, str]:
    """클레임 알림의 제목·본문을 만든다 — 단위는 **집(주문) 1건**이다.

    한 집이 세부옵션(상품주문번호) 여러 건으로 쪼개져 오므로, 링크마다 문안을 만들면
    같은 취소가 알림 4건이 된다(2026-08-25 운영 실사례: 상품주문번호 …391/401/411/421).
    번호는 대표 1개 + "외 N건"으로 적어 사람이 집 하나로 읽게 한다.

    문안에는 **실측 전/후 축**도 함께 나간다(2026-09-07 사용자 요구). 실측을 나가면
    사람·차·시간이 이미 나간 것이라 실측 전 취소와 실측 후 취소는 회수·정산·응대가
    전부 다르고, 담당자가 폰에서 한 줄로 그 차이를 읽어야 한다.

    다만 **알림 단위는 집이고 실측은 ERP 주문 1건의 사실**이다. 그래서 이 집이 붙은
    FOMS 주문이 있을 때만 붙인다 — 아직 주문으로 만들지 않은 수집분에는 실측을 말할
    근거가 없으므로 제목·본문 어디에도 넣지 않는다. 판정·문구는
    :func:`foms.services.orders.measure_progress.judge_measure_progress` 한 곳에서만
    나온다(유령 목록·집 pane 과 같은 함수·같은 낱말).

    Args:
        session: DB 세션(고객명 조회에만 쓴다).
        links: 같은 집에서 같은 상태로 바뀐 링크들(최소 1건, 입력 순서 보존).
        claim: :func:`mapping.extract_claim` 결과(``label``·``reason`` 사용).

    Returns:
        ``(title, message)`` — title 은 200자로 잘라 둔 상태다.
    """
    head = links[0]
    order_id = next((int(row.order_id) for row in links if row.order_id), None)
    order = session.get(Order, order_id) if order_id else None
    # 집 1건당 **한 번만** 잰다. 링크 루프 안에서 부르면 세부옵션 수만큼 실측일
    # 조회(``order.schedule_dates``)가 늘어 5분 스윕이 그만큼 무거워진다.
    progress = judge_measure_progress(order) if order is not None else None
    who = getattr(order, "customer_name", None) or _snapshot_customer(head)
    title = f"네이버 {claim['label']} — {who}".strip(" —")
    if progress is not None:
        # code 가 ``none`` 이어도 붙인다 — 폰에서 표식이 아예 없으면 '주문이 없어서'인지
        # '실측 여부를 모르는 건지' 구별이 안 된다. 모른다는 것도 사실이다.
        title = f"{title} · {progress.label}"
    reason = claim_reason_text(claim["reason"])
    detail = f" · 사유 {reason}" if reason else ""
    where = (f"FOMS 주문 #{order_id}" if order_id
             else "아직 주문으로 만들지 않은 수집분")
    extra = f" 외 {len(links) - 1}건" if len(links) > 1 else ""
    parts = [where]
    # 주문으로 만들기 전 건은 FOMS 안에 이름이 없다 — 원본에서 꺼내 적어야 사람이 찾는다.
    if not order_id and who:
        parts.append(who)
    product = _snapshot_product(head)
    if product:
        parts.append(product)
    parts.append(f"상품주문번호 {head.external_id}{extra}")
    # 주문이 없으면 빈 문자열 — 변경 전 문안과 한 글자도 달라지지 않는다.
    notice = f"{progress.notice} " if progress is not None else ""
    message = (
        f"네이버에서 {claim['label']} 상태로 바뀐 주문이 있습니다{detail}. "
        f"{notice}"
        f"({' · '.join(parts)}) "
        "일정·생산이 잡혀 있으면 진행을 멈추고 네이버 판매자센터에서 확인하세요."
    )
    return title[:200], message


#: 클레임 종류 → **우리가 냈다는 표식**이 남는 자리 ``(버킷, 키)``.
#:
#: 두 자리가 다른 것이 R-3 의 원인이었다. 취소는 ``fulfillment.cancel_order`` 가
#: ``triage_state['fulfillment']['canceled_at']`` 에, 반품은 ``fulfillment.request_return``
#: 이 ``triage_state['return']['requested_at']`` 에 남긴다. 억제 판정이 앞쪽만 읽어서
#: **반품 접수만 경보가 되어 돌아왔다**(2026-08-28).
#:
#: 교환은 우리가 내보내는 경로가 없어서 표식도 없다 — 생기면 여기 한 줄이다.
OUR_CLAIM_MARKERS = {
    "CANCEL": ("fulfillment", "canceled_at"),
    "RETURN": ("return", "requested_at"),
}


def _is_our_claim(link: ExternalOrderLink, claim: dict) -> bool:
    """이 클레임을 **우리가** 냈는가 (판매자 직접 접수 표식).

    표식은 :mod:`fulfillment` 이 집 전체에 남긴다(자리는 :data:`OUR_CLAIM_MARKERS`).
    이 모듈의 상태 키(:data:`STATE_KEY` = ``claim_sync``)와 **다른 축**이라 서로
    덮어쓰지 않는다.

    **종류가 맞을 때만 참이다.** 표식 하나가 모든 클레임을 덮으면, 반품을 한 번 접수한
    링크는 그 뒤 진짜 고객 취소가 나도 영영 조용해진다 — 억제가 사고를 삼키는 쪽으로
    틀리는 것이 이 함수의 유일한 위험이다. 종류를 모르면(빈 문자열) 억제하지 않는다.

    Args:
        link: 클레임이 감지된 링크.
        claim: :func:`mapping.extract_claim` 결과(종류 판정에 쓴다).

    Returns:
        bool: 같은 종류의 우리 표식이 있으면 True.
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


def _pending_groups(
    session: Session, pending: list[tuple[ExternalOrderLink, dict]],
) -> list[tuple[list[ExternalOrderLink], dict, list[int], list[int]]]:
    """알림 대기 링크를 **집 + 상태 + 수신자** 로 묶는다.

    집(:func:`grouping.resolve_group_key`)만으로 묶지 않는 이유: 같은 집이라도 링크가
    서로 다른 FOMS 주문에 붙어 담당자가 갈릴 수 있다(취소 후 재결제로 집이 주문 2건이
    되는 경로). 수신자가 다르면 문안의 "FOMS 주문 #" 도 달라야 하므로 따로 보낸다.
    상태를 키에 넣는 이유: 한 스윕에서 같은 집이 취소 요청과 취소 완료로 갈릴 수 있고,
    두 사건을 한 문장으로 합치면 어느 쪽이 사실인지 알 수 없어진다.

    Args:
        session: DB 세션(담당자 조회).
        pending: ``(link, claim)`` 목록 — 알림이 필요하다고 판정된 것만.

    Returns:
        ``(links, claim, holders, admins)`` 목록. 담당자도 관리자도 없는 링크는 빠진다
        (호출자가 ``notified_status`` 를 안 남겨 다음 스윕에서 다시 시도한다).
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


def _notify(session: Session, links: list[ExternalOrderLink], claim: dict,
            holders: list[int], admins: list[int], *, now: datetime) -> int:
    """취소·반품 발생을 **담당자와 관리자 양쪽**에 알린다.

    담당자에게는 ``target_type='USER'`` 알림을, 관리자에게는 ``target_type='ROLE'`` +
    ``target_role='ADMIN'`` 알림을 **1건만** 만든다 — 관리자 수만큼 Notification 을
    복제하지 않는다(NOTIF-ROLE-01). 담당자가 없으면 ROLE 알림만 남아 예전 폴백 동작과
    같아진다. 수신자별 읽음 상태는 :func:`recipients.fan_out_new_notification` 이
    ``notification_user_states`` 로 만든다. 여기서 "사건 1건"은 **집 1건**이다 —
    세부옵션 수만큼 알림을 만들지 않는다.

    Args:
        session: DB 세션(커밋은 호출자).
        links: 같은 집·같은 상태·같은 담당자인 링크들(:func:`_pending_groups` 산출).
        claim: :func:`mapping.extract_claim` 결과.
        holders: 담당자 사용자 id 목록(관리자와 겹치는 id 는 이미 빠져 있다).
        admins: 활성 ADMIN 사용자 id 목록.
        now: 알림 생성 시각.

    Returns:
        알림이 도달하는 **수신자 수**(대상이 없으면 0). Notification row 수가 아니다 —
        ROLE 알림은 row 1건으로 관리자 전원에게 간다. 호출부 카운터(``notified``)와
        중복 억제(``notified_status``)가 이 값의 "사람 수" 의미에 의존한다.
    """

    if not holders and not admins:
        return 0


    title, message = _compose(session, links, claim)
    order_id = next((int(row.order_id) for row in links if row.order_id), None)
    # 누르면 네이버 주문 처리 화면에서 이 집을 펼친다 — 화면은 링크가 속한 집을 되찾으므로 집 안 어느
    # 링크든 같다. 도크 링크(``dock._workbench_link_url``)와 같이 가장 나중에 수집된 링크를 싣는다.
    link_ids = [int(row.id) for row in links if getattr(row, "id", None)]
    facts = safe_facts("naver_order_claimed", link_id=max(link_ids)) if link_ids else None
    common = dict(order_id=order_id, notification_type=NOTIFICATION_TYPE,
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


#: 이력 최대 보관 건수. 5분 스윕이 같은 링크를 계속 다시 읽으므로 상한이 없으면
#: ``triage_state``(JSONB) 한 칸이 끝없이 커지고, 스냅샷을 갱신할 때마다 그 큰 값을
#: 통째로 다시 써야 한다. 클레임 하나가 지나가는 상태는 요청 → 수거중 → 수거완료 →
#: 완료 정도라 20건이면 취소 후 재결제 왕복까지 담고도 남는다.
_HISTORY_MAX = 20


def _append_history(sync: dict, claim: dict, detail: dict, *, stamp: datetime) -> None:
    """클레임 **상태가 바뀐 순간에만** 이력을 1건 덧붙인다(``sync`` 를 제자리 수정).

    지금까지 남는 것은 ``last_status`` **하나**(최신값)뿐이고 ``raw_snapshot`` 은 스윕마다
    통째로 덮어써졌다. 그래서 클레임이 ``RETURN_REQUEST`` → 수거중 → 수거완료 를 지나가면
    **지나간 상태와 그때의 값이 사라진다.** 스테이징에 진짜 반품이 0건이라 실물 1건이
    유일한 관측 기회인데, 그 1건이 와도 증거가 안 남는 상태였다.

    ``last_status`` 는 건드리지 않는다 — 호출자의 ``notified_status`` 중복 억제가 그 값에
    의존해서, 손대면 알림이 두 번 나간다.

    Args:
        sync: ``triage_state[STATE_KEY]`` 사본(이 함수가 ``history`` 키만 바꾼다).
        claim: :func:`mapping.extract_claim` 결과(``status``·``reason`` 사용).
        detail: 네이버 상세 응답 1건(보류·배송비 귀책을 여기서 훑는다).
        stamp: 이번 스윕 시각.

    Returns:
        None — ``sync['history']`` 를 제자리에서 갱신한다.
    """
    history = [row for row in (sync.get("history") or []) if isinstance(row, dict)]
    status = claim["status"]
    if not history and not status:
        # 클레임이 없던 건의 첫 스윕까지 남기면 링크 전부가 빈 항목을 하나씩 갖는다 —
        # 지나간 상태가 없으니 증거도 아니다. 클레임이 붙은 뒤 다시 빈 값이 되는 것
        # (철회)은 진짜 전이라 그때는 남긴다.
        return
    holdback = extract_claim_holdback(detail)
    # **중복 억제 키에 보류·귀책을 함께 넣는다.** `status` 하나로 막으면
    # `claimStatus` 가 `RETURN_REQUEST` 에 머문 채 `holdbackStatus` 만
    # `None` → `HOLDBACK_REQUEST` → `HOLDBACK_RELEASE` 로 가는 전이가 통째로 버려진다.
    # 그런데 그 축이 바로 이 함수가 존재하는 **유일한 이유**다(승인 분기의 입력).
    # 5분 스윕이 같은 모양을 계속 다시 보는 것은 이 키로도 그대로 막힌다.
    fingerprint = (status, holdback["holdback_status"], holdback["fee_pay_method"])
    if history:
        last = history[-1]
        if (last.get("status"), last.get("holdback_status"),
                last.get("fee_pay_method")) == fingerprint:
            return
    row = {
        "at": stamp.isoformat(),
        "status": status,
        "reason": claim["reason"],
        "holdback_status": holdback["holdback_status"],
        "holdback_block": holdback["holdback_block"],
        "fee_pay_method": holdback["fee_pay_method"],
        "fee_block": holdback["fee_block"],
    }
    if not history and sync.get("last_status") is not None:
        # 이 기능이 배포되기 **전부터** 진행 중이던 클레임이다. 첫 행의 `at` 은 전이
        # 시각이 아니라 배포 후 첫 스윕 시각이라, 표식을 안 남기면 나중에 "이 반품이
        # 언제 요청됐나"에 틀린 날짜로 답한다.
        row["backfilled"] = True
    history.append(row)
    if len(history) > _HISTORY_MAX:
        # 캡을 넘으면 오래된 쪽을 버리되 **첫 행 1건은 고정 보존**한다. 첫 행이 그
        # 클레임이 처음 관측된 시점이라, 그것까지 버리면 "증거를 남긴다"는 목적과
        # 방향이 반대가 된다(상태가 진동하면 실제로 잘려 나간다).
        history = history[:1] + history[-(_HISTORY_MAX - 1):]
    sync["history"] = history


def _refresh_link(link: ExternalOrderLink, detail: dict, *, stamp: datetime,
                  result: dict[str, int]) -> tuple[dict, dict, Optional[dict]]:
    """링크 1건에 상세를 반영하고 **알림이 필요한 claim** 을 돌려준다.

    스냅샷·발주상태·묶음키·``last_status`` 갱신은 여기서 끝낸다. 알림만은 호출자가 집
    단위로 묶어 보내야 해서(같은 집의 세부옵션 4건이 알림 4건이 되던 결함) 여기서는
    보내지 않는다.

    Args:
        link: 갱신 대상 링크(스냅샷·컬럼은 이 함수가 바로 쓴다).
        detail: 네이버 상세 응답 1건.
        stamp: 이번 스윕 시각.
        result: 집계 dict — ``refreshed``·``claimed``·``self_claimed`` 를 여기서 올린다.

    Returns:
        ``(state, sync, claim)`` — ``state``·``sync`` 는 **아직 링크에 되쓰지 않은**
        사본이고(``notified_status`` 는 알림 결과를 본 뒤 호출자가 넣는다),
        ``claim`` 이 None 이 아니면 알림 대기다.
    """
    claim = extract_claim(detail)
    # 원본을 최신으로 갈아 끼운다 — 화면(큐·트리아지·도크)이 전부 스냅샷에서 읽으므로
    # 이것만으로 표시가 최신이 된다.
    link.raw_snapshot = copy.deepcopy(detail)
    flag_modified(link, "raw_snapshot")
    # 발주 상태 사본도 같이 갱신한다 — 판매자센터에서 발주확인을 하면 이 스윕이 첫
    # 목격자다. 안 갱신하면 목록 필터만 옛 값에 머문다(T16-B).
    place = extract_place_status(detail)
    link.place_order_status = (place["status"] or "")[:20] or None
    # 묶음키 사본도 같은 이유로 갱신한다 — 확인 큐는 스냅샷에서 매번 다시 계산하므로,
    # 컬럼만 옛 값에 머물면 두 화면의 집 수가 또 갈린다.
    # 값을 못 만들면 기존 값을 지우지 않는다(폴백보다 옛 사본이 정확하다).
    refreshed_group_key = group_key_text(detail)
    if refreshed_group_key:
        link.group_key = refreshed_group_key
    # 클레임 축 사본도 같은 자리에서 갱신한다(NVMIRROR-01) — 스윕이 클레임의 첫 목격자라
    # 여기서 안 쓰면 사본이 영영 낡는다. 값을 못 뽑으면 옛 사본을 지우지 않는다.
    apply_claim_mirror(link, detail)
    state = copy.deepcopy(link.triage_state) if isinstance(link.triage_state, dict) else {}
    sync = dict(state.get(STATE_KEY) or {})
    sync["last_status"] = claim["status"]
    sync["refreshed_at"] = stamp.isoformat()
    # 지나간 상태를 남긴다 — ``last_status`` 는 최신값 하나뿐이라 전이가 사라진다.
    _append_history(sync, claim, detail, stamp=stamp)
    result["refreshed"] += 1
    if not claim["blocking"]:
        return state, sync, None

    result["claimed"] += 1
    # **우리가 낸 클레임은 알리지 않는다.** 판매자 직접취소(`fulfillment.cancel_order`)나
    # 반품 접수(`fulfillment.request_return`)를 보내면 다음 스윕이 그 결과를 클레임으로
    # 목격하고, 문안이 "일정·생산이 잡혀 있으면 진행을 멈추고 판매자센터에서
    # 확인하세요"인 긴급 알림을 담당자에게 되돌려 보냈다. 방금 자기가 누른 일이 5분 뒤
    # 경보로 돌아온다 — 진짜 고객 클레임과 구분이 안 되니 경보 전체가 무뎌진다
    # (2026-08-24 감사 = 취소, 2026-08-28 R-3 = 반품).
    # 상태 갱신(스냅샷·발주상태·묶음키·last_status)은 그대로 한다. 사실은 사실이고,
    # 화면의 '취소 완료'·'반품 요청' 표시는 이 갱신에서 나온다. 막는 것은 **알림뿐**이다.
    if _is_our_claim(link, claim):
        # 조용히 넘기지 않는다 — 억제도 기록이 남아야 나중에 셀 수 있다.
        logger.info("[NAVER] 우리가 낸 클레임이라 알림을 보내지 않는다 link=%s status=%s",
                    link.id, claim["status"])
        sync["notified_status"] = claim["status"]
        result["self_claimed"] += 1
        return state, sync, None
    # 같은 상태로 두 번 알리지 않는다(5분 폴링이라 중복 방지가 필수).
    if sync.get("notified_status") == claim["status"]:
        return state, sync, None
    return state, sync, claim
