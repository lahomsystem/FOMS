"""floor_alarm_rules.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Callable, Iterable

STAGE_PRODUCTION = "PRODUCTION"
Text = Callable[[str, Iterable[int]], Callable[..., tuple[str, str]]]
