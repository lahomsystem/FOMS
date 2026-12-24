"""파트 카드 한 장의 3판 상태 — 막힘 · 손 체크 · 밤 넘김 · 바뀐 기록 · 내 작업 꼬리 · 판 순서(설계서 2026-11-23 §4-6 · §4-9 ·
§4-11 · §8-1). 순수 계산 · 쿼리 0 — :mod:`foms.services.production.part_board` 가 이미 읽은 행 · 표시 줄을 넘긴다.

막는 판정은 쓰기 API 와 같은 함수(:mod:`foms.services.production.part_mark_gates`)를 그대로 부르고 그 글을 까닭 말풍선에
쓴다 — 화면 글과 서버 거절 글이 늘 같다. 카드 단추 · 이름 칸 글(``[작업 시작]`` · "이시영 · 김재단 작업 중" 등)은 템플릿 ·
:mod:`~foms.services.production.part_card_crew` 몫이다. 여기 글은 막힘 · 밤 넘김 · 꼬리 글뿐이다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.services.orders.confirm_drawing_gate import drawing_revision_in_progress
from foms.services.orders.drawing_fix import Block, blocked, entry_blocked
from foms.services.production.part_constants import PART_INSPECT, PRODUCTION_PART_LABELS
from foms.services.production.part_holders import handed_text, since_text
from foms.services.production.part_mark_gates import (
    DRAWING_REVISING,
    HOLD_ACTIVE,
    REVISING_MESSAGE,
    hand_step_gate,
    hold_message,
    inspect_gate,
)
from foms.services.production.part_mark_rules import MarkSnapshot
from foms.services.production.part_progress import inspect_left

#: 막힌 칸 종류 → CSS 꼴(``.fph-wi.pp-st-*``).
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
    """주문 전체가 막혔는지(B4) — 보류 · 도면 고치는 중. 칸 글 · 까닭 글 · 서버 코드. ``entry`` 를 주면 그 장의 막힘(도면별 포함).

    도면별 막힘(2026-11-25 설계서 §3-3 — 생산 단계 대상을 고른 영업 요청 · 고치는 중 · 공장 요청)은 그 장만 같은 모양 · 같은 글
    ("도면 고치는 중" · ``REVISING_MESSAGE`` — §2-4 "막힌 도면 모양 = 지금 그대로, 범위만 그 도면")으로 막는다. 쓰기 API 의
    :func:`~foms.services.production.part_mark_gates.order_gate` 와 같은 판정(화면 == 서버).

    Args:
        row: 첫 화면 행(``hold_active`` · ``structured_data``).
        entry: 확정 도면 항목(카드 한 장) — None 이면 주문 통째만 본다(공정 줄 · PC 창 머리).
        fix: 이 주문의 :func:`~foms.services.orders.drawing_fix.blocked` 를 이미 계산했으면 그 값(카드마다 다시 안 셈).
        lead: 보는 사람이 보류를 풀 수 있는지 — 보류 까닭 글만 가른다(답 193, :func:`~part_mark_gates.hold_message`).

    Returns:
        ``{kind, text, why, code}`` 또는 None. 보류 글은 "보류 · 자재 기다림"(사유 없으면 "보류").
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
    """검수 카드가 아직 못 열리는지(B11) — 그 장 재단 · 엣지 · 조립 중 미완료가 있으면 "엣지 · 조립 미완료".

    까닭 글은 쓰기 API 의 거절 글 그대로(:func:`inspect_gate`).
    """
    left = inspect_left(sd, marks, key)
    if not left:
        return None
    gate = inspect_gate(sd, marks, key, PART_INSPECT, "take")
    text = " · ".join(item["label"] for item in left) + " 미완료"
    return {"kind": BLOCK_PRE, "text": text, "why": gate.message if gate else "", "code": gate.code if gate else ""}


def hand_cell(sd: Any, marks: list[Any], part: str) -> Optional[dict[str, str]]:
    """카드를 한 장도 안 쓴 파트의 공정 칸이 손으로 체크돼 있으면 그 파트 모든 장이 완료(B5′ 왼쪽).

    Returns:
        ``{text: "재단 완료 · 박반장", name, why}`` 또는 None. 까닭 글은 쓰기 API 거절 글 그대로(:func:`hand_step_gate`).
    """
    gate = hand_step_gate(sd, marks, part)
    if gate is None:
        return None
    name = str(gate.extra.get("checked_by") or "")
    label = PRODUCTION_PART_LABELS[part]
    return {"text": f"{label} 완료 · {name}" if name else f"{label} 완료", "name": name, "why": gate.message}


