"""AS 영업 전달 배정 — 프리랜서 담당 판정과 '전달 담당' 고를 수 있는 명단.

두 곳이 같은 판정을 쓴다.

- 실측 일정 후보 · 쓰기 검사: 담당이 켜진 프리랜서인 실측 일정에는 전달 건을 태우지 않는다.
- 실측 화면 '전달 배정' 카드: 전달 담당을 바꿀 때 고를 수 있는 사람 = 출고 설정 '실측 담당' 명단에서
  프리랜서를 뺀 사람. 서버가 같은 함수로 명단을 만들어 화면 칸과 저장 검사에 함께 쓴다.

프리랜서 판정은 수수료 쪽과 같다 — 이름을 ``normalize_name`` 으로 정리해 켜진 프리랜서의 맞출 이름과
완전 일치할 때만 프리랜서로 본다(:func:`foms.services.sales_commission.settings.match_name_map`).
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.sales_commission.names import normalize_name
from foms.services.sales_commission.settings import match_name_map


def freelancer_names(db) -> frozenset[str]:
    """켜진 프리랜서의 맞출 이름(정리한 글자) 모음.

    Args:
        db: SQLAlchemy 세션.

    Returns:
        정리한 맞출 이름 집합. 프리랜서가 없으면 빈 집합.
    """
    return frozenset(match_name_map(db))


def is_freelancer_name(db, name: Any, *, names: Optional[frozenset[str]] = None) -> bool:
    """담당 이름이 켜진 프리랜서인지.

    Args:
        db: SQLAlchemy 세션.
        name: 담당 이름(비어 있을 수 있음).
        names: 미리 읽어 둔 :func:`freelancer_names` 결과(여러 건을 볼 때 재조회를 피한다).

    Returns:
        프리랜서면 True. 이름이 비었으면 False.
    """
    key = normalize_name(name)
    if not key:
        return False
    return key in (names if names is not None else freelancer_names(db))


def drop_freelancer_items(db, items: Iterable[dict]) -> list[dict]:
    """실측 후보 item 에서 담당이 프리랜서인 것을 뺀다.

    Args:
        db: SQLAlchemy 세션.
        items: ``build_measurement_candidate_item`` 이 만든 후보 목록(``manager`` 칸을 읽는다).

    Returns:
        프리랜서 담당 일정을 뺀 새 목록(순서 유지).
    """
    rows = list(items)
    names = freelancer_names(db)
    if not names:
        return rows
    return [item for item in rows if not is_freelancer_name(db, item.get("manager"), names=names)]


def assignable_manager_names(db) -> list[str]:
    """전달 담당으로 고를 수 있는 사람 이름 — 출고 설정 '실측 담당' 명단에서 프리랜서를 뺀 것.

    명단 순서(설정의 정렬 값 → 이름)를 따르고, 이름이 겹치면 한 번만 담는다.

    Args:
        db: SQLAlchemy 세션.

    Returns:
        이름 목록.
    """
    raw = (load_erp_shipment_settings() or {}).get("measurement_manager") or []
    entries: list[tuple[int, str]] = []
    for item in raw:
        name = str(item.get("name") if isinstance(item, dict) else item or "").strip()
        order = item.get("sort_order", 999) if isinstance(item, dict) else 999
        if name:
            entries.append((order if isinstance(order, int) else 999, name))
    names = freelancer_names(db)
    out: list[str] = []
    seen: set[str] = set()
    for _order, name in sorted(entries, key=lambda e: (e[0], e[1])):
        key = normalize_name(name)
        if key in seen or key in names:
            continue
        seen.add(key)
        out.append(name)
    return out


def resolve_assignable_manager(db, raw_name: Any) -> Optional[str]:
    """보낸 이름이 고를 수 있는 명단 안에 있으면 명단의 이름을, 아니면 None 을 돌려준다.

    Args:
        db: SQLAlchemy 세션.
        raw_name: 요청에 실린 담당 이름.

    Returns:
        명단에 적힌 이름, 명단 밖이면 None.
    """
    key = normalize_name(raw_name)
    if not key:
        return None
    for name in assignable_manager_names(db):
        if normalize_name(name) == key:
            return name
    return None
