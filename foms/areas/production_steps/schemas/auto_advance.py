"""auto_advance.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)
PRODUCTION_STAGE_CODES = ("PRODUCTION", "생산")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
