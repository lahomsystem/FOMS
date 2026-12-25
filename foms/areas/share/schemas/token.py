"""공유 링크의 종류 · 확인 결과 · 견적 사본에 담는 칸."""

from __future__ import annotations

import hashlib

#: 공유 링크 종류. ``bundle`` 은 도면과 계약서를 한 링크에서 함께 보여준다 — 고객에게
#: 링크 두 개를 보내지 않으려고 만든 종류다(사용자 결정 2026-08-25). 견적 동결 규칙은
#: ``estimate`` 와 같다(스냅샷 없는 링크는 존재하지 않는다).
SHARE_KINDS = ('drawing', 'estimate', 'bundle')

#: 견적 스냅샷을 함께 굳혀야 하는 종류(발급 시점 동결 — D6).
SNAPSHOT_KINDS = ('estimate', 'bundle')
_DEFAULT_TOKEN_DAYS = 30

#: estimate 스냅샷 직렬화 상한 — drawing_wizard 64KB 캡 선례(플랜 §1).
SNAPSHOT_MAX_BYTES = 65_536
SNAPSHOT_TOO_LARGE_MSG = '견적 항목이 너무 많아 공유 스냅샷을 만들 수 없습니다'

#: 스냅샷 품목 행에 허용되는 키 — 그 외는 구성 단계에서 소거된다(D5 화이트리스트).
_SNAPSHOT_ITEM_KEYS = (
    'product_name', 'spec', 'color', 'option_detail',
    'quantity', 'unit_price', 'amount',
)


class SnapshotTooLargeError(ValueError):
    """estimate 스냅샷이 64KB 캡을 넘었다 — 절단 없이 발급을 거절한다(금액 문서)."""


# verify_token 상태코드 — 열람 라우트(T2)가 410/404 매핑에 사용한다.
VERIFY_OK = 'ok'
VERIFY_NOT_FOUND = 'not_found'
VERIFY_EXPIRED = 'expired'
VERIFY_REVOKED = 'revoked'


def hash_token(token: str) -> str:
    """토큰 원문의 sha256 hex 해시(저장·조회 키).

    Args:
        token: ``secrets.token_urlsafe`` 원문.

    Returns:
        64자 hex 문자열.
    """
    return hashlib.sha256(token.encode('utf-8')).hexdigest()
