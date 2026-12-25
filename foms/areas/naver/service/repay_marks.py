"""다시 결제할 예정 · 다시 결제 끝 표시를 주문에 적고 읽는다."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.claim_blocks import CLAIM_BLOCK_KEYS, MONEY_BACK_CLAIM_KINDS, RETURN_BLOCK_KEYS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    claim_kind,
    extract_claim,
)
from foms.services.datetime_kst import now_kst
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.ghost_orders")

#: 취소된 주문으로 세는 단계. 거부 · 철회된 주문은 살아 있으므로 뺀다.
GHOST_CLAIM_PHASES = (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)

#: 취소된 주문으로 세는 종류. 단계만 보면 교환이 끝난 주문까지 버릴 수 있게 된다.
GHOST_CLAIM_KINDS = MONEY_BACK_CLAIM_KINDS

#: 목록에 펼쳐 보여 줄 최대 건수.
GHOST_LIST_LIMIT = 20

#: 일부만 취소된 주문 목록이 세는 단계. 확정된 것은 대부분 재결제로 이미 정리됐고, 남은 정리는
#: 옛 주문 정리 목록(``pending_origin_cleanup``)이 말한다.
PARTIAL_PENDING_PHASES = (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)

#: 일부만 취소된 주문 목록의 최대 건수.
PARTIAL_LIST_LIMIT = GHOST_LIST_LIMIT

#: 사유를 적지 않고도 휴지통에 보낼 수 있는 진행 단계.
#:
#: 접수를 지난 주문에는 실측 방문이나 치수가 붙어 있어, 접으면 그 이력이 화면에서 사라진다.
#: 그래서 관리자가 왜 접는지 적어야 한다.
DISCARDABLE_STATUSES = ("RECEIVED",)

#: 사람이 켠 '재결제 예정' 표시를 담는 주문 문서 칸. 고객이 다시 결제하기로 한 것은 결제가 들어오기
#: 전까지 담당자만 안다.
REPAY_EXPECTED_SD_KEY = "naver_repay_expected"

#: 표시에 붙이는 메모 한 줄의 최대 길이.
REPAY_EXPECTED_NOTE_MAX = 200

#: 표시가 켜져 있을 때 휴지통이 잠긴 까닭. 마침표는 화면이 붙인다.
REPAY_EXPECTED_BLOCK_TEXT = "재결제 예정으로 표시돼 있습니다 — 결제가 들어오면 저절로 풀립니다"

#: 재결제를 사람이 손으로 끝냈다는 기록을 담는 주문 문서 칸. 계좌로 직접 받은 돈은 네이버에
#: 들어오지 않아 '재결제 예정'이 저절로 풀리지 않는다. 예정 표시를 거친 주문만 끝낼 수 있다.
REPAY_SETTLED_SD_KEY = "naver_repay_settled"

#: 원본에서 골라 읽는 클레임 덩이. 손으로 적으면 덩이가 늘 때 빠져 '클레임 없음'으로 읽히므로
#: 클레임을 읽는 쪽의 목록에서 만든다.
GHOST_PROJECTION_BLOCK_KEYS = tuple(dict.fromkeys(
    tuple(CLAIM_BLOCK_KEYS) + tuple(RETURN_BLOCK_KEYS) + ("currentClaim", "beforeClaim")))


def _ghost_snapshot_projection(session):
    """클레임 판정과 금액에 쓰는 칸만 원본에서 골라 읽는 SQL 식.

    원본 전체를 읽으면 느리다. 원본과 같은 모양으로 만들어 판정 함수를 하나만 쓴다.
    ``COALESCE`` 는 상품주문 덩이 없이 평평하게 온 답을 위한 것이다.

    Returns:
        SQL 식. PostgreSQL 이 아니면 원본 칸 그대로.
    """
    bind = session.get_bind()
    if getattr(getattr(bind, "dialect", None), "name", "") != "postgresql":
        return ExternalOrderLink.raw_snapshot
    raw = ExternalOrderLink.raw_snapshot
    return func.jsonb_build_object(
        "order", func.jsonb_build_object("claimStatus", raw["order"]["claimStatus"]),
        "productOrder", func.jsonb_build_object(
            "claimStatus", func.coalesce(raw["productOrder"]["claimStatus"],
                                         raw["claimStatus"]),
            "claimType", func.coalesce(raw["productOrder"]["claimType"],
                                       raw["claimType"]),
            # 금액에는 COALESCE 를 쓰지 않는다. 원본을 셀 때도 상품주문 덩이 안만 본다.
            "totalPaymentAmount", raw["productOrder"]["totalPaymentAmount"]),
        *[arg for key in GHOST_PROJECTION_BLOCK_KEYS for arg in (key, raw[key])],
    )


def _claim_of(snapshot: Any) -> tuple[str, str, str]:
    """네이버 원본에서 클레임의 ``(상태 원문, 단계, 종류)`` 를 읽는다.

    클레임이 없으면 모두 빈 글자다. 모르는 상태나 종류도 빈 글자로 두어 휴지통을 열지 않는다.
    """
    if not isinstance(snapshot, dict) or not snapshot:
        return "", "", ""
    try:
        claim = extract_claim(snapshot)
    except (ValueError, TypeError, AttributeError) as exc:  # 목록 보조라 흐름을 막지 않는다
        logger.warning("[NAVER] 유령 판정 클레임 추출 실패: %s", exc)
        return "", "", ""
    return (str(claim.get("status") or "").strip(), str(claim.get("phase") or ""),
            claim_kind(claim))


def stage_label(status: Any) -> str:
    """진행 단계의 한글 이름. 모르는 코드는 그대로 돌려준다."""
    text = str(status or "")
    return STAGE_LABELS.get(text, text)


def _read_mark(order: Any, key: str) -> Optional[dict[str, Any]]:
    """주문 문서에 적힌 표시. 깨진 값은 없는 것으로 읽는다. 있다고 읽으면 화면에서 풀 길이 없어진다."""
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict):
        return None
    mark = data.get(key)
    return mark if isinstance(mark, dict) else None


def _write_mark(order: Any, key: str, *, actor_user_id: int, actor_name: str, note: str) -> dict[str, Any]:
    """누가 언제 적었는지와 함께 표시를 적는다. commit 은 부른 쪽이 한다."""
    mark = {
        # 화면이 그대로 찍는 한국 시각. ISO 로 적으면 화면이 UTC 로 읽어 9시간이 밀린다.
        "at": now_kst().strftime("%Y-%m-%d %H:%M"),
        "by": int(actor_user_id),
        "by_name": str(actor_name or ""),
        "note": str(note or "").strip()[:REPAY_EXPECTED_NOTE_MAX],
    }
    data = copy.deepcopy(order.structured_data or {})
    data[key] = mark
    order.structured_data = data
    flag_modified(order, "structured_data")
    return mark


def _clear_mark(order: Any, key: str) -> bool:
    """표시를 칸째 지운다. 지울 것이 없으면 주문 문서를 건드리지 않고 ``False`` 를 돌려준다."""
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict) or key not in data:
        return False
    new = copy.deepcopy(data)
    new.pop(key, None)
    order.structured_data = new
    flag_modified(order, "structured_data")
    return True


def read_repay_expected(order: Any) -> Optional[dict[str, Any]]:
    """'재결제 예정' 표시(``at`` · ``by`` · ``by_name`` · ``note``). 없으면 ``None``."""
    return _read_mark(order, REPAY_EXPECTED_SD_KEY)


def set_repay_expected(order: Any, *, actor_user_id: int, actor_name: str = "",
                       note: str = "") -> dict[str, Any]:
    """'재결제 예정' 표시를 켜고 적은 값을 돌려준다. commit 은 부른 쪽이 한다."""
    return _write_mark(order, REPAY_EXPECTED_SD_KEY, actor_user_id=actor_user_id, actor_name=actor_name, note=note)


def clear_repay_expected(order: Any) -> bool:
    """'재결제 예정' 표시를 지운다. 지웠으면 ``True``."""
    return _clear_mark(order, REPAY_EXPECTED_SD_KEY)


def read_repay_settled(order: Any) -> Optional[dict[str, Any]]:
    """재결제를 손으로 끝낸 기록. 모양은 '재결제 예정' 표시와 같고, 없으면 ``None``."""
    return _read_mark(order, REPAY_SETTLED_SD_KEY)


def set_repay_settled(order: Any, *, actor_user_id: int, actor_name: str = "",
                      note: str) -> dict[str, Any]:
    """재결제를 손으로 끝냈다고 적는다. commit 은 부른 쪽이 한다.

    '재결제 예정' 표시는 지우지 않는다. 되돌리면 그 표시로 다시 목록에 서야 한다.
    메모가 비었는지는 부른 쪽이 막는다.
    """
    return _write_mark(order, REPAY_SETTLED_SD_KEY, actor_user_id=actor_user_id, actor_name=actor_name, note=note)


def clear_repay_settled(order: Any) -> bool:
    """재결제를 손으로 끝낸 기록을 지운다. 지웠으면 ``True``."""
    return _clear_mark(order, REPAY_SETTLED_SD_KEY)
