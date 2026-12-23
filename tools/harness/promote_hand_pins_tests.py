"""``promote_hand_pins.py`` 가 번호를 올릴 때, 그 번호를 글자로 적어 둔 시험을 함께 맞춘다.

운영 시험은 번호를 여러 꼴로 적는다. 어느 파일의 번호인지 글에서 분명히 알 수 있을 때만 바꾼다.
  - 주소 바로 뒤: ``parts.css') }}?v=20261223a``
  - 이름과 짝: ``"static/js/a.js": "20261223a"`` · ``("a.js", "20261223a")`` · 내용 지문까지 셋을 적은 표
  - 상수: ``PIN = "20261223a"`` — 상수를 쓰는 줄에 적힌 파일이 모두 이번에 올린 파일일 때
``>=`` 로 '이보다 뒤'만 보는 시험은 바꿀 까닭이 없어 그대로 둔다.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

#: 정규식 글 안의 ``parts\.css`` 처럼 역슬래시가 낀 이름도 한 이름으로 본다.
_RE_PATH = re.compile(r"(?:[A-Za-z0-9_./\-]|\\(?=[.\-/]))*[A-Za-z0-9_\-]\\?\.(?:css|js|html|png|svg|jpg|webp|ico|json)\b")
_RE_CONST = re.compile(r"^\s*(?P<name>[A-Za-z_]\w*)\s*(?::[^=\n]+)?=\s*[rf]?[\x27\x22](?P<value>[^\x27\x22\n]*)[\x27\x22]")
_RE_COMPARE = re.compile(r"(?:>=|<=|>|<)\s*[\x27\x22]$")
_ASSET_SUFFIX = (".css", ".js", ".png", ".svg", ".jpg", ".webp", ".ico", ".json")


@dataclass(frozen=True)
class PinMove:
    """파일 하나의 번호가 ``old`` 에서 ``new`` 로 올랐다."""

    asset: str
    old: frozenset[str]
    new: str
    before: bytes | None = None
    after: bytes | None = None

    def called(self, written: str) -> bool:
        """시험에 적힌 경로 조각이 이 파일인가(뒤쪽부터 폴더 단위로 맞춘다)."""
        tail = written.replace("./", "").strip("/")
        return self.asset == tail or self.asset.endswith("/" + tail)


def _digest(raw: bytes) -> str:
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()


class _TestText:
    """시험 파일 하나. 줄마다 어떤 파일을 말하는지 알아본다."""

    def __init__(self, text: str) -> None:
        self.lines = text.split("\n")
        self.consts: dict[str, str] = {}
        for line in self.lines:
            m = _RE_CONST.match(line)
            path = _RE_PATH.search(m.group("value")) if m else None
            if path:
                self.consts[m.group("name")] = path.group(0).replace("\\", "")
        self.names = re.compile(r"\b(?:" + "|".join(map(re.escape, self.consts)) + r")\b") if self.consts else None

    def paths(self, line: str) -> list[tuple[int, str]]:
        """줄에 적힌 static 파일과 그 자리. 경로를 담은 상수 이름도 경로로 본다."""
        found = [(m.start(), m.group(0).replace("\\", "")) for m in _RE_PATH.finditer(line)]
        if self.names:
            found += [(m.start(), self.consts[m.group(0)]) for m in self.names.finditer(line)]
        return sorted((at, path) for at, path in found if path.endswith(_ASSET_SUFFIX))

    def path_for(self, line: str, at: int) -> str | None:
        """``at`` 자리의 번호가 어느 파일 것인가 — 바로 앞에 적힌 파일, 없으면 줄에 하나뿐인 파일."""
        paths = self.paths(line)
        before = [path for start, path in paths if start < at]
        if before:
            return before[-1]
        after = {path for _, path in paths}
        return after.pop() if len(after) == 1 else None

    def const_paths(self, name: str) -> set[str]:
        """상수를 쓰는 줄마다 그 자리의 파일."""
        word = re.compile(r"\b" + re.escape(name) + r"\b")
        found = set()
        for line in self.lines:
            m = _RE_CONST.match(line)
            if m and m.group("name") == name:
                continue
            for use in word.finditer(line):
                path = self.path_for(line, use.start())
                if path:
                    found.add(path)
        return found


def _move_for(paths: set[str], moves: list[PinMove], old: str) -> tuple[PinMove | None, bool]:
    """적힌 파일이 모두 이번에 ``old`` 에서 오른 파일이면 그 이동을, 일부만 그러면 (없음, 참)을 돌려준다."""
    hits = [next((m for m in moves if old in m.old and m.called(path)), None) for path in sorted(paths)]
    return (hits[0], False) if hits and all(hits) else (None, any(hits))


def edit_test_text(text: str, moves: list[PinMove]) -> tuple[str, int, bool]:
    """(바꾼 글, 바꾼 곳 수, 알아보지 못한 옛 번호가 남았는가)."""
    page = _TestText(text)
    olds = sorted({old for move in moves for old in move.old}, key=len, reverse=True)
    pattern = re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(map(re.escape, olds)) + r")(?![A-Za-z0-9])")
    leaves = {move.asset.rsplit("/", 1)[-1] for move in moves}
    about_us = any(leaf in text or leaf.rsplit(".", 1)[0] in text for leaf in leaves)
    out, hits, unsure = [], 0, False
    for line in page.lines:
        pieces, last = [], 0
        for m in pattern.finditer(line):
            if line.lstrip().startswith("#") or _RE_COMPARE.search(line[:m.start()]):
                continue
            const = _RE_CONST.match(line)
            path = page.path_for(line, m.start())
            named = {path} if path else page.const_paths(const.group("name")) if const else set()
            move, partly = _move_for(named, moves, m.group(0))
            if move is None:
                unsure = unsure or partly or (about_us and not named)
                continue
            pieces += [line[last:m.start()], move.new]
            last = m.end()
            hits += 1
        new = "".join(pieces) + line[last:]
        out.append(_swap_digest(new, moves) if pieces else new)
    return "\n".join(out), hits, unsure


def _swap_digest(line: str, moves: list[PinMove]) -> str:
    """번호 옆에 적어 둔 내용 지문도 새 내용의 것으로 바꾼다."""
    for move in moves:
        if move.before is None or move.after is None:
            continue
        old, new = _digest(move.before), _digest(move.after)
        line = re.sub(r"(?<![0-9a-f])[0-9a-f]{8,64}(?![0-9a-f])",
                      lambda m: new[:len(m.group(0))] if old.startswith(m.group(0)) else m.group(0), line)
    return line
