"""제안함 묶음 — 같은 물음을 한 번에 묻는 카드 묶음(설계 글 2026-12-08 일 3 '묶음').

열린 카드 목록(:func:`.inbox.inbox` 의 ``cards``)에서 **묶음 길(``lane == "group"``)의 ⑥ 규칙 잇기 · ④ 같은 값 표시 연결 더하기**를
묶는다. 차례는 이렇다.

1. 종류도 끝도 같은 카드가 3장 이상이면 한 묶음(``by = "end"`` — 끝 하나에 시작 여럿).
2. 남은 카드 가운데 종류도 시작도 같은 카드가 3장 이상이면 한 묶음(``by = "start"`` — 시작 하나에 끝 여럿).
3. 그래도 남은 카드 가운데 종류만 같은 카드가 3장 이상이면 한 묶음(``by = "kind"`` — 끝도 시작도 제각각인 같은 종류.
   2026-12-10 사장님 결정 "같은 종류끼리 10장씩 묶기"). 줄마다 "시작 이름 → 끝 이름"이 함께 보인다. 묶음 이름표(``label``)는
   그 종류를 사람이 읽는 말(적용 · 사본 · 대체 …), ``key`` 는 종류 이름이다.

카드 한 장은 묶음 하나에만 든다. 묶음은 최대 10장 — 10장씩 자르고, 남은 장수가 3장 미만이면 묶지 않고 남겨 둔다(다음 차례나 한 장씩).
붙은 제안(``attached``)이 있는 카드 · 이미 [모르겠음]으로 미뤄 둔 카드는 묶지 않는다(한 장씩 본다).

묶음 번호(``id``)는 든 카드 번호를 정렬해 해시한 값이라 같은 구성이면 늘 같다 — 승인 때 서버가 같은 함수로 다시 세고, 감사 줄의
``group`` 칸에 이 번호를 남긴다. 순수 함수만 있다(DB 를 읽지 않는다).

묶음 한 개의 꼴::

    {"id": "g-<10자>", "kind": "applies_to", "by": "end" | "start" | "kind", "key": "<묶는 끝 · 시작 키 · 종류 이름>", "label": "<그 이름>",
     "question": "아래 7가지가 모두 「붙박이장」에 적용하는 규칙이 맞습니까?", "count": 7, "ids": [카드 번호…],
     "rows": [{"n": 1, "id": 카드 번호, "name": "줄 이름", "front": "글 머리(없으면 빈 글)"}…]}

이름 없음 카드(두 글에 상대 이름이 안 나오는 뜻 연결)의 줄에는 ``front_from``(시작 글 머리) · ``front_to``(끝 글 머리)가 더 실린다.
"""

from __future__ import annotations

import hashlib
from typing import Any, Optional

from foms.services.brain.display import LINK_DISPLAY
from foms.services.brain.inbox_bins import BIN_MARK, BIN_RULES
from foms.services.brain.link_words import _fill
from foms.services.brain.sure import GROUP

__all__ = ["GROUP_MAX", "GROUP_MIN", "build_groups", "group_id", "split_groups"]

GROUP_MIN, GROUP_MAX = 3, 10

