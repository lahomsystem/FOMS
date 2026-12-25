"""회사 지식 새 화면의 CSS · 템플릿 · 스크립트 파일이 지켜야 하는 약속.

브라우저를 띄우지 않고 파일의 글과 서버가 그린 화면만 본다.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from jinja2 import ChoiceLoader, DictLoader

from db import db_session
from foms.services.ai_staff.registry import TOOLS
from foms.services.brain import actions
from foms.services.brain.display import FIELD_LABELS, LINK_DISPLAY, TYPE_DISPLAY
from foms.services.brain.ontology_view import LINK_STANDARDS, PROP_STANDARDS, TYPE_STANDARDS
from tests.support.asset_urls import asset_url_call, hashed_asset_ref
from tests.support.brain_screen_support import world
from tests.support.client_helpers import client_for_user_id

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "frontend/knowledge"
TEMPLATES = ROOT / "templates/knowledge"

#: ``.style.`` 을 써도 되는 파일과 까닭.
STYLE_ALLOWED = {
    "shell/frame.ts": "화면 크기 값을 CSS 변수로 넘긴다",
    "inbox/erp-aside.ts": "막대 폭은 자료에서 나온 비율이라 클래스로 적을 수 없다",
}


def _css(name: str) -> str:
    """주석을 뺀 새 CSS."""
    return re.sub(r"/\*.*?\*/", "", (SCRIPTS / "css" / name).read_text(encoding="utf-8"), flags=re.S)


def _phone_part(css: str) -> str:
    return css[css.index("@media"):]


def _template(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def _string_table(script: str, name: str) -> dict[str, str]:
    """스크립트에 적힌 ``이름: Record<string, string> = {…}`` 표를 읽는다."""
    text = (SCRIPTS / script).read_text(encoding="utf-8")
    body = re.search(rf"const {name}: Record<string, string> = \{{(.*?)\}};", text, re.S)
    assert body, f"{script} 에 {name} 표가 없다"
    pairs = re.findall(r"(?:'([^']+)'|(\w+)):\s*'([^']*)'", body[1])
    return {quoted or bare: value for quoted, bare, value in pairs}


# --- 좁은 자리 ---


def test_stacked_table_hides_its_head_for_eyes_only_and_shows_labels() -> None:
    css = _css("onto.css")
    assert ".fb-onto .fb-onto-table.is-stacked thead { position: absolute;" in css  # display: none 이면 화면 낭독기도 못 읽는다
    assert "td[data-label]::before" in css and "content: attr(data-label)" in css
    assert "@container" not in css


def _old_browser_part(css: str) -> str:
    """자리 폭을 묻지 못하는 브라우저가 대신 쓰는 휴대폰 규칙."""
    found = re.search(
        r"@supports not \(container-type: inline-size\) \{\s*@media \(max-width: 639\.98px\) \{(.*?)\n  \}\n\}", css, re.S)
    assert found
    return found[1]


def test_browsers_without_container_queries_get_the_narrow_layout() -> None:
    duties = _old_browser_part(_css("agents.css"))
    assert ".fb-agents-duties thead { position: absolute;" in duties
    assert ".fb-agents-duties tr { display: grid;" in duties
    assert ".fb-agents-duties .fb-agents-label { display: inline;" in duties
    evals = _old_browser_part(_css("agents-evals.css"))
    assert ".fb-evals-row { grid-template-columns: minmax(0, 1fr) max-content;" in evals
    assert ".fb-evals-form { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); }" in evals


# --- 손가락으로 누르는 크기와 화면 폭 ---


def test_phone_approve_button_leaves_its_height_to_the_shared_rule() -> None:
    css = _css("inbox-erp.css")
    rule = re.search(r"\.fb-erp-phone \.fb-phone-approve \{([^}]*)\}", css)
    assert rule and "height" not in rule[1]
    assert all(int(px) >= 44 for px in re.findall(r"min-height:\s*(\d+)px", css))
    assert re.search(r"\.fb-shell \.f-btn,[^{]*\{\s*min-height: 44px;", _css("shell.css"))


def test_phone_width_is_one_rule_for_css_and_scripts() -> None:
    css = _css("shell.css")
    query = re.search(r"const PHONE_QUERY = '([^']+)';", (SCRIPTS / "shell/frame.ts").read_text(encoding="utf-8"))
    assert query
    assert [found.strip() for found in re.findall(r"@media ([^{]+)\{", css)] == [query[1]] == ["(max-width: 991.98px)"]
    phone = _phone_part(css)
    for rule in (".fb-shell .f-tab { height: 44px; min-width: 44px;", ".fb-shell a.f-nav-item,",
                 ".fb-shell .f-btn { min-width: 44px; }", ".fb-shell a.f-chip", ".fb-shell .f-breadcrumbs a",
                 ".fb-shell .f-table td a", "details > summary:not(.f-nav-item)"):
        assert rule in phone, rule
    assert "44px" not in css[:css.index("@media")]  # PC 의 촘촘한 크기는 그대로다


def test_bottom_menu_height_is_written_once() -> None:
    css = _css("shell.css")
    assert "--fb-tabbar-h: 68px;" in css
    assert "height: calc(var(--fb-tabbar-h) + env(safe-area-inset-bottom, 0px));" in css
    assert "bottom: calc(var(--fb-tabbar-h) + 8px + env(safe-area-inset-bottom, 0px));" in css
    assert "76px" not in css  # 68 + 8 을 숫자로 다시 적지 않는다


# --- 디자인 부품과 색 ---


def _split_outside_parentheses(head: str) -> list[str]:
    parts, depth, start = [], 0, 0
    for at, letter in enumerate(head):
        depth += (letter == "(") - (letter == ")")
        if letter == "," and depth == 0:
            parts.append(head[start:at])
            start = at + 1
    return [*parts, head[start:]]


def _selectors(css: str) -> Iterator[str]:
    """모든 선택자. ``@media`` 머리는 빼고 그 안의 규칙은 센다."""
    for head in re.findall(r"([^{}]+)\{", re.sub(r"\{[^{}]*\}", "{}", css)):
        if head.strip() and not head.strip().startswith("@"):
            yield from (part.strip() for part in _split_outside_parentheses(head) if part.strip())


def test_every_design_piece_selector_starts_with_its_own_prefix() -> None:
    css = _css("ds.css")
    selectors = list(_selectors(css))
    assert len(selectors) > 250
    assert [one for one in selectors if not one.startswith(".f-")] == []
    assert ":root" not in css and "@import" not in css


def test_colours_in_css_match_the_display_table() -> None:
    css = _css("pieces.css")
    types = dict(re.findall(r"\.brain-type--([a-z_]+) \{ --brain-type: (#[0-9a-f]{6}); \}", css))
    links = dict(re.findall(r"\.brain-link--([a-z_]+) \{ --brain-link: (#[0-9a-f]{6}); \}", css))
    assert types == {name: value[1] for name, value in TYPE_DISPLAY.items()}
    assert links == {name: value[1] for name, value in LINK_DISPLAY.items()}
    assert len(set(types.values())) == len(types) and len(set(links.values())) == len(links)
    for rule in (".brain-state--draft", ".brain-state--retired", ".brain-state--stale", "dashed",
                 "--brain-stale: #ea580c", "--brain-retired: #9ca3af"):
        assert rule in css, rule


# --- 템플릿 ---


def test_drawing_library_is_loaded_only_when_the_map_opens() -> None:
    pages = sorted((ROOT / "templates").rglob("*.html"))
    loaded = [page.name for page in pages
              for tag in re.findall(r"<(?:script|link)\b[^>]*>", page.read_text(encoding="utf-8")) if "vendor/cytoscape" in tag]
    assert loaded == []
    cytoscape = "data-cytoscape-url=\"{{ asset_url('vendor/cytoscape-3.34.4.esm.min.js') }}\""
    map_page = _template("partials/onto_map.html")
    assert cytoscape in map_page and cytoscape in _template("partials/item_neighbours.html")
    assert "data-dagre-url=\"{{ asset_url('vendor/cytoscape-dagre-4.0.1.esm.min.js') }}\"" in map_page
    for script in ("ontology/type-map.ts", "item/neighbours.ts"):
        assert re.search(r"\bimport\([^)]*cytoscape", (SCRIPTS / script).read_text(encoding="utf-8")), script


def test_search_box_hint_names_only_what_it_finds() -> None:
    layout = _template("layout.html")
    assert 'placeholder="지식 이름이나 유형"' in layout and "할 일 이름" not in layout


@pytest.fixture
def people(app: Flask, monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """새 화면을 켜고 지어낸 직원들을 만든다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "knowledge")
    return {name: user.id for name, user in world(db_session).items()}


