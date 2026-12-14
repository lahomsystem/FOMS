"""log 기간 보고(설계서 §9.2 · §9.3 · §3.1-4 · [Q] 끝 문단, U1b).

`gate_log.jsonl` 에 쌓인 "막았을 일"을 세어 enforce 로 바꿔도 되는지 보여 준다.

명령:
  order_report.py [--days 7] [--phase log|enforce]   기간 보고
  order_report.py label --report <보고 글 파일>        reviewer 라벨을 labels.jsonl 로 옮김
끝 코드: 0 모두 맞음 · 1 어긋남 · 2 표본 모자람 또는 쓰임 오류.
0 이어도 enforce 로 바로 바꾸지 않는다 — 기록이 깨끗하다고 사장님께 여쭙고 승인을 받은 뒤에 바꾼다(U21, 12-14 사장님 답).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hook_timing  # noqa: E402
import order_commits as oc  # noqa: E402
import order_ledger as ol  # noqa: E402
import task_card_state_load as tcl  # noqa: E402
import task_card_state_reasons as tcr  # noqa: E402
from order_ledger_checks import find_tags  # noqa: E402
from order_report_judge import (  # noqa: E402,F401 — 시험이 rep.JUDGE_* 로 쓴다
    JUDGE_DEVICES,
    JUDGE_DROP_LEGACY,
    JUDGE_DROP_OK,
    JUDGE_DROPPED,
    JUDGE_ERR_AFTER_WRITE,
    JUDGE_WRITE_FAILED,
    _template_re,
)
from order_report_judge import judge_counts as _judge_counts  # noqa: E402
from order_report_judge import row_reasons as _reasons  # noqa: E402

MIN_BIG_CARDS = 3
MIN_PAIRS = 10
MAX_FALSE_PCT = 20
MAX_HOOK_MS = 300
MAX_MEDIAN_ASKS = 3
SAMPLE_SHORT, FAILED, OK = 2, 1, 0
_LABEL_RE = re.compile(r"```label-json\s*(\{.*?\})\s*```", re.S)


def _when(row: dict[str, Any]) -> datetime | None:
    try:
        return datetime.fromisoformat(str(row.get("t")))
    except ValueError:
        return None


def _recent(rows: list[dict[str, Any]], cutoff: datetime) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        t = _when(r)
        if t is not None and t >= cutoff:
            out.append(r)
    return out


def _read_or_empty(path: Path) -> list[dict[str, Any]]:
    return ol.read(path) if path.is_file() else []


# ---------------------------------------------------------------- 카드 · 창에서 세기

def _card_dirs(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_")) \
        if root.is_dir() else []


def _closed_edit_paths(root: Path, events: list[dict[str, Any]]) -> set[str]:
    """닫은 카드의 범위(시작~끝, 양 끝 포함) 안에서 센 줄이 고친 파일 경로들.

    범위는 카드 읽기 쪽과 같은 `ranges_from_events` 로 센다(창이 여럿인 모양 · 다시 열기를 같이 따진다)."""
    paths: set[str] = set()
    for sid, rng in tcl.ranges_from_events(events)[1].items():
        lo, hi = rng["edits"]
        for r in _read_or_empty(root / "_sessions" / sid / "edits.jsonl"):
            if r.get("k") in ("edit", "shell-commit") and r["n"] >= lo and (hi is None or r["n"] <= hi):
                paths.add(str(r.get("path")))
    return paths


def _ask_counts(root: Path) -> dict[str, int]:
    """카드마다 표지 든 질문 창 수. 표지 없는 창은 세지 않는다."""
    counts: dict[str, int] = {}
    for f in sorted((root / "_sessions").glob("*/owner.jsonl")):
        for r in _read_or_empty(f):
            if r.get("k") != "ask":
                continue
            texts = "\n".join([str(r.get("tag") or "")] + [str(q.get("q", "") if isinstance(q, dict) else q)
                                                          for q in r.get("qs") or []])
            for name in {t[0] for t in find_tags(texts)}:
                counts[name] = counts.get(name, 0) + 1
    return counts


# 12-12 사고(창이 잡히기 전 옛 커밋 수백 줄이 카드에 들어옴)를 고친 커밋 d36e01b1f 의 커밋 시각.
# 그보다 앞서 적힌 커밋 줄은 고치기 전 동작이 남긴 사고 줄(실제 230건)이라 기간 안 카드에 있어도 세지 않는다 —
# 이 셈은 고친 뒤에도 옛 커밋이 섞이는지를 보는 것이다(사고 전에 연 카드라도 고친 뒤 적힌 줄은 센다).
OLD_COMMIT_FIX_AT = datetime.fromisoformat("2026-12-12T12:34:41+09:00")
# 줄에 적힌 작업 폴더가 없어졌을 때 커밋 시각을 다시 묻는 곳 — 이 도구가 든 체크아웃이다(메인 폴더에서 돌리면
# 메인, 작업 폴더에서 돌리면 그 작업 폴더). 작업 폴더는 메인과 같은 저장소를 나눠 쓰므로 어느 쪽이든 커밋이 보인다.
TOOL_REPO = str(Path(__file__).resolve().parents[2])
_COMMIT_TIMES: dict[tuple[str, str], datetime | None] = {}


def _git_commit_time(repo: str, sha: str) -> datetime | None:
    if (repo, sha) not in _COMMIT_TIMES:
        try:
            out = subprocess.run(["git", "-C", repo, "show", "-s", "--format=%cI", sha], capture_output=True,
                                 text=True, timeout=20, check=True).stdout.strip()
            _COMMIT_TIMES[(repo, sha)] = datetime.fromisoformat(out)
        except (OSError, ValueError, subprocess.SubprocessError):
            _COMMIT_TIMES[(repo, sha)] = None
    return _COMMIT_TIMES[(repo, sha)]


def _commit_time(repo: str, sha: str) -> datetime | None:
    """커밋 시각. 줄에 적힌 작업 폴더에서 못 읽으면(폴더를 지웠으면) 이 도구가 든 체크아웃(`TOOL_REPO`)에 다시 묻는다.

    둘 다 못 읽으면 None(옛 커밋으로 센다 — 모르면 깨끗하다고 하지 않는다)."""
    when = _git_commit_time(repo, sha) if repo else None
    return when if when is not None or repo == TOOL_REPO else _git_commit_time(TOOL_REPO, sha)


def _session_start(sid: str) -> datetime | None:
    """창이 훅에 처음 잡힌 시각(`order_commits.report_start`) — 커밋 옮기기가 그 창의 커밋을 옮길 때 쓴 잣대와 같다.

    카드는 그 창의 Bash 가 끝난 뒤 열려 첫 커밋보다 늦는 일이 흔하므로, 카드에 붙은 때가 아니라 이 시각을 쓴다.
    못 읽으면 None(옛 커밋으로 센다)."""
    try:
        return oc.report_start(sid)
    except (ol.LedgerError, OSError, ValueError):
        return None


def _old_commits(root: Path, events: list[dict[str, Any]], old: set[str]) -> None:
    """창마다 카드 범위 안 `shell-commit` 줄에 든 커밋 가운데, 그 창이 훅에 처음 잡히기 전 것을 `old` 에 더한다.

    같은 커밋이 여러 창 · 카드 · 작업 폴더에 적혀도 창마다 따로 따진 뒤 집합으로 한 번만 센다 — 앞에서 본 창이
    깨끗했다고 뒤 창의 옛 커밋을 건너뛰지 않게(읽는 순서가 바뀌어도 숫자가 같다). 고친 커밋(`OLD_COMMIT_FIX_AT`)
    보다 앞서 적힌 줄은 고치기 전 동작이라 세지 않는다.
    빠진 잣대 #15 의 ② "고친 뒤 새로 연 창의 커밋 줄이 모두 그 창이 잡힌 뒤 커밋인지"를 잰다(사장님 답 「일주일 기록에 셋 더하기」)."""
    for sid, rng in tcl.ranges_from_events(events)[1].items():
        lo, hi = rng["edits"]
        start: datetime | None = None
        for r in _read_or_empty(root / "_sessions" / sid / "edits.jsonl"):
            if r.get("k") != "shell-commit" or r["n"] < lo or (hi is not None and r["n"] > hi):
                continue
            wrote = _when(r)
            if wrote is not None and wrote < OLD_COMMIT_FIX_AT:
                continue
            sha = str(r.get("commit") or "")
            start = start or _session_start(sid)
            when = _commit_time(str(r.get("root") or ""), sha) if sha else None
            if when is None or start is None or when < start:
                old.add(sha or f"{sid}#{r['n']}")