#: 끝이 같은 묶음의 물음 틀(``{n}`` = 장수, ``{b}`` = 끝 이름). 종류마다 뜻이 드러나게 — 틀에 없는 종류는 :data:`_END_FALLBACK`.
_END_QUESTIONS: dict[str, str] = {
    "applies_to": "아래 {n}가지가 모두 {b}에 적용하는 규칙이 맞습니까?",
    "uses": "아래 {n}가지 글이 모두 {b}(을/를) 가져다 쓰는 게 맞습니까?",
    "refines": "아래 {n}가지가 모두 {b}(을/를) 더 자세히 풀어 쓴 글이 맞습니까?",
    "at_step": "아래 {n}가지가 모두 {b} 단계에서 쓰는 지식이 맞습니까?",
    "copy_in": "아래 {n}가지의 내용이 모두 {b}에도 똑같이 적혀 있는 게 맞습니까?",
    "answers": "손님이 {b}(을/를) 물으면 아래 {n}가지 문구를 참고해 답하는 게 맞습니까?",
    "about": "아래 {n}가지가 모두 {b}에 대한 것이 맞습니까?",
    "decided_by": "아래 {n}가지가 모두 {b} 결정에서 나온 것이 맞습니까?",
    "evidence_of": "아래 {n}가지 기록이 모두 {b}의 근거가 맞습니까?",
    "caused_by": "{b}(이/가) 아래 {n}가지의 원인이 맞습니까?",
    "fixed_by": "아래 {n}가지를 모두 {b}(으로/로) 고치는 게 맞습니까?",
    "broader": "아래 {n}가지가 모두 {b}에 속하는 더 좁은 지식이 맞습니까?",
    "part_of": "아래 {n}가지가 모두 {b} 제품의 한 부분이 맞습니까?",
}
_END_FALLBACK = "아래 {n}가지를 모두 {b}(과/와) 이어도 맞습니까?"
#: 시작이 같은 묶음의 물음 틀(``{a}`` = 시작 이름).
_START_QUESTIONS: dict[str, str] = {
    "applies_to": "{a} 규칙을 아래 {n}곳에 모두 적용하는 게 맞습니까?",
    "uses": "{a} 글이 아래 {n}가지를 모두 가져다 쓰는 게 맞습니까?",
    "refines": "{a}(은/는) 아래 {n}가지를 모두 더 자세히 풀어 쓴 글이 맞습니까?",
    "at_step": "{a}(은/는) 아래 {n}개 단계에서 모두 쓰는 지식이 맞습니까?",
    "copy_in": "{a}의 내용이 아래 {n}곳에도 똑같이 적혀 있는 게 맞습니까?",
    "answers": "손님이 아래 {n}가지를 물으면 {a} 문구를 참고해 답하는 게 맞습니까?",
    "about": "{a}(은/는) 아래 {n}가지에 대한 것이 맞습니까?",
    "decided_by": "{a}(은/는) 아래 {n}가지 결정에서 나온 것이 맞습니까?",
    "evidence_of": "{a} 기록이 아래 {n}가지의 근거가 맞습니까?",
    "caused_by": "{a}의 원인이 아래 {n}가지가 모두 맞습니까?",
    "fixed_by": "{a}(은/는) 아래 {n}가지로 모두 고치는 게 맞습니까?",
    "broader": "{a}(은/는) 아래 {n}가지에 모두 속하는 더 좁은 지식이 맞습니까?",
    "part_of": "{a}(은/는) 아래 {n}가지 제품에 모두 속하는 부분이 맞습니까?",
}
_START_FALLBACK = "{a}(과/와) 아래 {n}가지를 모두 이어도 맞습니까?"
#: 종류만 같은 묶음의 물음 틀(끝도 시작도 제각각이라 이름 없이 종류 뜻만 묻는다).
_KIND_QUESTIONS: dict[str, str] = {
    "applies_to": "아래 {n}줄 모두, 화살표 왼쪽 규칙을 오른쪽에 적용하는 게 맞습니까?",
    "uses": "아래 {n}줄 모두, 화살표 왼쪽 글이 오른쪽을 가져다 쓰는 게 맞습니까?",
    "refines": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽을 더 자세히 풀어 쓴 글이 맞습니까?",
    "at_step": "아래 {n}줄 모두, 화살표 왼쪽 지식을 오른쪽 단계에서 쓰는 게 맞습니까?",
    "copy_in": "아래 {n}줄 모두, 화살표 왼쪽 내용이 오른쪽에도 똑같이 적혀 있는 게 맞습니까?",
    "answers": "아래 {n}줄 모두, 손님이 화살표 오른쪽을 물으면 왼쪽 문구를 참고해 답하는 게 맞습니까?",
    "about": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽에 대한 내용이 맞습니까?",
    "decided_by": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽 결정에서 나온 것이 맞습니까?",
    "evidence_of": "아래 {n}줄 모두, 화살표 왼쪽 기록이 오른쪽의 근거가 맞습니까?",
    "caused_by": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽 때문에 생긴 것이 맞습니까?",
    "fixed_by": "아래 {n}줄 모두, 화살표 왼쪽을 오른쪽 방법으로 고치는 게 맞습니까?",
    "broader": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽에 속하는 더 좁은 지식이 맞습니까?",
    "part_of": "아래 {n}줄 모두, 화살표 왼쪽이 오른쪽 제품의 한 부분이 맞습니까?",
    "value_from": "아래 {n}줄 모두, 화살표 왼쪽의 값을 오른쪽에서 가져오는 게 맞습니까?",
    "requires": "아래 {n}줄 모두, 화살표 왼쪽에 오른쪽이 꼭 함께 있어야 합니까?",
    "excludes": "아래 {n}줄 모두, 화살표 왼쪽과 오른쪽을 함께 쓸 수 없는 게 맞습니까?",
    "supersedes": "아래 {n}줄 모두, 화살표 왼쪽 새 결정이 오른쪽 앞 지식을 대신하는 게 맞습니까?",
    "quantity_from": "아래 {n}줄 모두, 화살표 왼쪽의 수량을 오른쪽 표에 따라 정하는 게 맞습니까?",
}
_KIND_FALLBACK = "아래 {n}줄 모두, 화살표 왼쪽과 오른쪽을 이어도 맞습니까?"


def group_id(ids: Any) -> str:
    """묶음 번호 — 든 카드 번호(정렬)의 해시 앞 10자."""
    digest = hashlib.sha1(",".join(str(i) for i in sorted(int(i) for i in ids)).encode("ascii")).hexdigest()
    return "g-" + digest[:10]


