"""앞 훅(`bash_pre`)의 "큰 일 카드인가 · 지켜볼 파일" 판단을 입력 파일 지문으로 줄인다(12-16 훅 빠르게 셋째).

셸 명령마다 앞 훅이 카드와 붙은 창 장부를 모두 읽고(`load_card`, 사슬 검사 포함) 사유를 셌다. 조용한 창에서
이것만 80~90ms 였다. 그 판단이 바뀔 수 있는 입력은 `load_card` 가 읽는 파일뿐이므로(`tcsi.auto_inputs` 와 같은
지문 — 켜는 방식 파일 · 카드 장부 · gate_log · 붙은 창 장부 셋 · 못 옮긴 tamper 기록, 각각 끝 표시까지),
지난번과 지문이 같으면 지난 답을 쓴다.

- 남기는 것은 "큰 일이다"(True)와 지켜볼 파일 목록뿐이다. 가벼운 카드라는 답은 남기지 않는다 —
  고친 시각을 되돌린 손질이 카드를 큰 일로 바꾸는 것을 놓치지 않게 매번 끝까지 읽는다.
- 지문은 읽기 전과 뒤가 같을 때만 남긴다(읽는 사이 다른 창이 줄을 붙였거나 사슬 검사가 끝 표시를 고쳤으면
  남기지 않는다). 장부가 깨졌거나(`problems`) gate_log 에 손댄 흔적이 있는 카드도 남기지 않는다.
- 없는 카드(`LedgerError`)는 예전처럼 None 이고 지문을 지운다.
- 기록은 카드 폴더의 `.pre_fp.json`(사슬 없는 기록 — 장부 감시는 `.jsonl` 만 장부로 본다).
"""

from __future__ import annotations

import json
from typing import Any, Callable

from . import edits as core

ol = core.ol
tcsl = core.tcsl
tcsi = core.tcsi

PRE_FP_NAME = ".pre_fp.json"


def _read(card: str) -> dict[str, Any]:
    try:
        got = json.loads((ol.tasks_root() / card / PRE_FP_NAME).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 없거나 깨졌으면 끝까지 읽는다
        return {}
    return got if isinstance(got, dict) else {}


def _save(card: str, value: dict[str, Any] | None, saved: dict[str, Any]) -> None:
    """바뀌었을 때만 적는다. None 이면 지운다. 카드 폴더가 없으면 만들지 않는다. 실패해도 훅을 막지 않는다."""
    if value == (saved or None):
        return
    try:
        path = ol.tasks_root() / card / PRE_FP_NAME
        if value is None:
            path.unlink(missing_ok=True)
        elif path.parent.is_dir():
            ol.atomic_write(path, json.dumps(value, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        pass


def big_watch(card: str, project: Any, watch_of: Callable[[Any], list[str]]) -> list[str] | None:
    """큰 일 카드면 지켜볼 파일 목록, 아니면(없는 카드 포함) None. `load_card` → `is_big` → `watch_of` 와 같은 답."""
    saved = _read(card)
    sids = saved.get("sessions")
    sids = sids if isinstance(sids, list) and all(isinstance(s, str) for s in sids) else []
    before = tcsi._inputs_or_none(card, project, sids)
    watch = saved.get("watch")
    if (before is not None and saved.get("inputs") == before and saved.get("big") is True
            and isinstance(watch, list) and all(isinstance(w, str) for w in watch)):
        return list(watch)
    import task_card_state as tcs  # 지문이 맞으면 안 부른다

    try:
        data = tcsl.load_card(card, project)
    except ol.LedgerError:
        _save(card, None, saved)
        return None
    if not tcs.is_big(data):
        _save(card, {"sessions": data.sessions, "inputs": None}, saved)
        return None
    watch = watch_of(data)
    after = tcsi._inputs_or_none(card, project, data.sessions)
    clean = (after is not None and after == before and sids == data.sessions
             and not data.problems and not data.gate_tampers)
    _save(card, {"sessions": data.sessions, "inputs": after if clean else None, "big": True, "watch": watch},
          saved)
    return watch
