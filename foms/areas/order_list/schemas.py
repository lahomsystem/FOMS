"""주문 목록 구역에서 주고받는 값의 꼴."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ListFilter:
    """주문 목록을 무엇으로 거르고 몇 쪽을 볼지."""

    #: 단계와 지역. 검색할 때는 둘 다 쓰지 않는다.
    status: str | None
    region: str | None
    search: str
    #: 칸마다 적은 거르는 글. 비워 둔 칸도 화면에 돌려주려고 그대로 둔다.
    columns: dict[str, str]
    #: 협력사 거르기 값. 빈 글이면 모든 주문.
    partner: str
    page: int
