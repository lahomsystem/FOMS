"""``asset_pin_codemod.py --bump-all`` — 손으로 적은 번호를 모두 같은 새 값으로 올린다(설계서 9절).

전환 커밋을 되돌리면 주소가 옛 번호로 돌아가, 브라우저와 서비스 워커가 옛 내용을 더 쓸 수 있다. 그때 쓴다.
번호 글자만 바꾼다. manifest 두 파일 안의 번호(``tools/design`` 이 만든다)와 시험 파일은 건드리지 않는다.
"""
from __future__ import annotations

import datetime
import re

from tools.qa.asset_pin_files import PIN, Q, RE_CSS_COMMENT, RE_JCOMMENT, Tree

#: 손으로 주는 값의 꼴 — 날짜 여덟 자리 + 글자.
RE_VALUE = re.compile(r"20\d{6}[a-z][a-z0-9]{0,3}")

#: ``?v=번호``. ``?v={{ … }}`` 처럼 서버가 만드는 값은 걸리지 않는다.
RE_QUERY = re.compile(r"\?v=(?P<pin>" + PIN + ")")
#: ``url_for('static', filename=…, v='번호')`` · ``url_for('favicon', v='번호')``.
RE_URL_FOR_V = re.compile(r"url_for\([^()]*?\bv\s*=\s*" + Q + "(?P<pin>" + PIN + ")" + Q)
RE_PIN_VAR_USE = re.compile(r"\?v=\{\{\s*(\w+)\s*\}\}")
RE_CHAIN_URL = re.compile(r"/static/[A-Za-z0-9_./\-]+\.(?:css|js)\?v=(?P<pin>" + PIN + ")")
RE_CHAIN_VAR = re.compile(r"var [A-Z_]+_JS_V = \x27(?P<pin>" + PIN + ")\x27")
#: JS 는 줄 머리에서 시작하는 주석만 가린다(글자 속 ``/*`` 를 주석으로 잘못 보지 않게).
RE_JS_COMMENT = re.compile(r"(?ms)^[ \t]*/\*.*?\*/|^[ \t]*//[^\n]*")


def _mask(comment: re.Pattern, text: str) -> str:
    """주석을 같은 길이의 빈칸으로 덮는다."""
    return comment.sub(lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), text)


def _set_line(names: set[str]) -> re.Pattern | None:
    """``{% set 이름 = '번호' %}`` — ``?v={{ 이름 }}`` 으로 쓰는 이름만."""
    if not names:
        return None
    joined = "|".join(sorted(map(re.escape, names)))
    return re.compile(r"\{%-?\s*set\s+(?:" + joined + r")\s*=\s*" + Q + "(?P<pin>" + PIN + ")" + Q)


def _pin_spans(comment: re.Pattern, patterns: list[tuple[str, re.Pattern]], text: str) -> list[tuple[int, int, str]]:
    """주석 밖 번호 글자의 자리 목록. (시작, 끝, 갈래)"""
    masked = _mask(comment, text)
    spans = []
    for kind, pattern in patterns:
        spans += [(*m.span("pin"), kind) for m in pattern.finditer(masked)]
    return sorted(spans)


def _css_kind(text: str, start: int) -> str:
    before = text[text.rfind("\n", 0, start) + 1:start]
    if "@import" in before:
        return "CSS @import"
    return "CSS url()" if "url(" in before else "CSS 그 밖"


def _find_all(tree: Tree) -> dict[str, list[tuple[int, int, str]]]:
    """{파일: 번호 자리 목록}."""
    templates = tree.templates()
    names: set[str] = set()
    for rel in templates:
        names |= set(RE_PIN_VAR_USE.findall(RE_JCOMMENT.sub("", tree.read(rel) or "")))
    patterns = [("템플릿 ?v=", RE_QUERY), ("템플릿 url_for(v=) 인자", RE_URL_FOR_V)]
    set_line = _set_line(names)
    if set_line:
        patterns.append(("템플릿 번호 변수 줄", set_line))
    found = {}
    for rel in templates:
        found[rel] = _pin_spans(RE_JCOMMENT, patterns, tree.read(rel) or "")
    for rel in tree.static_files((".css",)):
        text = tree.read(rel) or ""
        spans = _pin_spans(RE_CSS_COMMENT, [("", RE_QUERY)], text)
        found[rel] = [(a, b, _css_kind(text, a)) for a, b, _ in spans]
    for rel in tree.static_files((".js",)):
        found[rel] = _pin_spans(RE_JS_COMMENT, [("진입 JS 목록 주소", RE_CHAIN_URL), ("진입 JS 번호 변수", RE_CHAIN_VAR)],
                                tree.read(rel) or "")
    return {rel: spans for rel, spans in found.items() if spans}


def default_value(tree: Tree, today: datetime.date | None = None) -> str:
    """오늘 날짜 + 저장소에 오늘 날짜로 적힌 어느 번호보다도 뒤인 글자."""
    day = (today or datetime.date.today()).strftime("%Y%m%d")
    used = [""]
    for rel, spans in _find_all(tree).items():
        text = tree.read(rel) or ""
        used += [text[a + 8:b] for a, b, _ in spans if text[a:b].startswith(day)]
    letters = "abcdefghijklmnopqrstuvwxyz"
    candidates = list(letters) + ["z" + c for c in letters]
    return day + next((c for c in candidates if c > max(used)), "zzz")


def bump_all(tree: Tree, value: str) -> dict[str, int]:
    """모든 손 번호를 ``value`` 로. {파일: 바꾼 곳 수}를 돌려주고 갈래별 수는 ``tree.count`` 에 센다."""
    per_file: dict[str, int] = {}
    for rel, spans in _find_all(tree).items():
        text = tree.read(rel) or ""
        pieces, last = [], 0
        for start, end, kind in spans:
            if start < last or text[start:end] == value:
                continue
            pieces += [text[last:start], value]
            last = end
            tree.count[kind] += 1
            per_file[rel] = per_file.get(rel, 0) + 1
        if rel in per_file:
            tree.put(rel, "".join(pieces) + text[last:])
    return per_file