def _non_html_covers(rows: list[dict[str, Any]]) -> int:
    """html 이 아닌 파일로 생긴 시안 칸 수(빠진 잣대 #15 · #22 가 재던 것). 시안 칸 줄은 `cover` 명령만 적는다."""
    return sum(1 for r in rows if r.get("k") == "cover" and r.get("mockup")
               and not str(r["mockup"]).lower().endswith((".html", ".htm")))


def _card_facts(root: Path, cutoff: datetime) -> dict[str, Any]:
    """카드 폴더를 읽어 기간 안에 열린 카드 · 닫은 카드와 창마다 카드 수를 낸다."""
    opened: set[str] = set()
    per_session: dict[str, set[str]] = {}
    closed: dict[str, set[str]] = {}
    tamper: list[str] = []
    non_html = 0
    old_shas: set[str] = set()
    for d in _card_dirs(root):
        events = _read_or_empty(d / "events.jsonl")
        tamper += [str(r.get("file")) for r in _recent(events, cutoff) if r.get("k") == "tamper"]
        non_html += _non_html_covers(_recent(events, cutoff))
        if any(r.get("k") == "open" and (_when(r) or cutoff) >= cutoff for r in events):
            opened.add(d.name)
            _old_commits(root, events, old_shas)
            for a in (r for r in events if r.get("k") == "attached"):
                per_session.setdefault(str(a.get("session")), set()).add(d.name)
        shut = [r for r in events if r.get("k") == "closed"]
        if shut and tcl.ranges_from_events(events)[0] == "closed" and (_when(shut[-1]) or cutoff) >= cutoff:
            closed[d.name] = _closed_edit_paths(root, events)
    return {"opened": opened, "per_session": per_session, "closed": closed, "tamper": tamper,
            "old_commits": len(old_shas), "non_html": non_html}


