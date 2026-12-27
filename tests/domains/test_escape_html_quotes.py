"""화면 이스케이프 함수는 따옴표까지 바꾼다 (SPEC 2026-10-20-escape-html-quotes).

``div.textContent = x; return div.innerHTML`` 방식은 ``&``·``<``·``>`` 만 바꾸고 ``"``·``'``
는 그대로 둔다. 그 결과를 ``title="..."``·``data-*="..."`` 같은 속성값에 넣으면 파일 이름·
제품명·주소에 든 따옴표가 속성을 끝내 버린다. 정적 JS·템플릿의 이스케이프 함수 정의를
전부 찾아 몸통이 두 따옴표를 바꾸는지(또는 그런 함수에 맡기는지) 본다.

새 화면 코드(frontend/**/*.ts)는 ``frontend/shell/html.ts`` 의 ``html`` · ``setHtml`` 이 값을 바꿔 넣는다.
그 길을 건너뛰어 ``innerHTML`` 에 글을 바로 넣거나 ``new Html(...)`` 로 안전하다고 우기는 자리도 막는다.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

_DEF = re.compile(
    r"function\s+(?P<a>escapeHtml|escHtml|esc|escapeHTML|_esc|escapeAttr|htmlEscape)\s*\("
    r"|(?P<b>escapeHtml|escHtml|escapeHTML|htmlEscape|esc)\s*=\s*(?:function\b|\()"
)
_DQ = re.compile(r"&quot;|&#34;|&#x22;")
_SQ = re.compile(r"&#39;|&#039;|&apos;|&#x27;")
# 다른 (검사받는) 이스케이프 함수에 그대로 맡기는 몸통 — 예: esc(v) { return escapeHtml(v)... }
_DELEGATE = re.compile(r"\b(?:escapeHtml|escHtml|_escapeHtml)\s*\(")


def _sources():
    out = subprocess.run(
        ["git", "ls-files", "static/js", "templates", "frontend"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
    ).stdout.split()
    for rel in out:
        if not rel.endswith((".js", ".ts", ".tsx", ".html")) or "/vendor/" in rel or ".min." in rel:
            continue
        yield rel, (ROOT / rel).read_text(encoding="utf-8")


def _body(text, start):
    """정의 시작 뒤 첫 ``{`` 부터 짝 ``}`` 까지(화살표 한 줄 함수는 줄 끝까지)."""
    brace = text.find("{", start)
    newline = text.find("\n", start)
    if brace == -1 or (newline != -1 and brace > newline and "=>" in text[start:newline]):
        return text[start:newline]
    depth = 0
    for i in range(brace, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[brace:i + 1]
    return text[brace:]


def _definitions():
    for rel, text in _sources():
        for m in _DEF.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            yield f"{rel}:{line}", _body(text, m.end())


def _quote_safe(body):
    if _DQ.search(body) and _SQ.search(body):
        return True
    return bool(_DELEGATE.search(body)) and not ("textContent" in body or "innerHTML" in body)


_SAFE_HTML = "frontend/shell/html.ts"
_SINK = re.compile(
    r"\.(?:innerHTML|outerHTML|srcdoc)\s*\+?=(?!=)\s*(?P<value>[^\n]*)"
    r"|\b(?:insertAdjacentHTML|createContextualFragment|document\.write(?:ln)?)\s*\((?P<call>[^\n]*)"
    r"|\bnew Html\((?P<made>[^\n]*)"
)
# 값이 끼지 않는 글자 그대로. 백틱 글은 ``${`` 가 없을 때만이다.
_LITERAL = r"""(?:'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*"|`(?:[^`$\\\n]|\\.)*`)"""
# (파일, 넣는 값) -> 바꾸지 않고 넣어도 되는 까닭
_SINK_ALLOWED = {
    ("frontend/my_tasks/actions/customer.ts", "String((source as { html?: string } | null)?.html ?? '')"):
        "서버가 화면 틀로 그려 준 창을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/order_detail/mobile/timeline.ts", "html"):
        "서버가 화면 틀로 그려 준 이력 조각을 넣는다(값은 틀이 바꿔 넣었다)",
    ("frontend/order_detail/panel/needed.ts", "text)"):
        "주문 고치기 구역이 html 로 값을 바꿔 만든 조각을 글로 받아 그대로 쓴다",
    ("frontend/order_edit/estimate/mobile-preview.ts", "originalHTML"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/estimate/send.ts", "originalHtml"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/estimate/send.ts", "originalHTML"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/shared/as-receive-send.ts", "origHtml"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/shared/channel-push.ts", "before"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/shared/save.ts", "btn.dataset.erpOriginalHtml"):
        "누르기 전에 읽어 둔 단추 글을 되돌린다",
    ("frontend/order_edit/shared/attachment-list.ts", "made)"):
        "같은 구역의 지난 AS 회차 화면이 html 로 값을 바꿔 만든 조각을 글로 받아 그대로 쓴다",
    ("frontend/order_edit/shared/attachment-pending.ts", "where, made.text)"):
        "html 로 값을 바꿔 만든 조각이다. 끼워 넣는 자리를 옛 화면과 같게 하려고 글로 넣는다",
    ("frontend/order_edit/shared/measure-days.ts", "text)"):
        "화면에 이미 그려 둔 제 조각을 읽어 그대로 옮긴다",
    ("frontend/order_list/page/column-width.ts", "html"):
        "화면에 이미 그려진 고객명 칸을 너비를 재려고 그대로 옮긴다",
}


def _raw_sinks(rel, text):
    for m in _SINK.finditer(text):
        value = next(v for v in m.group("value", "call", "made") if v is not None).strip().removesuffix(";")
        fixed = re.fullmatch(_LITERAL, value.removesuffix(")") if m["made"] is not None else value)
        named = re.fullmatch(r"[A-Z][A-Z0-9_]*", value)
        if fixed or (named and re.search(rf"^const {value} = {_LITERAL};", text, re.M)):
            continue
        if (rel, value) not in _SINK_ALLOWED:
            yield f"{rel}:{text.count(chr(10), 0, m.start()) + 1} {m[0].strip()}"


def test_new_screens_put_values_in_only_through_the_html_helper():
    bad = [hit for rel, text in _sources() if rel.startswith("frontend/") and rel != _SAFE_HTML
           for hit in _raw_sinks(rel, text)]
    assert not bad, "값을 바꾸지 않고 HTML 로 넣는 자리:\n" + "\n".join(bad)


@pytest.mark.parametrize("line", [
    "box.innerHTML = `<b>${name}</b>`;", "box.innerHTML = '<b>' + name + '</b>';", "box.innerHTML += row;",
    "box.insertAdjacentHTML('beforeend', `<li>${name}</li>`);", "setHtml(box, new Html(name));",
])
def test_raw_sink_check_catches_an_unescaped_value(line):
    assert list(_raw_sinks("frontend/x/a.ts", line))


def test_raw_sink_check_lets_fixed_words_through():
    text = "const ONE = '<option value=\"\">부서만</option>';\nbox.innerHTML = ONE;\nbox.innerHTML = '<div></div>';\n"
    assert not list(_raw_sinks("frontend/x/a.ts", text))


def test_finds_escape_definitions():
    defs = list(_definitions())
    # 2026-10-20 기준 40개 안팎 — 검색식이 깨져 0 이 되면 아래 검사가 거짓 통과한다.
    assert len(defs) >= 30, len(defs)


def test_every_escape_function_escapes_both_quotes():
    bad = [loc for loc, body in _definitions() if not _quote_safe(body)]
    assert not bad, "따옴표를 안 바꾸는 이스케이프 함수:\n" + "\n".join(bad)
