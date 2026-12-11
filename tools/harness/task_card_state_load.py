"""카드가 기대는 장부를 읽어 범위 안의 줄만 모은다(설계서 §3.2 범위 · §3.3 장부 지키기).

`task_card_state.py` 가 500줄을 넘지 않게 나눈 쪽이다. 공개 함수는 `task_card_state` 에서 부른다.
장부 파일만 읽는다 — git 도 다른 장치도 부르지 않는다.

`events.jsonl` 의 범위 칸 모양(U2b 가 이 모양으로 적는다):
- `attached.starts` = {"owner": n, "edits": n, "state": n} — 그 창 장부 셋의 시작 줄 번호(그 줄부터 센다).
- `closed.ends` = {"<창 번호>": {"owner": n, "edits": n, "state": n}, ...} — 끝 줄 번호(그 줄까지 센다).
  창이 하나뿐이면 {"owner": n, "edits": n, "state": n} 로 바로 적어도 붙은 창 모두에 쓴다.
- `reopened` 는 닫음을 지우고 범위를 그대로 잇는다. `moved` 가 있으면 그 카드의 줄은 옮겨 간 카드가 센다.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import order_ledger as ol

FILES = ("owner", "edits", "state")
COUNTED_EDITS = ("edit", "shell-commit")  # 센 줄. `shell` 은 약한 줄(§3.2)
SCREEN_PREFIXES = ("templates/", "static/")


@dataclass
class CardData:
    """카드 하나를 읽은 결과. 범위 밖 줄은 이미 빠져 있다."""

    name: str
    repo_root: Path
    window: int
    status: str = "open"  # open · closed · moved · missing
    events: list[dict[str, Any]] = field(default_factory=list)
    sessions: list[str] = field(default_factory=list)
    owner: list[dict[str, Any]] = field(default_factory=list)
    edits: list[dict[str, Any]] = field(default_factory=list)
    state: list[dict[str, Any]] = field(default_factory=list)
    problems: dict[str, list[str]] = field(default_factory=dict)

    @property
    def card_dir(self) -> Path:
        return ol.tasks_root() / self.name


def sha256_file(path: Path) -> str | None:
    """파일 바이트의 sha256(없으면 None)."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _safe_read(path: Path, problems: dict[str, list[str]]) -> list[dict[str, Any]]:
    """장부 파일을 읽고 깨진 곳은 `problems` 에 모은다. 없는 파일은 잠금 폴더도 만들지 않는다."""
    if not path.is_file() and not ol.head_path(path).is_file():
        return []
    rows, probs = ol.read_checked(path)
    if probs:
        rel = Path(path).relative_to(ol.tasks_root()).as_posix()
        problems[rel] = probs
    return rows


