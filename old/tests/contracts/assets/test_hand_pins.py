"""손으로 적은 화면 파일 번호(``?v=날짜``)와 번호 없이 부르는 css · js 가 다시 생기지 않게 막는다
(설계서 2026-12-23-asset-url-auto 4절).

화면 파일 주소는 ``asset_url`` 이 파일 내용에서 만든다. 그래서 손 번호는 한 곳도 없어야 하고,
``KEPT`` 에 적은 예외는 파일마다 개수가 딱 맞아야 한다.

설명글 · 주석 속 번호와 ``asset_url(…)`` 은 세지 않는다.
"""
from __future__ import annotations

import ast
import os
import re
from collections.abc import Iterator
from pathlib import Path

from tests.support.asset_urls import REPO_ROOT

#: 예외로 남기는 곳. {갈래: {파일: 개수}}. 개수가 늘어도 줄어도 실패한다.
KEPT = {
    "템플릿의 손 번호": {  # manifest 를 부르는 주소 2 + favicon 주소 2(url_for('favicon', v=…))
        "templates/brain/ds/layout.html": 2,
        "templates/partials/shared/layout_head.html": 2,
        "templates/frame/head/identity.html": 2,
    },
    # three.js — 폴더 이름이 판이고, 주소가 달라지면 같은 모듈이 두 벌 실린다.
    "템플릿에서 번호 없이 부르는 css · js": {"templates/brain/partials/card_brain3d.html": 2},
    "static CSS 의 ?v=": {"static/css/contexts/orders/dashboard-tower-weather.css": 12},  # url() 그림
    "static JS · JSON 의 /static/…?v=": {"static/manifest.json": 3, "static/manifest-partner.json": 3},
    # 서비스 워커를 등록하는 주소(바뀌면 안 된다) 둘과, 워커가 깔릴 때 미리 받는 vendor 파일 둘.
    "static JS 에서 번호 없이 부르는 css · js": {
        "static/js/foms/sync.js": 1, "static/js/partner/partner-push.js": 1, "static/sw.js": 2},
}

HELP = ("`asset_url` 을 쓰거나 `python tools/qa/asset_pin_codemod.py . --write` 를 돌리세요"
        "(번호 없이 부른 곳까지 바꾸려면 --with-unversioned 를 붙입니다).")
#: 시험은 도구가 바꿔 주지 않는다.
HELP_TESTS = ("시험에는 날짜 번호를 적지 말고 `tests/support/asset_urls.py` 의 `asset_url_call`(템플릿 글) · "
              "`hashed_asset_ref`(그려진 화면)로 견주세요.")
_TESTS_KIND = "시험 폴더에 글자로 적은 날짜 번호"

#: 날짜 번호를 시험 자료로 적어 둔 파일(승격 도구 시험). 손 번호로 세지 않는다.
DATA_TEST_FILES = ("tests/harness/test_promote_completeness.py", "tests/harness/test_promote_hand_pins.py",
                   "tests/harness/test_promote_own_to_production.py")

_QUOTE = "[\"']"
_RE_JINJA_COMMENT = re.compile(r"\{#.*?#\}", re.S)
_RE_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
#: 줄 머리에서 시작하는 JS 주석만 지운다(``accept="image/*"`` 같은 글자를 주석으로 보지 않게).
_RE_LINE_COMMENT = re.compile(r"(?ms)^[ \t]*/\*.*?\*/|^[ \t]*//[^\n]*")
_RE_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_RE_QUERY_PIN = re.compile(r"(?:\?|&(?:amp;)?)v=(?!\{\{\s*asset_version\()")
_RE_KWARG_PIN = re.compile(r"url_for\(([^()]*?)\bv\s*=\s*" + _QUOTE)
_RE_KEPT_CALL = re.compile(_QUOTE + r"(?:favicon|manifest(?:-partner)?\.json)" + _QUOTE)
_RE_BARE_URL_FOR = re.compile(
    r"url_for\(\s*" + _QUOTE + "static" + _QUOTE + r"\s*,\s*filename\s*=\s*" + _QUOTE + r"[^\"']+\.(?:css|js)" + _QUOTE
    + r"(?P<rest>[^()]*)\)(?!\s*-?\}\}\?v=)")
