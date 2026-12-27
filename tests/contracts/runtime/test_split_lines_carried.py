"""한 구역이 옛 템플릿에 넣은 갈림 줄은 그 파일을 싣는 새 템플릿에도 있어야 한다. 빠진 자리를 잡는다."""
from __future__ import annotations

from pathlib import Path

import pytest

from tools.qa import split_lines

OLD_TAG = """<script src="{{ asset_url('js/old.js') }}" defer></script>"""
NEW_TAG = """<script src="{{ asset_url('dist/desk.js') }}" defer></script>"""
SPLIT = "{% if area_is_new('desk') %}" + NEW_TAG + "{% else %}" + OLD_TAG + "{% endif %}"


def test_every_new_template_carries_the_split_lines() -> None:
    found = split_lines.missing()
    assert not found, split_lines.report(found)


def _repo(root: Path, templates: dict[str, str]) -> Path:
    """구역 둘(desk · board)이 있는 작은 저장소. desk 는 새 스크립트로 옛 것을 갈아 끼운다."""
    for area in ("desk", "board"):
        (root / "foms/areas" / area).mkdir(parents=True)
    for name, source in templates.items():
        path = root / "templates" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return root


@pytest.mark.parametrize("old_page", [
    pytest.param(SPLIT, id="plain"),
    pytest.param("{% if not area_is_new('desk') %}" + OLD_TAG + "{% endif %}", id="old-side-first"),
    pytest.param("""<script src="{{ asset_url('dist/desk.js' if area_is_new('desk') else 'js/old.js') }}"></script>""", id="inline"),
    pytest.param("{% if area_is_new('desk') %}{% if admin %}<b></b>{% endif %}" + NEW_TAG + "{% else %}{# 옛것 #}\n<i></i>\n" + OLD_TAG + "{% endif %}",
                 id="several-lines"),
])
def test_a_forgotten_split_line_is_reported(tmp_path: Path, old_page: str) -> None:
    root = _repo(tmp_path, {"orders/page.html": old_page, "board/page.html": "<main>\n" + OLD_TAG + "\n</main>"})
    spot, = split_lines.missing(root)
    assert (spot.template, spot.line, spot.name, spot.area) == ("templates/board/page.html", 2, "js/old.js", "desk")
    assert "templates/orders/page.html" in split_lines.report([spot])


@pytest.mark.parametrize("templates", [
    pytest.param({"board/page.html": SPLIT}, id="carried"),
    pytest.param({"board/page.html": "{% for row in rows %}" + SPLIT + "{% else %}없음{% endfor %}"}, id="inside-a-loop"),
    pytest.param({"board/page.html": OLD_TAG, "desk/page.html": OLD_TAG}, id="shared-part"),
    pytest.param({"board/page.html": "{% include 'orders/part.html' %}",
                  "orders/part.html": "{% if area_is_new('desk') %}<b></b>{% else %}<i></i>{% endif %}",
                  "orders/other.html": "{% if area_is_new('desk') %}<b></b>{% else %}{% include 'orders/part.html' %}{% endif %}"},
                 id="part-that-splits-itself"),
    pytest.param({"cs/page.html": OLD_TAG}, id="old-template"),
])
def test_places_that_need_no_split_line_are_left_alone(tmp_path: Path, templates: dict[str, str]) -> None:
    assert not split_lines.missing(_repo(tmp_path, {"orders/page.html": SPLIT, **templates}))
