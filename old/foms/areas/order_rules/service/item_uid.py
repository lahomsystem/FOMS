"""품목마다 바뀌지 않는 번호를 붙인다."""

from __future__ import annotations

import uuid
from typing import Any

# 품목 번호 줄 발급은 이 문으로 내준다. 다른 구역은 service 만 부를 수 있다.
from foms.areas.order_rules.queries.item_identity import get_or_create_identity as get_or_create_identity

#: 품목 dict 안의 식별자 키.
ITEM_UID_KEY = "uid"

#: uid 형식 검사 — 서버가 발급한 UUID4 문자열만 인정한다(길이가 다르면 위조/오염으로 본다).
_UID_LENGTH = 36


def _items_of(document: Any) -> list[dict[str, Any]]:
    """``structured_data['items']`` 를 dict 목록으로 본다(형식이 아니면 빈 목록).

    :param document: ``structured_data``.
    :return: 품목 dict 목록(원본 참조 — 호출부가 in-place 로 고친다).
    """
    if not isinstance(document, dict):
        return []
    items = document.get("items")
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def item_uid_of(item: Any) -> str | None:
    """품목의 uid 를 꺼낸다(형식이 아니면 ``None``).

    :param item: 품목 dict.
    :return: uid 문자열 또는 ``None``.
    """
    if not isinstance(item, dict):
        return None
    value = item.get(ITEM_UID_KEY)
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if len(value) == _UID_LENGTH else None


def _claimed_uids(new_items: list[dict[str, Any]], known: set[str]) -> tuple[list[str | None], set[str]]:
    """품목이 들고 온 uid 가운데 이 주문에 이미 있던 것을 먼저 확정한다(위치 상속보다 우선).

    :param new_items: 저장될 품목 목록.
    :param known: 저장 전 품목의 uid 모음.
    :return: (자리별 확정 uid, 이미 쓴 uid).
    """
    used: set[str] = set()
    settled: list[str | None] = [None] * len(new_items)
    for index, item in enumerate(new_items):
        claimed = item_uid_of(item)
        if claimed and claimed in known and claimed not in used:
            used.add(claimed)
            settled[index] = claimed
    return settled, used


def ensure_item_uids(old_sd: Any, new_sd: Any) -> int:
    """저장될 문서의 모든 품목에 안정 uid 를 보장한다(in-place).

    **2패스여야 한다.** 위치 상속을 먼저 돌리면, 맨 앞에 끼운 새 품목이 0번 자리의 옛 uid 를
    가로채고 정작 그 uid 를 들고 온 품목은 새 값을 받는다 — 삽입 1건이 "앞 품목이 바뀌고 뒤에
    하나 추가됨"으로 기록된다(정확히 uid 로 없애려던 그 오해다).

    1. **1패스** — 클라이언트가 보낸 uid 중 *이 주문에 이미 있던* 값을 먼저 확정한다.
    2. **2패스** — 남은 품목에 **같은 위치의 옛 uid** 중 아직 안 쓰인 것을 물려준다
       (uid 를 모르는 입력 경로 보호).
    3. 그래도 없으면 새로 발급한다(신규 품목).

    :param old_sd: 저장 전 ``structured_data``.
    :param new_sd: 저장될 ``structured_data``(여기 품목에 uid 가 채워진다).
    :return: 새로 발급한 uid 개수(0 이면 전부 기존 값 유지).
    """
    new_items = _items_of(new_sd)
    if not new_items:
        return 0

    old_items = _items_of(old_sd)
    known: set[str] = {uid for uid in (item_uid_of(item) for item in old_items) if uid}
    by_position = [item_uid_of(item) for item in old_items]

    # 1패스: 클라이언트가 정당하게 들고 온 uid 를 먼저 확정한다(위치 상속보다 우선).
    settled, used = _claimed_uids(new_items, known)

    # 2패스: 남은 자리에 같은 위치의 옛 uid → 없으면 새 발급.
    issued = 0
    for index, item in enumerate(new_items):
        if settled[index]:
            item[ITEM_UID_KEY] = settled[index]
            continue

        inherited = by_position[index] if index < len(by_position) else None
        if inherited and inherited not in used:
            used.add(inherited)
            item[ITEM_UID_KEY] = inherited
            continue

        fresh = str(uuid.uuid4())
        used.add(fresh)
        item[ITEM_UID_KEY] = fresh
        issued += 1
    return issued