# ---------------------------------------------------------------- 기간 셈

def _big_cards(gate: list[dict[str, Any]]) -> dict[str, set[str]]:
    """`reasons` 가 적힌 카드와 그 카드의 큰 일 사유들.

    `reasons` 칸에는 큰 일 사유 말고도 막은 까닭 · 판정 버림 글(`judge-skip` · `judge-recorded`) 같은 글이 들어간다.
    판정 일꾼 줄(`rule` 이 `judge-` 로 시작)은 큰 일 판정이 아니므로 세지 않는다. 사유로는 큰 일 사유 이름(`tcr.REASON_TEXT` 의 키)만 담는다.
    """
    big: dict[str, set[str]] = {}
    for r in gate:
        if str(r.get("rule") or "").startswith("judge-"):
            continue
        if r.get("card") and _reasons(r):
            big.setdefault(str(r["card"]), set()).update(x for x in _reasons(r) if x in tcr.REASON_TEXT)
    return big


def _false_rates(labels: list[dict[str, Any]], muted: set[str]) -> dict[str, tuple[int, int]]:
    """장치마다 (헛막음 수, 가른 줄 수). `log` 로 내린 장치는 뺀다."""
    out: dict[str, tuple[int, int]] = {}
    for r in labels:
        dev = str(r.get("device"))
        if dev in muted:
            continue
        bad, total = out.get(dev, (0, 0))
        out[dev] = (bad + (r.get("label") == "false"), total + 1)
    return out


