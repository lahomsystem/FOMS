"""바뀐 상품주문 목록을 새것과 이미 가진 것으로 가른다."""

from __future__ import annotations

import logging

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.accounts import (
    IngestAccountError as _IngestAccountError,
    resolve_ingest_account_ids as _resolve_ingest_account_ids,
)
from foms.areas.naver.service.constants import (
    ACTOR_USERNAME as _ACTOR_USERNAME,
    CHANNEL as _CHANNEL,
    OWNER_USERNAME as _OWNER_USERNAME,
)
from foms.areas.naver.service.detail import COLLECTIBLE_STATUS, unwrap_detail
from foms.areas.naver.service.link_mirror import claim_mirror_values
from models import ExternalOrderLink

logger = logging.getLogger(__name__)

# 상수 정본은 constants.py 다(의존성 없는 모듈). web 화면도 같은 값을 알아야 하는데 이 모듈을
# import 하면 web 이 수집 파이프라인을 끌어오게 되어 WORKER 단일 출구 계약이 흐려진다.
CHANNEL = _CHANNEL
ACTOR_USERNAME = _ACTOR_USERNAME
OWNER_USERNAME = _OWNER_USERNAME


@dataclass
class SyncResult:
    """한 번의 수집 실행 결과(운영 로그·관리 화면 표시용)."""

    changed: int = 0            # 변경분 이벤트 총건수
    candidates: int = 0         # 그중 결제완료(PAYED) 후보
    fetched: int = 0            # 상세를 실제로 받아온 건수
    collected: int = 0          # 링크로 보관한 건수(T12 — 주문은 만들지 않는다)
    skipped: int = 0            # 이미 수집된 건(멱등 skip)
    pending_review: int = 0     # 매핑 실패로 보류한 건
    claims_refreshed: int = 0   # 수집 후 변경분 재조회로 원본을 갱신한 건 (T14-F)
    claims_flagged: int = 0     # 그중 취소·반품 상태인 건
    claims_notified: int = 0    # 그로 인해 보낸 알림 건수
    quiet_collected: int = 0    # 처음 본 비결제완료 건(큐 밖으로 수집 — D1)
    dropped_by_status: dict[str, int] = field(default_factory=dict)  # 상태별 버린 건수(D3)
    link_ids: list[int] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        """JSON 출력용 dict(runner --json 이 그대로 찍는다).

        ``created`` 는 **항상 0** 으로 함께 싣는다 — 워터마크에 남은 옛 요약과 관리 화면이
        같은 키를 읽어 오므로 키를 없애면 과거 실행 기록 표시가 깨진다.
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


# 계정 해석기는 ``accounts`` 로 옮겼다(주문 생성이 web 에서도 일어나므로 — WORKER 단일 출구
# 계약 때문에 web 이 이 모듈을 import 하면 안 된다). 기존 호출자·테스트를 위해 이름만 남긴다.
IngestAccountError = _IngestAccountError
resolve_ingest_accounts = _resolve_ingest_account_ids


def existing_external_ids(session: Session, external_ids: list[str]) -> set[str]:
    """이미 링크된 ``productOrderId`` 집합을 배치 조회로 구한다(N+1 금지)."""
    if not external_ids:
        return set()
    rows = (
        session.query(ExternalOrderLink.external_id)
        .filter(
            ExternalOrderLink.channel == CHANNEL,
            ExternalOrderLink.external_id.in_(external_ids),
        )
        .all()
    )
    return {row[0] for row in rows}


def _record_pending(session: Session, *, external_id: str, detail: dict, reason: str) -> None:
    """매핑 실패 건을 주문 없이 보류 링크로 남긴다(원본 보존).

    보류분도 매칭 축 사본을 채운다 — 보류라고 해서 "안 붙은 집" 짚기에서 빠지면,
    사람이 손볼 건일수록 화면이 조용해진다.
    """
    _order, product_order, _shipping = _safe_unwrap(detail)
    match_keys = _match_key_values(detail)
    session.add(
        ExternalOrderLink(
            channel=CHANNEL,
            external_id=external_id,
            order_id=None,
            external_order_no=str((_order or {}).get("orderId") or "") or None,
            raw_snapshot=detail,
            sync_status="PENDING_REVIEW",
            place_order_status=_place_status_value(detail),
            group_key=_group_key_value(detail),
            recipient_name=match_keys["recipient_name"],
            recipient_phone_digits=match_keys["recipient_phone_digits"],
            orderer_phone_digits=match_keys["orderer_phone_digits"],
            # 클레임 축 사본 — 유령 스캔·다시 읽기 판정이 TOAST 를 안 읽게 한다(NVMIRROR-01).
            **claim_mirror_values(detail),
            failure_reason=reason[:2000],
        )
    )
    session.flush()


def _place_status_value(detail: dict) -> Optional[str]:
    """원본에서 발주 상태를 뽑아 컬럼에 넣을 값으로 만든다(없으면 None).

    정본은 ``raw_snapshot`` 이고 이 컬럼은 필터 전용 사본이다 — 추출이 실패해도 수집은
    막지 않는다(못 받은 주문은 되돌릴 수 없다).

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        상태 문자열(최대 20자) 또는 None.
    """
    try:
        from foms.services.integrations.naver_commerce.mapping import extract_place_status

        status = extract_place_status(detail)["status"]
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # 표시용 값이라 흐름을 막지 않는다
        logger.warning("[NAVER] 발주 상태 추출 실패(무시): %s", exc)
        return None
    return status[:20] or None


def _match_key_values(detail: dict) -> dict[str, Optional[str]]:
    """원본에서 매칭 축 사본(수령인명·수취인 전화·주문자 전화)을 뽑는다.

    ``_group_key_value`` 와 같은 규약이다 — 정본은 ``raw_snapshot`` 이고 이 값들은 SQL 이
    "오늘 실측인데 안 붙은 집"을 좁힐 수 있게 두는 필터 전용 사본이다. 추출이 실패해도
    수집은 막지 않는다(못 받은 주문은 되돌릴 수 없다).

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        ``{"recipient_name", "recipient_phone_digits", "orderer_phone_digits"}``.
        못 뽑으면 값은 None(읽는 쪽이 옛 스캔 경로로 폴백한다).
    """
    empty = {"recipient_name": None, "recipient_phone_digits": None,
             "orderer_phone_digits": None}
    try:
        from foms.services.integrations.naver_commerce.order_candidates import _snapshot_keys

        keys = _snapshot_keys(detail)
    except (ValueError, TypeError, AttributeError, KeyError, ImportError) as exc:
        logger.warning("[NAVER] 매칭 축 사본 추출 실패(무시): %s", exc)
        return empty
    return {
        "recipient_name": (keys.get("name") or "")[:80] or None,
        "recipient_phone_digits": (keys.get("recipient_phone") or "")[:20] or None,
        "orderer_phone_digits": (keys.get("orderer_phone") or "")[:20] or None,
    }


def _group_key_value(detail: dict) -> Optional[str]:
    """원본에서 묶음('집') 키를 만들어 컬럼에 넣을 값으로 만든다(못 만들면 None).

    ``_place_status_value`` 와 같은 규약이다 — 정본은 ``raw_snapshot`` 이고 이 컬럼은
    이력 표가 SQL 로 집을 셀 수 있게 하는 사본이다. 추출이 실패해도 수집은 막지 않는다
    (못 받은 주문은 되돌릴 수 없다). 값이 없으면 읽는 쪽이 주문번호로 폴백한다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        묶음키 문자열 또는 None.
    """
    try:
        from foms.services.integrations.naver_commerce.mapping import group_key_text

        return group_key_text(detail) or None
    except (ValueError, TypeError, AttributeError, KeyError) as exc:  # 표시용 사본이라 흐름을 막지 않는다
        logger.warning("[NAVER] 묶음키 계산 실패(무시): %s", exc)
        return None


def _safe_unwrap(detail: dict) -> tuple[dict, dict, dict]:
    """매핑 모듈의 unwrap 을 쓰되 실패해도 흐름을 막지 않는다."""

    try:
        return unwrap_detail(detail)
    except Exception as exc:  # noqa: BLE001 - 보류 기록 경로라 실패해도 진행한다
        logger.warning("[NAVER] 상세 unwrap 실패(보류 기록은 계속): %s", exc, exc_info=True)
        return ({}, {}, {})


#: 상태 문자열이 아예 없는 변경 이벤트를 셀 때 쓰는 자리표시 키(D3 카운터용).
UNKNOWN_STATUS = "UNKNOWN"


def _feed_status_map(changed: list[dict]) -> dict[str, str]:
    """변경 이벤트 목록을 ``{상품주문번호: 대표 상태}`` 로 접는다.

    같은 상품주문에 이벤트가 여러 개 실려 오면 ``PAYED`` 를 우선한다 — 결제완료 이벤트가
    하나라도 있으면 그 건은 지금까지와 똑같이 처리 큐 안으로 들어가야 한다.

    Args:
        changed: ``last-changed-statuses`` 응답 항목 목록.

    Returns:
        상품주문번호 → 상태(대문자) 사전. 번호가 없는 항목은 버린다.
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


