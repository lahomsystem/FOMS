"""바뀐 상품주문 목록을 새것과 이미 가진 것으로 가른다."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.collected_links import collected_external_ids
from foms.areas.naver.service.accounts import (
    IngestAccountError as _IngestAccountError,
    resolve_ingest_account_ids as _resolve_ingest_account_ids,
)
from foms.areas.naver.service.axes import extract_place_status
from foms.areas.naver.service.constants import (
    ACTOR_USERNAME as _ACTOR_USERNAME,
    CHANNEL as _CHANNEL,
    OWNER_USERNAME as _OWNER_USERNAME,
)
from foms.areas.naver.service.detail import COLLECTIBLE_STATUS, unwrap_detail
from foms.areas.naver.service.household_facts import snapshot_keys
from foms.areas.naver.service.link_mirror import claim_mirror_values
from foms.areas.naver.service.order_fields import group_key_text
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.ingest")

# 값은 constants.py 에 있다. 화면 코드는 거기서 읽는다. 이 모듈을 부르면 워커만 써야 할 수집 코드가
# 웹까지 딸려 온다.
CHANNEL = _CHANNEL
ACTOR_USERNAME = _ACTOR_USERNAME
OWNER_USERNAME = _OWNER_USERNAME


@dataclass
class SyncResult:
    """수집을 한 번 돌린 결과. 로그와 관리 화면에 보여 준다."""

    changed: int = 0            # 상태가 바뀌었다고 온 이벤트 수
    candidates: int = 0         # 그중 가져올 상품주문 수(이미 가진 것도 센다)
    fetched: int = 0            # 상세를 실제로 받아온 건수
    collected: int = 0          # 연결 줄로 보관한 건수(주문은 만들지 않는다)
    skipped: int = 0            # 이미 가지고 있어 건너뛴 건수
    pending_review: int = 0     # 꼭 있어야 할 값이 없어 보류한 건수
    claims_refreshed: int = 0   # 이미 모은 주문 중 원본을 새로 받아 바꾼 건수
    claims_flagged: int = 0     # 그중 취소 · 반품 상태인 건수
    claims_notified: int = 0    # 그 때문에 보낸 알림 수
    quiet_collected: int = 0    # 처음 봤는데 결제완료가 아니라 처리할 목록에 넣지 않은 건수
    dropped_by_status: dict[str, int] = field(default_factory=dict)  # 상태별로 가져오지 않은 건수
    link_ids: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """JSON 으로 내보낼 dict 를 만든다.

        수집은 주문을 만들지 않으므로 ``created`` 는 늘 0 이다. 수집을 돌리는 스크립트가
        이 키를 읽으므로 빼지 않는다.
        """
        return {
            "changed": self.changed,
            "candidates": self.candidates,
            "fetched": self.fetched,
            "collected": self.collected,
            "created": 0,
            "skipped": self.skipped,
            "pending_review": self.pending_review,
            "claims_refreshed": self.claims_refreshed,
            "claims_flagged": self.claims_flagged,
            "claims_notified": self.claims_notified,
            "quiet_collected": self.quiet_collected,
            "dropped_by_status": dict(self.dropped_by_status),
            "link_ids": list(self.link_ids),
            "errors": list(self.errors),
        }


# 계정을 찾는 코드는 ``accounts`` 에 있다. 이 모듈의 이름으로 부르는 곳을 위해 이름만 둔다.
IngestAccountError = _IngestAccountError
resolve_ingest_accounts = _resolve_ingest_account_ids


def existing_external_ids(session: Session, external_ids: list[str]) -> set[str]:
    """이미 연결 줄이 있는 상품주문번호를 한꺼번에 찾는다. 한 건씩 묻지 않는다."""
    if not external_ids:
        return set()
    return collected_external_ids(session, external_ids, channel=CHANNEL)


def record_pending(session: Session, *, external_id: str, detail: dict, reason: str) -> None:
    """꼭 있어야 할 값이 없는 건을 보류로 남긴다. 원본도 함께 보관한다."""
    session.add(new_link(external_id, detail, sync_status="PENDING_REVIEW", failure_reason=reason[:2000]))
    session.flush()


def new_link(external_id: str, detail: dict, **own: Any) -> ExternalOrderLink:
    """상세 1건을 담을 연결 줄을 만든다(세션에는 넣지 않는다).

    원본과 함께, 목록 · 집 묶기 · 안 붙은 집 찾기 · 클레임 판정이 원본을 펼치지 않고 읽을 값을
    칸마다 베껴 둔다. 보류한 건도 똑같이 채워야 찾기에서 빠지지 않는다.

    Args:
        external_id: 상품주문번호.
        detail: 상품주문 상세 1건.
        own: 보관과 보류가 저마다 다르게 채우는 칸.
    """
    order = _safe_unwrap(detail)[0] or {}
    return ExternalOrderLink(
        channel=CHANNEL,
        external_id=external_id,
        order_id=None,
        external_order_no=str(order.get("orderId") or "") or None,
        raw_snapshot=detail,
        place_order_status=_place_status_value(detail),
        group_key=_group_key_value(detail),
        **_match_key_values(detail),
        **claim_mirror_values(detail),
        **own,
    )


def _place_status_value(detail: dict) -> Optional[str]:
    """원본에서 발주 상태를 꺼내 칸에 넣을 값으로 만든다.

    기준이 되는 값은 ``raw_snapshot`` 이고, 이 칸은 목록을 거를 때만 쓴다. 꺼내지 못해도 주문을
    놓치면 안 되므로 수집은 계속한다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        상태 문자열(최대 20자). 없으면 ``None``.
    """
    try:
        status = extract_place_status(detail)["status"]
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # 목록을 거를 때만 쓰는 값이라 수집을 막지 않는다
        logger.warning("[NAVER] 발주 상태 추출 실패(무시): %s", exc)
        return None
    return status[:20] or None


def _match_key_values(detail: dict) -> dict[str, Optional[str]]:
    """원본에서 받는 사람 이름 · 전화와 주문자 전화를 꺼낸다.

    기준이 되는 값은 ``raw_snapshot`` 이고, 이 칸들은 오늘 실측인데 주문에 안 붙은 집을 SQL 로 찾을
    때만 쓴다. 꺼내지 못해도 주문을 놓치면 안 되므로 수집은 계속한다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        ``{"recipient_name", "recipient_phone_digits", "orderer_phone_digits"}``.
        꺼내지 못한 값은 ``None`` 이고, 그때는 읽는 쪽이 원본을 직접 본다.
    """
    empty = {"recipient_name": None, "recipient_phone_digits": None,
             "orderer_phone_digits": None}
    try:
        keys = snapshot_keys(detail)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 매칭 축 사본 추출 실패(무시): %s", exc)
        return empty
    return {
        "recipient_name": (keys.get("name") or "")[:80] or None,
        "recipient_phone_digits": (keys.get("recipient_phone") or "")[:20] or None,
        "orderer_phone_digits": (keys.get("orderer_phone") or "")[:20] or None,
    }


def _group_key_value(detail: dict) -> Optional[str]:
    """원본에서 한 집으로 묶는 열쇠를 만든다.

    기준이 되는 값은 ``raw_snapshot`` 이고, 이 칸은 SQL 로 집을 셀 때 쓴다. 만들지 못해도 주문을
    놓치면 안 되므로 수집은 계속한다. 값이 없으면 읽는 쪽이 주문번호로 묶는다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        집 열쇠 문자열. 만들지 못하면 ``None``.
    """
    try:
        return group_key_text(detail) or None
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # 집을 셀 때만 쓰는 값이라 수집을 막지 않는다
        logger.warning("[NAVER] 묶음키 계산 실패(무시): %s", exc)
        return None


def _safe_unwrap(detail: dict) -> tuple[dict, dict, dict]:
    """상세 1건을 :func:`unwrap_detail` 로 나눈다. 실패하면 빈 dict 셋을 주고 계속한다."""
    try:
        return unwrap_detail(detail)
    except Exception as exc:  # noqa: BLE001 — 보류 기록 경로라 실패해도 진행한다
        logger.warning("[NAVER] 상세 unwrap 실패(보류 기록은 계속): %s", exc, exc_info=True)
        return ({}, {}, {})


#: 상태가 없이 온 변경 이벤트를 셀 때 쓰는 이름.
UNKNOWN_STATUS = "UNKNOWN"


def feed_status_map(changed: list[dict]) -> dict[str, str]:
    """변경 이벤트를 상품주문마다 하나로 모아 ``{상품주문번호: 상태}`` 로 만든다.

    한 상품주문에 이벤트가 여럿이면 ``PAYED`` 를 고른다. 결제완료가 하나라도 있으면 처리할 목록에
    들어가야 한다.

    Args:
        changed: ``last-changed-statuses`` 응답 항목 목록.

    Returns:
        상품주문번호와 대문자로 쓴 상태. 번호가 없는 항목은 버린다.
    """
    folded: dict[str, str] = {}
    for entry in changed or []:
        if not isinstance(entry, dict):
            continue
        external_id = str(entry.get("productOrderId") or "")
        if not external_id:
            continue
        if folded.get(external_id) == COLLECTIBLE_STATUS:
            continue
        folded[external_id] = str(entry.get("productOrderStatus") or "").upper() or UNKNOWN_STATUS
    return folded


def partition_feed(
    folded: dict[str, str], known: set[str], *, collect_all: bool,
) -> tuple[list[str], set[str], dict[str, int]]:
    """바뀐 상품주문을 가져올 것과 가져오지 않을 것으로 가른다.

    * ``PAYED`` 는 가져와서 처리할 목록에 넣는다.
    * 처음 보는 번호는 상태가 무엇이든 가져오되 처리할 목록에는 넣지 않는다. 수집을 시작하기 전에
      결제된 주문은 결제완료 이벤트가 다시 오지 않아, 상태로 거르면 끝내 빠진다. 가져올 상태를
      하나하나 적어 두지 않는 것도, 적지 못한 상태의 주문이 빠지기 때문이다.
    * 이미 가진 번호가 결제완료가 아닌 상태로 오면 가져오지 않는다. 나중에 까닭을 찾을 수 있게
      상태별로 세어 둔다.

    Args:
        folded: :func:`feed_status_map` 결과.
        known: 이미 연결 줄이 있는 상품주문번호.
        collect_all: True 면 상태로 거르지 않는다. 지난 구간을 가져올 때 쓴다.

    Returns:
        ``(가져올 번호, 그중 처리할 목록에 넣지 않을 번호, 상태별로 가져오지 않은 건수)``.
    """
    if collect_all:
        return (list(folded.keys()), set(), {})
    candidates: list[str] = []
    quiet: set[str] = set()
    dropped: dict[str, int] = {}
    for external_id, status in folded.items():
        if status == COLLECTIBLE_STATUS:
            candidates.append(external_id)
        elif external_id in known:
            dropped[status] = dropped.get(status, 0) + 1
        else:
            candidates.append(external_id)
            quiet.add(external_id)
    return (candidates, quiet, dropped)