#: filename 에 변수나 이어 붙인 글을 넣은 주소. 무슨 파일인지 여기서는 알 수 없으니 ``asset_url(변수)`` 로 쓴다.
_RE_VARIABLE_URL_FOR = re.compile(
    r"url_for\(\s*" + _QUOTE + "static" + _QUOTE + r"\s*,\s*filename\s*=\s*(?!" + _QUOTE + r"[^\"']*" + _QUOTE
    + r"\s*[,)])")
_RE_BARE_TEXT = re.compile(r"/static/[A-Za-z0-9_./\-]+\.(?:css|js)(?![A-Za-z0-9_\-]|\.[A-Za-z0-9]|\?v=)")
_RE_STATIC_PIN = re.compile(r"/static/[^\s\"'`?()]*\?v=")
_RE_IMPORT = re.compile(r"@import\b")
_RE_URL_PIN = re.compile(r"url\(\s*" + _QUOTE + r"?[^\"')\s]*\?v=")
_RE_IMPORT_STATEMENT = re.compile(r"@import[^;]*;")
_RE_DATE_LIKE = re.compile(r"20\d{6}[a-z]")  # 파일을 빨리 거르는 데만 쓴다
_RE_DATE_PIN = re.compile(r"(?<![0-9])20\d\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[a-z]{1,3}[0-9]*(?![A-Za-z0-9_])")


def _template_code(text: str) -> str:
    """설명글 · 주석을 지운 템플릿."""
    return _RE_LINE_COMMENT.sub("", _RE_HTML_COMMENT.sub("", _RE_JINJA_COMMENT.sub("", text)))


def template_pins(text: str) -> tuple[int, int]:
    """템플릿 한 장의 (바꿔야 할 손 번호 수, 남기는 손 번호 수)."""
    code = _template_code(text)
    calls = [m.group(1) for m in _RE_KWARG_PIN.finditer(code)]
    kept = sum(1 for args in calls if _RE_KEPT_CALL.search(args))
    return len(_RE_QUERY_PIN.findall(code)) + len(calls) - kept, kept


def bare_refs(text: str) -> tuple[int, int]:
    """템플릿 한 장에서 번호 없이 부르는 css · js 의 (바꿔야 할 수, three.js 수)."""
    code = _template_code(text)
    refs = [m.group(0) for m in _RE_BARE_URL_FOR.finditer(code) if not re.search(r"\bv\s*=", m.group("rest"))]
    refs += _RE_VARIABLE_URL_FOR.findall(code) + _RE_BARE_TEXT.findall(code)
    kept = sum(1 for ref in refs if "vendor/three-" in ref)
    return len(refs) - kept, kept


def css_pins(text: str) -> tuple[int, int, int]:
    """CSS 한 장의 (@import 수, url() 밖 ?v= 수, url() 그림의 ?v= 수)."""
    code = _RE_BLOCK_COMMENT.sub("", text)
    url_pins = len(_RE_URL_PIN.findall(_RE_IMPORT_STATEMENT.sub("", code)))
    return len(_RE_IMPORT.findall(code)), code.count("?v=") - url_pins, url_pins


def script_pins(text: str) -> int:
    """JS · JSON 한 장의 ``/static/…?v=`` 수."""
    return len(_RE_STATIC_PIN.findall(_RE_LINE_COMMENT.sub("", text)))


def script_bare_refs(text: str) -> int:
    """JS 한 장에서 번호 없이 적은 ``/static/….js`` · ``.css`` 주소 수."""
    return len(_RE_BARE_TEXT.findall(_RE_LINE_COMMENT.sub("", text)))


