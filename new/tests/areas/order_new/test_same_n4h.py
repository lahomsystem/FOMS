"""새 주문 마법사 화면의 템플릿과 스타일이 옛것과 같은 화면을 그리는지 본다."""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import render_template

from app import app
from foms.platform.area_switch import uses_new

ROOT = Path(__file__).resolve().parents[3]
STYLES = ROOT / "frontend/order_new"
OLD = "orders/wizard/wizard_shell.html"
NEW = "order_new/wizard/wizard_shell.html"

Event = tuple[str, str, dict[str, str]]


class _Page(HTMLParser):
    """태그 · 속성 · 글을 차례대로 적는다. 빈칸만 있는 글은 뺀다."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.events.append(("열기", tag, {name: value or "" for name, value in attrs}))

    def handle_endtag(self, tag: str) -> None:
        self.events.append(("닫기", tag, {}))

    def handle_data(self, data: str) -> None:
        if text := " ".join(data.split()):
            self.events.append(("글", text, {}))


def _draw(template: str, step: int = 1) -> list[Event]:
    with app.test_request_context("/add"):
        html = render_template(
            template, today="2026-01-02", current_time="09:30", draft_key="new.0123456789abcdef", initial_step=step,
            wizard_sales_staff=["홍길동", "김철수"], wizard_construction_staff=["이영희"])
    page = _Page()
    page.feed(html)
    return page.events


def _wizard(events: list[Event]) -> list[Event]:
    """마법사 뿌리부터 화면 아래 스크립트 앞까지."""
    start = next(i for i, event in enumerate(events) if event[2].get("id") == "foms-wizard-root")
    end = next(i for i, event in enumerate(events) if i > start and event[1] == "script")
    return events[start:end]


def _files(events: list[Event]) -> list[str]:
    """화면이 싣는 스크립트와 스타일을 차례대로. 주소 뒤의 판 번호는 뺀다."""
    found = [event[2].get("src") or event[2].get("href") or "" for event in events
             if event[0] == "열기" and event[1] in ("script", "link")]
    return [name.split("?")[0].removeprefix("/static/") for name in found if name]


def _different(old: list[Event], new: list[Event]) -> list[tuple[Event, Event]]:
    assert len(new) == len(old)
    return [(before, after) for before, after in zip(old, new, strict=True) if before != after]


@pytest.mark.parametrize("step", [1, 2, 3, 4])
def test_only_the_known_places_differ(step: int) -> None:
    places = _different(_wizard(_draw(OLD, step)), _wizard(_draw(NEW, step)))
    changed = [{name: (before[2].get(name), after[2].get(name))
                for name in before[2].keys() | after[2].keys() if before[2].get(name) != after[2].get(name)}
               for before, after in places]
    assert [(before[0], before[1]) for before, _ in places] == [(after[0], after[1]) for _, after in places]
    assert [sorted(names) for names in changed] == [
        ["data-factory2-label"], ["placeholder"], ["style"], ["class", "style"]]
    assert changed[0]["data-factory2-label"] == (None, "라홈시스템")
    assert changed[1]["placeholder"][1] == "예: 홍길동"
    assert changed[2]["style"] == ("font-size:calc(18px * var(--foms-fs, 1))", None)
    assert changed[3] == {"style": ("display:grid;gap:8px;margin-top:12px", None),
                          "class": (None, "foms-wizard__conflict-actions")}


def test_company_name_comes_from_the_company(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(app.jinja_env.globals, "current_company", lambda: SimpleNamespace(factory2_label="다른 <공장>"))
    page = _wizard(_draw(NEW))
    assert page[0][2]["data-factory2-label"] == "다른 <공장>"
    label = next(i for i, event in enumerate(page) if event[2].get("id") == "wiz-flag-factory2")
    assert "다른 <공장>" in [event[1] for event in page[label:label + 12] if event[0] == "글"]
    assert "라홈시스템" not in [event[1] for event in page]


def test_page_loads_the_bundles_in_place_of_the_old_files() -> None:
    old, new = _files(_draw(OLD)), _files(_draw(NEW))
    bundled = {f"js/foms/{name}.js" for name in (
        "draft", "draft-device", "wizard-attachments", "wizard-enrich", "wizard", "wizard-send", "wizard-same-customer")}
    assert bundled <= set(old)
    swapped = {"js/foms/product-item.js": "dist/order-new-product-rows.js",
               "css/components/foms-wizard.css": "dist/order-new.css"}
    dropped = bundled | {"css/components/foms-product-item.css"}
    if uses_new("frame"):  # 새 틀은 사진 칸의 꾸밈을 모든 화면이 받는 묶음에 담아 두었다.
        assert "dist/frame-parts.css" in new
        dropped.add("css/foms/photo-capture.css")
    expected = [swapped.get(name, name) for name in old if name not in dropped]
    expected.insert(expected.index("js/wdcalculator/spec-width-eval.js") + 1, "dist/order-new.js")
    assert new == expected


def _body(template: str, monkeypatch: pytest.MonkeyPatch) -> str:
    """마법사를 쓰는 사람에게 그린 화면의 body 이름."""
    monkeypatch.setattr("foms.services.context_processors.should_render_new_order_wizard", lambda user_id, request: True)
    return next(event[2]["class"] for event in _draw(template) if event[:2] == ("열기", "body"))


def test_the_server_marks_the_body_so_no_script_does(monkeypatch: pytest.MonkeyPatch) -> None:
    assert any("foms-wizard-page" in event[1] for event in _draw(OLD))
    assert not any("foms-wizard-page" in event[1] for event in _draw(NEW))
    assert _body(NEW, monkeypatch) == _body(OLD, monkeypatch)
    assert "foms-wizard-active" in _body(NEW, monkeypatch).split()


def _rules(text: str) -> Iterator[tuple[str, tuple[str, ...]]]:
    """스타일의 규칙을 (고르는 말, 값들)로 편다. @media 안의 것은 조건을 앞에 붙인다."""
    text = re.sub(r"/\*.*?\*/|@import[^;]*;", "", text, flags=re.S)
    around, chosen, start = "", "", 0
    for found in re.finditer(r"[{}]", text):
        said = " ".join(text[start:found.start()].split())
        start = found.end()
        if found[0] == "{":
            if said.startswith("@"):
                around = said + " "
            else:
                chosen = said
        elif said:
            values = re.split(r";\s*", said.rstrip("; "))
            yield around + chosen, tuple(values)
        elif text[:found.start()].rstrip().endswith("}"):
            around = ""


def _all_values(paths: list[Path]) -> set[tuple[str, str]]:
    """쉼표로 묶은 말을 풀어 (고르는 말 하나, 값 하나)로 모은다."""
    return {(one.strip(), re.sub(r"\s*!important", "", value).replace(": ", ":"))
            for path in paths for chosen, values in _rules(path.read_text(encoding="utf-8"))
            for one in re.split(r",(?![^(]*\))", chosen) for value in values}


def test_styles_keep_every_value() -> None:
    old = _all_values([ROOT / "static/css/components/foms-wizard.css", ROOT / "static/css/components/foms-draft-resume.css"])
    new = _all_values([*sorted((STYLES / "wizard").glob("*.css")), *sorted((STYLES / "draft").glob("*.css"))])

    def renamed(rule: tuple[str, str]) -> tuple[str, str]:
        chosen, value = rule
        marked = ".foms-wizard-active" if ".icon-btn" in chosen else "body.foms-wizard-active"
        return re.sub(r"\.foms-wizard-page\b", marked, chosen), value

    assert {renamed(rule) for rule in old} - new == set()
    assert new - {renamed(rule) for rule in old} == {
        (".foms-wizard__conflict-panel .foms-wizard__title", "font-size:calc(18px * var(--foms-fs, 1))"),
        (".foms-wizard__conflict-actions", "display:grid"),
        (".foms-wizard__conflict-actions", "gap:8px"),
        (".foms-wizard__conflict-actions", "margin-top:12px"),
    }
