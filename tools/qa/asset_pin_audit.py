"""``asset_pin_codemod.py`` 의 끝 점검 — 남은 손 번호, 없는 파일을 부르는 ``asset_url``, 바꾼 템플릿의 문법."""
from __future__ import annotations

import re

from tools.qa.asset_pin_files import PIN, RE_ASSET_CALL, RE_CSS_COMMENT, RE_JCOMMENT, STATIC_ARG, Q, Tree

#: ``url_for('static', …, v='번호')`` 꼴.
RE_KWARG_V = re.compile(STATIC_ARG + r"\s*,\s*v\s*=\s*" + Q + PIN + Q + r"\s*\)")
#: CSS 의 ``url("그림?v=번호")``. ``@import url(…)`` 은 @import 로 따로 센다.
RE_CSS_URL_PIN = re.compile(r"url\(\s*" + Q + r"?[^\x27\x22)\s]*\?v=")
RE_CSS_IMPORT_STATEMENT = re.compile(r"@import[^;]*;")

LEFT_TEMPLATE = "[남음] 템플릿 손 번호"
LEFT_CSS = "[남음] CSS 손 번호(@import · /static/ 주소)"
LEFT_CSS_URL = "[남음] CSS url() 그림 번호(일부러 손으로 둠)"
LEFT_JS = "[남음] JS·JSON 손 번호"
MISSING = "[점검] asset_url 이 가리키는 없는 파일"
JINJA_BAD = "[점검] 바꾼 템플릿의 Jinja 문법 오류"


def _audit_templates(tree: Tree) -> None:
    static_root = tree.root / "static"
    missing = set()
    left = 0
    for rel in tree.templates():
        code = RE_JCOMMENT.sub("", tree.read(rel) or "")
        for m in RE_ASSET_CALL.finditer(code):
            p = m.group("p")
            if not p.startswith("dist/") and not (static_root / p).is_file() and tree.pending.get("static/" + p, "") is not None:
                missing.add("%s ← %s" % (p, rel))
        hits = re.findall(r"\?v=(?!\{\{\s*asset_version)[^\s\"\x27<]*", code)
        hits += RE_KWARG_V.findall(code)
        if hits:
            left += len(hits)
            tree.notes.append("남은 손 번호(템플릿) %s: %d곳" % (rel, len(hits)))
    tree.count[LEFT_TEMPLATE] = left
    for item in sorted(missing):
        tree.notes.append("asset_url 이 가리키는 파일이 없다(화면을 열면 오류): " + item)
    tree.count[MISSING] = len(missing)


def _audit_static(tree: Tree) -> None:
    left_css = left_css_url = left_js = 0
    for rel in tree.static_files((".css", ".js", ".json")):
        text = tree.read(rel)
        if text is None:
            continue
        code = RE_CSS_COMMENT.sub("", text)
        code = re.sub(r"(?m)^\s*//.*$", "", code)
        n = len(re.findall(r"/static/[A-Za-z0-9_./\-]+\?v=|@import[^;]*\?v=", code))
        if rel.endswith(".css"):
            left_css += n
            urls = len(RE_CSS_URL_PIN.findall(RE_CSS_IMPORT_STATEMENT.sub("", code)))
            if urls:
                left_css_url += urls
                tree.notes.append("남은 손 번호(CSS url() 그림) %s: %d곳" % (rel, urls))
        elif n:
            left_js += n
            tree.notes.append("남은 손 번호(%s) %s: %d곳" % (rel[rel.rfind("."):], rel, n))
    tree.count[LEFT_CSS] = left_css
    tree.count[LEFT_CSS_URL] = left_css_url
    tree.count[LEFT_JS] = left_js


def _audit_jinja(tree: Tree) -> None:
    try:
        import jinja2
    except ImportError:
        tree.notes.append("jinja2 가 없어 문법 점검을 건너뜀")
        return
    env = jinja2.Environment()
    bad = 0
    for rel in sorted(tree.changed):
        text = tree.pending.get(rel)
        if rel.startswith("templates/") and text is not None:
            try:
                env.parse(text)
            except jinja2.TemplateSyntaxError as exc:
                if "unknown tag" in str(exc).lower():
                    continue
                bad += 1
                tree.notes.append("Jinja 문법 오류: %s: %s" % (rel, exc))
    tree.count[JINJA_BAD] = bad


def audit(tree: Tree) -> None:
    _audit_templates(tree)
    _audit_static(tree)
    _audit_jinja(tree)
