"""장부 뿌리 찾기 — 메인 체크아웃 뿌리와 창마다의 뿌리 핀(설계서 §3.3, 2026-12-12 `order_ledger` 에서 나눔).

`order_ledger` 가 이 모듈의 이름을 그대로 다시 내보내므로 다른 파일은 `order_ledger.main_root` 등으로 쓴다.
"""

from __future__ import annotations

import os
import re
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any


class LedgerError(Exception):
    """장부 모양 · 쓰임 오류."""


_START: list[str] = []  # root_from 안에서만 차 있다


@contextmanager
def root_from(start: str | Path) -> Iterator[None]:
    """이 안에서는 `main_root()` 가 지금 폴더 대신 `start` 에서 뿌리를 찾는다(저장소 밖에서 부르는 도구용)."""
    _START.append(str(start))
    try:
        yield
    finally:
        _START.pop()


_SID: list[str] = []  # session_scope 안에서만 차 있다(훅이 입력의 창 번호를 묶는다)
PIN_DIR_ENV = "FOMS_ORDER_PIN_DIR"


@contextmanager
def session_scope(sid: Any) -> Iterator[None]:
    """이 안에서는 창 번호를 `sid` 로 보고 그 창의 뿌리 핀을 따른다(훅용 — 훅 환경에는 창 번호 변수가 없을 수 있다)."""
    _SID.append(str(sid) if sid else "")
    try:
        yield
    finally:
        _SID.pop()


def _find_root(start: str | Path) -> Path:
    cur = Path(start).resolve()
    for d in (cur, *cur.parents):
        g = d / ".git"
        if g.is_dir():
            return d
        if g.is_file():
            return _root_from_gitfile(g, d)
    raise LedgerError("저장소를 찾지 못했습니다")


def _pin_file(sid: str) -> Path:
    base = os.environ.get(PIN_DIR_ENV)
    folder = Path(base) if base else Path(tempfile.gettempdir()) / "foms_orderkeep" / "roots"
    return folder / (re.sub(r"[^\w.-]", "_", sid) + ".txt")


def _read_pin(sid: str) -> Path | None:
    try:
        text = _pin_file(sid).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    root = Path(text) if text else None
    return root if root and (root / ".git").exists() else None


def _write_pin(sid: str, root: Path) -> None:
    pin = _pin_file(sid)
    try:
        pin.parent.mkdir(parents=True, exist_ok=True)
        tmp = pin.with_name(pin.name + f".{os.getpid()}.tmp")
        tmp.write_text(str(root), encoding="utf-8")
        os.replace(tmp, pin)
    except OSError:
        pass


def main_root(start: str | Path | None = None) -> Path:
    """`.git` 을 거슬러 올라가 메인 체크아웃 뿌리를 파일만 읽어 찾는다(git 을 부르지 않는다).

    `start` 나 `root_from` 이 없으면 창마다 처음 잡은 뿌리를 핀 파일로 따른다(2026-12-12). 창의 작업 폴더가
    다른 저장소로 옮겨 가도 그 창의 장부가 두 곳으로 갈라지지 않게 하려는 것이다. 처음 잡을 때는
    `CLAUDE_PROJECT_DIR`(Claude Code 가 훅에 주는 프로젝트 폴더)를 먼저 보고, 저장소가 아니면 지금 폴더를 본다.
    """
    if start or _START:
        return _find_root(start or _START[-1])
    sid = (_SID[-1] if _SID else "") or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    if sid and (pinned := _read_pin(sid)):
        return pinned
    root = None
    for base in (os.environ.get("CLAUDE_PROJECT_DIR"), os.getcwd()):
        if not base:
            continue
        try:
            root = _find_root(base)
            break
        except LedgerError:
            continue
    if root is None:
        raise LedgerError("저장소를 찾지 못했습니다")
    if sid:
        _write_pin(sid, root)
    return root


def _root_from_gitfile(gitfile: Path, workdir: Path) -> Path:
    """작업 폴더의 `.git` 파일에서 공통 git 폴더를 따라가 메인 뿌리를 낸다."""
    text = gitfile.read_text(encoding="utf-8").strip()
    if not text.startswith("gitdir:"):
        return workdir
    gitdir = Path(text.split(":", 1)[1].strip())
    if not gitdir.is_absolute():
        gitdir = (workdir / gitdir).resolve()
    common = gitdir / "commondir"
    if common.is_file():
        gitdir = (gitdir / common.read_text(encoding="utf-8").strip()).resolve()
    return gitdir.parent
