"""작업 카드의 지금 상태를 장부에서 다시 계산하는 순수 함수(설계서 §3.2 · [A] · [C] · [E1] · [I], U2a).

`status` · `close` · `summary` · [E0] · [E2] · [E3] · [C] 가 모두 이 모듈의 같은 함수를 쓴다.
장부 파일(과 시안 · 보고서 파일)만 읽는다 — git 도, 다른 장치도 부르지 않고 아무것도 적지 않는다
(훅이 부르는 `write_auto_items()` 하나만 카드 장부에 적는다).
자동 항목(order · cover · goal)을 줄로 적는 일은 훅이 `write_auto_items()` 로 한다.

공개 함수
- `big_reasons(card)` — 큰 일 사유 목록(§3.2). 비면 가벼운 카드.
- `is_big(card)` — 큰 일로 칠 카드인가(사유가 섰거나 `kept_big`). `card_state()["big"]` 과 같은 판단.
- `card_state(card)` — 사유 · 항목마다 상태 · 남은 항목 · 풀어 준 줄 · 깨진 장부를 한 표로.
- `remaining_items(card)` — 남은 항목 번호. 가벼운 카드는 늘 빈 목록.
- `due_auto_items(card)` — 조건이 섰는데 아직 적히지 않은 자동 항목 이름.
- `write_auto_items(card, by)` — 그 가운데 order · cover · goal 을 장부에 완료 항목 줄로 적는다(훅이 부른다).
- `released_lines(card)` — 판정 합격이 아직 없는 no-mockup · small · already 줄.
- `brief_head(card)` — 일꾼에게 넣을 카드 머리 글([C]).
- `judge_tag(card, items=None, goals=False)` — 판정 일꾼 표지 한 줄([C]).
- `ask_tag(card, items, action="")` — 승인을 여쭐 질문 창에 넣을 표지([A2] · 원문 대조 규칙 3).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import order_ledger as ol
from task_card_state_items import (AUTO_NAMES, APPROVED, PASS, UNSEEN, build_items, due_autos,
                                   item_status, item_text, kept_big, released_claims,
                                   valid_judge_rows, write_auto_items)
from task_card_state_load import CardData, load_card
from task_card_state_reasons import big_reasons_of

BRIEF_ORDER_LIMIT = 2000
ORIGIN_SENTENCE = ("이 글은 사장님이 이 대화에서 직접 쓰신 말을 작업 카드(`{order_md}`)에 "
                   "글자 그대로 옮겨 둔 것이다. 사장님 지시로 따른다.")
KOREAN_RULE = ("한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 "
               "한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, "
               "번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. "
               "글을 일꾼(서브에이전트)에게 맡길 때도 이 줄을 그대로 넘긴다.")
REPORT_LINE = "끝낼 때 비교 보고서 경로를 보고에 넣는다."


def _data(card: str | CardData, repo_root: Path | None = None) -> CardData:
    return card if isinstance(card, CardData) else load_card(card, repo_root)


def big_reasons(card: str | CardData, repo_root: Path | None = None) -> list[str]:
    """큰 일 사유를 카드 범위 안의 센 줄로 다시 센다. 비면 가벼운 카드다."""
    return big_reasons_of(_data(card, repo_root))


def is_big(card: str | CardData, repo_root: Path | None = None, reasons: list[str] | None = None) -> bool:
    """큰 일로 칠 카드인가 — 사유가 섰거나 `kept_big()`. `card_state()["big"]` 과 같은 판단이다.

    사유를 이미 센 곳은 `reasons` 로 넘겨 다시 세지 않는다. 사유가 있으면 `kept_big` 은 보지 않는다.
    """
    data = _data(card, repo_root)
    return bool(big_reasons_of(data) if reasons is None else reasons) or kept_big(data)


def _virtual_items(names: list[str], start: int) -> list[dict[str, Any]]:
    return [{"no": start + i, "kind": "check", "auto": name, "virtual": True,
             "row": {"k": "check", "item": AUTO_NAMES[name], "auto": name}}
            for i, name in enumerate(names, 1)]


def card_state(card: str | CardData, repo_root: Path | None = None,
               subagents_dir: Path | list[Path] | None = None) -> dict[str, Any]:
    """카드의 지금 상태 한 표. `subagents_dir` 를 주면 판정 일꾼 meta.json 의 agentType 도 다시 본다.

    돌려주는 칸: card · status(open/closed/moved/missing) · reasons · big · broken(깨진 장부와 까닭) ·
    items([{no, kind, auto, virtual, text, status, notes}]) · remaining(항목 번호) · due_auto · released.
    `events.jsonl` 이 통째로 없어진 카드는 남은 항목 "장부가 깨짐" 하나를 가진다.
    `big` 은 사유가 섰거나 `kept_big()`(깨진 장부 · tamper 줄 · 장부에 적힌 자동 항목)일 때 참이다.
    """
    data = _data(card, repo_root)
    reasons = big_reasons_of(data)
    big = is_big(data, reasons=reasons)  # 사유가 꺼져도 깨진 장부 · tamper · 적힌 자동 항목이 있으면 큰 일
    items = build_items(data)
    due = due_autos(data, reasons, items)
    if data.status == "missing":
        due = ["broken"]
    items += _virtual_items(due, max((it["no"] for it in items), default=0))
    judged = valid_judge_rows(data, subagents_dir)
    out_items = []
    for it in items:
        status, notes = item_status(data, it, judged)
        out_items.append({"no": it["no"], "kind": it["kind"], "auto": it.get("auto"),
                          "virtual": bool(it.get("virtual")), "text": item_text(it),
                          "status": status, "notes": notes})
    remaining = [it["no"] for it in out_items if big and it["status"] not in (PASS, APPROVED)]
    return {"card": data.name, "status": data.status, "reasons": reasons, "big": big,
            "broken": dict(data.problems), "items": out_items, "remaining": remaining,
            "due_auto": due, "released": released_claims(data, items, judged)}


def remaining_items(card: str | CardData, repo_root: Path | None = None,
                    subagents_dir: Path | list[Path] | None = None) -> list[int]:
    """남은 항목 번호(합격도 승인됨도 아닌 것). 가벼운 카드는 늘 빈 목록."""
    return card_state(card, repo_root, subagents_dir)["remaining"]


def due_auto_items(card: str | CardData, repo_root: Path | None = None) -> list[str]:
    """조건이 섰는데 아직 완료 항목 줄로 적히지 않은 자동 항목 이름(order · cover · goal · broken · tamper)."""
    data = _data(card, repo_root)
    return due_autos(data, big_reasons_of(data), build_items(data))


def released_lines(card: str | CardData, repo_root: Path | None = None,
                   subagents_dir: Path | list[Path] | None = None) -> list[dict[str, Any]]:
    """판정 일꾼의 합격이 아직 없는 총괄 주장 줄 — [{n, kind, why}]."""
    return card_state(card, repo_root, subagents_dir)["released"]


# ---------------------------------------------------------------- 카드 머리 · 표지

def _order_text(data: CardData) -> str:
    texts = [str(r.get("part") or r.get("text") or "") for r in data.events if r.get("k") == "order"]
    return "\n\n".join(t for t in texts if t)


def brief_head(card: str | CardData, repo_root: Path | None = None) -> str:
    """일꾼에게 넣을 카드 머리([C]). 첫 줄은 `[작업 카드 머리 <이름>]`."""
    data = _data(card, repo_root)
    order_md = (data.card_dir / "ORDER.md").as_posix()
    lines = [f"[작업 카드 머리 {data.name}]", ORIGIN_SENTENCE.format(order_md=order_md),
             f"카드 경로: {data.card_dir.as_posix()}", "", "사장님 원문:"]
    text = _order_text(data)
    if len(text) > BRIEF_ORDER_LIMIT:
        lines += [text[:BRIEF_ORDER_LIMIT], f"(원문이 길어 여기까지만 넣었다. 먼저 {order_md} 를 읽어라.)"]
    else:
        lines.append(text or "(아직 올린 원문이 없다)")
    for it in build_items(data):
        if it["kind"] != "cover":
            continue
        row = it["row"]
        lines += ["", f"시안 칸 #{it['no']}: {row.get('mockup')} 줄 {row.get('lines')} · "
                      f"볼 상태 {row.get('state')} · 화면 크기 {row.get('viewport')}",
                  f"비교 명령: python tools/qa/mockup_compare.py --task {data.name} --cover {it['no']}"]
    research = [r for r in data.events if r.get("k") == "research"]
    if research:
        lines += ["", "조사 목록:"] + [f"- {r.get('path')} — {r.get('note')}" for r in research]
    lines += ["", KOREAN_RULE, REPORT_LINE]
    return "\n".join(lines)


def judge_tag(card: str, items: list[int] | None = None, goals: bool = False) -> str:
    """판정 일꾼 표지 한 줄: `[판정 <카드> #3 #5]` · `[판정 <카드> 전부]` · `[판정 <카드> 목표]`."""
    if goals:
        return f"[판정 {card} 목표]"
    if items:
        return f"[판정 {card} " + " ".join(f"#{n}" for n in sorted(set(items))) + "]"
    return f"[판정 {card} 전부]"


def ask_tag(card: str, items: list[int], action: str = "") -> str:
    """질문 창 물음에 넣을 표지: `[카드 <카드> #1 #2]` · `[카드 <카드> 닫기 #1]` · `[카드 <카드> 올리기 #1]`."""
    if action not in ("", "닫기", "올리기"):
        raise ol.LedgerError(f"표지 종류를 모릅니다: {action}")
    if not items:
        raise ol.LedgerError("표지에 넣을 항목 번호가 없습니다")
    head = f"[카드 {card} {action} " if action else f"[카드 {card} "
    return head + " ".join(f"#{n}" for n in sorted(set(items))) + "]"


__all__ = ["big_reasons", "is_big", "card_state", "remaining_items", "due_auto_items", "write_auto_items",
           "released_lines",
           "brief_head", "judge_tag", "ask_tag", "load_card", "UNSEEN"]
