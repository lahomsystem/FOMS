"""손으로 적은 버전 숫자가 어디에 어떤 꼴로 있는지 센다(읽기만 한다).

쓰는 법: python survey_pins.py <저장소 폴더>
"""
from __future__ import annotations

import collections
import pathlib
import re
import sys

Q = "[\x27\x22]"  # 따옴표 한 글자
STATIC_CALL = re.compile(
    r"\{\{-?\s*url_for\(\s*" + Q + r"static" + Q + r"\s*,\s*filename\s*=\s*(?P<arg>[^)]*?)\s*\)\s*-?\}\}(?P<tail>\?v=(?P<pin>\{\{[^}]*\}\}|[A-Za-z0-9_.\-]*))?"
)
LIT_PATH = re.compile(r"^" + Q + r"(?P<path>[^\x27\x22]+)" + Q + r"$")
KWARG_V = re.compile(r"^" + Q + r"(?P<path>[^\x27\x22]+)" + Q + r"\s*,\s*v\s*=\s*(?P<v>.+)$")
RAW_STATIC = re.compile(r"(?<![\w}])/static/(?P<path>[A-Za-z0-9_./\-]+)\?v=(?P<pin>[A-Za-z0-9_.\-]*|\x27\s*\+\s*\w+)")
ANY_PIN = re.compile(r"\?v=")
DATE_PIN = re.compile(r"^20\d{6}[a-z0-9]{0,3}$")
COMMENT = re.compile(r"\{#.*?#\}", re.S)


def classify_template(text: str) -> tuple[collections.Counter, list[str]]:
    count: collections.Counter = collections.Counter()
    odd: list[str] = []
    body = COMMENT.sub(lambda m: " " * len(m.group(0)), text)
    seen_spans: list[tuple[int, int]] = []
    for m in STATIC_CALL.finditer(body):
        arg = m.group("arg")
        ext = ""
        lit = LIT_PATH.match(arg)
        kw = KWARG_V.match(arg)
        if lit:
            ext = pathlib.PurePosixPath(lit.group("path")).suffix.lstrip(".")
        if kw:
            count["D kwarg v= (url_for 인자로 번호)"] += 1
            seen_spans.append(m.span())
            continue
        pin = m.group("pin")
        if m.group("tail") is None:
            if lit and ext in ("css", "js", "mjs"):
                count["G 번호 없음 css·js"] += 1
            elif lit:
                count["H 번호 없음 그 밖(그림 등 .%s)" % ext] += 1
            else:
                count["I 번호 없음 · 파일 이름이 변수"] += 1
            continue
        seen_spans.append(m.span())
        if not lit:
            count["X 번호 있음 · 파일 이름이 변수"] += 1
            odd.append(m.group(0))
        elif pin.startswith("{{"):
            count["C 번호가 변수({{ … }})"] += 1
        elif DATE_PIN.match(pin):
            count["A 날짜 번호 (.%s)" % ext] += 1
        else:
            count["B 날짜 아닌 번호(.%s)" % ext] += 1
            odd.append(m.group(0)[-60:])
    for m in ANY_PIN.finditer(body):
        if any(a <= m.start() < b for a, b in seen_spans):
            continue
        line = body[body.rfind("\n", 0, m.start()) + 1 : body.find("\n", m.start())].strip()
        if RAW_STATIC.search(line):
            count["E 글자로 적은 /static/…?v="] += 1
        else:
            count["F 그 밖(상대 주소 · 다른 주소)"] += 1
            odd.append(line[:150])
    return count, odd


def main(root: pathlib.Path) -> None:
    total: collections.Counter = collections.Counter()
    files_with = 0
    odd_all: list[str] = []
    comment_pins = 0
    for path in sorted((root / "templates").rglob("*.html")):
        text = path.read_text(encoding="utf-8")
        count, odd = classify_template(text)
        comment_pins += sum(len(ANY_PIN.findall(c)) for c in COMMENT.findall(text))
        hand = sum(n for k, n in count.items() if k[0] in "ABCDEFX")
        if hand:
            files_with += 1
        total.update(count)
        odd_all += ["%s: %s" % (path.relative_to(root).as_posix(), o) for o in odd]
    print("== 템플릿 ==")
    for key in sorted(total):
        print("%5d  %s" % (total[key], key))
    print("손 번호(A~F·X) 합: %d곳, %d파일 / 주석 속 ?v= 글자: %d" % (
        sum(n for k, n in total.items() if k[0] in "ABCDEFX"), files_with, comment_pins))
    auto = 0
    auto_files = 0
    for path in sorted((root / "templates").rglob("*.html")):
        n = len(re.findall(r"asset_url\(", path.read_text(encoding="utf-8")))
        auto += n
        auto_files += 1 if n else 0
    print("이미 자동(asset_url): %d곳 %d파일" % (auto, auto_files))
    print("-- 눈으로 볼 것 --")
    for o in odd_all:
        print("   ", o)

    print("== CSS ==")
    imp = re.compile(r"^\s*@import\s+(?:url\()?\s*[\x27\x22]?(?P<u>[^\x27\x22)\s;]+)[\x27\x22]?\s*\)?(?P<rest>[^;]*);", re.M)
    parents = collections.Counter()
    children = set()
    with_pin = without_pin = cond = 0
    for path in sorted((root / "static").rglob("*.css")):
        rel = path.relative_to(root).as_posix()
        if rel.startswith("static/dist/"):
            continue
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8", errors="replace"), flags=re.S)
        for m in imp.finditer(text):
            parents[rel] += 1
            url = m.group("u")
            if "?v=" in url:
                with_pin += 1
            else:
                without_pin += 1
            if m.group("rest").strip():
                cond += 1
            child = (path.parent / url.split("?")[0]).resolve()
            children.add(child)
            if not child.exists():
                print("    없는 자식:", rel, url)
    print("@import 줄: 번호 있음 %d · 번호 없음 %d · 조건(media 등) 붙음 %d · 부모 %d파일 · 자식 %d파일" % (
        with_pin, without_pin, cond, len(parents), len(children)))
    nested = [c for c in children if any((root / p).resolve() == c for p in parents)]
    print("자식이 다시 @import 하는 것(두 겹): %d" % len(nested))
    for p, n in parents.most_common():
        print("%5d  %s" % (n, p))

    print("== JS · JSON ==")
    for pattern in ("*.js", "*.json", "*.webmanifest"):
        for path in sorted((root / "static").rglob(pattern)):
            rel = path.relative_to(root).as_posix()
            if rel.startswith(("static/dist/", "static/vendor/")):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            code = re.sub(r"(?m)^\s*//.*$", "", code)
            n_code = len(RAW_STATIC.findall(code))
            n_all = len(ANY_PIN.findall(text))
            if n_all:
                print("%5d 코드 속 주소 / %3d 전체 글자  %s" % (n_code, n_all, rel))


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "."))
