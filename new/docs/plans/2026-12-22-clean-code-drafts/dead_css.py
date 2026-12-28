"""아무 데도 이름이 없는 CSS 클래스를 찾고, --fix 를 주면 지운다.

    python -X utf8 dead_css.py [--all] [--fix] [CSS 파일이나 폴더 ...]

템플릿 · JS · TypeScript · 파이썬에서 이름을 모아, CSS 선택자가 요구하는 이름이 하나라도 없으면 '죽음'이라고 한다.
이름을 이어 붙여 만드는 것(`'is-' + kind`, `{{ ns }}__bell` 처럼)일 수 있으면 죽었다고 하지 않는다. 다만 이어 붙일 뒷부분도 코드 어딘가에 나와야 한다.
묶인 선택자는 죽은 것만 빼고, 남는 선택자가 없으면 규칙을 지운다. 한 설명 아래 규칙이 모두 지워지면 그 설명도 지운다.
빈 `@media` 와 아무도 부르지 않는 `@keyframes` 도 지운다. 규칙을 지워서 새로 남는 `@keyframes` 가 있으므로 0 이 나올 때까지 돌린다.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

NAME = r"-?[A-Za-z_][A-Za-z0-9_-]*"
#: 라이브러리가 붙이는 이름. 우리 코드에 안 보여도 화면에는 있다.
VENDOR = ("flatpickr", "fc-", "select2", "swiper", "leaflet", "ql-", "toast", "modal", "tooltip", "popover", "bs-", "fa-", "customoverlay",
          "arrowUp", "arrowDown", "cur-year", "numInputWrapper", "dayContainer", "startRange", "endRange")
#: 짧은 앞머리(`s-` · `pp-` …)가 변수와 이어지는 자리를 사람이 열어 보고, 이 이름은 거기서 나오지 않는다고 확인한 것(2026-12-23).
#: `s-` 는 날짜 숫자만, `pp-` · `wb-` · `wd-` · `as-` 는 요소 id 와 저장 번호에만 붙는다.
CHECKED = ("s-ip-", "s-ch-ops-", "s-pane-", "s-spacer", "pp-", "wb-", "wd-mtotal", "as-content-input", "f-btn-group")
#: 저장 번호나 뒤에 다른 클래스를 붙일 때만 이어지는 앞머리(2026-12-23 확인). 클래스 이름을 만들지 않는다.
KEYS = ("pp-as-", "foms-urgent-", "foms-urgent-pick")
#: 회사 지식 화면의 디자인 시스템 원본. 그 구역을 새로 쓸 때 함께 정리한다.
KEEP = "contexts/brain/ds/"


def used_text(root: Path) -> str:
    """이름이 쓰일 수 있는 글을 모두 모은다(바깥 라이브러리 파일도 static/js 아래면 들어간다)."""
    globs = ("templates/**/*.html", "static/**/*.js", "frontend/**/*.ts*", "foms/**/*.py", "*.py")
    return "\n".join(f.read_text(encoding="utf-8", errors="replace") for g in globs for f in root.glob(g))


class Names:
    """화면에 나올 수 있는 이름. `alive(이름)` 이 False 면 어디에서도 만들지 않는다."""

    def __init__(self, text: str, css: str = "") -> None:
        self.motions = set(re.findall(r"[\w-]+", re.sub(r"@(?:-webkit-)?keyframes\s+[\w-]+", "", css + text)))
        after = r"(?=\{\{|\$\{|\{[a-zA-Z_(]|%s|%\(|['\"`]\s*(?:\+|~|%(?!\})|\.concat|\.format))"
        self.names = set(re.findall(r"[A-Za-z0-9_-]+", text))
        heads = set(re.findall(rf"(?<![A-Za-z0-9_-])([A-Za-z][A-Za-z0-9_-]*){after}", text)) | set(re.findall(r"([A-Za-z][A-Za-z0-9_-]*[-_])(?=['\"`]|\{%)", text))
        self.heads = tuple(h for h in heads if h not in KEYS and (h[-1] in "-_" or len(h) >= 4))
        self.tails = tuple(set(re.findall(r"(?:\}|(?:\+|~)\s*['\"`])((?:__|--)[A-Za-z0-9_-]+)", text)))

    def joined(self, name: str) -> bool:
        heads = [h for h in self.heads if name.startswith(h) and (len(h) >= 4 or not name.startswith(CHECKED))]
        rests = [name[len(h):] for h in heads] + [name[: -len(t)] for t in self.tails if name.endswith(t)]
        return any(r.isdigit() or r in self.names or r.replace("-", "_") in self.names or self.joined(r) for r in rests if r)

    def alive(self, name: str) -> bool:
        return name in self.names or name.startswith(VENDOR) or self.joined(name)


@dataclass
class Node:
    """CSS 한 토막. kind: text(빈칸 · 한 줄 선언) · comment · rule · at(안에 규칙이 든 것)."""
    kind: str
    head: str
    body: str = ""
    children: list["Node"] = field(default_factory=list)

    def text(self) -> str:
        if self.kind in ("text", "comment", "gone"):
            return self.head
        return self.head + "{" + (self.body if self.kind == "rule" else "".join(c.text() for c in self.children)) + "}"


#: 지운 자리. 앞뒤 빈칸을 합칠 때 찾는다.
GONE = Node("gone", "\0")
TOKEN = re.compile(r"/\*.*?\*/|\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|url\([^)'\"]*\)|[{};]|[^/\"'{};u]+|.", re.S)
GROUPING = re.compile(r"@(media|supports|layer|container|scope)\b")


def parse(css: str) -> list[Node]:
    """CSS 를 토막으로 나눈다. 토막을 도로 이으면 글자 하나 다르지 않다."""
    tokens = [m.group() for m in TOKEN.finditer(css)]
    nodes, pos = _block(tokens, 0)
    if pos != len(tokens):
        raise ValueError("닫는 괄호가 남는다")
    return nodes


def _block(tokens: list[str], pos: int) -> tuple[list[Node], int]:
    nodes: list[Node] = []
    head = ""
    while pos < len(tokens) and tokens[pos] != "}":
        token = tokens[pos]
        pos += 1
        if token.startswith("/*") and not head.strip():
            nodes += [Node("text", head), Node("comment", token)]
            head = ""
        elif token == ";":
            nodes.append(Node("text", head + ";"))
            head = ""
        elif token == "{":
            lead = head[: len(head) - len(head.lstrip())]
            nodes.append(Node("text", lead))
            head = head[len(lead):]
            if GROUPING.match(head):
                children, pos = _block(tokens, pos)
                nodes.append(Node("at", head, children=children))
            else:
                start, depth = pos, 1
                while depth:
                    depth += {"{": 1, "}": -1}.get(tokens[pos], 0)
                    pos += 1
                pos -= 1
                nodes.append(Node("rule", head, "".join(tokens[start:pos])))
            pos += 1
            head = ""
        else:
            head += token
    nodes.append(Node("text", head))
    return nodes, pos


def selectors(head: str) -> list[str]:
    parts, depth, now = [], 0, ""
    for ch in re.sub(r"/\*.*?\*/", "", head, flags=re.S):
        depth += {"(": 1, "[": 1, ")": -1, "]": -1}.get(ch, 0)
        if ch == "," and not depth:
            parts.append(now.strip())
            now = ""
        else:
            now += ch
    return [*parts, now.strip()]


def missing(selector: str, names: Names) -> list[str]:
    """이 선택자가 맞으려면 꼭 있어야 하는데 아무도 만들지 않는 이름."""
    needed = re.sub(r"\[[^\]]*\]", "", selector)
    while (cut := re.sub(r":(not|is|where|has)\([^()]*(?:\([^()]*\)[^()]*)*\)", "", needed)) != needed:
        needed = cut
    return [n for n in re.findall(rf"[.#]({NAME})", needed) if not names.alive(n)]


def trim(node: Node, names: Names, found: list[tuple[str, list[str]]], indent: str) -> Node:
    """규칙 하나에서 죽은 선택자를 뺀다. 남는 것이 없으면 GONE 을 돌려준다."""
    all_ = selectors(node.head)
    gone = {s: m for s in all_ if (m := missing(s, names))}
    if not gone:
        return node
    found += gone.items()
    live = [s for s in all_ if s not in gone]
    glue = ",\n" + indent if "\n" in node.head.strip() else ", "
    return Node("rule", glue.join(live) + " ", node.body) if live else GONE


def sweep(nodes: list[Node], names: Names, found: list[tuple[str, list[str]]]) -> list[Node]:
    """죽은 규칙을 뺀 토막들. 한 설명 아래 규칙이 다 사라졌으면 그 설명도 뺀다."""
    groups: list[list[Node]] = [[]]
    for node in nodes:
        if node.kind == "comment" and any(n.kind != "comment" and n.text().strip() for n in groups[-1]):
            groups.append([])
        if node.kind == "rule" and not node.head.startswith("@"):
            before = groups[-1][-1].head if groups[-1] else ""
            node = trim(node, names, found, re.search(r"[ \t]*$", before).group())
        elif (motion := re.match(r"@(?:-webkit-)?keyframes\s+([\w-]+)", node.head)) and motion[1] not in names.motions:
            found.append((node.head.strip(), ["부르는 곳 없음"]))
            node = GONE
        elif node.kind == "at":
            inner = sweep(node.children, names, found)
            if any(n.kind in ("rule", "at") for n in inner) or node.head.startswith("@layer"):
                node = Node("at", node.head, children=inner)
            else:
                found += [] if GONE in inner else [(node.head.strip(), ["빈 묶음"])]
                node = GONE
        groups[-1].append(node)
    kept: list[Node] = []
    for group in groups:
        orphan = GONE in group and not any(n is not GONE and n.kind != "comment" and n.text().strip() for n in group)
        kept += [GONE if orphan and n.kind == "comment" else n for n in group]
    return kept


def close_gaps(css: str) -> str:
    """지운 자리(GONE)의 앞뒤 빈칸을 하나로 합친다. 빈 줄은 있던 만큼만 남기고, 설명에 붙어 있던 규칙이 빠지면 다음 규칙을 붙인다."""
    def one(m: re.Match) -> str:
        parts = m.group().split(GONE.head)
        near = parts[:1] if m.string.endswith("*/", 0, m.start()) else parts
        return "\n" * min(2, max(p.count("\n") for p in near)) + parts[-1].rsplit("\n", 1)[-1]

    css = re.sub(rf"\s*(?:{GONE.head}\s*)+", one, css)
    return re.sub(r"\n\s*\n([ \t]*\})", r"\n\1", css).strip("\n") + "\n"


def clean(css: str, names: Names, found: list[tuple[str, list[str]]]) -> str:
    """파일 맨 위에 따로 떨어진 설명은 남긴다(내용이 맞는지는 사람이 본다)."""
    nodes = parse(css)
    if "".join(n.text() for n in nodes) != css:
        raise ValueError("읽은 것과 도로 이은 것이 다르다")
    top = next((i + 1 for i, n in enumerate(nodes) if n.text().strip()), 0)
    if not (top and nodes[top - 1].kind == "comment" and nodes[top].text().count("\n") > 1):
        top = 0
    return close_gaps("".join(n.text() for n in nodes[:top] + sweep(nodes[top:], names, found)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--all", action="store_true", help="파일마다 선택자까지 모두 보인다")
    ap.add_argument("--fix", action="store_true", help="죽은 것을 지운다")
    ap.add_argument("paths", nargs="*", default=["static/css"])
    args = ap.parse_args()
    root = Path(args.root)
    names = Names(used_text(root), "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in (root / "static").rglob("*.css")))
    files = [f for p in args.paths for f in ([root / p] if (root / p).is_file() else sorted((root / p).rglob("*.css")))]
    lines, count = Counter(), Counter()
    for path in (f for f in files if KEEP not in f.as_posix()):
        raw = path.read_bytes().decode("utf-8")
        css, name = raw.replace("\r\n", "\n"), path.relative_to(root).as_posix()
        found: list[tuple[str, list[str]]] = []
        after = clean(css, names, found)
        if not found:
            continue
        count[name], lines[name] = len(found), css.count("\n") - after.count("\n")
        if args.all:
            print(name, *(f"    {sel[:110]}  <- {', '.join(miss)}" for sel, miss in found), sep="\n")
        if args.fix:
            path.write_bytes(after.replace("\n", "\r\n" if "\r\n" in raw else "\n").encode("utf-8"))
    print(f"죽은 선택자 {count.total()}개 · 지우면 {lines.total():,}줄이 준다{' (지웠다)' if args.fix else ''}")
    for name, n in lines.most_common():
        print(f"{count[name]:>5}개 {n:>5}줄  {name}")
    return 1 if count and not args.fix else 0


if __name__ == "__main__":
    raise SystemExit(main())
