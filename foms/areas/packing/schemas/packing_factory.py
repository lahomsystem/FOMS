"""packing_factory.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import re

LAYOUT_KEY = "layout"
LAYOUT_FACTORY = "factory"
LOADED_KEY = "factory_loaded"
HARDWARE_LABEL = "철물 · 기타"
_HW = "hardware:"
_CUSTOM = "custom_"
_STATE_KEYS = ("checked", "at", "by_name", "issue", "issue_at", "issue_by_name")
_LEGACY_KEY = re.compile(r"^item\d+_(?:body|door|hardware)$")
