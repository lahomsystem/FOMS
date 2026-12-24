"""말씀 장부 돌보기 — 깨진 장부 다시 만들기 · 오래된 창 폴더 치우기 · 확인.

명령: `python tools/harness/order_ledger_keep.py verify` · `… prune [--days 60]`
끝 코드: 0 됨 · 1 깨진 장부가 있음 · 2 쓰임 오류.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import order_ledger as ol

OWNER = "owner.jsonl"
PRUNE_DAYS = 60
MAX_GAP = 200  # 못 읽은 줄의 자리를 채우는 상한. 줄 번호가 터무니없이 뛰면 채우지 않는다.


# ---------------------------------------------------------------- 깨진 장부 다시 만들기

def start_over(path: Path) -> str:
    """깨진 장부를 같은 폴더에 베껴 두고 읽히는 줄만으로 다시 만든다. 한 일을 한 줄로 낸다(깨지지 않았으면 빈 글).

    이름만 바꿔 치우면 끝 표시(`.head`)가 남아 새 장부도 "통째로 없어졌습니다"로 막힌다. 그래서 끝 표시까지 함께 새로 쓴다.
    말씀 번호는 그대로 둔다. 보고와 판정이 그 번호로 말씀을 가리키기 때문이다. 못 읽은 줄의 자리는 `lost` 줄로 채운다.
    잠근 뒤에 정말 깨졌는지 다시 본다. 두 훅이 함께 봤으면 먼저 온 쪽이 이미 고쳐 놓았을 수 있다.
    """
    with ol._Lock(path):
        why = _why_broken(path)
        if not why:
            return ""
        rows = _readable(path)
        aside = _set_aside(path)
        texts = _rebuild(rows)
        ol.atomic_write(path, "".join(text + "\n" for text in texts))
        ol._write_head(ol.head_path(path), len(texts), ol.fingerprint(texts[-1]) if texts else "0")
    kept = sum(row is not None for row in rows)
    return f"{why} → " + (f"읽힌 줄 {kept}개를 옮기고 옛 파일은 {aside} 로 두었습니다" if aside else "새 장부로 다시 시작했습니다")


def _why_broken(path: Path) -> str:
    """장부가 깨진 까닭. 멀쩡하면 빈 글. 파일을 열지 못한 것은 깨진 것이 아니라서 예외를 그대로 올린다."""
    try:
        return " · ".join(ol._load(path)[2])
    except OSError:
        raise
    except Exception as exc:  # noqa: BLE001 - 깨진 바이트 · 사전이 아닌 줄 · 끝없이 겹친 줄처럼 꼴마다 예외가 다르다
        return f"읽지 못했습니다({type(exc).__name__})"


def _readable(path: Path) -> list[dict[str, Any] | None]:
    """줄을 온 차례대로 푼다. 못 읽거나 장부 표에 없는 종류면 None."""
    kinds = ol.kinds_for(path)
    out: list[dict[str, Any] | None] = []
    for raw in (path.read_bytes() if path.is_file() else b"").split(b"\n"):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except (ValueError, RecursionError):
            row = None
        kind = row.get("k") if isinstance(row, dict) else None
        out.append(row if isinstance(kind, str) and kind in kinds else None)
    return out


def _set_aside(path: Path) -> str:
    """깨진 장부를 `owner.broken-<시각>.txt` 로 베끼고 그 이름을 낸다. 파일이 없으면 빈 글."""
    if not path.is_file():
        return ""
    stamp, count = datetime.now(ol.KST).strftime("%Y%m%d-%H%M%S"), 1
    while True:
        target = path.with_name(f"{path.stem}.broken-{stamp}{'' if count == 1 else f'-{count}'}.txt")
        try:
            with open(target, "xb") as fh:
                fh.write(path.read_bytes())
            return target.name
        except FileExistsError:
            count += 1


def _rebuild(rows: list[dict[str, Any] | None]) -> list[str]:
    """줄마다 번호와 지문을 다시 이은 글. 읽힌 줄의 번호는 되도록 그대로 두고, 빈 번호는 `lost` 로 채운다."""
    texts: list[str] = []

    def add(row: dict[str, Any]) -> None:
        prev = ol.fingerprint(texts[-1]) if texts else "0"
        body = {key: value for key, value in row.items() if key not in ("n", "p")}
        text = json.dumps({"n": len(texts) + 1, "p": prev, **body}, ensure_ascii=False, separators=(",", ":"))
        texts.append(text.encode("utf-8", "replace").decode("utf-8"))

    def fill(count: int) -> None:
        for _ in range(count):
            add({"t": ol.now_kst(), "by": "order_ledger_keep", "k": "lost"})

    pending = 0
    for row in rows:
        if row is None:
            pending += 1
            continue
        want = row.get("n")
        gap = want - len(texts) - 1 if type(want) is int else 0
        fill(gap if 0 < gap <= MAX_GAP else 0)
        add(row)
        pending = 0
    fill(min(pending, MAX_GAP))  # 맨 끝의 못 읽은 줄은 뒤에 번호를 알려 줄 줄이 없다
    return texts


# ---------------------------------------------------------------- 치우기 · 확인

def prune(days: int = PRUNE_DAYS) -> list[str]:
    """`days` 일 넘게 손대지 않은 창 폴더를 끝 표시와 함께 지우고 이름을 낸다. `keep.log` 의 그보다 오래된 줄도 걷어 낸다.

    옛 카드가 아직 열려 있는 창(`card` 파일에 글이 있음)은 남긴다. 카드 폴더(`w-…`)와 `_log` 의 다른 파일은 건드리지 않는다.
    """
    import shutil

    root, limit = ol.tasks_root(), time.time() - days * 86400
    gone, sessions = [], root / "_sessions"
    for folder in sorted(sessions.iterdir()) if sessions.is_dir() else []:
        card = folder / "card"
        if not folder.is_dir() or (card.is_file() and card.read_bytes().strip()):
            continue
        if max([folder.stat().st_mtime, *(p.stat().st_mtime for p in folder.rglob("*") if p.is_file())]) < limit:
            shutil.rmtree(folder, ignore_errors=True)
            shutil.rmtree(root / "_heads" / "_sessions" / folder.name, ignore_errors=True)
            gone.append(folder.name)
    _trim_log(root / "_log" / "keep.log", datetime.fromtimestamp(limit, ol.KST).isoformat(timespec="seconds"))
    return gone


def _trim_log(path: Path, since: str) -> None:
    """`since`(한국 시간 글자)보다 앞선 줄을 걷어 낸다. 걷어 낼 줄이 없으면 파일에 손대지 않는다."""
    if not path.is_file():
        return
    with ol._Lock(path):
        lines = path.read_bytes().split(b"\n")
        kept = [line for line in lines if line.strip() and _stamp(line) >= since]
        if len(kept) < sum(bool(line.strip()) for line in lines):
            ol.atomic_write(path, b"".join(line + b"\n" for line in kept).decode("utf-8", "replace"))


def _stamp(line: bytes) -> str:
    try:
        row = json.loads(line)
    except (ValueError, RecursionError):
        return ""
    return str(row.get("t") or "") if isinstance(row, dict) else ""


def verify() -> dict[str, list[str]]:
    """깨진 말씀 장부와 까닭(`_sessions/<창>/owner.jsonl` → 까닭들). 없으면 빈 표."""
    root = ol.tasks_root()
    heads = root / "_heads"
    found = {p.relative_to(root) for p in root.glob(f"_sessions/*/{OWNER}")}
    found |= {p.relative_to(heads).with_suffix("") for p in heads.glob(f"_sessions/*/{OWNER}.head")}
    bad = {}
    for rel in sorted(found):
        try:
            problems = ol.read_checked(root / rel)[1]
        except Exception as exc:  # noqa: BLE001 - 하나를 못 읽어도 나머지는 본다
            problems = [f"읽지 못했습니다({type(exc).__name__})"]
        if problems:
            bad[rel.as_posix()] = problems
    return bad


def main(argv: list[str] | None = None) -> int:
    """명령줄 들머리."""
    import argparse

    parser = argparse.ArgumentParser(description="사장님 말씀 장부 돌보기")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify", help="깨진 장부가 있는지 본다")
    sub.add_parser("prune", help="오래된 창 폴더를 치운다").add_argument("--days", type=int, default=PRUNE_DAYS)
    args = parser.parse_args(argv)
    if args.cmd == "prune":
        print(f"치운 창 폴더 {len(prune(max(1, args.days)))}개")
        return 0
    bad = verify()
    for rel, problems in bad.items():
        print(f"{rel}: {' · '.join(problems)}")
    print(f"깨진 장부 {len(bad)}개" if bad else "깨진 장부가 없습니다")
    return 1 if bad else 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8")
    sys.exit(main())