def _string_values(text: str) -> Iterator[str]:
    """파이썬 한 파일에 적힌 글자 값. 주석과 설명글은 뺀다."""
    nodes = list(ast.walk(ast.parse(text)))
    notes = {id(n.value) for n in nodes if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    for node in nodes:
        if not isinstance(node, ast.Constant) or id(node) in notes:
            continue
        value = node.value.decode("utf-8", "replace") if isinstance(node.value, bytes) else node.value
        if isinstance(value, str):
            yield value


def python_pins(text: str) -> int:
    """파이썬 시험 한 파일의 글자 값에 적힌 날짜 번호 수."""
    if not _RE_DATE_LIKE.search(text):
        return 0
    return sum(len(_RE_DATE_PIN.findall(value)) for value in _string_values(text))


def server_pins(text: str) -> int:
    """앱 파이썬 한 파일에서 손 번호(날짜 번호나 ``/static/…?v=``)가 적힌 글자 값 수."""
    if "?v=" not in text and not _RE_DATE_LIKE.search(text):
        return 0
    return sum(1 for value in _string_values(text) if _RE_DATE_PIN.search(value) or _RE_STATIC_PIN.search(value))


def judge(kind: str, found: dict[str, int], kept: dict[str, int], allowed: dict[str, int]) -> list[str]:
    """어긋난 것을 글로 돌려준다. 비어 있으면 통과다."""
    problems = []
    where = [f"{rel} {count}곳" for rel, count in sorted(found.items()) if count]
    if where:
        problems.append(f"{kind}: 한 곳도 없어야 하는데 {sum(found.values())}곳 있습니다({', '.join(where)}). "
                        f"{HELP_TESTS if kind == _TESTS_KIND else HELP}")
    for rel in sorted(set(kept) | set(allowed)):
        if kept.get(rel, 0) != allowed.get(rel, 0):
            problems.append(f"{kind}: 예외로 적어 둔 곳의 개수가 다릅니다. {rel} — 적어 둔 값 {allowed.get(rel, 0)}, "
                            f"지금 {kept.get(rel, 0)}. {HELP} 일부러 없앴다면 이 파일의 KEPT 를 고치세요.")
    return problems


def _files(root: Path, folder: str, suffixes: tuple[str, ...]):
    """(저장소 기준 경로, 글). 빌드 결과 · 바깥 코드 · 컴파일 찌꺼기는 뺀다."""
    for base, folders, names in os.walk(root / folder):
        here = Path(base).relative_to(root).as_posix()
        folders[:] = [f for f in folders if f != "__pycache__" and f"{here}/{f}" not in ("static/dist", "static/vendor")]
        for name in names:
            if name.endswith(suffixes):
                with open(os.path.join(base, name), encoding="utf-8", errors="replace") as handle:
                    yield f"{here}/{name}", handle.read()


def _check(kind: str, found: dict[str, int], kept: dict[str, int] | None = None) -> None:
    problems = judge(kind, found, {k: n for k, n in (kept or {}).items() if n}, KEPT.get(kind, {}))
    assert not problems, "\n".join(problems)


def test_templates_have_no_hand_pins() -> None:
    counted = {rel: template_pins(text) for rel, text in _files(REPO_ROOT, "templates", (".html",))}
    _check("템플릿의 손 번호", {r: c[0] for r, c in counted.items()}, {r: c[1] for r, c in counted.items()})


def test_templates_have_no_bare_css_or_js() -> None:
    counted = {rel: bare_refs(text) for rel, text in _files(REPO_ROOT, "templates", (".html",))}
    _check("템플릿에서 번호 없이 부르는 css · js", {r: c[0] for r, c in counted.items()},
           {r: c[1] for r, c in counted.items()})


def test_css_has_no_imports_or_hand_pins() -> None:
    counted = {rel: css_pins(text) for rel, text in _files(REPO_ROOT, "static", (".css",))}
    _check("static CSS 의 @import", {r: c[0] for r, c in counted.items()})
    _check("static CSS 의 ?v=", {r: c[1] for r, c in counted.items()}, {r: c[2] for r, c in counted.items()})


def test_scripts_have_no_hand_pins() -> None:
    counted = {rel: script_pins(text) for rel, text in _files(REPO_ROOT, "static", (".js", ".mjs", ".json"))}
    manifests = KEPT["static JS · JSON 의 /static/…?v="]
    _check("static JS · JSON 의 /static/…?v=",
           {r: n for r, n in counted.items() if r not in manifests}, {r: n for r, n in counted.items() if r in manifests})


def test_scripts_have_no_bare_css_or_js() -> None:
    kind = "static JS 에서 번호 없이 부르는 css · js"
    counted = {rel: script_bare_refs(text) for rel, text in _files(REPO_ROOT, "static", (".js", ".mjs"))}
    _check(kind, {r: n for r, n in counted.items() if r not in KEPT[kind]},
           {r: n for r, n in counted.items() if r in KEPT[kind]})


def test_server_code_has_no_hand_pins() -> None:
    _check("앱 코드의 손 번호", {rel: server_pins(text) for rel, text in _files(REPO_ROOT, "foms", (".py",))})


def test_tests_have_no_literal_date_pins() -> None:
    counted = {rel: python_pins(text) for rel, text in _files(REPO_ROOT, "tests", (".py",))
               if rel not in DATA_TEST_FILES}
    counted.update({rel: len(_RE_DATE_PIN.findall(_RE_LINE_COMMENT.sub("", text)))
                    for rel, text in _files(REPO_ROOT, "tests", (".js",))})
    _check(_TESTS_KIND, counted)


# --- 음성 대조: 판정 함수가 잡을 것은 잡고, 잡지 말 것은 잡지 않는다 ---------------------------------------------

_PIN = "2026" + "0101" + "a"  # 이어 붙여야 이 파일이 위 시험에 걸리지 않는다
_STATIC_ARG = "url_for('static', filename='js/a.js'"


def test_template_judge_catches_every_hand_form() -> None:
    assert template_pins("<script src=\"{{ " + _STATIC_ARG + ") }}?v=" + _PIN + "\"></script>") == (1, 0)
    assert template_pins("<script src=\"/static/js/a.js?v=3\"></script>") == (1, 0)
    assert template_pins("<script src=\"{{ " + _STATIC_ARG + ") }}?v={{ JS_V }}\"></script>") == (1, 0)
    assert template_pins("<script src=\"{{ " + _STATIC_ARG + ", v='" + _PIN + "') }}\"></script>") == (1, 0)
    assert template_pins("<script src=\"{{ asset_url('js/a.js') }}&amp;v=" + _PIN + "\"></script>") == (1, 0)
    assert template_pins("<script src=\"/static/js/a.js?x=1&v=3\"></script>") == (1, 0)
    assert template_pins("<input accept=\"image/*\">\n<link href=\"/a.css?v=1\">\n<!-- */ -->") == (1, 0)
    assert template_pins("<link href=\"{{ url_for('favicon', v='1') }}\">") == (0, 1)
    assert template_pins("<link href=\"{{ url_for('static', filename='manifest.json', v='1') }}\">") == (0, 1)


def test_template_judge_skips_notes_and_asset_url() -> None:
    text = "\n".join([
        "{# 옛 주소는 ?v=" + _PIN + " 였다 #}",
        "<!-- ?v=" + _PIN + " -->",
        "  // ?v=" + _PIN,
        "  /* ?v=" + _PIN + " */",
        "<script src=\"{{ asset_url('js/a.js') }}\"></script>",
        "<script src=\"app.js?v={{ asset_version('js/a.js') }}\"></script>",
    ])
    assert template_pins(text) == (0, 0)


def test_bare_judge_catches_only_unnumbered_css_and_js() -> None:
    assert bare_refs("<script src=\"{{ " + _STATIC_ARG + ") }}\"></script>") == (1, 0)
    assert bare_refs("<link href=\"{{ url_for('static', filename='css/a.css', _external=True) }}\">") == (1, 0)
    assert bare_refs("<script src=\"/static/js/a.js\"></script>") == (1, 0)
    assert bare_refs("<script src=\"{{ url_for('static', filename=name) }}\"></script>") == (1, 0)
    assert bare_refs("<script src=\"{{ url_for('static', filename='js/' ~ name) }}\"></script>") == (1, 0)
    assert bare_refs("{{ url_for('static', filename='vendor/three-1/t.js') }}") == (0, 1)
    assert bare_refs("\n".join([
        "{# <script src=\"/static/js/a.js\"></script> #}",
        "  // /static/js/a.js",
        "<script src=\"{{ asset_url('js/a.js') }}\"></script>",
        "<script src=\"{{ " + _STATIC_ARG + ") }}?v=1\"></script>",
        "<script src=\"{{ " + _STATIC_ARG + ", v='1') }}\"></script>",
        "<script src=\"/static/js/a.js?v=1\"></script>",
        "<img src=\"{{ url_for('static', filename='img/a.png') }}\"><a href=\"/static/manifest.json\"></a>",
    ])) == (0, 0)


def test_static_judges_split_imports_images_and_notes() -> None:
    css = "/* @import './x.css?v=1'; */\n@import url('./a.css?v=1');\n.a{background:url(\"../i.png?v=1\")}\n"
    assert css_pins(css) == (1, 1, 1)
    assert script_pins("// '/static/a.js?v=1'\n/* /static/b.js?v=1 */\nfetch('/api?v=2');\n") == 0
    assert script_pins("var A = ['/static/js/a.js?v=' + V, `/static/js/${n}.js?v=1`];\n") == 2
    assert script_bare_refs("// '/static/js/a.js'\nload('/static/js/b.js');\nload('/static/js/c.js?v=' + V);\n") == 1


def test_python_judge_counts_only_string_values() -> None:
    notes = f'"""옛 번호 {_PIN}"""\n# {_PIN}\nx = 1  # {_PIN}\n'
    assert python_pins(notes) == 0
    assert python_pins(f'assert "a.js?v={_PIN}" in html\nassert b"{_PIN}" in raw\n') == 2
    assert python_pins(f'assert f"{{name}}?v={_PIN}" in html\nrevision = "{_PIN}_add_table"\n') == 1


def test_server_judge_catches_dates_and_static_queries() -> None:
    assert server_pins(f'"""옛 주소 /static/js/a.js?v={_PIN}"""\nA = "/static/css/a.css"\nB = "/api/image?v=3"\n') == 0
    assert server_pins(f'A = "/static/js/a.js?v=3"\nB = f"/static/js/a.js?v={{V}}"\nC = "{_PIN}"\n') == 3


def test_judge_fails_on_any_pin_and_on_changed_kept() -> None:
    assert not judge("갈래", {"a": 0}, {"m": 3}, {"m": 3})
    assert not judge("갈래", {}, {}, {})
    (problem,) = judge("갈래", {"a": 1, "b": 0, "c": 2}, {"m": 3}, {"m": 3})
    assert "3곳 있습니다(a 1곳, c 2곳)" in problem and HELP in problem
    assert HELP_TESTS in judge(_TESTS_KIND, {"tests/test_a.py": 1}, {}, {})[0]
    assert "적어 둔 값 3, 지금 2" in judge("갈래", {}, {"m": 2}, {"m": 3})[0]
    assert "적어 둔 값 3, 지금 0" in judge("갈래", {}, {}, {"m": 3})[0]
    assert "적어 둔 값 0, 지금 1" in judge("갈래", {}, {"n": 1}, {})[0]
