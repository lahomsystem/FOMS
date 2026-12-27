"""시공일이 다가온 묶음을 밤에 제작 완료로 넘길 때 쓰는 값."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)
PRODUCTION_STAGE_CODES = ("PRODUCTION", "생산")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