def _link(card: dict[str, Any]) -> Optional[dict[str, Any]]:
    link = (card.get("main") or {}).get("link")
    return link if isinstance(link, dict) else None


def _groupable(card: dict[str, Any]) -> bool:
    """묶을 수 있는 카드인가 — 묶음 길 · ⑥ ④ · 연결 · 붙은 제안 없음 · 미뤄 두지 않음."""
    return (card.get("lane") == GROUP and card.get("bin") in (BIN_RULES, BIN_MARK) and _link(card) is not None
            and not card.get("attached") and not card.get("unsure"))


def _question(kind: str, by: str, label: str, count: int) -> str:
    if by == "kind":
        return _KIND_QUESTIONS.get(kind, _KIND_FALLBACK).replace("{n}", str(count))
    table, fallback = (_END_QUESTIONS, _END_FALLBACK) if by == "end" else (_START_QUESTIONS, _START_FALLBACK)
    template = table.get(kind, fallback).replace("{n}", str(count))
    name = label or "이름 없음"
    return _fill(template, name if by == "start" else "", name if by == "end" else "")


def _text(value: Any) -> str:
    """글 머리 칸 값 — 글이 아니면 빈 글."""
    return value if isinstance(value, str) else ""


def _row(n: int, card: dict[str, Any], by: str) -> dict[str, Any]:
    """묶음의 한 줄 — 번호 · 카드 번호 · 이름(끝 묶음은 시작 이름, 시작 묶음은 끝 이름) · 글 머리(나란히 보기의 그쪽 글)."""
    main, link = card.get("main") or {}, _link(card) or {}
    glance = main.get("glance") or {}
    if by == "kind":
        name = f"{link.get('from_label') or card.get('title') or ''} → {link.get('to_label') or ''}"
    else:
        name = (link.get("from_label") or card.get("title") or "") if by == "end" else (link.get("to_label") or "")
    front = glance.get("to" if by == "start" else "from") or ""
    row = {"n": n, "id": card["id"], "name": name, "front": front if isinstance(front, str) else ""}
    if main.get("no_name"):  # 이름 없음 카드(뜻으로 이은 연결) — 두 글에 상대 이름이 없으니 두 글 머리를 모두 실어 나란히 보게 한다
        row.update({"front_from": _text(glance.get("from")), "front_to": _text(glance.get("to"))})
    return row


def _chunks(cards: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """10장씩 자르고 3장 미만으로 남는 꼬리는 뺀다."""
    pieces = [cards[i:i + GROUP_MAX] for i in range(0, len(cards), GROUP_MAX)]
    return [piece for piece in pieces if len(piece) >= GROUP_MIN]


def _collect(pool: list[dict[str, Any]], by: str) -> list[list[dict[str, Any]]]:
    """같은 종류 · 같은 끝(또는 시작 · 종류만) 카드를 모아 3장 이상인 덩어리(10장씩 자름)만."""
    field = {"end": "to", "start": "from"}.get(by)
    buckets: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for card in pool:
        link = _link(card) or {}
        buckets.setdefault((link.get("kind") or "", (link.get(field) or "") if field else ""), []).append(card)
    out: list[list[dict[str, Any]]] = []
    for cards in buckets.values():
        if len(cards) >= GROUP_MIN:
            out.extend(_chunks(cards))
    return out


def build_groups(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """열린 카드 목록 → 묶음 목록(맨 앞 카드 차례). 카드는 바꾸지 않는다."""
    pool = [card for card in cards if _groupable(card)]
    taken: set[int] = set()
    found: list[tuple[str, list[dict[str, Any]]]] = []
    for by in ("end", "start", "kind"):
        for chunk in _collect([c for c in pool if c["id"] not in taken], by):
            found.append((by, chunk))
            taken.update(c["id"] for c in chunk)
    position = {card["id"]: i for i, card in enumerate(cards)}
    found.sort(key=lambda pair: min(position[c["id"]] for c in pair[1]))
    groups = []
    for by, chunk in found:
        link = _link(chunk[0]) or {}
        kind = link.get("kind") or ""
        if by == "kind":
            label, key = LINK_DISPLAY.get(kind, (kind or "연결",))[0], kind
        else:
            label = (link.get("to_label") if by == "end" else link.get("from_label")) or ""
            key = (link.get("to") if by == "end" else link.get("from")) or ""
        ids = [c["id"] for c in chunk]
        groups.append({"id": group_id(ids), "kind": kind, "by": by, "key": key,
                       "label": label, "question": _question(kind, by, label, len(chunk)), "count": len(chunk), "ids": ids,
                       "rows": [_row(i + 1, c, by) for i, c in enumerate(chunk)]})
    return groups


def split_groups(cards: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(묶음 목록, 묶음에 들지 않은 카드 목록 — 차례 그대로)."""
    groups = build_groups(cards)
    grouped = {i for g in groups for i in g["ids"]}
    return groups, [c for c in cards if c["id"] not in grouped]
