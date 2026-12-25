"""고객이 본 계약서 기록의 종류와 내용 지문."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping

#: 라이브 재구성본 / 발급 시점 폴백본. 폴백으로 뜬 화면도 고객이 본 화면이라 똑같이 남기되
#: 구별은 해 둔다(분쟁 때 "왜 옛 금액이 떴나"의 답이 여기에 있다).
SOURCE_LIVE = 'live'
SOURCE_STORED = 'stored'

#: 계약 내용이 있는 종류만 남긴다 — ``drawing`` 은 도면 파일 목록이라 대상이 아니다.
HISTORY_KINDS = ('estimate', 'bundle')

#: 목록 API 가 한 번에 돌려주는 최대 행 수(원장은 무제한으로 쌓인다 — 화면만 자른다).
LIST_LIMIT = 50


def canonical_json(snapshot: Mapping[str, Any]) -> str:
    """중복 판정용 정규 직렬화 — 키 순서·공백에 흔들리지 않는 표현을 만든다.

    :param snapshot: 렌더된 계약서 dict.
    :return: 정규 JSON 문자열.
    """
    return json.dumps(snapshot, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), default=str)


def content_hash(snapshot: Mapping[str, Any]) -> str:
    """계약서 내용의 sha256 hex — 같은 내용이면 같은 값.

    :param snapshot: 렌더된 계약서 dict.
    :return: 64자 hex 문자열.
    """
    return hashlib.sha256(canonical_json(snapshot).encode('utf-8')).hexdigest()


def summarize(snapshot: Any) -> dict[str, Any]:
    """목록 화면용 금액 요약 — 스냅샷 원문은 목록 응답에 싣지 않는다(응답 비대).

    :param snapshot: 저장된 계약서 dict.
    :return: 요약 dict(스냅샷이 dict 가 아니면 0 으로 채운 형태).
    """
    snap = snapshot if isinstance(snapshot, Mapping) else {}
    items = snap.get('items')
    return {
        'issued_date': snap.get('issued_date') or '',
        'items_count': len(items) if isinstance(items, list) else 0,
        'items_subtotal': int(snap.get('items_subtotal') or 0),
        'shipping_price': int(snap.get('shipping_price') or 0),
        'deposit_amount': int(snap.get('deposit_amount') or 0),
        'balance_amount': int(snap.get('balance_amount') or 0),
    }
