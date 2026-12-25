"""알람 규칙이 쓰는 생산 단계 이름과 글 만드는 함수의 꼴."""

from __future__ import annotations

from typing import Callable, Iterable

STAGE_PRODUCTION = "PRODUCTION"
Text = Callable[[str, Iterable[int]], Callable[..., tuple[str, str]]]
