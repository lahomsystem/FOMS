"""작업 카드 명령의 바탕 — 창 · 카드 찾기, 장부 덧붙이기, 승인 대조(설계서 [A], §7 U2b).

`task_card.py` 와 `task_card_items.py` 가 함께 쓴다. 끝 코드: 0 됨 · 1 남은 항목이 있어 거절(읽는 쪽) ·
2 쓰임 오류 · 없는 카드나 창 · 3 원문 · 승인 대조 실패. 카드의 모든 기록은 `order_ledger.append()` 로만 덧붙인다.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import order_ledger as ol
import order_ledger_checks as chk
import task_card_state_load as tcsl
from task_card_state_items import build_items

BY = "task_card"
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*")


class CmdError(Exception):
    """명령을 끝낼 수 없는 까닭과 끝 코드."""

    def __init__(self, msg: str, code: int = 2) -> None:
        super().__init__(msg)
        self.code = code


def _need_session() -> str:
    sid = ol.session_id()
    if not sid:
        raise CmdError("창 번호(CLAUDE_CODE_SESSION_ID)를 알 수 없어 기록 명령을 쓸 수 없습니다")
    return sid


def _repo_root() -> Path:
    try:
        return ol.main_root()
    except ol.LedgerError:
        return Path.cwd()


def _work_root() -> Path:
    cur = Path.cwd().resolve()
    for d in (cur, *cur.parents):
        if (d / ".git").exists():
            return d
    return _repo_root()


def _card_file(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid / "card"


def _events(card: str) -> Path:
    return ol.tasks_root() / card / "events.jsonl"


def _load(name: str) -> tcsl.CardData:
    return tcsl.load_card(name, repo_root=_repo_root())


def _current(sid: str) -> tcsl.CardData | None:
    """이 창에 지금 열려 있고 이 창이 붙은 카드. 없거나 닫혔거나 이 창이 안 붙은 카드면 None.

    셸이 `card` 파일을 열린 남의 카드로 바꿔도 이 창의 카드로 치지 않는다 — 훅의 `current_card` 와 같다(깨진 카드는 붙은 채로).
    """
    f = _card_file(sid)
    name = f.read_text(encoding="utf-8").strip() if f.is_file() else ""
    if not name:
        return None
    try:
        data = _load(name)
    except ol.LedgerError:
        return None
    if data.status != "open":
        return None
    return data if sid in data.sessions or f"{name}/events.jsonl" in data.problems else None


def _need_card(sid: str) -> tcsl.CardData:
    data = _current(sid)
    if data is None:
        raise CmdError("이 창에 열린 카드가 없습니다. 저장소 파일을 처음 고치면 카드가 저절로 열리고, "
                       "미리 쓰려면 `task_card.py open <이름>` 을 부르세요")
    return data


def _ev(card: str, kind: str, cmd: str, /, **fields: Any) -> dict[str, Any]:
    return ol.append(_events(card), kind, f"{BY} {cmd}", **fields)


def _write_card_file(sid: str, name: str) -> None:
    f = _card_file(sid)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w", encoding="utf-8", newline="") as fh:
        fh.write(name + "\n")


def window_starts(sid: str) -> dict[str, int]:
    """이 창이 새 카드를 열 때 범위가 시작할 줄 번호 셋 — 앞 카드가 닫힌 줄 바로 다음(없으면 첫 줄)."""
    floor = {f: 1 for f in tcsl.FILES}
    root = ol.tasks_root()
    for d in (sorted(root.iterdir()) if root.is_dir() else []):
        if d.name.startswith("_") or not (d / "events.jsonl").is_file():
            continue
        try:
            rows = ol.read(d / "events.jsonl")
        except ol.LedgerError:
            continue
        status, ranges = tcsl.ranges_from_events(rows)
        if status != "closed" or sid not in ranges:
            continue
        for f in tcsl.FILES:
            end = ranges[sid][f][1]
            if end is not None:
                floor[f] = max(floor[f], end + 1)
    return floor


def _starts_of(data: tcsl.CardData, sid: str) -> dict[str, int]:
    for r in data.events:
        if r.get("k") == "attached" and r.get("session") == sid:
            return dict(r.get("starts") or {})
    return window_starts(sid)


def _is_empty(data: tcsl.CardData) -> bool:
    return not build_items(data) and not any(r.get("k") == "order" for r in data.events)


def _head_commit() -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                           encoding="utf-8", timeout=10, cwd=str(_work_root()))
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _rel(path: str) -> str:
    p = str(path).replace("\\", "/")
    for root in (_repo_root(), _work_root()):
        r = str(root).replace("\\", "/").rstrip("/")
        if p.lower().startswith(r.lower() + "/"):
            p = p[len(r) + 1:]
            break
    while p.startswith("./"):
        p = p[2:]
    return p


def _items_of(data: tcsl.CardData) -> dict[int, dict[str, Any]]:
    return {it["no"]: it for it in build_items(data)}


def _approved(card: str, items: list[int], pick: str) -> None:
    """질문 창 답이 이 카드 · 이 항목의 승인으로 쓸 수 있는지. 아니면 끝 코드 3."""
    try:
        ok, why = chk.check_approval(pick, card, set(items), "")
    except (ol.LedgerError, StopIteration) as exc:
        ok, why = False, str(exc) or "장부를 읽지 못했습니다"
    if not ok:
        raise CmdError(f"승인으로 쓸 수 없습니다: {why}", 3)


def _nums(text: str) -> list[int]:
    if not re.fullmatch(r"\s*#?\d+(?:\s*,\s*#?\d+)*\s*", text or ""):
        raise CmdError("조각 번호는 `1,2` 꼴로 쓰세요")
    return [int(x) for x in re.findall(r"\d+", text)]


def _clauses(data: tcsl.CardData, nums: list[int]) -> list[int]:
    for n in nums:
        _clause_item(data, n)
    return nums


def _clause_item(data: tcsl.CardData, no: int) -> dict[str, Any]:
    for it in build_items(data):
        if it["no"] == no and it["kind"] == "clause":
            return it
    raise CmdError(f"원문 조각 #{no} 이 없습니다")
