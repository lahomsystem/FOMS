"""판정 보고 읽기 · 옮길 줄 만들기 — 장부를 건드리지 않는 순수 함수(설계서 [E1] 조건 5, U10).

`judge.py` 가 500줄 래칫에 닿아 나눴다. 이 파일은 보고 글과 카드 줄을 받아 덧붙일 (종류, 칸) 목록만
만든다. 파일을 읽거나 쓰지 않는다. 하나라도 어긋나면 `Skip` 을 던진다(아무것도 적지 않는다).
다만 이 판정 호출에 없던 항목의 줄은 그 줄만 빼고(합격이든 불합격이든 적지 않는다) 나머지를 적는다 — 뺀 번호는
`dropped` 에 모아 `judge.py` 가 `gate_log` 와 알림 글에 남긴다(12-13 판정 버림 사고 뒤 총괄 판단 — 사장님 승인 전: 한 줄 때문에 판정 전체를 버리지 않는다).
가상 항목 "셸이 장부를 건드림"(`tamper`)만은 카드 항목 번호처럼 판정을 받는다 — 부를 때 적은 번호 대조 · 장부 다시 재기 ·
`auto` · `upto` 칸 붙이기는 `judge_tamper.py` 에 있다(12-13 사장님 결정 "닫는 길 만들기"). "장부가 깨짐"은 여전히 뺀다.
`judge.py` 가 이 이름들을 그대로 다시 내보낸다.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

from task_card_state_items import ITEM_KINDS, build_items  # noqa: E402
from task_card_state_load import CardData  # noqa: E402

from .judge_tamper import Refused, mark, notes, split  # noqa: E402

RESULTS = ("pass", "fail")
_BLOCK_RE = re.compile(r"```judge-json[ \t]*\r?\n(.*?)```", re.S)
NEW_AREA_ITEM = "새 탭 · 새 영역: {file}"
DROP_NOTE = "이번 판정 호출에 없던 항목({nos})의 판정은 합격이든 불합격이든 적지 않았습니다."


class Skip(Exception):
    """조건이 어긋나 적지 않는다. 글은 까닭이다."""


# ---------------------------------------------------------------- 보고 읽기(조건 5)

def _parse(text: str, card: str) -> dict[str, Any]:
    """보고 글 끝의 `judge-json` 덩어리(마지막 것)를 읽는다."""
    blocks = _BLOCK_RE.findall(text)
    if not blocks:
        raise Skip("보고 끝에 judge-json 덩어리가 없습니다")
    try:
        report = json.loads(blocks[-1])
    except ValueError:
        raise Skip("judge-json 을 읽지 못했습니다") from None
    if not isinstance(report, dict):
        raise Skip("judge-json 모양이 맞지 않습니다")
    if report.get("card") != card:
        raise Skip(f"judge-json 의 카드({report.get('card')})가 이 창의 카드가 아닙니다")
    return report


def _entries(report: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = report.get(key) or []
    if not isinstance(value, list) or not all(isinstance(e, dict) for e in value):
        raise Skip(f"judge-json 의 {key} 모양이 맞지 않습니다")
    return value


def _number(entry: dict[str, Any], key: str) -> int:
    try:
        return int(entry[key])
    except (KeyError, TypeError, ValueError):
        raise Skip(f"판정 줄의 {key} 를 읽지 못했습니다") from None


def _result(entry: dict[str, Any]) -> str:
    if entry.get("result") not in RESULTS:
        raise Skip(f"result 는 pass · fail 둘뿐입니다({entry.get('result')})")
    return str(entry["result"])


def _allowed(call: dict[str, Any], real: set[int]) -> set[int]:
    """판정을 받을 수 있는 항목. `judge_call` 에 번호가 적혔으면 그 안, 비었으면(전부 · 목표) 카드 항목 전부."""
    items = call.get("items")
    if not isinstance(items, list) or not items:
        return real
    nums = set()
    for x in items:
        text = str(x).lstrip("#")
        if text.isdigit():
            nums.add(int(text))
    return nums


def _numbering(rows: list[dict[str, Any]]) -> list[tuple[int, dict[str, Any]]]:
    """항목 줄과 그 번호(`build_items` 와 같은 센 법: 시안 칸 · 조각 · 기준 · 완료 항목 줄 차례)."""
    out = []
    for row in rows:
        if row.get("k") in ITEM_KINDS:
            out.append((len(out) + 1, row))
    return out


# ---------------------------------------------------------------- 옮길 줄 만들기

def _goal_ok(no: int, checks: list[dict[str, Any]]) -> bool:
    """목표 기준은 goal_checks 에 그 항목의 줄이 있고 모두 pass 이며 반례가 비었을 때만 합격이다."""
    mine = [c for c in checks if _number(c, "item") == no]
    return bool(mine) and all(c.get("result") == "pass" and not str(c.get("counterexample") or "").strip()
                              for c in mine)


def _nos(nums: set[int]) -> str:
    return ", ".join(f"#{n}" for n in sorted(nums))


def drop_note(dropped: list[int]) -> str:
    """빼고 적은 항목 번호를 알릴 글. "셸이 장부를 건드림" 판정을 못 적은 번호(`Refused`)는 까닭별로 따로 알린다. 뺀 것이 없으면 빈 글."""
    nos = {int(n) for n in dropped if not isinstance(n, Refused)}
    parts = [DROP_NOTE.format(nos=_nos(nos))] if nos else []
    return " ".join(parts + notes([n for n in dropped if isinstance(n, Refused)]))


def _drop(no: int, allowed: set[int], dropped: list[int] | None) -> bool:
    """이 호출에 없던 항목이면 번호를 `dropped` 에 남기고 참. 판정 일꾼이 맡지 않은 항목은 결과와 상관없이 적지 않는다."""
    if no in allowed:
        return False
    if dropped is None:
        raise Skip(f"이 판정 호출에 없던 항목의 판정입니다(#{no})")
    dropped.append(no)
    return True


def _plan_goal_checks(checks: list[dict[str, Any]], allowed: set[int],
                      dropped: list[int] | None = None) -> list[tuple[str, dict]]:
    out = []
    for c in checks:
        no = _number(c, "item")
        if _drop(no, allowed, dropped):
            continue
        out.append(("goal_check", {
            "item": no, "clause": c.get("clause"), "target": str(c.get("target") or ""),
            "measures": str(c.get("measures") or ""),
            "counterexample": str(c.get("counterexample") or ""), "result": _result(c)}))
    return out


def _plan_verdicts(verdicts: list[dict[str, Any]], checks: list[dict[str, Any]], goals: set[int],
                   allowed: set[int], dropped: list[int] | None = None) -> list[tuple[str, dict]]:
    out = []
    for v in verdicts:
        no = _number(v, "item")
        if _drop(no, allowed, dropped):
            continue
        result = _result(v)
        if no in goals and result == "pass" and not _goal_ok(no, checks):
            result = "fail"
        out.append(("verdict", {"item": no, "result": result, "evidence": str(v.get("evidence") or ""),
                                "quote": str(v.get("quote") or "")}))
    return out


def _plan_new_areas(areas: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[tuple[str, dict]]:
    """새 탭 · 새 영역. 불합격이면 완료 항목 "새 탭 · 새 영역: <파일>"을 만들어 불합격 판정을 건다."""
    numbered = _numbering(rows)
    nxt = len(numbered) + 1
    known = {str(r.get("item")): no for no, r in numbered if r.get("k") == "check"}
    out: list[tuple[str, dict]] = []
    for a in areas:
        file, result = str(a.get("file") or ""), _result(a)
        out.append(("new_area", {"file": file, "what": str(a.get("what") or ""), "result": result}))
        text = NEW_AREA_ITEM.format(file=file)
        if text not in known and result == "fail":
            out.append(("check", {"item": text, "kind": "화면", "auto": None}))
            known[text], nxt = nxt, nxt + 1
        if text in known:
            out.append(("verdict", {"item": known[text], "result": result, "evidence": file,
                                    "quote": str(a.get("what") or "")}))
    return out


def _plan(report: dict[str, Any], rows: list[dict[str, Any]], call: dict[str, Any],
          dropped: list[int] | None = None, tamper: dict[str, Any] | None = None) -> list[tuple[str, dict]]:
    """보고 하나를 장부 줄 목록으로. 하나라도 어긋나면 `Skip`(아무것도 적지 않는다).

    `dropped` 를 주면 이 호출에 없던 항목의 줄은 버리지 않고 빼고 그 번호를 `dropped` 에 담는다(안 주면 옛처럼 `Skip`).
    `tamper`(`judge_tamper.context()`)를 주면 부를 때의 "셸이 장부를 건드림" 번호도 판정을 받을 수 있는 항목에 든다.
    부른 뒤 그 번호가 장부 항목이 됐으면 그 번호의 줄은 빼고 적지 않는다(`judge_tamper.mark`).
    """
    items = build_items(CardData(name="", repo_root=Path("."), window=0, events=rows))
    t_no, moved = split(items, tamper)
    t_nos = {n for n in (t_no, moved) if n is not None}
    real = {it["no"] for it in items} | ({t_no} if t_no is not None else set())
    goals = {it["no"] for it in items if it["kind"] == "goal"}
    allowed = _allowed(call, real) & real
    if isinstance(call.get("last_no"), int):  # 부른 뒤 생긴 항목(가상 항목의 번호를 이어받은 새 지시)은 보지 못한 것이다
        allowed = {n for n in allowed if n <= call["last_no"] or n in t_nos}
    checks = _entries(report, "goal_checks")
    plan = _plan_goal_checks(checks, allowed - t_nos, dropped)
    verdicts = _plan_verdicts(_entries(report, "verdicts"), checks, goals, allowed, dropped)
    plan += mark(verdicts, tamper, items, dropped, rows)
    return plan + _plan_new_areas(_entries(report, "new_areas"), rows)
