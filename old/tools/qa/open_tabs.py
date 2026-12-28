"""배포 전에 열어 둔 탭에서 화면이 멈추지 않는지 본다. 운영에 올리기 전에 돌린다.

    python -X utf8 tools/qa/open_tabs.py <운영에 있는 커밋> [올릴 커밋]

화면을 옮겨 다니면 셸은 새 HTML 만 갈아 끼우고, 이미 읽은 옛 스크립트는 탭에 그대로 남는다. 그래서 옛 스크립트가
읽는 표시(id · name · data-* · class)를 HTML 에서 지우면 그 탭에서는 단추가 소리 없이 멈춘다. 표시를 지우려면
읽는 스크립트부터 고쳐 운영에 내보내고, 표시는 그다음 배포에서 지운다.

여기서는 옛 스크립트가 읽는데 새 HTML 에서 사라진 표시를 적는다. 단추를 눌렀을 때만 찾는 곳이나 없어도 괜찮게
짠 곳도 함께 나오므로, 나온 줄은 그 스크립트를 열어 보고 정한다.
종료 코드: 0 없음 · 1 살펴볼 표시가 있음.
"""
from __future__ import annotations

import argparse
import re
import subprocess
from itertools import groupby
from pathlib import Path
from typing import Iterable, Mapping, NamedTuple

ROOT = Path(__file__).resolve().parents[2]

NOT_MARKUP = re.compile(r"\{#.*?#\}|<!--.*?-->|<script\b(?![^>]*\bsrc=).*?</script>", re.S)
INLINE_SCRIPT = re.compile(r"<script\b(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)
JINJA = re.compile(r"\{[{%].*?[}%]\}", re.S)
MARKS = {
    "id": re.compile(r'\bid="([^"{}%]+)"'),
    "name": re.compile(r'\bname="([^"{}%]+)"'),
    "data": re.compile(r"\b(data-[a-z0-9-]+)"),
}
CLASSES = re.compile(r'\bclass="([^"]*)"')


class Mark(NamedTuple):
    """HTML 에 달린 표시 하나."""

    kind: str
    word: str


class Lost(NamedTuple):
    """한 화면 파일에서 사라졌는데 옛 스크립트가 읽는 표시."""

    template: str
    mark: Mark
    readers: list[str]


def marks_of(html: str) -> set[Mark]:
    """HTML 에 적힌 표시. 주석과 화면 안 스크립트에 적힌 것은 빼고 센다."""
    html = NOT_MARKUP.sub(" ", html)
    found = {Mark(kind, word.strip()) for kind, pattern in MARKS.items() for word in pattern.findall(html)}
    return found | {Mark("class", word) for value in CLASSES.findall(html) for word in JINJA.sub(" ", value).split()}


def reads(mark: Mark, script: str) -> bool:
    """이 스크립트가 표시를 찾는가.

    data-* 는 `dataset.이름` 으로 읽는 것도 센다. name 은 흔한 낱말이 많아 `[name=…]` · `elements` · `get(…)` 꼴만 센다.
    """
    if mark.kind == "data":
        first, *rest = mark.word.removeprefix("data-").split("-")
        by_name = "dataset." + first + "".join(part.capitalize() for part in rest)
        if by_name in script and re.search(rf"\b{re.escape(by_name)}\b", script):
            return True
    if mark.word not in script:
        return False
    word = re.escape(mark.word)
    if mark.kind == "name":
        return bool(re.search(rf"""(?:name=\\?["']?|elements\.|elements\[["']|get\(["']){word}(?![\w-])""", script))
    return bool(re.search(rf"(?<![\w-]){word}(?![\w-])", script))


def lost_marks(before: Mapping[str, str], after: Mapping[str, str], scripts: Mapping[str, str]) -> list[Lost]:
    """새 HTML 에서 사라졌는데 옛 스크립트가 읽는 표시. class 는 어느 화면에도 남지 않았을 때만 센다."""
    everywhere = set().union(*(marks_of(html) for html in after.values()))
    lost = []
    for path, html in sorted(before.items()):
        if html == after.get(path):
            continue
        for mark in sorted(marks_of(html) - marks_of(after.get(path, ""))):
            readers = [] if mark.kind == "class" and mark in everywhere else [name for name, script in scripts.items() if reads(mark, script)]
            if readers:
                lost.append(Lost(path, mark, readers))
    return lost


def files_at(root: Path, commit: str, folder: str, ends: str) -> dict[str, str]:
    """그 커밋에 있던 파일들의 글."""
    paths = [path for path in _git(root, "ls-tree", "-r", "--name-only", commit, "--", folder).decode("utf-8").splitlines() if path.endswith(ends)]
    return dict(zip(paths, _texts(_git(root, "cat-file", "--batch", ask="".join(f"{commit}:{path}\n" for path in paths)))))


def _texts(answer: bytes) -> Iterable[str]:
    """`git cat-file --batch` 의 답을 파일마다 자른다. 머리 줄의 마지막 값이 글의 길이다."""
    at = 0
    while at < len(answer):
        head_end = answer.index(b"\n", at)
        size = int(answer[at:head_end].split()[-1])
        yield answer[head_end + 1 : head_end + 1 + size].decode("utf-8", "replace")
        at = head_end + size + 2


def _git(root: Path, *words: str, ask: str = "") -> bytes:
    return subprocess.run(["git", "-c", "core.quotepath=off", "-C", str(root), *words], input=ask.encode("utf-8"), capture_output=True, check=True).stdout


def _lines(template: str, rows: list[Lost], gone: bool) -> list[str]:
    """표시마다 한 줄. 파일째 지운 것은 그 화면이 통째로 없어진 것이라 한 줄로 묶는다."""
    if gone:
        return [f"{template} (지운 파일) · 표시 {len(rows)}개 · 읽는 곳: {_names(sorted({name for row in rows for name in row.readers}))}"]
    return [f"{template} · {row.mark.kind} {row.mark.word} · 읽는 곳: {_names(row.readers)}" for row in rows]


def _names(readers: list[str]) -> str:
    return ", ".join(readers[:4]) + (f" 등 {len(readers)}곳" if len(readers) > 4 else "")


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("old", help="탭을 열었을 때의 커밋(지금 운영에 있는 것)")
    parser.add_argument("new", nargs="?", default="HEAD", help="올릴 커밋")
    chosen = parser.parse_args(argv)
    before = files_at(root, chosen.old, "templates", ".html")
    scripts = files_at(root, chosen.old, "static/js", ".js")
    scripts |= {path: "\n".join(INLINE_SCRIPT.findall(html)) for path, html in before.items()}
    after = files_at(root, chosen.new, "templates", ".html")
    lost = lost_marks(before, after, scripts)
    for template, rows in groupby(lost, key=lambda one: one.template):
        for line in _lines(template, list(rows), gone=template not in after):
            print(line)
    print(f"사라진 표시 가운데 옛 스크립트가 읽는 것 {len(lost)}개")
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
