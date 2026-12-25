"""packing_items.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import re

#: 파생 기본 항목: (key 접미사, 라벨 접미사) — 패킹 API 의 지금 목록 그대로.
PACKING_PART_SUFFIXES: tuple[tuple[str, str], ...] = (
    ("body", "본체 패널"),
    ("door", "도어"),
    ("hardware", "철물"),
)
_ITEM_KEY = re.compile(r"^item(\d+)_")