def _partition_feed(
    folded: dict[str, str], known: set[str], *, collect_all: bool,
) -> tuple[list[str], set[str], dict[str, int]]:
    """변경 피드를 후보/조용한 후보/버린 것으로 가른다 (D1·D3).

    규칙 세 줄이 전부다:

    * ``PAYED`` 는 지금까지와 똑같이 후보다(처리 큐 안).
    * **우리가 모르는** 상품주문번호는 상태와 무관하게 후보로 삼되 '조용한' 쪽에 넣는다.
      결제가 스윕 시작보다 앞서고 그 뒤 상태 변경만 있는 주문은 결제완료 이벤트를 영영
      다시 주지 않아, 상태로 거르면 어느 경로에도 안 걸린다(운영 실측 2026-09-02).
      수집 대상 상태를 열거하는 방식은 쓰지 않는다 — 관측하지 못한 상태에서 같은 누락이
      되풀이된다.
    * 이미 아는 번호의 비결제완료 이벤트는 지금처럼 상세를 조회하지 않는다(호출량 불변).
      대신 상태별로 세어 남긴다 — 무음으로 버리면 사후 규명이 불가능하다.

    Args:
        folded: :func:`_feed_status_map` 결과.
        known: 이미 링크가 있는 상품주문번호 집합.
        collect_all: True 면 상태로 거르지 않는다(과거 구간 소급 수집).

    Returns:
        ``(후보 번호 목록, 조용히 넣을 번호 집합, 상태별 버린 건수)``.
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
