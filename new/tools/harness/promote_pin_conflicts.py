"""승격 cherry-pick 이 화면 파일 버전 때문에 부딪힌 곳을 푼다.

"충돌 = 타 세션 의존 신호, 임의 해결 금지" 의 유일한 예외다. 덩어리마다 아래 둘 중 하나일 때만 푼다.
  1. 양쪽이 손 번호(``?v=``)만 다르다 — 큰 번호를 쓴다.
  2. 운영 글과 바탕 글의 차이가 버전 전환이 만든 것뿐이다 — 부르는 방법(운영 ``url_for(…)?v=N`` · deploy
     ``asset_url(…)``)과, 전환이 같은 파일에서 함께 고친 줄(주석 · 묶음 목록). 커밋이 고친 줄만 받고
     나머지 줄은 운영 글을 그대로 둔다. 그 밖의 차이가 한 줄이라도 있으면 풀지 않는다.
     전환이 고친 줄을 커밋이 또 고쳤거나 끼울 자리가 애매해도 풀지 않는다(운영에만 남은 @import 줄이 사라진다).
"""
from __future__ import annotations

import difflib
import os
import subprocess

from promote_file_compare import (
    PIN_RE,
    SWITCH_AFTER,
    SWITCH_BEFORE,
    _blob_text,
    _run,
    comparable,
    normalize_calls,
    normalize_pins,
)

#: 덩어리에 바탕 글까지 적게 한다(2 를 가리려면 있어야 한다).
CONFLICT_STYLE = ("-c", "merge.conflictStyle=diff3")
#: 전환이 새로 만든 목록 파일. 운영에는 아직 없다.
_NEW_LISTS = ("/css_bundles/", "/js_chains/")
Edits = frozenset[tuple[tuple[str, ...], tuple[str, ...]]]


def _newer_pins(ours: list[str], theirs: list[str]) -> list[str] | None:
    """줄마다 번호만 다르면 큰 번호를 넣은 줄들."""
    if len(ours) != len(theirs):
        return None
    out = []
    for a, b in zip(ours, theirs):
        if normalize_pins(a) != normalize_pins(b):
            return None
        tokens = iter(max(x, y) for x, y in zip(PIN_RE.findall(a), PIN_RE.findall(b)))
        out.append(PIN_RE.sub(lambda _m: f"?v={next(tokens)}", a))
    return out


def _marks(lines: list[str], same=comparable) -> list[str]:
    return [same(line.rstrip("\r\n")) for line in lines]


def _same_call(line: str) -> str:
    """커밋이 고친 줄을 가릴 때 쓰는 글. ``?v=`` 말고는 숫자 하나도 지우지 않는다(지우면 고침을 놓친다)."""
    return normalize_calls(PIN_RE.sub("?v=0", line))


def _blocks(a: list[str], b: list[str]) -> list[tuple[str, int, int, int, int]]:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()


def switch_edits(wt: str, rel: str) -> Edits:
    """전환이 이 파일에서 부르는 글 말고 더 고친 덩어리들 — (운영 글, deploy 글) 짝."""
    before, after = (_blob_text(wt, ref, rel) for ref in (SWITCH_BEFORE, SWITCH_AFTER))
    if before is None or after is None:
        return frozenset()
    a, b = _marks(before.splitlines()), _marks(after.splitlines())
    return frozenset((tuple(a[i1:i2]), tuple(b[j1:j2])) for tag, i1, i2, j1, j2 in _blocks(a, b) if tag != "equal")


def _pairs(ours: list[str], base: list[str], edits: Edits) -> dict[int, int] | None:
    """바탕 글의 줄마다 짝이 되는 운영 줄 번호. 전환이 고친 줄은 짝이 없고, 남의 차이가 있으면 통째로 None."""
    now, was = _marks(ours), _marks(base)
    pair = {-1: -1, len(was): len(now)}  # 덩어리의 맨 앞과 맨 끝
    for tag, i1, i2, j1, j2 in _blocks(now, was):
        if tag == "equal":
            pair.update(zip(range(j1, j2), range(i1, i2)))
        elif (tuple(now[i1:i2]), tuple(was[j1:j2])) not in edits:
            return None
    return pair


def _spot(pair: dict[int, int], start: int, end: int) -> tuple[int, int] | None:
    """커밋이 고친 바탕 줄(start~end)이 운영 글의 어디인지. 전환이 고친 줄과 겹치거나 자리가 애매하면 None."""
    if start == end:  # 새 줄을 끼웠다
        left, right = pair.get(start - 1), pair.get(start)
        if left is None:
            return None if right is None else (right, right)
        return (left + 1, left + 1) if right in (None, left + 1) else None
    lines = [pair.get(i) for i in range(start, end)]
    if None in lines or lines[-1] - lines[0] != end - start - 1:
        return None
    return lines[0], lines[-1] + 1