def claim_notes(snap: MarkSnapshot, today: datetime.date, *, mine: bool, crew_tag: str = "") -> dict[str, Any]:
    """밤 넘김 · 바뀐 기록 글(B3 · B12) — 남의 작업 칸 둘째 줄과 내 카드 다른 파트 줄 꼬리.

    Args:
        snap: 그 장 · 그 파트 표시 모습.
        today: KST 오늘.
        mine: 내 몫이 작업 중인 장인지(꼬리 "내 작업 …" — multi-holder §8-2 9).
        crew_tag: 같이 작업하는 사람 글("이시영과 같이" · "이시영 완료" — :func:`~part_card_crew.crew_view` 의 ``tag``).

    Returns:
        ``{old, handed, held_note, tag}`` — ``held_note`` = 남의 작업 칸 둘째 줄("김민준에서 바뀜 14:20" · "어제부터"),
        ``tag`` = 내 카드 꼬리 ``{crew, old, chg, aria}``(내 작업이 아니면 None).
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


#: 그 파트 일이 끝난 카드 상태(완료 · 기본 · 손 체크 — 누가 했든). 판 순서 '완료' 묶음 · 파트 계정 '남은 도면' 셈(답 100)이 같이 쓴다.
FINISHED_STATES = ("done", "basic", "hand")


def sort_rank(card: dict[str, Any], part: str) -> int:  # noqa: ARG001 — part: 부르는 쪽 자리(파트마다 같은 규칙이 됐다)
    """판 순서(§8-1 '판 순서' + UI 평가 G2 · D10, 2026-11-29) — 남은 일 앞 · 완료 뒤 · 막힌 카드 맨 뒤 한 묶음.

    모든 파트 미정(검수 = 검수 할 수 있음) → 담당 → 완료 → 막힘. 막힘 = 지금 못 누르는 장(``card['block']`` — 보류 · 도면 수정 중 ·
    검수 전 '… 미완료', 미정 · 담당 칸에만 실린다). 전에는 막힌 미정 장이 '미정'으로 셈돼 맨 앞에 섰고(G2) 검수 전은 완료 앞이었다(D10).
    한 묶음 안은 주문 · 장 번호 순(:func:`~foms.services.production.part_board.sort_cards`) — 같은 주문 장끼리 붙는다.
    """
    if card.get("block"):
        return 4
    state = card["state"]
    if state in FINISHED_STATES:
        return 3
    if state == "need":
        return 1
    return 0


def goes_to_mine_tab(card: dict[str, Any], ctx: dict[str, Any]) -> bool:
    """파트 계정 판에서 뺄 카드 — 내가 담았거나 같이 작업하는 카드(``mine_row``). 그 카드는 '내 공정' 탭에 같은 조각으로 모인다(설계서
    2026-11-28-production-my-steps-flow 답 2 · 19). 반장 · 관리자 · 읽기 전용 판은 늘 거짓(아무것도 안 빠진다). 내가 끝낸 카드는 판에 남는다."""
    return bool(ctx["mine"] and card["mine_row"])


def away_slots(ordered: list[dict[str, Any]], out: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """크게 보기에서 그날 도면을 모두 넘겨 볼 때(2026-12-23) '내 공정' 탭으로 뺀 장이 설 자리.

    Args:
        ordered: 빼기 전 카드 모두를 판 순서로 세운 목록.
        out: 그 가운데 판에서 뺀 카드.

    Returns:
        ``[{at, card}]`` — ``at`` 은 ``ordered`` 에서 몇째인지(0부터).
    """
    gone = {id(card) for card in out}
    return [{"at": at, "card": card} for at, card in enumerate(ordered) if id(card) in gone]


__all__ = ["BLOCK_HOLD", "BLOCK_PRE", "BLOCK_REVISE", "FINISHED_STATES", "away_slots", "claim_notes", "goes_to_mine_tab", "hand_cell",
           "inspect_block", "order_block", "sort_rank"]