def _search_page(app: Flask, user_id: int) -> str:
    answer = client_for_user_id(app, user_id).get("/brain?tab=search")
    assert answer.status_code == 200
    body = answer.get_data(as_text=True)
    assert "dist/knowledge-shell.js" in body  # 옛 화면을 보고 통과하지 않게
    return body


def test_urgent_call_and_notice_windows_are_wired(app: Flask, people: dict[str, int]) -> None:
    body = _search_page(app, people["cs_mgr"])
    head = body[:body.index("</head>")]
    urgent = "css/components/foms-urgent-alert.css"
    assert asset_url_call(urgent) in (ROOT / "templates/partials/shared/layout_head.html").read_text(encoding="utf-8")
    assert hashed_asset_ref(urgent) in head
    assert head.index("js/foms/urgent-sound.js") < head.index("js/foms/foms-urgent-alert.js")
    assert "js/foms/notification-write.js" in head
    assert "data-foms-notice-popup" in body and "/api/notices?view=popup" in body
    assert re.search(r"js/foms/foms-notice-popup\.js\?v=[0-9a-f]{12}\" defer", body)
    assert "css/components/foms-notice.css" in body


@pytest.fixture
def page_with_subtitle(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """찾기 화면 자리에 제목 아래 한 줄을 채운 화면을 끼운다."""
    child = '{% extends "knowledge/layout.html" %}{% block page_sub %} 합성 부제 {% endblock %}'
    pages, whole = app.jinja_loader, app.jinja_env.loader
    monkeypatch.setattr(app, "jinja_loader", ChoiceLoader([DictLoader({"knowledge/search.html": child}), pages]))
    app.jinja_env.loader = app.create_global_jinja_loader()
    app.jinja_env.cache.clear()
    yield
    app.jinja_env.loader = whole
    app.jinja_env.cache.clear()


def test_page_without_subtitle_has_no_empty_place(app: Flask, people: dict[str, int]) -> None:
    assert "data-ds-nav-sub" not in _search_page(app, people["admin"])


@pytest.mark.usefixtures("page_with_subtitle")
def test_phone_subtitle_sits_inside_the_top_bar(app: Flask, people: dict[str, int]) -> None:
    body = _search_page(app, people["admin"])
    top = body[body.index('aria-label="상단 메뉴"'):body.index("</nav>")]
    assert '<span class="fb-nav-sub" data-ds-nav-sub>합성 부제</span>' in top
    css = _css("shell.css")
    assert re.search(r"\.fb-nav-sub \{ display: none; \}", css)  # PC 에서는 숨는다
    assert ".fb-nav-sub { display: block; flex: 1 0 100%;" in _phone_part(css)


# --- 화면 말 ---


def test_dictionary_covers_every_standard_and_tool_name() -> None:
    plain = _string_table("shell/words.ts", "PLAIN")
    names = {*TYPE_STANDARDS.values(), *LINK_STANDARDS.values(), *PROP_STANDARDS.values(), *TOOLS}
    assert len(names) > 20
    assert sorted(name for name in names if not name.startswith("foms:") and name not in plain) == []


def test_problem_labels_follow_the_action_list() -> None:
    labels = {param.name: param.label for action in actions.ACTIONS.values() if action.stage == "propose" for param in action.params}
    names = sorted(name for name in labels if name not in FIELD_LABELS)
    assert names == ["ack", "after", "base_version", "direct", "key", "reason", "to_version"]
    shown = _string_table("shell/problem.ts", "PARAM_LABELS")
    assert shown == {name: labels[name].replace("항목", "지식") for name in names}


# --- 스크립트 ---


def _scripts() -> dict[str, str]:
    return {path.relative_to(SCRIPTS).as_posix(): path.read_text(encoding="utf-8") for path in sorted(SCRIPTS.rglob("*.ts"))}


def test_scripts_write_words_as_text_only() -> None:
    """서버 글은 글자로만 넣는다. 태그가 든 이름이 화면을 바꾸지 못하게 한다."""
    banned = re.compile(r"\.(?:innerHTML|outerHTML)\b|insertAdjacentHTML|document\.write|jQuery|\$\(")
    scripts = _scripts()
    assert len(scripts) > 50
    assert {name: banned.findall(text) for name, text in scripts.items() if banned.search(text)} == {}


def test_scripts_leave_looks_to_the_css() -> None:
    using = {name for name, text in _scripts().items() if re.search(r"\.style\.|cssText|setAttribute\('style'", text)}
    assert using == set(STYLE_ALLOWED)