def _keep_production_lines(ours: list[str], base: list[str], theirs: list[str],
                           edits: Edits = frozenset()) -> list[str] | None:
    """운영과 바탕의 차이가 전환이 만든 것뿐이면, 커밋이 고친 줄만 갈아 끼운 운영 글."""
    pair = _pairs(ours, base, edits) if base else None
    if pair is None:
        return None
    out = list(ours)
    for tag, i1, i2, j1, j2 in reversed(_blocks(_marks(base, _same_call), _marks(theirs, _same_call))):
        if tag != "equal":
            spot = _spot(pair, i1, i2)
            if spot is None:
                return None
            out[slice(*spot)] = theirs[j1:j2]
            continue
        for i, j in zip(range(i1, i2), range(j1, j2)):
            at = pair.get(i)
            if at is not None and base[i] != theirs[j]:  # 번호만 고친 줄은 큰 번호를 쓴다
                out[at] = (_newer_pins([out[at]], [theirs[j]]) or [out[at]])[0]
    return out


def resolve_pin_hunks(text: str, edits: Edits = frozenset()) -> str | None:
    """충돌 표시가 든 글을 푼다. 풀 수 없는 덩어리가 하나라도 있으면 None."""
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i, found = 0, False
    while i < len(lines):
        if not lines[i].startswith("<<<<<<<"):
            out.append(lines[i])
            i += 1
            continue
        found = True
        parts: dict[str, list[str]] = {"ours": [], "base": [], "theirs": []}
        section = "ours"
        i += 1
        while i < len(lines) and not lines[i].startswith(">>>>>>>"):
            if lines[i].startswith("|||||||"):
                section = "base"
            elif lines[i].startswith("=======") and section != "theirs":
                section = "theirs"
            else:
                parts[section].append(lines[i])
            i += 1
        if i >= len(lines):
            return None  # 닫는 표시가 없다
        i += 1
        fixed = _newer_pins(parts["ours"], parts["theirs"])
        if fixed is None:
            fixed = _keep_production_lines(parts["ours"], parts["base"], parts["theirs"], edits)
        if fixed is None:
            return None
        out += fixed
    return "".join(out) if found else None


def _unmerged(wt: str) -> list[str]:
    proc = _run(wt, "git", "diff", "--name-only", "--diff-filter=U")
    return [p.strip() for p in proc.stdout.splitlines() if p.strip()] if proc.returncode == 0 else []


def try_resolve_pin_conflicts(wt: str) -> bool:
    """부딪힌 파일을 모두 풀었으면 커밋까지 마치고 True. 아니면 작업 폴더를 건드리지 않고 False."""
    resolved: dict[str, str] = {}
    for rel in _unmerged(wt):
        try:
            with open(os.path.join(wt, rel), encoding="utf-8", newline="") as fh:
                fixed = resolve_pin_hunks(fh.read(), switch_edits(wt, rel))
        except (OSError, UnicodeDecodeError):
            return False
        if fixed is None:
            return False
        resolved[rel] = fixed
    if not resolved:
        return False
    for rel, fixed in resolved.items():
        with open(os.path.join(wt, rel), "w", encoding="utf-8", newline="") as fh:
            fh.write(fixed)
    if _run(wt, "git", "add", "--", *resolved.keys()).returncode != 0:
        return False
    # 편집기를 띄우지 않게 GIT_EDITOR=true (core.editor 는 환경변수에 밀린다).
    cont = subprocess.run(
        ["git", "-c", "user.email=promote@foms.local", "-c", "user.name=FOMS Promote", "cherry-pick", "--continue"],
        cwd=wt, capture_output=True, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, env={**os.environ, "GIT_EDITOR": "true"}, timeout=120,
    )
    return cont.returncode == 0


def conflict_hint(wt: str) -> str:
    """버전 전환 때문에 부딪힌 것이면 사람이 먼저 볼 것을 알려 준다."""
    if any(part in "/" + path for path in _unmerged(wt) for part in _NEW_LISTS):
        return ("묶음 목록 파일(css_bundles · js_chains)은 화면 파일 버전 전환이 운영에 올라가야 생깁니다. "
                "운영에서는 옛 묶음 파일(@import · 진입 JS)에 같은 고침을 넣어야 하니 사용자에게 확인하세요.\n")
    return ""
