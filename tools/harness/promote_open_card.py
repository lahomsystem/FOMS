"""운영 올리기 앞에서 열린 큰 카드의 남은 항목을 따진다(설계서 [E3] 운영 올리기 · [A3] sync_commits, §7 U13).

`promote_own_to_production.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `check()` 하나.

  1. 올릴 커밋을 만든 창마다 `sync_commits` 를 먼저 불러 커밋을 고친 파일 장부로 옮긴다.
  2. 올릴 커밋이 `shell-commit` 줄로 든 열린 카드를 찾는다(이미 닫은 카드의 범위 안 커밋은 걸리지 않는다).
  3. 그 카드에 남은 항목이 있으면 enforce 는 끝 코드 4, log 는 경고와 `would` 한 줄 뒤 0.
     남은 항목은 없고 총괄이 풀어 준 줄만 있으면 경고 한 줄과 PR 본문 덧붙임만 하고 0.
  4. `--card-force <카드> --pick <번호>`: 올리기 표지가 붙은 질문 창의 답이거나, 그 카드에 붙은 창의
     "핫픽스" 로 시작하는 사장님 글이고 올릴 커밋이 모두 그 글보다 뒤에 만들어졌으면 통과한다.
  5. 다른 창의 큰 카드가 같은 파일을 고치는 중이면 경고 한 줄만 낸다(막지 않는다).
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

import order_commits as oc
import order_ledger as ol
import order_ledger_checks as chk
import session_commit_ledger as scl
import task_card_read_summary as summ
import task_card_state as tcs
from task_card_state_load import CardData, counted_edits

GATE_DEVICE = "E3"
GATE_RULE = "promote-remaining"
EXIT_CARD_STOP = 4


@dataclass
class Result:
    code: int = 0
    notes: list[str] = field(default_factory=list)  # PR 본문에 덧붙일 줄


def _owner_windows(project_root: str, shas: Sequence[str]) -> set[str]:
    """올릴 커밋을 만든 창 번호들(들여온 것은 뺀다)."""
    out: set[str] = set()
    for root in scl.ledger_roots(project_root):
        ledger = scl.load_ledger(root)
        for sha in shas:
            hit = scl.owner_of(ledger, sha)
            if hit and hit[1] == "shas":
                out.add(hit[0])
    return out


def _sync(project_root: str, windows: set[str]) -> None:
    for sid in sorted(windows | ({ol.session_id()} - {None})):
        try:
            oc.sync_commits(project_root, sid)
        except Exception as exc:  # 커밋 옮기기가 운영 올리기를 막으면 안 된다
            print(f"경고: 커밋을 장부로 옮기지 못했습니다: {exc}", file=sys.stderr)


def _cards(project_root: str) -> list[CardData]:
    root = ol.tasks_root()
    out: list[CardData] = []
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        if d.name.startswith("_") or not (d / "events.jsonl").is_file():
            continue
        try:
            data = tcs.load_card(d.name, Path(project_root))
        except ol.LedgerError:
            continue
        if data.status == "open":
            out.append(data)
    return out


def _holds(data: CardData, shas: Sequence[str]) -> bool:
    return any(r.get("k") == "shell-commit" and scl.sha_in_list(str(r.get("commit", "")), list(shas))
               for r in data.edits)


def _state(data: CardData) -> dict[str, Any]:
    return tcs.card_state(data, data.repo_root, summ.subagents_dirs(data))


def _commit_time(project_root: str, sha: str) -> datetime | None:
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cI", sha], cwd=project_root, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=30)
        return datetime.fromisoformat(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _hotfix_ok(project_root: str, data: CardData, shas: Sequence[str], pick: str) -> bool:
    """`--pick` 이 이 카드에 붙은 창의 "핫픽스" 글이고 올릴 커밋이 모두 그 글보다 뒤인가."""
    try:
        row = chk.resolve_pick(pick)
    except ol.LedgerError:
        return False
    if row.get("k") != "prompt" or not str(row.get("text", "")).lstrip().startswith("핫픽스"):
        return False
    if not any(sid.startswith(pick.split(":", 1)[0]) for sid in data.sessions):
        return False
    try:
        said = datetime.fromisoformat(str(row.get("t")))
    except ValueError:
        return False
    times = [_commit_time(project_root, s) for s in shas]
    return all(t is not None and t > said for t in times)


def _stop(data: CardData, state: dict[str, Any], why: str = "") -> int:
    ol.log_gate(GATE_DEVICE, GATE_RULE, card=data.name, did="deny", reasons=list(state["reasons"]),
                remaining=list(state["remaining"]))
    lines = [f"카드 {data.name} 에 남은 항목이 {len(state['remaining'])}개 있어 운영에 올릴 수 없습니다:"]
    lines += summ.remaining_text(state) + summ.released_text(state)
    if why:
        lines.append(f"이 승인으로는 올릴 수 없습니다: {why}")
    lines.append("항목을 채우거나, 사장님께 `task_card.py ask-tag --promote` 표지로 여쭌 뒤 "
                 "`--card-force <카드> --pick <번호>` 를 주세요")
    print("\n".join(lines))
    return EXIT_CARD_STOP


def _would_once(data: CardData, state: dict[str, Any]) -> None:
    mark = data.card_dir / "would" / f"{GATE_DEVICE}-{GATE_RULE}"
    if mark.exists():
        return
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("", encoding="utf-8")
    ol.log_gate(GATE_DEVICE, GATE_RULE, card=data.name, would="deny", reasons=list(state["reasons"]),
                remaining=list(state["remaining"]))


def _released_note(data: CardData, state: dict[str, Any], res: Result) -> None:
    """남은 항목은 없고 풀어 준 줄만 있을 때: 경고 한 줄 + PR 본문 덧붙임."""
    lines = summ.released_text(state)
    print(f"경고: 카드 {data.name} 에 총괄이 풀어 준 줄 {len(state['released'])}개가 있습니다"
          "(판정 일꾼의 합격이 아직 없음)", file=sys.stderr)
    res.notes += [f"카드 {data.name}"] + lines


def _overlaps(project_root: str, shas: Sequence[str], skip: set[str], windows: set[str]) -> None:
    others = [d for d in _cards(project_root) if d.name not in skip and not (set(d.sessions) & windows)]
    others = [d for d in others if _state(d)["big"]]
    if not others:
        return
    files: set[str] = set()
    for sha in shas:
        shown = oc.git_show(project_root, sha)
        if shown:
            files |= {p for _, p in shown[1]}
    for d in others:
        mine = sorted({rel for _, rel in counted_edits(d)} & files)
        for rel in mine:
            print(f"경고: 카드 {d.name} 이 같은 파일 {rel} 를 고치는 중입니다", file=sys.stderr)


def check(project_root: str, shas: Sequence[str], card_force: str = "", pick: str = "") -> Result:
    """운영 올리기 앞 점검. `code` 가 0 이 아니면 올리지 않는다."""
    res = Result()
    way = ol.mode(GATE_DEVICE)
    if way == "off":
        return res
    windows = _owner_windows(project_root, shas)
    _sync(project_root, windows)
    caught: set[str] = set()
    for data in _cards(project_root):
        if not _holds(data, shas):
            continue
        caught.add(data.name)
        state = _state(data)
        if state["remaining"]:
            if card_force == data.name:
                if _hotfix_ok(project_root, data, shas, pick):
                    ok, why = True, ""
                else:
                    ok, why = chk.check_approval(pick, data.name, set(state["remaining"]), "올리기")
                if not ok:
                    res.code = _stop(data, state, why)
                    return res
                ol.append(data.card_dir / "events.jsonl", "force", "promote_own_to_production",
                          items=sorted(state["remaining"]), pick=pick)
            elif way == "enforce":
                res.code = _stop(data, state)
                return res
            else:
                print(f"경고: 카드 {data.name} 에 남은 항목 {len(state['remaining'])}개인 채 올립니다"
                      "(지금은 기록만 하는 방식이라 막지 않습니다)", file=sys.stderr)
                for line in summ.remaining_text(state) + summ.released_text(state):
                    print(line, file=sys.stderr)
                _would_once(data, state)
        elif state["released"]:
            _released_note(data, state, res)
    _overlaps(project_root, shas, caught, windows)
    return res
