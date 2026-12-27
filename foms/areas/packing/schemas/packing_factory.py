"""공장마다 나눈 패킹이 주문 문서에 쓰는 이름."""

from __future__ import annotations

import re

LAYOUT_KEY = "layout"
LAYOUT_FACTORY = "factory"
LOADED_KEY = "factory_loaded"
HARDWARE_LABEL = "철물 · 기타"
HW = "hardware:"
CUSTOM = "custom_"
STATE_KEYS = ("checked", "at", "by_name", "issue", "issue_at", "issue_by_name")
LEGACY_KEY = re.compile(r"^item\d+_(?:body|door|hardware)$")
