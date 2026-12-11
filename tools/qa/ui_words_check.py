"""화면 글에 쓰지 않을 낱말 검사(설계서 [H1], U14).

`docs/harness/policy/ui_words.json` 의 낱말 목록으로, 이 카드가 고친 화면 파일의 **더한 줄만** 훑는다.
옛 글은 건드리지 않아서 한 줄 고치다가 옛 글을 다 고칠 일이 없다.

잡는 것
  ① 쓰지 않을 낱말 — 띄어 쓴 낱말 단위로 본다(한 글자 낱말은 목록에 넣지 않으므로 "판매"의 "판"은 안 잡힌다)
  ② ①~⑳ 같은 번호 부호
  ③ 한글 문장 속 코드값(`xxx:yyy` · snake_case · `orders.status`)
  ④ 한 기능을 두 이름으로 부름(목록의 groups — 한 파일에 같은 묶음의 이름이 둘 이상 나옴)

명령
  python tools/qa/ui_words_check.py --task <카드>        카드가 고친 화면 파일의 더한 줄
  python tools/qa/ui_words_check.py --diff <파일|->       통 diff 글(`git diff -U0`)의 더한 줄
  python tools/qa/ui_words_check.py --file <화면 파일>    그 파일 전체를 더한 줄로 본다(낱말 표만 낼 때)

끝 코드: 0 잡힌 것 없음 · 1 하나라도 잡힘 · 2 쓰임 오류.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))

import order_ledger as ol  # noqa: E402

WORDS_REL = "docs/harness/policy/ui_words.json"
CHECK_EXT = (".html", ".js")
HANGUL = re.compile(r"[가-힣]")
NUMBER_MARK = re.compile(r"[①-⑳❶-❿]")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
PARTICLE = re.compile(r"^(?:은|는|이|가|을|를|의|에|에서|에는|로|으로|와|과|도|만|입니다|이다|입니까)?$")
EDGE = "\"'()[]{}<>.,:;!?·~…"
FILE_EXT = {"com", "kr", "net", "co", "io", "png", "jpg", "jpeg", "gif", "svg", "webp", "pdf",
            "xlsx", "xls", "csv", "js", "css", "html", "json", "txt", "py", "md", "ico"}
CODE_RES = (
    ("콜론 코드값", re.compile(r"(?<![\w/:.])[a-z][a-z0-9_]*:[A-Za-z0-9_][\w/.-]*")),
    ("snake_case 코드값", re.compile(r"(?<!\w)[a-z][a-z0-9]*(?:_[a-z0-9]+)+(?!\w)")),
    ("점 코드값", re.compile(r"(?<![\w.])[a-z_][a-z0-9_]*\.[a-z_][a-z0-9_]*(?![\w(])")),
)
CODE_CHARS = re.compile(r"[{};=]|=>")
BLOCK_OPEN = re.compile(r"<(?:script|style)\b(?![^>]*\bsrc=)", re.I)
BLOCK_CLOSE = re.compile(r"</(?:script|style)\s*>", re.I)
NOTE_OPEN = re.compile(r"\{#|<!--")
NOTE_CLOSE = re.compile(r"#\}|-->")
JINJA = re.compile(r"\{#.*?#\}|\{\{.*?\}\}|\{%.*?%\}|<!--.*?-->")
TAG = re.compile(r"<[^>]*>?")
ATTR = re.compile(r"""\b(?:title|placeholder|aria-label|alt)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
STRING = re.compile(r"""\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'|`((?:[^`\\]|\\.)*)`""")
CODE_LINE = re.compile(r";\s*$|=>|\bfunction\b|\b(?:const|let|var|return|if|for)\b|\bfetch\(|[({]\s*$")


def load_words(path: Path | None = None) -> dict[str, Any]:
    """낱말 목록을 읽고 한 글자 낱말이 섞였는지 따진다. 한 글자 낱말은 오류다."""
    p = path or (REPO / WORDS_REL)
    data = json.loads(p.read_text(encoding="utf-8"))
    for w in data.get("words", []):
        if len(w["term"].replace(" ", "")) < 2:
            raise ValueError(f"한 글자 낱말은 목록에 넣을 수 없습니다: {w['term']}")
    return data


def _stripped(token: str) -> str:
    return token.strip(EDGE)


