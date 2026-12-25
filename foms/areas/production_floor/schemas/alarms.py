"""생산 알람 한 줄의 꼴."""

from __future__ import annotations

import datetime

URGENT_WINDOW = datetime.timedelta(hours=72)
NOTICE_WINDOW = datetime.timedelta(hours=12)
URGENT_LIMIT = 5
NOTICE_LIMIT = 5
