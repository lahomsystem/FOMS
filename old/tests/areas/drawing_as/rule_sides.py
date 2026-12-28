"""옛 규칙과 새 규칙에 같은 값을 넣고 견주는 도우미."""

from __future__ import annotations

import copy
import json
import re
from typing import Any, Callable


def _run(rule: Callable[..., Any], args: tuple[Any, ...], named: dict[str, Any]) -> tuple[Any, str]:
    """답(또는 거절)과, 넣은 값이 어떻게 바뀌었는지를 칸의 차례까지 글로 적는다."""
    mine, mine_named = copy.deepcopy((args, named))
    try:
        answer = rule(*mine, **mine_named)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류로 멈추는지도 견준다
        answer = [type(exc).__name__, str(exc), getattr(exc, "code", None), getattr(exc, "status", None)]
    text = json.dumps([answer, mine, mine_named], ensure_ascii=False, default=repr)
    return answer, re.sub(r"(?<=asf_)[0-9a-f]{12}", "<무작위>", text)


def both(old: Callable[..., Any], new: Callable[..., Any], *args: Any, **named: Any) -> Any:
    """두 규칙의 답 · 거절 · 고친 값이 모두 같은지 보고 새 답을 돌려준다."""
    before, after = _run(old, args, named), _run(new, args, named)
    assert after[1] == before[1]
    return after[0]
