"""alarms.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime

URGENT_WINDOW = datetime.timedelta(hours=72)
NOTICE_WINDOW = datetime.timedelta(hours=12)
URGENT_LIMIT = 5
NOTICE_LIMIT = 5
