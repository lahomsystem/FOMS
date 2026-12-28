"""AI 시험 문제 후보를 훑는 걸음 한 번의 재료와 셈."""

from __future__ import annotations

import datetime
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

__all__ = ["Walk"]


@dataclass
class Walk:
    """후보를 하나씩 훑는 걸음 한 번의 재료와 지금까지의 셈."""

    session: Any
    client: Any
    now: datetime.datetime
    day: str
    settings: Any
    cfg: Any
    checks: int  # 오늘 앞선 걸음에서 이미 확인한 수
    counts: dict[str, Any]
    known: set[int]
    chats: set[str]
    links: Counter[str]
    questions: list[str]
    added_n: int
    pending_n: int
    started: float
    run: Any = None  # 시험 재료 — 처음 풀 때 한 번 만든다
    unknown: int = 0  # 답을 못 받은 후보가 잇달아 나온 수
    exhausted: bool = True  # 더 찾을 것이 없어 그날을 닫아도 되는가

    def halt(self, code: str, *, exhausted: bool = False) -> bool:
        """멈춘 까닭을 적고 거짓(더 훑지 않는다)을 돌려준다."""
        self.counts["halted"], self.exhausted = code, exhausted
        return False

    def spent(self) -> Decimal:
        """이 걸음이 쓴 돈."""
        return self.run.tally.spent if self.run is not None else Decimal(0)
