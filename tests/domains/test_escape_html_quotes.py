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
    ("frontend/production_floor/board/inspect-photos-card.ts", "inspectUpload().CAM"): "코드에 적어 둔 카메라 그림이다(바깥 값이 없다)",
    ("frontend/production_floor/board/inspect-upload-cells.ts", "icon"): "코드에 적어 둔 카메라 · 앨범 그림이다(바깥 값이 없다)",
    ("frontend/production_floor/flow/flow-reload.ts", "html"): "서버가 화면 틀로 그려 준 첫 화면을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/production_floor/home/days-pane.ts", "html"): "서버가 화면 틀로 그려 준 하루치 목록을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/production_floor/home/step-pane-view.ts", "html"): "서버가 화면 틀로 그려 준 공정 판을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/production_floor/pc/sheet-draw.ts", "html"): "서버가 화면 틀로 그려 준 목록 줄을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/naver_desk/act/seek.ts", "html"): "서버가 화면 틀로 그려 준 찾은 주문 목록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/naver_desk/pane/load.ts", "html"): "서버가 화면 틀로 그려 준 네이버 원본과 옆 창이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/availability.ts", "popHtml(state)"): "코드에 적어 둔 창이다. 고른 요일 · 시간은 견주기만 하고 메모는 글로 넣는다",
    ("frontend/as_board/billing-decision.ts", "'afterbegin', html)"): "서버가 화면 틀로 그려 준 기록 한 줄이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/billing.ts", "'beforeend', html)"): "서버가 화면 틀로 그려 준 비용 배지다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/billing.ts", "FORM_HTML"): "코드에 적어 둔 비용 양식이다(바깥 값이 없다)",
    ("frontend/as_board/card-lazy.ts", "await res.text()"): "서버가 화면 틀로 그려 준 카드 상세다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/card-lazy.ts", "FAILED"): "코드에 적어 둔 실패 안내다(바깥 값이 없다)",
    ("frontend/as_board/clear-dialog.ts", "AS_CLEAR_DIALOG_HTML[kind]"): "코드에 적어 둔 창 둘 가운데 하나다(손님 이름은 글로 넣는다)",
    ("frontend/as_board/installers.ts", "WORKER_ROW"): "코드에 적어 둔 시공자 칸이다(이름은 글과 속성으로 넣는다)",
    ("frontend/as_board/log-edit.ts", "html"): "서버가 화면 틀로 그려 준 고친 기록 한 줄이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/log-edit.ts", "EDIT_FORM"): "코드에 적어 둔 고치기 양식이다(바깥 값이 없다)",
    ("frontend/as_board/move-notice.ts", "NOTICE"): "코드에 적어 둔 알림 줄이다(주문 번호와 손님 이름은 글로 넣는다)",
    ("frontend/as_board/pc-table.ts", "await res.text()"): "서버가 화면 틀로 그려 준 화면을 template 에 담아 표만 꺼낸다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/push-confirm.ts", "originalHtml"): "보내는 동안 바꿔 둔 단추 글을 처음 것으로 되돌린다",
    ("frontend/as_board/quick-add.ts", "'afterbegin', html)"): "서버가 화면 틀로 그려 준 새 기록 한 줄이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/round-chart.ts", "await fetchTimelineHtml(orderId)"): "서버가 화면 틀로 그려 준 회차 차트다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/timeline-cell.ts", "html"): "서버가 화면 틀로 그려 준 기록 한 줄과 내용 칸이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/timeline.ts", "EXPAND_ROW"): "코드에 적어 둔 펼친 줄이다(바깥 값이 없다)",
    ("frontend/as_board/timeline.ts", "await fetchTimelineHtml(orderId)"): "서버가 화면 틀로 그려 준 AS 기록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/timeline.ts", "await fetchTimelineHtml(orderId, '?full=1')"): "서버가 화면 틀로 그려 준 AS 기록 전부다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_board/upload-cards.ts", "'afterbegin', waitingCard(file, id))"): "html 도우미가 파일 이름을 바꿔 넣은 카드다",
    ("frontend/my_tasks/actions/customer.ts", "String((source as { html?: string } | null)?.html ?? '')"):
        "서버가 화면 틀로 그려 준 창을 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/site_map/page/load-map.ts", "answer.map_html))"): "서버가 다 그려 준 지도다(값은 서버가 바꿔 넣었다)",
    ("frontend/site_map/page/order-detail.ts", "await response.text()"): "서버가 화면 틀로 그려 준 AS 기록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/frame/nav/swap.ts", "stripTitleTags(html)"): "서버가 화면 틀로 그려 준 다음 화면이다(값은 틀이 바꿔 넣었다)",
    ("frontend/frame/shell/fragment-loader.ts", "text"): "서버가 화면 틀로 그려 준 화면 조각이다(값은 틀이 바꿔 넣었다)",
    ("frontend/frame/shell/swap.ts", "html))"): "서버가 화면 틀로 그려 준 다음 화면이다(값은 틀이 바꿔 넣었다)",
    ("frontend/board/phone/calendar.ts", "data.html"): "서버가 화면 틀로 그려 준 한 달 달력이다(값은 틀이 바꿔 넣었다)",
    ("frontend/board/phone/day-sheet.ts", "data.html"): "서버가 화면 틀로 그려 준 그날의 일 목록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/board/queue/more-cards.ts", "html.trim()"): "서버가 화면 틀로 그려 준 다음 쪽을 화면 밖 칸에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/board/queue/more-cards.ts", "'beforeend', chunk.innerHTML)"): "서버가 화면 틀로 그려 준 다음 쪽의 카드다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/image-export/export.ts", "originalText"): "그림을 만드는 동안 바꿔 둔 단추 글을 처음 것으로 되돌린다",
    ("frontend/ship_board/image-export/late-table.ts", "html"): "서버가 화면 틀로 그려 준 표를 template 에 담는다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/item-workers/fold.ts", "first"): "제품마다 펼친 칸을 접을 때 펼치기 전 모습으로 되돌린다",
    ("frontend/ship_board/phone/drawer.ts", "await response.text())"): "서버가 화면 틀로 그려 준 세부다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/recommend/cards.ts", "found.as_timeline_html || '<div class=\"text-muted small\">기록 없음</div>'"):
        "서버가 화면 틀로 그려 준 AS 기록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/side-sheet/for-pc.ts", "log))"): "서버가 화면 틀로 그려 준 AS 기록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/side-sheet/load.ts", "sheet))"): "서버가 화면 틀로 그려 준 세부다(값은 틀이 바꿔 넣었다)",
    ("frontend/ship_board/tablet/row-drawer.ts", "await response.text())"): "서버가 화면 틀로 그려 준 AS 기록이다(값은 틀이 바꿔 넣었다)",
    ("frontend/as_installer/detail.ts", "await response.text())"): "서버가 화면 틀로 그려 준 상세다(값은 틀이 바꿔 넣었다)",
    ("frontend/construction_home/pc/detail-parts.ts", "html`${plain(orDash(value))}`.text.replace(/\\n/g, '<br>'))"):
        "값은 html 도우미가 먼저 바꾸고, 그 뒤에 줄바꿈만 태그로 바꾼다",
    ("frontend/construction_home/pc/detail-parts.ts", "frame.nav(index, items.length))}"): "공용 제품 고르기 틀이 숫자만으로 만든 단추다",
    ("frontend/construction_home/pc/detail-parts.ts",
     "frame.render(items, items.map((item, index) => itemCard(item, head(item, index)).text)))"):
        "카드는 html 도우미가 만들고, 틀이 넣는 제품 이름은 틀이 바꿔 넣는다",
    ("frontend/construction_home/pc/shared-parts.ts",
     "shared<(orderId: number, list: readonly Attachment[]) => string>('buildMainAttachThumbsHtml')(orderId, list))"):
        "공용 첨부 스크립트가 값을 바꿔 넣어 만든 그림 줄이다",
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
