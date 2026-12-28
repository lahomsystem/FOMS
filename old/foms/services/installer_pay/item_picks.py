"""설치 시공비 — 품목 하나에 정해 둔 시공자 · 분류(줄 입력 ``WORKER`` · ``CATEGORY``, 설계서 §5.1.9 · §5.2.3).

출고 화면에 시공자가 빈 품목, 분류 규칙으로 분류를 못 찾은 품목을 담당자가 시공비 화면에서 **이 한 건만** 정한다.
주문 원본(``structured_data``)은 건드리지 않고 고침 표에 줄로 남긴다. 금액은 늘 0 — 셈은 기존 길을 그대로 탄다.

- 시공자: 정한 이름들을 이 품목 시공자 칸 대신 쓴다 — 칸이 비었든 엉뚱한 사람이 적혔든(몫 = 자수 / 우리 기사님 수,
  새 셈 없음). 이름 없이 ``cleared`` 로 정하면 '시공자 지움' — 이 품목은 시공비에서 뺀다(되돌리면 다시 들어간다).
- 분류: 규칙으로 분류를 못 찾았을 때만 정한 분류를 쓴다(단가는 그날 단가표).
- 정할 때 적어 둔 품목 이름 · 자수(``snapshot``)가 지금 품목과 다르면 쓰지 않는다 — 확인 필요가 다시 뜨고, 그 카드에
  옛 입력 번호(``entry_id``)를 실어 화면이 ``replaces`` 로 다시 정하게 한다.

순수 함수만 둔다(DB 를 부르지 않는다).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Optional, Union

__all__ = ["CategoryPick", "PickIndex", "WorkerPick", "category_pick", "worker_pick"]


@dataclass(frozen=True)
class WorkerPick:
    """품목 하나에 정해 둔 시공자(1~6명). ``cleared`` 면 이름 없이 '이 품목은 시공비에서 뺀다'."""

    day: str
    order_id: int
    item_ref: str
    workers: tuple[str, ...]
    item_name: Optional[str] = None
    item_units: Any = None
    entry_id: Optional[int] = None
    cleared: bool = False


@dataclass(frozen=True)
class CategoryPick:
    """품목 하나에 정해 둔 분류."""

    day: str
    order_id: int
    item_ref: str
    category: str
    item_name: Optional[str] = None
    item_units: Any = None
    entry_id: Optional[int] = None


Pick = Union[WorkerPick, CategoryPick]


def _snap(e: Any) -> dict:
    return e.snapshot if isinstance(getattr(e, "snapshot", None), dict) else {}


def worker_pick(e: Any) -> Optional[WorkerPick]:
    """``WORKER`` 행 → :class:`WorkerPick`. 지운 것(``cleared``)은 이름 없이 싣고, 그 밖에 이름이 하나도 없으면 None."""
    snap = _snap(e)
    raw = snap.get("workers") if isinstance(snap.get("workers"), list) else []
    cleared = snap.get("cleared") is True
    names = () if cleared else tuple(str(n).strip() for n in raw if str(n or "").strip())
    if (not names and not cleared) or e.order_id is None:
        return None
    return WorkerPick(e.work_date.isoformat(), int(e.order_id), str(e.item_ref or ""), names,
                      snap.get("item_name"), snap.get("item_units"), entry_id=e.id, cleared=cleared)


def category_pick(e: Any) -> Optional[CategoryPick]:
    """``CATEGORY`` 행 → :class:`CategoryPick`. 분류가 비었으면 None."""
    snap = _snap(e)
    category = str(snap.get("category") or "").strip()
    if not category or e.order_id is None:
        return None
    return CategoryPick(e.work_date.isoformat(), int(e.order_id), str(e.item_ref or ""), category,
                        snap.get("item_name"), snap.get("item_units"), entry_id=e.id)


class PickIndex:
    """(주문, 품목) → 정해 둔 것들. :meth:`find` 가 그날 · 같은 품목인 것을 고른다."""

    def __init__(self, picks: Optional[Iterable[Pick]]):
        self._by: dict[tuple[int, str], list[Pick]] = {}
        for p in picks or ():
            self._by.setdefault((int(p.order_id), str(p.item_ref)), []).append(p)

    def find(self, day: str, order_id: int, item_ref: str, same_item: Any) -> tuple[Optional[Pick], Optional[int]]:
        """→ ``(쓸 것, 못 쓴 옛 입력 번호)``. 날 · 품목 이름 · 자수가 맞는 것이 있으면 그것을 쓴다.

        맞는 것이 없는데 그 품목에 정해 둔 것이 있으면(날이 옮겨졌거나 품목이 바뀜) 쓰지 않고 그 입력 번호를 돌려준다 —
        확인 필요 카드에 실어 화면이 ``replaces`` 로 다시 정하게 한다. ``same_item(pick)`` 은 부르는 쪽 견주기.
        """
        group = self._by.get((int(order_id), str(item_ref)))
        if not group:
            return None, None
        for p in group:
            if p.day == day and same_item(p):
                return p, None
        return None, group[0].entry_id
