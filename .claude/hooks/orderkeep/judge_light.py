"""가벼운 카드 판단 — 판정 훅의 앞 길(`judge._check_call`)과 뒤 길(`judge_stop._unpaired`)이 함께 쓴다.

호출 줄(`judge_call`)은 큰 일 카드에서만 적히므로, 가벼운 카드 창에서 부른 판정 보고는 짝이 없는 것이 정상이다.
그런데 판정 일꾼이 도는 사이 카드가 큰 일이 되거나 창의 카드가 바뀌면, 끝날 때 카드만 다시 보고는 '호출 줄을 못
찾음'(실패)으로 남는다(8차 · 10차 검토). 그래서 부를 때 카드가 가벼웠으면 `brief.py` 가 창 장부에 `judge_light`
줄(시각 · 호출 번호 · 카드)을 남기고, 끝날 때 이렇게 가른다.
- 지금 카드가 가벼우면 '가벼운 카드' 글(`judge.MSG_LIGHT`) — 다시 불러도 안 적힌다.
- 호출 번호와 카드가 함께 맞는 줄이 있고 그 사이 카드가 큰 일이 됐으면 '도는 사이 큰 일이 됨' 글
  (`judge.MSG_TURNED_BIG`) — 이제는 큰 일 카드이니 다시 부르면 적힌다.
- 호출 번호는 맞는데 카드가 다른 줄만 있으면 '부른 뒤 카드가 바뀜' 글(`judge.MSG_CARD_CHANGED`) — 그 판정은 지금
  카드의 것이 아니니 적지 않고, 지금 카드에서 다시 부르게 한다.
처음부터 큰 일 카드였으면 이 줄이 없으니 예전대로 실패로 센다.
"""

from __future__ import annotations

from typing import Any

import order_ledger as ol

from . import edits

LIGHT = "light"  # 지금도 큰 일 카드가 아니다(또는 부를 때 가벼웠고 지금 카드를 못 읽음)
TURNED_BIG = "turned_big"  # 부를 때는 가벼웠는데 도는 사이 큰 일 카드가 되었다
CARD_CHANGED = "card_changed"  # 부를 때는 다른 가벼운 카드였는데 그 뒤 창의 카드가 바뀌었다


def light_cards(sid: str, call_id: Any) -> set[str]:
    """이 창 장부에서 이 호출 번호의 `judge_light` 줄에 적힌 카드들 — 부를 때 그 카드가 가벼웠다는 표시."""
    if not sid or not call_id:
        return set()
    path = edits.session_dir(sid) / "state.jsonl"
    if not path.is_file():
        return set()
    return {str(r.get("card")) for r in ol.read(path)
            if r.get("k") == "judge_light" and r.get("tool_use_id") == call_id and r.get("card")}


def called_light(sid: str, call_id: Any, card: str) -> bool:
    """이 창 장부에 이 호출 번호 · 이 카드의 `judge_light` 줄이 있나. 호출 번호만 맞고 카드가 다르면 아니다."""
    return bool(card) and card in light_cards(sid, call_id)


def light_kind(payload: dict[str, Any], card: str, call_id: Any = None) -> str:
    """호출 줄이 없는 판정 보고를 가른다 — `LIGHT` · `TURNED_BIG` · `CARD_CHANGED` · 빈 글(큰 일 카드인데 짝이
    없음 = 실패).

    지금 카드가 가벼우면 `judge_light` 줄과 상관없이 `LIGHT` 다. 카드를 못 읽으면 부를 때 이 카드가 가벼웠던 경우만
    `LIGHT`(예전과 같음)이고, 장부를 못 읽으면 가볍다고 단정하지 않고 빈 글 — 원래 까닭을 남긴다."""
    import task_card_state as tcs  # 드문 길(호출 줄이 없을 때)에서만 — 모든 보고가 이 짐을 지지 않게
    try:
        big: bool | None = bool(tcs.is_big(card, edits.project_root(payload)))
    except Exception:  # noqa: BLE001 — 못 읽으면 부를 때의 표시만 본다
        big = None
    if big is False:
        return LIGHT
    try:
        cards = light_cards(str(payload.get("session_id") or ""), call_id) if card else set()
    except Exception:  # noqa: BLE001 — 못 읽으면 원래 까닭으로 넘어간다
        return ""
    if not cards:
        return ""
    if card not in cards:
        return CARD_CHANGED
    return TURNED_BIG if big else LIGHT


def is_light(payload: dict[str, Any], card: str, call_id: Any = None) -> bool:
    """호출 줄이 없어도 실패로 세지 않을 보고인가(`light_kind` 가 빈 글이 아님)."""
    return bool(light_kind(payload, card, call_id))
