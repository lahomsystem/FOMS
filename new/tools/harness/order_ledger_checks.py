"""장부 확인 · 치우기 · 원문 대조(설계서 [A] 원문 대조 규칙, 장부 지키기 §3.3).

`order_ledger.py` 가 500줄을 넘지 않게 나눈 쪽이다. 명령줄은 `order_ledger.py` 한 곳으로 들어온다.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

import order_ledger as ol
from order_ledger import (LedgerError, append, head_path, read, read_checked, tasks_root)  # noqa: F401

if TYPE_CHECKING:  # 글자 꼴 표시에만 — 실제로는 `build_parser` 가 불러온다
    import argparse

# ---------------------------------------------------------------- 확인 · 치우기

def is_ledger_rel(rel: str, has_head: bool) -> bool:
    """`tasks/` 기준 상대 경로 `rel` 이 사슬 장부인가.

    이름이 장부 표(`LINE_KINDS`)에 있거나 끝 표시(`_heads/<rel>.head`)가 있어야 장부다. 사슬 없는 기록 파일
    (옛 `_log/hook_ms.jsonl` 등)을 지우거나 고친 것은 변조가 아니다. 이름 표로도 보므로 진짜 장부는
    끝 표시까지 같이 지워도 빠지지 않는다.
    """
    return rel.endswith(".jsonl") and (rel.rsplit("/", 1)[-1] in ol.LINE_KINDS or has_head)


def _ledger_files(root: Path, card: str | None) -> list[Path]:
    base = root / card if card else root
    files = [p for p in base.rglob("*.jsonl")] if base.is_dir() else []
    return sorted(p for p in files if "_heads" not in p.relative_to(root).parts
                  and is_ledger_rel(p.relative_to(root).as_posix(), head_path(p).is_file()))


def _orphan_heads(root: Path, card: str | None) -> list[Path]:
    heads = root / "_heads"
    if not heads.is_dir():
        return []
    prefix = (heads / card) if card else heads
    found = [h for h in heads.rglob("*.head") if card is None or prefix in h.parents]
    out = []
    for h in found:
        rel = h.relative_to(heads).as_posix()[: -len(".head")]
        if not (root / rel).is_file():
            out.append(root / rel)
    return out


def verify(card: str | None = None) -> dict[str, list[str]]:
    """깨진 장부 파일과 까닭. 깨진 것이 없으면 빈 표."""
    root = tasks_root()
    bad: dict[str, list[str]] = {}
    for p in _ledger_files(root, card):
        _, problems = read_checked(p)
        if problems:
            bad[p.relative_to(root).as_posix()] = problems
    for p in _orphan_heads(root, card):
        # 끝 표시만 남은 장부도 같은 길로 따진다 — 첫 줄을 붙이기 전에 죽은 0번 끝 표시는 빈 장부다.
        _, problems = read_checked(p)
        if problems:
            bad[p.relative_to(root).as_posix()] = problems
    return bad


def prune(days: int = 60) -> list[str]:
    """오래 안 쓴 창 폴더와 하루 넘은 Bash 앞 기록을 치우고 `gate_log.jsonl` 에 적는다."""
    import shutil
    root, gone = tasks_root(), []
    now = time.time()
    sessions = root / "_sessions"
    for d in (sessions.iterdir() if sessions.is_dir() else []):
        card = d / "card"
        open_card = card.is_file() and card.read_text(encoding="utf-8").strip()
        if not open_card and now - _newest_mtime(d) > days * 86400:
            # 끝 표시를 남기면 verify 가 '장부 파일이 통째로 없어졌습니다' 를 계속 낸다 — 폴더와 함께 지운다.
            shutil.rmtree(d, ignore_errors=True)
            shutil.rmtree(root / "_heads" / "_sessions" / d.name, ignore_errors=True)
            gone.append(d.name)
        else:
            gone += _prune_bash_pre(d, now)
    if gone:
        append(root / "_log" / "gate_log.jsonl", "pruned", "order_ledger prune", what=gone)
    return gone


def _newest_mtime(d: Path) -> float:
    times = [p.stat().st_mtime for p in d.rglob("*") if p.is_file()]
    return max(times) if times else d.stat().st_mtime


def _prune_bash_pre(d: Path, now: float) -> list[str]:
    out = []
    for f in (d / "bash_pre").glob("*.json") if (d / "bash_pre").is_dir() else []:
        if now - f.stat().st_mtime > 86400:
            f.unlink(missing_ok=True)
            out.append(f"{d.name}/bash_pre/{f.name}")
    return out


# ---------------------------------------------------------------- 원문 · 승인 대조

def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def split_sentences(text: str) -> list[str]:
    """줄바꿈과 마침표 · 물음표 · 느낌표 뒤 빈칸에서 문장을 끊는다."""
    out: list[str] = []
    for chunk in re.split(r"\n+", text):
        out += [s for s in re.split(r"(?<=[.?!])\s+", chunk) if s.strip()]
    return out


def clause_sentences(text: str) -> list[str]:
    """원문 조각을 만들 문장들 — `1.` · `---` 처럼 글자 없는 토막은 다음 문장에(마지막이면 앞 문장에) 붙인다.

    조각은 원문에서 그대로 잘라 낸 글이다. `--part` 대조는 예전대로 `split_sentences` 를 쓴다.
    """
    spans, cursor = [], 0
    for s in split_sentences(text):
        start = text.find(s, cursor)
        cursor = start + len(s)
        spans.append([start, cursor, bool(re.search(r"[^\W\d_]", s))])
    out: list[list[Any]] = []
    for span in spans:
        if out and not out[-1][2]:  # 앞 토막에 글자가 없으면 이 문장에 붙인다
            out[-1][1:] = span[1:]
        else:
            out.append(span)
    if len(out) > 1 and not out[-1][2]:
        tail = out.pop()
        out[-1][1] = tail[1]
    return [text[a:b] for a, b, _ in out]


def part_matches(text: str, part: str) -> bool:
    """`part` 가 `text` 안의 이어진 문장 하나 이상과 통째로 같은가(대소문자 · 띄어쓰기 무시)."""
    want = _norm(part)
    if not want:
        return False
    sents = [_norm(s) for s in split_sentences(text)]
    for i in range(len(sents)):
        acc = ""
        for j in range(i, len(sents)):
            acc += sents[j]
            if acc == want:
                return True
            if len(acc) >= len(want):
                break
    return False


def resolve_pick(pick: str) -> dict[str, Any]:
    """`<창 번호 앞 8자>:<줄>` 로 사장님 글 장부의 줄 하나를 찾는다."""
    m = re.fullmatch(r"([0-9A-Za-z-]{4,}):(\d+)", pick.strip())
    if not m:
        raise LedgerError(f"번호 모양이 틀립니다: {pick}")
    sessions = tasks_root() / "_sessions"
    hits = [d for d in (sessions.iterdir() if sessions.is_dir() else []) if d.name.startswith(m[1])]
    if len(hits) != 1:
        raise LedgerError(f"창을 하나로 정하지 못했습니다: {m[1]}")
    for row in read(hits[0] / "owner.jsonl"):
        if row["n"] == int(m[2]):
            return row
    raise LedgerError(f"그 줄이 없습니다: {pick}")


_TAG_RE = re.compile(r"\[카드 (\S+?)(?: (닫기|올리기))?((?: #\d+)+)\]")


def find_tags(text: str) -> list[tuple[str, str, set[int]]]:
    """글에서 표지를 모두 찾아 (카드 이름, 닫기/올리기/'', 항목 번호들) 로 낸다."""
    return [(m[1], m[2] or "", {int(x) for x in re.findall(r"#(\d+)", m[3])})
            for m in _TAG_RE.finditer(text)]


def _ask_texts(ask: dict[str, Any]) -> str:
    parts = [str(ask.get("tag") or "")]
    for q in ask.get("qs") or []:
        parts.append(str(q.get("q", "")) if isinstance(q, dict) else str(q))
    return "\n".join(parts)


def check_approval(pick: str, card: str, items: set[int], action: str = "") -> tuple[bool, str]:
    """승인으로 고른 답이 쓸 수 있는지 따진다. 못 쓰면 (False, 까닭) — 끝 코드 3."""
    try:
        row = resolve_pick(pick)
    except LedgerError as exc:
        return False, str(exc)
    if row.get("k") != "answer":
        return False, "질문 창의 답이 아닙니다"
    if "그대로" in str(row.get("picked", "")):
        return False, "'그대로' 를 고른 답은 승인으로 쓸 수 없습니다"
    owner = resolve_owner_rows(pick)
    asks = [r for r in owner if r.get("k") == "ask" and r.get("tool_use_id") == row.get("tool_use_id")]
    for tag in (t for a in asks for t in find_tags(_ask_texts(a))):
        if tag[0] == card and tag[1] == action and items <= tag[2]:
            return True, "ok"
    return False, "물음에 이 카드 · 이 항목의 표지가 없습니다"


def resolve_owner_rows(pick: str) -> list[dict[str, Any]]:
    """고른 번호가 든 창의 사장님 글 장부 전체."""
    prefix = pick.split(":", 1)[0]
    sessions = tasks_root() / "_sessions"
    d = next(x for x in sessions.iterdir() if x.name.startswith(prefix))
    return read(d / "owner.jsonl")


# ---------------------------------------------------------------- 명령줄(들머리는 order_ledger.main)

def build_parser() -> argparse.ArgumentParser:
    import argparse  # 명령줄에서만 — 훅은 이 파일을 불러와도 argparse 를 안 쓴다(12-14 훅 빠르게)

    ap = argparse.ArgumentParser(prog="order_ledger.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mode")
    s = sub.add_parser("set")
    s.add_argument("field")
    s.add_argument("value")
    v = sub.add_parser("verify")
    v.add_argument("card", nargs="?")
    sub.add_parser("prune")
    c = sub.add_parser("check-approval")
    c.add_argument("--pick", required=True)
    c.add_argument("--card", required=True)
    c.add_argument("--items", default="")
    c.add_argument("--action", default="", choices=["", "닫기", "올리기"])
    return ap


def cmd_verify(card: str | None) -> int:
    bad = verify(card)
    for name, why in bad.items():
        print(f"깨짐 {name}: {' · '.join(why)}")
    if not bad:
        print("장부가 온전합니다")
    return 1 if bad else 0


def cmd_approval(a: argparse.Namespace) -> int:
    items = {int(x) for x in re.findall(r"\d+", a.items)}
    ok, why = check_approval(a.pick, a.card, items, a.action)
    print(why)
    return 0 if ok else 3


# ---------------------------------------------------------------- 켜는 방식 바꾸기

def _coerce(field: str, value: str) -> Any:
    if field == "mode" or field.startswith("devices."):
        allowed = ol.MODES if field == "mode" else ("log", "enforce")
        if value not in allowed:
            raise LedgerError(f"{field} 값은 {'/'.join(allowed)} 중 하나여야 합니다")
        return value
    if field == "brief":
        if value not in ol.BRIEF_MODES:
            raise LedgerError("brief 값은 start/rewrite/deny 중 하나여야 합니다")
        return value
    if field == "mockup_window":
        if not value.isdigit():
            raise LedgerError("mockup_window 는 0 이상의 정수여야 합니다")
        return int(value)
    raise LedgerError(f"바꿀 수 없는 칸입니다: {field}")


def set_field(field: str, value: str) -> dict[str, Any]:
    """`order_gate.json` 의 칸 하나를 바꾸고 `gate_log.jsonl` 에 남긴다."""
    new = _coerce(field, value)
    gate = ol.load_gate()
    if field.startswith("devices."):
        old = gate.setdefault("devices", {}).get(field[8:])
        gate["devices"][field[8:]] = new
    else:
        old = gate.get(field)
        gate[field] = new
    ol._atomic_write(ol.gate_path(), json.dumps(gate, ensure_ascii=False, indent=2) + "\n")
    append(tasks_root() / "_log" / "gate_log.jsonl", "gate-set", "order_ledger set",
           field=field, old=old, new=new)
    return gate


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    a = build_parser().parse_args(argv)
    try:
        if a.cmd == "mode":
            print(ol.mode())
        elif a.cmd == "set":
            set_field(a.field, a.value)
            print(f"{a.field} = {a.value}")
        elif a.cmd == "verify":
            return cmd_verify(a.card)
        elif a.cmd == "prune":
            print(f"치운 것 {len(prune())}개")
        else:
            return cmd_approval(a)
    except LedgerError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 2
    return 0
