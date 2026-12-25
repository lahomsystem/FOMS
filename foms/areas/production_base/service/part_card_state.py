"""도면 카드의 막힘 · 손 체크 · 이어진 작업 글과 작업판에서의 차례를 정한다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.production_base.service.part_constants import (
    PART_INSPECT,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_holders import handed_text, since_text
from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    HOLD_ACTIVE,
    REVISING_MESSAGE,
    hand_step_gate,
    hold_message,
    inspect_gate,
)
from foms.areas.production_base.service.part_mark_rules import MarkSnapshot
from foms.areas.production_base.service.part_progress import inspect_left
from foms.services.orders.confirm_drawing_gate import drawing_revision_in_progress
from foms.services.orders.drawing_fix import Block, blocked, entry_blocked

#: 막힌 까닭의 종류. 화면 CSS 이름(``.fph-wi.pp-st-*``)에 쓰인다.
BLOCK_HOLD = "hold"
BLOCK_REVISE = "revise"
BLOCK_PRE = "pre"


def _hold_reason(sd: Any) -> str:
    production = sd.get("production") if isinstance(sd, dict) else None
    hold = production.get("hold") if isinstance(production, dict) else None
    reason = hold.get("reason") if isinstance(hold, dict) else None
    return reason.strip() if isinstance(reason, str) else ""


def order_block(row: dict[str, Any], entry: Optional[dict[str, Any]] = None, *,
                fix: Optional[Block] = None, lead: bool = False) -> Optional[dict[str, str]]:
    """보류나 도면 수정으로 막혔으면 ``{kind, text, why, code}``, 아니면 None. 쓰기 API 의 ``order_gate`` 와 판정이 같아야 한다.

    ``entry`` 를 주면 그 도면만 막힌 것까지 보고, None 이면 주문 전체만 본다. ``fix`` 는 미리 계산한 ``drawing_fix.blocked`` 값이다.
    ``lead`` 는 보류를 풀 수 있는 사람인지로, 까닭 글만 달라진다.
    """
    sd = row.get("structured_data") or {}
    if row.get("hold_active"):
        reason = _hold_reason(sd)
        return {"kind": BLOCK_HOLD, "text": f"보류 · {reason}" if reason else "보류", "why": hold_message(lead),
                "code": HOLD_ACTIVE}
    if drawing_revision_in_progress(sd) or (entry is not None and entry_blocked(fix if fix is not None else blocked(sd), entry)):
        return {"kind": BLOCK_REVISE, "text": "도면 수정 중", "why": REVISING_MESSAGE, "code": DRAWING_REVISING}
    return None


def inspect_block(sd: Any, marks: list[Any], key: str) -> Optional[dict[str, str]]:
    """앞 공정이 남아 아직 검수를 못 하면 그 까닭("조립 미완료"), 할 수 있으면 None. 글은 쓰기 API 의 거절 글과 같다."""
    left = inspect_left(sd, marks, key)
    if not left:
        return None
    gate = inspect_gate(sd, marks, key, PART_INSPECT, "take")
    text = " · ".join(item["label"] for item in left) + " 미완료"
    return {"kind": BLOCK_PRE, "text": text, "why": gate.message if gate else "", "code": gate.code if gate else ""}


def hand_cell(sd: Any, marks: list[Any], part: str) -> Optional[dict[str, str]]:
    """카드를 쓰지 않고 공정 칸을 손으로 체크한 공정이면 ``{text, name, why}``, 아니면 None. 그 공정의 모든 도면이 완료다."""
    gate = hand_step_gate(sd, marks, part)
    if gate is None:
        return None
    name = str(gate.extra.get("checked_by") or "")
    label = PRODUCTION_PART_LABELS[part]
    return {"text": f"{label} 완료 · {name}" if name else f"{label} 완료", "name": name, "why": gate.message}


def claim_notes(snap: MarkSnapshot, today: datetime.date, *, mine: bool, crew_tag: str = "") -> dict[str, Any]:
    """어제부터 이어진 작업과 담당이 바뀐 기록의 글 ``{old, handed, held_note, tag}``.

    ``held_note`` 는 남이 작업 중인 칸의 둘째 줄("어제부터"), ``tag`` 는 내가 작업 중인 카드 뒤에 붙는 글이고 내 작업이 아니면 None.
    ``crew_tag`` 는 함께 작업하는 사람 글이다.
    """
    need = snap.seen_key == "need"
    old = since_text(snap.picked_at, today) if need else ""
    handed = handed_text(snap.handed_from_name, snap.handed_at, today) if snap.handed_from_name else ""
    tag = None
    if mine and need:
        chg = f"{snap.handed_from_name}에서 바뀜" if snap.handed_from_name else ""
        tag = {"crew": crew_tag, "old": old if not chg else "", "chg": chg,
               "aria": " · ".join(p for p in ("내 작업", crew_tag, old, handed) if p)}
    return {"old": old, "handed": handed, "held_note": (handed or old) if need else "", "tag": tag}


#: 누가 했든 그 공정이 끝난 카드 상태. 작업판의 차례와 '남은 도면' 수가 함께 쓴다.
FINISHED_STATES = ("done", "basic", "hand")


def sort_rank(card: dict[str, Any], part: str) -> int:  # noqa: ARG001 — 부르는 쪽이 공정을 함께 넘기지만 지금은 모든 공정의 규칙이 같다
    """작업판에서의 차례 — 미정 → 작업 중 → 완료 → 막힘. 지금 누를 수 없는 카드가 할 일 앞에 서지 않게 맨 뒤로 보낸다."""
    if card.get("block"):
        return 4
    state = card["state"]
    if state in FINISHED_STATES:
        return 3
    if state == "need":
        return 1
    return 0


def goes_to_mine_tab(card: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """파트 계정의 작업판에서 빼고 '내 공정' 탭에만 보일 카드인지 — 내가 작업 중인 카드. 내가 끝낸 카드는 작업판에 남는다."""
    return bool(ctx["mine"] and card["mine_row"])


def away_slots(ordered: list[dict[str, Any]], out: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """작업판에서 뺀 카드가 원래 섰던 자리 ``[{at, card}]``. 크게 보기에서 그날 도면을 모두 넘겨 볼 때 쓴다.

    ``ordered`` 는 빼기 전 모든 카드를 차례대로 세운 목록이고, ``at`` 은 거기서 0부터 센 자리다.
    """
    gone = {id(card) for card in out}
    return [{"at": at, "card": card} for at, card in enumerate(ordered) if id(card) in gone]