def _session_dir(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid


def ranges_from_events(events: list[dict[str, Any]]) -> tuple[str, dict[str, dict[str, list]]]:
    """events 줄을 차례로 읽어 (상태, 창마다 {파일: [시작, 끝|None]}) 를 낸다."""
    status = "open"
    ranges: dict[str, dict[str, list]] = {}
    for row in events:
        k = row.get("k")
        if k == "attached":
            sid = str(row.get("session") or "")
            starts = row.get("starts") or {}
            if sid and sid not in ranges:
                ranges[sid] = {f: [int(starts.get(f) or 1), None] for f in FILES}
        elif k == "closed":
            status = "closed"
            ends = row.get("ends") or {}
            flat = set(ends) <= set(FILES)
            for sid, rng in ranges.items():
                end = ends if flat else (ends.get(sid) or {})
                for f in FILES:
                    rng[f][1] = int(end[f]) if f in end else None
        elif k == "reopened":
            status = "open"
            for rng in ranges.values():
                for f in FILES:
                    rng[f][1] = None
        elif k == "moved":
            status = "moved"
    return status, ranges


def _in_range(row: dict[str, Any], rng: list) -> bool:
    start, end = rng
    return row.get("n", 0) >= start and (end is None or row.get("n", 0) <= end)


def load_card(name: str, repo_root: Path | None = None, window: int | None = None) -> CardData:
    """카드와 붙은 창들의 장부를 읽어 범위 안 줄만 담는다. 없는 카드는 `LedgerError`."""
    if window is None:
        window = int(ol.load_gate().get("mockup_window", 3))
    data = CardData(name=name, repo_root=Path(repo_root) if repo_root else ol.main_root(),
                    window=window)
    events_path = data.card_dir / "events.jsonl"
    if not events_path.is_file():
        if ol.head_path(events_path).is_file():
            data.status = "missing"
            data.problems[f"{name}/events.jsonl"] = ["카드 장부가 통째로 없어졌습니다"]
            return data
        raise ol.LedgerError(f"없는 카드입니다: {name}")
    data.events = _safe_read(events_path, data.problems)
    data.status, ranges = ranges_from_events(data.events)
    data.sessions = list(ranges)
    for sid, rng in ranges.items():
        for f in FILES:
            rows = _safe_read(_session_dir(sid) / f"{f}.jsonl", data.problems)
            getattr(data, f).extend({**r, "_s": sid} for r in rows if _in_range(r, rng[f]))
    for f in FILES:
        getattr(data, f).sort(key=lambda r: (str(r.get("t", "")), r.get("n", 0)))
    return data


# ---------------------------------------------------------------- 경로 가르기(§3.1-8)

_ABS_RE = re.compile(r"^(?:[A-Za-z]:/|/)")


def rel_path(row: dict[str, Any]) -> str | None:
    """장부 줄의 경로를 저장소 뿌리에서 본 경로로. 저장소 파일이 아니면 None."""
    p = str(row.get("path") or "").replace("\\", "/")
    root = str(row.get("root") or "").replace("\\", "/").rstrip("/")
    if root and p.lower().startswith(root.lower() + "/"):
        p = p[len(root) + 1:]
    elif _ABS_RE.match(p):
        return None
    while p.startswith("./"):
        p = p[2:]
    if not p or p.startswith("../") or p.startswith("docs/harness/runtime/"):
        return None
    return p


def is_screen(rel: str) -> bool:
    """화면 파일 — `templates/` 나 `static/` 아래."""
    return rel.startswith(SCREEN_PREFIXES)


def is_partial(rel: str) -> bool:
    """조각 템플릿 — 경로에 `partials/` 가 들었거나 이름이 `_` 로 시작하는 `.html`."""
    return "partials/" in rel or rel.rsplit("/", 1)[-1].startswith("_")


def is_new_screen_path(rel: str) -> bool:
    """새 화면 파일이 될 수 있는 경로 — 조각이 아닌 `templates/**/*.html`."""
    return rel.startswith("templates/") and rel.endswith(".html") and not is_partial(rel)


def existed(row: dict[str, Any], state: list[dict[str, Any]]) -> bool:
    """고치기 직전에 파일이 있었나. 줄에 없으면 같은 tool_use_id 의 `pre` 줄을 본다."""
    value = row.get("existed")
    if value is None:
        tid = row.get("tool_use_id")
        pre = [s for s in state if s.get("k") == "pre" and tid and s.get("tool_use_id") == tid]
        value = pre[-1].get("existed") if pre else True
    return value is not False


def counted_edits(data: CardData) -> list[tuple[dict[str, Any], str]]:
    """센 줄(Edit · Write · NotebookEdit · shell-commit)과 그 저장소 경로."""
    out = []
    for row in data.edits:
        rel = rel_path(row)
        if row.get("k") in COUNTED_EDITS and rel:
            out.append((row, rel))
    return out


def last_shas(data: CardData) -> dict[str, str]:
    """경로마다 고친 파일 장부의 마지막 지문(약한 줄도 본다)."""
    out: dict[str, str] = {}
    for row in data.edits:
        rel = rel_path(row)
        if rel and row.get("sha"):
            out[rel] = str(row["sha"])
    return out