def term_hits(segment: str, term: str) -> bool:
    """띄어 쓴 낱말 단위로 `term` 이 들었나. 마지막 낱말 뒤의 흔한 토씨는 봐준다."""
    parts = term.split()
    toks = [_stripped(t) for t in segment.split()]
    n = len(parts)
    for i in range(len(toks) - n + 1):
        head = toks[i:i + n - 1]
        last = toks[i + n - 1]
        if head == parts[:-1] and last.startswith(parts[-1]) and PARTICLE.match(last[len(parts[-1]):]):
            return True
    return False


def _strings(line: str) -> list[str]:
    """따옴표 글들. 따옴표 안에 따옴표 글이 또 있으면(속성 안의 코드) 안쪽 것만 쓴다."""
    out: list[str] = []
    for m in STRING.finditer(JINJA.sub(" ", line)):
        inner = next(g for g in m.groups() if g is not None)
        out += _strings(inner) if STRING.search(inner) else [inner]
    return out


def segments(path: str, line: str, in_code: bool = False) -> list[str]:
    """줄에서 사람이 읽는 글 조각만 뽑는다. 태그 · 템플릿 식 · 주석 · 코드는 뺀다.

    `in_code` 는 `<script>` · `<style>` 안의 줄이라는 뜻이다. 코드 줄에서는 따옴표 글만 본다.
    """
    text = line.strip()
    plain = TAG.sub(" ", JINJA.sub(" ", text))
    if path.endswith(".js") or in_code or CODE_LINE.search(text) or CODE_CHARS.search(plain):
        if text.startswith(("//", "*", "/*")):
            return []
        return [s for s in _strings(text) if HANGUL.search(s)]
    clean = JINJA.sub(" ", text)
    attrs = [a or b for a, b in ATTR.findall(clean)]
    body = TAG.sub(" ", clean)
    return [s for s in [*attrs, body] if HANGUL.search(s) or NUMBER_MARK.search(s)]


def check_segment(seg: str, words: dict[str, Any]) -> list[tuple[str, str, str]]:
    """글 조각 하나의 ①②③ 결과. (종류, 걸린 글, 바꿀 말) 목록."""
    out = []
    for w in words.get("words", []):
        if term_hits(seg, w["term"]):
            out.append(("쓰지 않을 낱말", w["term"], w["use"]))
    for m in NUMBER_MARK.finditer(seg):
        out.append(("번호 부호", m.group(0), "번호 부호를 빼고 이름만 씁니다"))
    if HANGUL.search(seg):
        for label, rx in CODE_RES:
            for m in rx.finditer(seg):
                if label == "점 코드값" and m.group(0).rsplit(".", 1)[1] in FILE_EXT:
                    continue
                out.append((label, m.group(0), "코드값 대신 직원이 쓰는 말로 씁니다"))
    return out


def check_group(hits: list[tuple[int, str]], words: dict[str, Any], path: str) -> list[dict]:
    """④ 한 파일에 같은 묶음의 이름이 둘 이상 나오면 그 줄들을 모두 낸다."""
    out = []
    for g in words.get("groups", []):
        seen = {name for _, name in hits if name in g["names"]}
        if len(seen) >= 2:
            for ln, name in hits:
                if name in g["names"]:
                    out.append({"path": path, "line": ln, "kind": "이름이 둘",
                                "found": name, "use": g["use"]})
    return out


def check_lines(path: str, lines: Iterable[tuple[int, str]], words: dict[str, Any]) -> list[dict]:
    """한 파일의 더한 줄들(줄 번호, 글)을 훑어 걸린 것을 모은다."""
    if not path.endswith(CHECK_EXT):
        return []
    found: list[dict] = []
    group_hits: list[tuple[int, str]] = []
    names = [n for g in words.get("groups", []) for n in g["names"]]
    in_code = False
    in_note = False  # 여러 줄에 걸친 `{# #}` · `<!-- -->` 주석 안
    for ln, text in lines:
        was_note = in_note
        if NOTE_OPEN.search(text) and not NOTE_CLOSE.search(text.split("{#")[-1].split("<!--")[-1]):
            in_note = True
        elif in_note and NOTE_CLOSE.search(text):
            in_note = False
        if was_note or in_note:
            continue
        if BLOCK_OPEN.search(text):
            in_code = True
        for seg in segments(path, text, in_code):
            for kind, what, use in check_segment(seg, words):
                found.append({"path": path, "line": ln, "kind": kind, "found": what, "use": use})
            group_hits += [(ln, n) for n in names if term_hits(seg, n)]
        if BLOCK_CLOSE.search(text):
            in_code = False
    return found + check_group(group_hits, words, path)


