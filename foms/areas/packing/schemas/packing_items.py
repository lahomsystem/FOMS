"""품목에서 만드는 패킹 줄의 이름."""

from __future__ import annotations

import re

#: 품목마다 만드는 줄. (줄 열쇠 끝, 줄 이름 끝)
PACKING_PART_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("body", "본체 패널"),
    ("door", "도어"),
    ("hardware", "철물"),
)
_ITEM_KEY = re.compile(r"^item(\d+)_")
