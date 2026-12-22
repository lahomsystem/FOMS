"""아무 데도 이름이 없는 CSS 클래스를 찾는다.

    python -X utf8 dead_css.py [--root <코드 폴더>] [CSS 파일이나 폴더 ...]

템플릿 · JS · 파이썬 · 시험이 아닌 모든 글에서 이름을 모아, CSS 선택자가 요구하는 이름이 하나라도 없으면 '죽음'이라고 한다.
이름을 이어 붙여 만드는 것(`'tone-' + kind` 처럼)일 수 있으면 '이어 붙인 이름일 수 있음'으로 따로 낸다.
죽음이라고 나와도 바로 지우지 않는다: 바깥 라이브러리(flatpickr · fullcalendar 등)가 붙이는 이름이 섞여 있다.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from pathlib import Path

NAME = r"-?[A-Za-z_][A-Za-z0-9_-]*"
VENDOR = ("flatpickr", "fc-", "select2", "swiper", "leaflet", "ql-", "toast", "modal", "tooltip", "popover", "bs-", "fa-", "customoverlay")


def used_text(root: Path) -> str:
    """이름이 쓰일 수 있는 글을 모두 모은다(바깥 라이브러리 파일도 static/js 아래면 들어간다)."""
    files = [*root.glob("templates/**/*.html"), *root.glob("static/**/*.js"), *root.glob("foms/**/*.py"), *root.glob("*.py")]
    return "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in files)


def stems(text: str) -> tuple[set[str], set[str]]:
    """이어 붙이는 자리에 놓인 이름 조각. 앞은 -/_ 로 끝나는 것, 뒤는 {{ · ${ 가 바로 붙는 것."""
    dashed = {m.group(1) for m in re.finditer(r"([A-Za-z][A-Za-z0-9_-]*[-_])(?=['\"`]|\{\{|\{%|\$\{|\{[a-zA-Z_(]|%s|%\()", text)}
    glued = {m.group(1) for m in re.finditer(r"([A-Za-z][A-Za-z0-9_-]{3,})(?=\{\{|\$\{)", text)}
    return {s for s in dashed if len(s) >= 4}, glued


def rules(css: str):
    """(줄, 줄 수, [선택자 ...]). 주석과 @ 규칙 머리는 빼고, 쉼표로 묶인 것은 나눈다."""
    css = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group().count("\n"), css, flags=re.S)
    for m in re.finditer(r"([^{};]+)\{", css):
        head = m.group(1)
        if head.strip().startswith("@") or re.fullmatch(r"[\d.%\s,]+|from|to", head.strip()):
            continue
        start = m.start() + len(head) - len(head.lstrip())
        end = css.find("}", m.end())
        yield css.count("\n", 0, start) + 1, css.count("\n", start, end) + 1, [" ".join(s.split()) for s in re.split(r",(?![^(]*\))", head)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--all", action="store_true", help="파일마다 줄까지 모두 보인다")
    ap.add_argument("paths", nargs="*")
    args = ap.parse_args()
    root = Path(args.root)
    text = used_text(root)
    names, (dashed, glued) = set(re.findall(r"[A-Za-z0-9_-]+", text)), stems(text)
    files = [f for p in (args.paths or ["static/css"]) for f in ([root / p] if (root / p).is_file() else sorted((root / p).rglob("*.css")))]
    dead, maybe, whole = defaultdict(list), 0, Counter()
    for path in files:
        name = path.relative_to(root).as_posix()
        for line, length, sels in rules(path.read_text(encoding="utf-8", errors="replace")):
            gone = 0
            for sel in sels:
                needed = re.sub(r":(not|is|where|has)\([^)]*\)", "", sel)
                missing = [n for n in re.findall(rf"[.#]({NAME})", needed) if n not in names]
                sure = [n for n in missing if not any(n.startswith(s) and n != s for s in dashed | glued)]
                maybe += bool(missing) and not sure
                if sure:
                    gone += 1
                    dead[name].append((line, sel, sure))
            if gone == len(sels):
                whole.update({"규칙": 1, "줄": length, name: length})
    kinds = {n for rows in dead.values() for _, _, miss in rows for n in miss}
    vendor = sorted(n for n in kinds if n.startswith(VENDOR))
    print(f"이름이 아무 데도 없는 클래스 {len(kinds)}종 · 선택자 {sum(map(len, dead.values()))}개 · 이어 붙인 이름일 수 있는 선택자 {maybe}개")
    print(f"규칙을 통째로 지울 수 있는 것 {whole['규칙']}개 · {whole['줄']:,}줄")
    print(f"그 가운데 라이브러리가 붙이는 이름처럼 보이는 것 {len(vendor)}종: {', '.join(vendor[:12])}")
    for name, rows in sorted(dead.items(), key=lambda kv: -len(kv[1])):
        print(f"{len(rows):>5}개 {whole[name]:>5}줄  {name}")
        for line, sel, miss in rows if args.all else []:
            print(f"         {line}: {sel[:90]}  <- {', '.join(miss)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