def added_lines(diff_text: str) -> dict[str, list[tuple[int, str]]]:
    """`git diff -U0` 글에서 파일마다 더한 줄(새 줄 번호, 글)만 뽑는다."""
    out: dict[str, list[tuple[int, str]]] = {}
    path, ln = "", 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            tail = raw[4:].strip()
            path = "" if tail == "/dev/null" else tail[2:] if tail[:2] == "b/" else tail
        elif m := HUNK.match(raw):
            ln = int(m.group(1))
        elif raw.startswith("+") and path:
            out.setdefault(path, []).append((ln, raw[1:]))
            ln += 1
    return out


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def file_added_lines(root: Path, base: str, rel: str) -> list[tuple[int, str]]:
    """기준 커밋 뒤로 `rel` 에 더해진 줄. 기준에 없던 새 파일은 전체를 더한 줄로 본다."""
    full = root / rel
    if not full.is_file():
        return []
    if _git(root, "cat-file", "-e", f"{base}:{rel}").returncode != 0:
        text = full.read_text(encoding="utf-8", errors="replace")
        return list(enumerate(text.splitlines(), 1))
    diff = _git(root, "diff", "-U0", "--no-color", base, "--", rel).stdout
    return added_lines(diff).get(rel, [])


def task_files(card: str, repo_root: Path | None = None) -> tuple[str, list[tuple[Path, str]]]:
    """카드의 기준 커밋과, 센 줄에 있는 화면 파일(작업 폴더 뿌리, 상대 경로). 약한 줄은 뺀다."""
    import task_card_state_load as load

    data = load.load_card(card, repo_root)
    base = next((r.get("base_commit") for r in data.events if r.get("k") == "open"), "") or "HEAD"
    seen: dict[tuple[str, str], tuple[Path, str]] = {}
    for row, rel in load.counted_edits(data):
        if load.is_screen(rel):
            root = Path(str(row.get("root") or data.repo_root))
            seen[(str(root), rel)] = (root, rel)
    return str(base), list(seen.values())


def check_task(card: str, words: dict[str, Any], repo_root: Path | None = None) -> list[dict]:
    """카드가 고친 화면 파일의 더한 줄을 훑는다."""
    base, files = task_files(card, repo_root)
    out: list[dict] = []
    for root, rel in files:
        out += check_lines(rel, file_added_lines(root, base, rel), words)
    return out


def report(findings: list[dict]) -> str:
    """사람이 읽는 결과 글. 잡힌 낱말과 바꿀 말을 한 줄씩 적는다."""
    if not findings:
        return "쓰지 않을 낱말 검사: 잡힌 것 없음"
    rows = [f"{f['path']}:{f['line']}: [{f['kind']}] {f['found']} → {f['use']}" for f in findings]
    return "\n".join([*rows, f"쓰지 않을 낱말 검사: {len(findings)}건 잡힘"])


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="화면 글에 쓰지 않을 낱말 검사")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--task", help="작업 카드 이름")
    g.add_argument("--diff", help="git diff -U0 글이 든 파일(표준 입력은 -)")
    g.add_argument("--file", help="화면 파일 하나를 전부 더한 줄로 본다")
    p.add_argument("--words", help="낱말 목록 파일(기본 ui_words.json)")
    return p


def main(argv: list[str] | None = None) -> int:
    """명령 진입점."""
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")
    a = _build_parser().parse_args(argv)
    try:
        words = load_words(Path(a.words) if a.words else None)
        if a.task:
            found = check_task(a.task, words)
        elif a.diff:
            text = sys.stdin.read() if a.diff == "-" else Path(a.diff).read_text(encoding="utf-8")
            found = [f for p, ls in added_lines(text).items() for f in check_lines(p, ls, words)]
        else:
            src = Path(a.file).read_text(encoding="utf-8")
            found = check_lines(Path(a.file).as_posix(), enumerate(src.splitlines(), 1), words)
    except (OSError, ValueError, KeyError, ol.LedgerError) as exc:
        print(f"쓰임 오류: {exc}", file=sys.stderr)
        return 2
    print(report(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
