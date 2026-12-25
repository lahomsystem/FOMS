"""파트 카드를 따라 바뀐 공정 칸 하나의 꼴."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

STEP_EVENT = "PRODUCTION_STEP_CHECKED"


@dataclass(frozen=True)
class StepChange:
    """공정 칸 하나의 바뀜. 켤 때 ``by_name`` 은 그 파트를 마지막으로 끝낸 사람이다."""

    key: str
    done: bool
    by_name: Optional[str] = None