def _unlabeled(pairs: set[tuple[str, str, str]], labels: list[dict[str, Any]], muted: set[str]) -> dict[str, int]:
    """장치마다 기간 안 `would` 짝 가운데 라벨을 가르지 않은 짝 수. `log` 로 내린 장치는 뺀다."""
    done = {(str(r.get("card")), str(r.get("device")), str(r.get("rule"))) for r in labels}
    out: dict[str, int] = {}
    for pair in pairs:
        if pair[1] not in muted:
            out[pair[1]] = out.get(pair[1], 0) + (pair not in done)
    return out


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, -(-95 * len(ordered) // 100) - 1)]


def _big_sessions(root: Path, big: dict[str, set[str]], gate: list[dict[str, Any]]) -> set[str]:
    """큰 일 카드가 붙은 창들 — 카드의 `attached` 줄과 그 카드 gate 줄의 창 번호."""
    out = {str(r["session"]) for r in gate if r.get("card") in big and r.get("session")}
    for card in big:
        out.update(str(r.get("session")) for r in _read_or_empty(root / card / "events.jsonl")
                   if r.get("k") == "attached" and r.get("session"))
    return out


def _timed(root: Path, cutoff: datetime, big: dict[str, set[str]], gate: list[dict[str, Any]]) -> list[tuple[str, float]]:
    """큰 일 카드 창에서 잰 (사건 이름, 걸린 ms). `hook_ms.log`(배분기가 적음)와 gate 줄의 `ms` 를 함께 센다."""
    rows = hook_timing.samples(root / "_log", cutoff, _big_sessions(root, big, gate))
    out = [(hook_timing.label(r), float(r["ms"])) for r in rows]
    out += [(f"gate:{r.get('device')}", float(r["ms"])) for r in gate if r.get("card") in big and r.get("ms") is not None]
    return out


def gather(days: int, now: datetime | None = None) -> dict[str, Any]:
    """기간 안의 장부를 읽어 보고에 쓸 숫자를 모은다."""
    root = ol.tasks_root()
    cutoff = (now or datetime.now(ol.KST)) - timedelta(days=days)
    # 카드 장부를 읽다가 덜 붙은 묶음을 걷어내면 `rolled-back` 줄이 gate_log 에 새로 적힌다 —
    # 카드 장부를 다 읽은 뒤 gate_log 를 맨 나중에 읽어야 그 회차 보고에 잡힌다.
    facts = _card_facts(root, cutoff)
    asks = _ask_counts(root)
    labels = _recent(_read_or_empty(root / "_log" / "labels.jsonl"), cutoff)  # 헛막음 라벨도 기간 안 것만
    devices = ol.load_gate().get("devices", {})
    muted = {d for d, v in devices.items() if v == "log"}
    gate = _recent(_read_or_empty(root / "_log" / "gate_log.jsonl"), cutoff)
    big = _big_cards(gate)
    # log 장치는 막을 뻔한 줄을 `would` 로, enforce 장치는 막은 줄을 `did: deny` 로 적는다 — 둘 다 라벨을 갈라야 할 짝이다.
    # 라벨은 gate 줄의 (카드, 장치, 규칙)을 그대로 옮기므로 두 줄 모두 같은 열쇠로 맞춰진다.
    pairs = {(str(r.get("card")), str(r.get("device")), str(r.get("rule")))
             for r in gate if r.get("k") == "gate" and (r.get("would") or r.get("did") == "deny")}
    return {
        "pairs": pairs,
        "big": big,
        "errors": len(_recent(_read_or_empty(root / "_log" / "hook_errors.jsonl"), cutoff)),
        "false": _false_rates(labels, muted),
        "unlabeled": _unlabeled(pairs, labels, muted),
        "ms": _timed(root, cutoff, big, gate),
        "asks": [asks.get(c, 0) for c in sorted(big)],
        "light": {c: p for c, p in facts["closed"].items() if c not in big},
        "per_session": {s: len(c) for s, c in facts["per_session"].items()},
        # 셸이 장부를 건드린 줄은 카드 장부에 적히고, 카드 장부가 깨졌을 때만 gate_log 에 적힌다 — 둘 다 센다.
        "tamper": facts["tamper"] + [str(r.get("file")) for r in gate if r.get("k") == "tamper"],
        "rolled_back": [str(r.get("file")) for r in gate if r.get("k") == "rolled-back"],
        "old_commits": facts["old_commits"],
        "non_html": facts["non_html"],
        **_judge_counts(gate, _recent(_read_or_empty(root / "_log" / "hook_errors.jsonl"), cutoff)),
    }


# ---------------------------------------------------------------- 판정과 글

def _sample_lines(d: dict[str, Any], phase: str) -> tuple[list[str], bool]:
    short = len(d["big"]) < MIN_BIG_CARDS or (phase == "log" and len(d["pairs"]) < MIN_PAIRS)
    lines = [f"큰 일 카드 {len(d['big'])}건 (기준 {MIN_BIG_CARDS}건 이상)"]
    if phase == "log":
        lines.append(f"`would` · `did` 가 적힌 서로 다른 짝 {len(d['pairs'])}개 (기준 {MIN_PAIRS}개 이상)")
    if short:
        lines.append("표본이 모자랍니다 — 7일을 더 봅니다")
    return lines, short


def _time_lines(timed: list[tuple[str, float]]) -> tuple[list[str], bool, bool]:
    """훅 걸린 시간 줄들과 (넘음, 표본 없음). 넘으면 기준을 넘은 사건을 95% 값이 큰 차례로 보인다."""
    p95 = _p95([ms for _, ms in timed])
    if p95 is None:
        return ["훅 걸린 시간 95%: 잰 값 없음 — 표본이 모자랍니다"], False, True
    slow = p95 > MAX_HOOK_MS
    lines = [f"훅 걸린 시간 95%: {p95:g}ms (기준 {MAX_HOOK_MS}ms 이하, {len(timed)}번 잼){' — 넘음' if slow else ''}"]
    by: dict[str, list[float]] = {}
    for name, ms in timed:
        by.setdefault(name, []).append(ms)
    over = sorted(((v, k, len(by[k])) for k in by if (v := _p95(by[k]) or 0) > MAX_HOOK_MS), reverse=True)
    if over:
        lines.append("기준을 넘은 사건: " + ", ".join(f"{k} {v:g}ms({n}번)" for v, k, n in over))
    return lines, slow, False


def _false_lines(d: dict[str, Any]) -> tuple[list[str], bool, bool]:
    """장치마다 헛막음 줄과 (넘음, 표본 없음). 기간 안 `would` 짝이 있는데 그 장치 라벨이 0개면 0% 로 통과시키지
    않고 표본 모자람으로 친다(훅 걸린 시간에 잰 값이 없을 때와 같은 규칙). 라벨을 가르지 않은 짝 수도 보인다."""
    lines, over, short = [], False, False
    unlabeled: dict[str, int] = d.get("unlabeled", {})
    for dev in sorted(set(d["false"]) | set(unlabeled)):
        bad, total = d["false"].get(dev, (0, 0))
        left = unlabeled.get(dev, 0)
        rest = f" · 라벨을 가르지 않은 짝 {left}개" if left else ""
        if not total:
            lines.append(f"헛막음 {dev}: 가른 라벨 0개{rest} — 표본이 모자랍니다")
            short = True
            continue
        hit = bad * 100 > MAX_FALSE_PCT * total
        lines.append(f"헛막음 {dev}: {bad}/{total} (기준 {MAX_FALSE_PCT}% 이하){rest}{' — 넘음' if hit else ''}")
        over |= hit
    return lines, over, short


def _ledger_lines(d: dict[str, Any]) -> tuple[list[str], bool]:
    """장부를 건드린 줄(`tamper`)과 덜 붙은 묶음을 걷어낸 줄(`rolled-back`). 0건이어도 한 줄씩 보인다(§9.2-3).

    걷어내기는 끝 표시를 꾸며서도 일어나므로(지문까지 맞추면 감시가 못 가른다), 둘 다 기준 0건이다.
    지우거나 빼지 않고 파일마다 건수를 보여 총괄이 까닭을 보고 글에 적게 한다."""
    lines = []
    for name, key in (("셸이 장부를 건드림(tamper)", "tamper"), ("덜 붙은 묶음을 걷어냄(rolled-back)", "rolled_back")):
        files = d[key]
        lines.append(f"{name} {len(files)}건 (기준 0건)")
        if files:
            by: dict[str, int] = {}
            for f in files:
                by[f] = by.get(f, 0) + 1
            lines.append("  파일별: " + ", ".join(f"{f} {n}" for f, n in sorted(by.items())))
    return lines, bool(d["tamper"] or d["rolled_back"])


PROOFS = (("카드를 열기 전 옛 커밋이 새 창 커밋 줄에 섞임", "old_commits"),
          ("html 이 아닌 파일로 생긴 시안 칸", "non_html"),
          ("판정 일꾼 보고를 카드에 적으려다 실패함", "judge_failed"))


def _proof_lines(d: dict[str, Any]) -> tuple[list[str], bool]:
    """빠진 잣대 #15 · #21 · #22 · #23 대신 세는 셋(12-14 사장님 답). 하나라도 0 이 아니면 끝 코드 0 을 내지 않는다."""
    return [f"{name} {d[key]}건 (기준 0건)" for name, key in PROOFS], any(d[key] for _, key in PROOFS)


def _check_lines(d: dict[str, Any], phase: str) -> tuple[list[str], bool]:
    lines, failed = [], False
    lines.append(f"훅 고장 {d['errors']}건 (기준 0건)")
    failed |= d["errors"] > 0
    ledger, broke = _ledger_lines(d)
    lines += ledger
    failed |= broke
    proof, dirty = _proof_lines(d)
    lines += proof
    failed |= dirty
    false_lines, over, _ = _false_lines(d)
    lines += false_lines
    failed |= over
    time_lines, slow, _ = _time_lines(d["ms"])
    lines += time_lines
    failed |= slow
    med = statistics.median(d["asks"]) if d["asks"] else 0
    over = phase == "enforce" and med > MAX_MEDIAN_ASKS
    lines.append(f"큰 일 카드마다 표지 든 질문 창 수의 가운데값 {med:g}"
                 + (f" (기준 {MAX_MEDIAN_ASKS} 이하)" if phase == "enforce" else " (log 기간은 숫자만)"))
    return lines, failed or over


def _number_lines(d: dict[str, Any]) -> list[str]:
    files = len(set().union(*d["light"].values())) if d["light"] else 0
    reasons: dict[str, int] = {}
    for rs in d["big"].values():
        for x in rs:
            reasons[x] = reasons.get(x, 0) + 1
    each = ", ".join(f"{k} {v}" for k, v in sorted(reasons.items())) or "없음"
    sess = ", ".join(f"{s[:8]} {n}" for s, n in sorted(d["per_session"].items())) or "없음"
    return [f"닫은 가벼운 카드 {len(d['light'])}건, 그 카드들이 고친 파일 {files}개",
            f"창마다 카드 수: {sess}", f"큰 일 사유별 카드 수: {each}",
            f"훅이 규칙대로 버린 판정 보고 {d['judge_dropped']}건 (숫자만 — 표지 한 줄 아님 · 덧말 뒤 보고 등)"]


def report(days: int, phase: str, now: datetime | None = None) -> tuple[list[str], int]:
    """보고 글과 끝 코드."""
    d = gather(days, now)
    head, short = _sample_lines(d, phase)
    body, failed = _check_lines(d, phase)
    short |= _time_lines(d["ms"])[2]  # 잰 값이 없으면 통과로 치지 않는다(§9.2-3 · 표본 모자람)
    short |= _false_lines(d)[2]  # 짝이 있는데 라벨이 0개인 장치도 같다(0% 로 통과시키지 않는다)
    lines = [f"[{phase}] 최근 {days}일"] + head + body + _number_lines(d)
    code = SAMPLE_SHORT if short else (FAILED if failed else OK)
    ask = ["기록이 깨끗합니다. enforce 로 바꾸기 전에 사장님께 여쭙고 승인을 받으세요(U21)."] if code == OK else []
    return lines + ask + [f"끝 코드 {code}"], code


# ---------------------------------------------------------------- 라벨 옮기기

def _parse_labels(text: str) -> list[dict[str, Any]]:
    found = _LABEL_RE.findall(text)
    if not found:
        raise ol.LedgerError("보고 글에 `label-json` 덩어리가 없습니다")
    try:
        items = json.loads(found[-1]).get("labels", [])
    except (json.JSONDecodeError, AttributeError) as exc:
        raise ol.LedgerError(f"label-json 을 읽지 못했습니다: {exc}") from exc
    for it in items:
        if not isinstance(it, dict) or not isinstance(it.get("line"), int) \
                or it.get("label") not in ("right", "false"):
            raise ol.LedgerError(f"라벨 모양이 틀립니다: {it}")
    return items


def label(report_file: Path) -> int:
    """보고 글의 `label-json` 을 `labels.jsonl` 로 옮기고 보고 글 사본을 지문과 함께 남긴다."""
    data = report_file.read_bytes()
    items = _parse_labels(data.decode("utf-8"))
    sha = hashlib.sha256(data).hexdigest()[:16]
    log = ol.tasks_root() / "_log"
    gate = {r["n"]: r for r in ol.read(log / "gate_log.jsonl") if r.get("k") == "gate"}
    missing = [it["line"] for it in items if it["line"] not in gate]
    if missing:
        raise ol.LedgerError(f"gate_log 에 없는 줄 번호: {missing}")
    copy = log / "label_reports" / f"{sha}.md"
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(data)
    for it in items:
        g = gate[it["line"]]
        ol.append(log / "labels.jsonl", "label", "order_report label", card=g.get("card"),
                  device=g.get("device"), rule=g.get("rule"), label=it["label"],
                  report=f"label_reports/{sha}.md")
    print(f"라벨 {len(items)}개를 옮겼습니다 (보고 글 지문 {sha})")
    return OK


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    args = list(sys.argv[1:] if argv is None else argv)
    ap = argparse.ArgumentParser(prog="order_report.py")
    if args[:1] == ["label"]:
        ap.add_argument("cmd")
        ap.add_argument("--report", required=True)
    else:
        ap.add_argument("--days", type=int, default=7)
        ap.add_argument("--phase", choices=["log", "enforce"], default="log")
    try:
        a = ap.parse_args(args)
        if getattr(a, "cmd", None) == "label":
            return label(Path(a.report))
        lines, code = report(a.days, a.phase)
        print("\n".join(lines))
        return code
    except (ol.LedgerError, OSError) as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return SAMPLE_SHORT


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
