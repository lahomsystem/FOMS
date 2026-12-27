"""출고 표가 지도 주소에 실어 보내는 번호를 읽는다."""

from __future__ import annotations

#: 한 번에 찍는 주문 수 상한(출고 표 300줄과 같은 크기).
SHIP_MAP_MAX = 300


def parse_ship_marks(raw: str | None) -> dict[int, tuple[int, bool]]:
    """``"12-1,40-2a"`` → ``{12: (1, False), 40: (2, True)}``. 틀린 조각은 버린다."""
    marks: dict[int, tuple[int, bool]] = {}
    for part in str(raw or "").split(",")[:SHIP_MAP_MAX]:
        part = part.strip()
        is_as = part.endswith("a")
        oid, _, no = part.rstrip("a").partition("-")
        if oid.isdigit() and no.isdigit():
            marks[int(oid)] = (int(no), is_as)
    return marks
