"""part_steps_sync.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

STEP_EVENT = "PRODUCTION_STEP_CHECKED"


@dataclass(frozen=True)
class StepChange:
    """공정 칸 하나의 바뀜 — 켤 때 ``by_name`` = 그 파트에서 마지막으로 끝낸 사람."""

    key: str
    done: bool
    by_name: Optional[str] = None
