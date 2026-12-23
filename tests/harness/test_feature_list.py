"""기능 목록 도구(feature_list.py · screen_features.py)가 빠뜨리지 않고 세는지 본다."""
from __future__ import annotations

from collections import Counter

import pytest

from tools.qa import feature_list as fl
from tools.qa import screen_features as sf
from tools.qa.areas import AREAS, SHARED, area_of, is_product, tracked

AREA = "정산 · 완료"


@pytest.fixture(scope="module")
def rows() -> list[fl.Row]:
    return fl.Area(AREA).rows()


@pytest.fixture(scope="module")
def listed() -> sf.Listed:
    return sf.Listed()


def seen(tag: str = "button", id: str = "", classes: str = "", data: str = "", text: str = "", name: str = "") -> dict:
    return {"tag": tag, "id": id, "classes": classes.split(), "data": data.split(), "text": text, "name": name}


def test_every_product_file_has_an_area() -> None:
    names = {SHARED, *(name for name, _ in AREAS)}
    assert {area_of(path) for path in tracked(fl.ROOT) if is_product(path)} <= names


def test_elements_reads_templates_past_jinja_and_quotes() -> None:
    text = """{% if a > b %}<button id="save" title="a > b">저장</button>{% endif %}
<div role="tab" data-x>탭</div><div>글</div>"""
    found = list(fl.elements(text))
    assert [(e.tag, e.label, e.line) for e in found] == [("button", "저장", 1), ("div", "탭", 2)]
    assert found[0].marks["title"] == "a > b"


@pytest.mark.parametrize("script, marks, label", [
    ("const b = document.createElement('button'); b.className = 'x y'; b.setAttribute('data-go', '1'); b.textContent = '가기';",
     {"class": "x y", "data-go": "1"}, "가기"),
    ("const b = el('button', 'x', '가기'); b.id = 'go';", {"class": "x", "id": "go"}, "가기"),
])
def test_elements_made_line_by_line_in_js(script: str, marks: dict[str, str], label: str) -> None:
    [made] = fl.made_elements(script)
    assert {k: v for k, v in made.marks.items() if k != "textContent"} == marks
    assert made.label == label


def test_a_box_counts_only_when_it_has_a_role_or_a_name() -> None:
    script = ("a = createElement('div'); a.className = 'plain'; b = createElement('div'); b.setAttribute('role', 'button');"
              "c = createElement('div'); c.setAttribute('data-tile', key);")
    assert [set(e.marks) - {"class"} for e in fl.made_elements(script)] == [{"role"}, {"data-tile"}]


def test_looking_for_a_button_is_not_making_one() -> None:
    assert not list(fl.made_elements("e.target.closest('button'); box.querySelector('button');"))


def test_rows_match_the_server(rows: list[fl.Row]) -> None:
    """주소는 서버에 등록된 것과 하나도 다르지 않아야 한다."""
    from app import app

    listed = {row.name.split(" ", 1)[1] for row in rows if row.kind == "주소"}
    assert {r.rule for r in app.url_map.iter_rules() if r.rule.startswith("/api/settlement/channel")} <= listed
    assert all("권한 없음" not in row.detail for row in rows if row.kind == "주소")
    assert len({row[:2] for row in rows}) == len(rows)


def test_notes_survive_a_second_run(tmp_path, rows: list[fl.Row]) -> None:
    path = tmp_path / "area.md"
    key = (rows[0].kind, fl.cell(rows[0].name))
    fl.write(path, AREA, rows, {key: ("foms/new.py", "봄")})
    notes = fl.read_notes(path)
    assert notes[key] == ("foms/new.py", "봄")
    assert notes.keys() == {(row.kind, fl.cell(row.name)) for row in rows}


def test_wrong_area_is_refused(monkeypatch, tmp_path, capsys) -> None:
    monkeypatch.setattr("sys.argv", ["feature_list.py", "없는 구역", "--out", str(tmp_path / "x.md")])
    assert fl.main() == 2
    assert not (tmp_path / "x.md").exists()


def test_known_button_is_found_and_a_stranger_is_not(listed: sf.Listed) -> None:
    assert listed.find(seen(data="data-settlement-ops-issue")) == "static/js/settlement/operations.js"
    assert listed.find(seen(data="data-nobody-wrote-this", classes="btn btn-primary", text="저장")) is None
    assert listed.find(seen(id="nobody-wrote-this")) is None


def test_missing_things_are_reported(listed: sf.Listed) -> None:
    script = "js/settlement/operations.js"
    scene = {"els": [seen(id="nobody-wrote-this", text="몰래")], "handed": [["data-nobody", "/api/hidden"]],
             "calls": [["듣는 움직임", script, "nobody-event"], ["부르는 주소", script, "/api/hidden"], ["듣는 움직임", script, "click"]]}
    own: Counter = Counter()
    missing = sf.check(AREA, listed, scene, own)
    assert [line.split()[0] for line in missing] == ["요소", "듣는", "부르는"]
    assert own["듣는 움직임"] == 2


@pytest.mark.parametrize("called, listed_as, same", [
    ("/api/orders/3/as", "/api/orders/${id}/as", True),
    ("/api/orders?x=1", "/api/orders", True),
    ("/api/users/3", "/api/orders/${id}", False),
])
def test_same_address(called: str, listed_as: str, same: bool) -> None:
    assert sf.same_address(called, listed_as) is same
