"""카드 명령이 사람에게 찍는 글(설계서 [Q] 카드 요약 · [E3] 풀어 준 줄, §7 U2c).

`task_card_read.py` 가 500줄을 넘지 않게 나눈 쪽이다. 장부 파일만 읽는다 — git 도 다른 장치도 부르지 않는다.
공개 함수: `status_lines` · `released_text` · `remaining_text` · `build_summary` · `REASON_TEXT`.
글은 사장님이 그대로 읽으므로 한글 말투로 쓴다(코드 이름은 괄호 안에만 둔다).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import order_ledger as ol
import order_ledger_checks as chk
from task_card_state_items import APPROVED, FAIL, PASS, RECHECK, UNSEEN, valid_judge_rows
from task_card_state_load import CardData

STATUS_TEXT = {"open": "열림", "closed": "닫힘", "moved": "다른 카드로 옮겨 감",
               "missing": "장부가 통째로 없어짐"}
REASON_TEXT = {
    "spec": "설계서나 계획서를 새로 쓰고 코드나 화면도 고침(spec)",
    "planner": "planner 일꾼에게 계획을 받고 코드나 화면도 고침(planner)",
    "new-screen": "새 화면 파일을 만듦(new-screen)",
    "screens": "고친 화면 파일이 3개를 넘음(screens)",
    "files": "고친 파일이 10개를 넘음(files)",
    "mockup": "시안이 있는 일(mockup)",
}
KIND_PREFIX = {"clause": "원문 조각: ", "check": "완료 항목: "}
APPROVAL_TEXT = {"allow": "시안과 다르게 하기", "short": "줄여서 하기", "uncover": "시안 칸 빼기",
                 "force": "남은 채 닫기"}
CLAIM_TEXT = {"no-mockup": "시안 없는 일이라고 함", "small": "작은 새 화면이라고 함",
              "already": "이미 있다고 함"}
STATUS_ORDER = (PASS, FAIL, UNSEEN, APPROVED, RECHECK)
CUT = 120
_JUDGE_JSON = re.compile(r"```judge-json\s*(\{.*?\})\s*```", re.DOTALL)


def cut(text: Any, limit: int = CUT) -> str:
    one = " ".join(str(text or "").split())
    return one if len(one) <= limit else one[:limit] + "…"


def reasons_text(state: dict[str, Any]) -> str:
    """큰 일 사유 한 줄."""
    if not state["big"]:
        return "큰 일 사유: 없음(가벼운 카드라 남은 항목을 세지 않습니다)"
    return "큰 일 사유: " + " · ".join(REASON_TEXT.get(r, r) for r in state["reasons"])


def item_line(it: dict[str, Any]) -> str:
    """항목 한 줄 — `#번호 [상태] 글 (덧붙임)`."""
    text = KIND_PREFIX.get(it["kind"], "") + str(it["text"])
    notes = f" ({' · '.join(it['notes'])})" if it.get("notes") else ""
    return f"#{it['no']} [{it['status']}] {cut(text, 200)}{notes}"


def released_text(state: dict[str, Any]) -> list[str]:
    """총괄이 풀어 준 줄(판정 일꾼의 합격이 아직 없는 no-mockup · small · already)을 종류와 까닭 그대로."""
    rel = state.get("released") or []
    if not rel:
        return []
    out = ["총괄이 풀어 준 줄(판정 일꾼의 합격이 아직 없음):"]
    for r in rel:
        why = str(r["why"])
        shown = f'no-mockup "{why}"' if r["kind"] == "no-mockup" else f"{r['kind']} {why}"
        out.append(f"  - {shown} (카드 장부 {r['n']}번)")
    return out


def remaining_text(state: dict[str, Any]) -> list[str]:
    """남은 항목 목록(닫기를 거절할 때 보여 주는 글)."""
    by_no = {it["no"]: it for it in state["items"]}
    return [f"  {item_line(by_no[n])}" for n in state["remaining"] if n in by_no]


def status_lines(state: dict[str, Any]) -> list[str]:
    """`status` 가 찍는 글. 마지막 줄은 남은 항목 수다."""
    out = [f"카드 {state['card']} — {STATUS_TEXT.get(state['status'], state['status'])}",
           reasons_text(state)]
    if state["items"]:
        out.append("항목:")
        out += [f"  {item_line(it)}" for it in state["items"]]
    for name, why in state["broken"].items():
        out.append(f"깨진 장부 {name}: {' · '.join(why)}")
    out += released_text(state)
    n = len(state["remaining"])
    out.append(f"남은 항목 {n}개" if n else "남은 항목 없음")
    return out


# ---------------------------------------------------------------- 카드 요약([Q])

def subagents_dirs(data: CardData) -> list[Path]:
    """카드에 붙은 창마다 `<projects>/*/<창 번호>/subagents` 폴더들(판정 일꾼 meta.json 다시 보기용).

    projects 폴더는 환경 변수 `FOMS_CLAUDE_PROJECTS_DIR` 가 있으면 그것, 없으면 `~/.claude/projects`."""
    env = os.environ.get("FOMS_CLAUDE_PROJECTS_DIR")
    root = Path(env) if env else Path.home() / ".claude" / "projects"
    if not root.is_dir():
        return []
    return sorted(d for sid in data.sessions for d in root.glob(f"*/{sid}/subagents") if d.is_dir())


def _rows(data: CardData, kind: str) -> list[dict[str, Any]]:
    return [r for r in data.events if r.get("k") == kind]


def _head(data: CardData, state: dict[str, Any]) -> list[str]:
    return [f"[카드 요약 {data.name}]",
            f"상태: {STATUS_TEXT.get(state['status'], state['status'])}", reasons_text(state)]


def _orders(data: CardData) -> list[str]:
    rows = _rows(data, "order")
    if not rows:
        return ["원문: 아직 올리지 않음"]
    first = rows[0].get("part") or rows[0].get("text")
    return [f"원문: {len(rows)}건 — 첫 원문 「{cut(first)}」"]


def _coverage(data: CardData, mockup: str | None) -> str:
    rows = [r for r in _rows(data, "compare") if r.get("mode") == "coverage"
            and (mockup is None or r.get("mockup") in (None, mockup))]
    where = f" ({mockup})" if mockup else ""
    if not rows:
        return f"시안의 글자 덩어리 중 시안 칸이 덮는 수: 안 잼{where}"
    last = rows[-1]
    return (f"시안의 글자 덩어리 {last.get('total')}개 중 시안 칸이 덮는 {last.get('covered')}개{where}")


def _covers(data: CardData, state: dict[str, Any]) -> list[str]:
    cover = [it for it in state["items"] if it["kind"] == "cover" and not it["virtual"]]
    if not cover:
        return ["시안 칸: 없음"]
    out = [f"시안 칸 {len(cover)}개:"] + [f"  {item_line(it)}" for it in cover]
    mockups = list(dict.fromkeys(str(r.get("mockup")) for r in _rows(data, "cover")))
    return out + [_coverage(data, m) for m in mockups]


def _clauses(state: dict[str, Any]) -> list[str]:
    items = [it for it in state["items"] if it["kind"] == "clause"]
    if not items:
        return ["원문 조각: 아직 없음"]
    return [f"원문 조각 {len(items)}개:"] + [f"  {item_line(it)}" for it in items]


def _goals(data: CardData, state: dict[str, Any]) -> list[str]:
    items = [it for it in state["items"] if it["kind"] == "goal"]
    if not items:
        return ["목표 기준: 아직 없음"]
    checks: dict[int, dict[str, Any]] = {}
    for r in valid_judge_rows(data, subagents_dirs(data)):
        if r.get("k") == "goal_check":
            checks[int(r.get("item") or 0)] = r
    out = [f"목표 기준 {len(items)}개:"]
    for it in items:
        out.append(f"  {item_line(it)}")
        c = checks.get(it["no"])
        if not c:
            out.append("    목표를 재는지 판정: 아직 없음")
            continue
        got = "맞음" if c.get("result") == "pass" else "안 맞음"
        out.append(f"    목표를 재는지 판정: {got} — 목표 「{cut(c.get('target'), 80)}」 · "
                   f"기준이 재는 것 「{cut(c.get('measures'), 80)}」")
        if str(c.get("counterexample") or "").strip():
            out.append(f"    기준은 합격인데 목표는 안 되는 경우: {cut(c.get('counterexample'), 100)}")
    return out


def _counts(state: dict[str, Any]) -> list[str]:
    if not state["items"]:
        return ["항목: 없음"]
    count = {s: 0 for s in STATUS_ORDER}
    for it in state["items"]:
        count[it["status"]] = count.get(it["status"], 0) + 1
    shown = " · ".join(f"{s} {n}" for s, n in count.items() if n)
    return [f"항목 {len(state['items'])}개: {shown} — 남은 항목 {len(state['remaining'])}개"]


def _picked_text(pick: Any) -> str:
    try:
        row = chk.resolve_pick(str(pick))
    except (ol.LedgerError, OSError):
        return "(장부에서 못 찾음)"
    return cut(row.get("picked"), 80)


def _approvals(data: CardData) -> list[str]:
    out = []
    for r in data.events:
        k = r.get("k")
        if k not in APPROVAL_TEXT:
            continue
        target = r.get("items") if k == "force" else r.get("item")
        nos = target if isinstance(target, list) else [target]
        what = " ".join(f"#{n}" for n in nos)
        out.append(f"  - {APPROVAL_TEXT[k]} {what}: 장부 {r.get('pick')} — 고르신 글 「{_picked_text(r.get('pick'))}」")
    return ["승인 " + str(len(out)) + "건:"] + out if out else ["승인: 없음"]


def _claims(data: CardData, state: dict[str, Any]) -> list[str]:
    open_ns = {r["n"] for r in state.get("released") or []}
    out = []
    for r in data.events:
        k = r.get("k")
        if k not in CLAIM_TEXT:
            continue
        body = {"no-mockup": r.get("reason"), "small": f"{r.get('file')} — {r.get('reason')}",
                "already": f"{r.get('claim')} (증거 {r.get('evidence')})"}[k]
        seen = "판정 일꾼의 합격이 아직 없음" if r.get("n") in open_ns else "판정 일꾼이 합격 줬음"
        out.append(f"  - {CLAIM_TEXT[k]}: {cut(body)} ({seen})")
    return ["총괄 주장:"] + out if out else ["총괄 주장: 없음"]


def _wording(data: CardData) -> list[str]:
    rows = _rows(data, "wording")
    if not rows:
        return ["이번에 잡힌 낱말과 바꾼 말: 없음"]
    out = ["이번에 잡힌 낱말과 바꾼 말:"]
    for r in rows:
        out.append(f"  - 「{cut(r.get('text'), 60)}」 = {cut(r.get('meaning'), 60)} "
                   f"(근거 {cut(r.get('basis'), 60)})")
    return out


def unclear_words(data: CardData) -> list[str]:
    """판정 일꾼 보고 글(지문이 장부와 맞는 것)의 `judge-json` 에서 헷갈릴 글을 모은다."""
    shas = {str(r.get("report")) for r in data.events if r.get("report")}
    found: list[str] = []
    vdir = data.card_dir / "verdicts"
    for f in sorted(vdir.glob("*.md")) if vdir.is_dir() else []:
        raw = f.read_bytes()
        if hashlib.sha256(raw).hexdigest() not in shas:
            continue
        for m in _JUDGE_JSON.finditer(raw.decode("utf-8", errors="replace")):
            try:
                words = json.loads(m[1]).get("unclear_words") or []
            except ValueError:
                continue
            found += [str(w) for w in words if str(w).strip()]
    return list(dict.fromkeys(found))


def _unclear(data: CardData) -> list[str]:
    words = unclear_words(data)
    if not words:
        return ["헷갈릴 글(처음 보는 직원 눈): 없음"]
    return ["헷갈릴 글(처음 보는 직원 눈):"] + [f"  - 「{cut(w, 80)}」" for w in words]


def ask_count(data: CardData) -> int:
    """이 카드에서 띄운, 표지가 든 질문 창 수(표지에 이 카드 이름이 든 `ask` 줄만)."""
    n = 0
    for r in data.owner:
        if r.get("k") != "ask":
            continue
        text = str(r.get("tag") or "") + "\n" + json.dumps(r.get("qs") or [], ensure_ascii=False)
        if any(name == data.name for name, _, _ in chk.find_tags(text)):
            n += 1
    return n


def build_summary(data: CardData, state: dict[str, Any]) -> str:
    """보고 글에 붙일 카드 요약. git 밖의 글(대화 보고)에만 붙인다."""
    parts = (_head(data, state), _orders(data), _covers(data, state), _clauses(state),
             _goals(data, state), _counts(state), _approvals(data), _claims(data, state),
             _wording(data), _unclear(data),
             [f"이 카드에서 띄운 표지 든 질문 창: {ask_count(data)}개"], released_text(state))
    return "\n".join(line for part in parts for line in part)


__all__ = ["REASON_TEXT", "subagents_dirs", "status_lines", "released_text", "remaining_text", "build_summary",
           "cut", "item_line", "reasons_text", "unclear_words", "ask_count"]
