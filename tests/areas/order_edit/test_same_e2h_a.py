"""주문 고치기 화면에서 예전 주문서의 스크립트를 걷어 낸 뒤에도 나머지가 옛 화면과 같은지 본다."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import app

TEMPLATES = Path(__file__).resolve().parents[3] / "templates"
OLD = "orders/edit_order.html"
NEW = "order_edit/edit_order.html"
#: frontend/order_edit/page/ 로 옮긴 옛 스크립트 둘. 첫째 자리에 새 표시가 섰다.
MOVED = re.compile(r"<script>\s*var USE_DIRECT_UPLOAD.*?</script>\n\n<script>\n    // ERP 대시보드/알림/통합검색: \?open=erp-order.*?</script>", re.S)
LEFT = re.compile(r'(?:\{#[^\n]*#\}\n)?<div id="edit-order-page"[^\n]*</div>')
#: 새 묶음(dist/order-edit.css)이 이미 담고 있어 뺀 스타일.
SHEETS = ("wdc-split", "edit-embedded", "construction-only", "inline-edit")
BUNDLED = re.compile(rf"<link rel=\"stylesheet\" href=\"\{{\{{ asset_url\('css/\w+/(?:erp|foms)-(?:{'|'.join(SHEETS)})\.css'\) \}}\}}\">\n")
#: 우리말로 다시 적은 설명.
SHELL_NOTE = (
    re.compile(r"\{# Mobile v2 cohort:.*?#\}", re.S),
    re.compile(r"\{# 새 휴대폰 화면을 쓰는 직원에게는[^\n]*#\}"),
)


def _source(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def _scripts(name: str, time: str | None) -> str:
    """화면 맨 아래 스크립트 자리를 그린다. 주문서 스크립트 묶음과 본문은 다른 시험이 본다."""
    block = _source(name).split("{% block scripts %}")[1].split("{% endblock %}")[0]
    block = re.sub(r"\{% include [^%]*%\}", "", block)
    order = SimpleNamespace(id=1, measurement_time=time)
    with app.test_request_context("/edit/1"):
        return app.jinja_env.from_string(block).render(order=order, use_direct_upload=True)


PAGE_SHEET = """<link rel="stylesheet" href="{{ asset_url('dist/order-edit-page.css') }}">\n"""


def test_only_the_scripts_left_the_template() -> None:
    old, taken = MOVED.subn("<자리>", _source(OLD))
    new, put = LEFT.subn("<자리>", _source(NEW))
    assert new.count(PAGE_SHEET) == 1
    new = new.replace(PAGE_SHEET, "")
    old, dropped = BUNDLED.subn("", old)
    assert (taken, put, dropped, len(BUNDLED.findall(new))) == (1, 1, len(SHEETS), 0)
    old, old_note = SHELL_NOTE[0].subn("<설명>", old)
    new, new_note = SHELL_NOTE[1].subn("<설명>", new)
    assert (old_note, new_note) == (1, 1)
    assert new.replace("order_edit/", "orders/partials/") == old


def test_dropped_style_stays_in_the_head() -> None:
    """옛 화면이 머리에서 싣던 스타일은 새 화면도 머리에서 싣는다. 옆 칸 조각은 머리가 없어 맨 위에서 싣는다."""
    head = re.search(r"{% block styles %}(.*?){% endblock %}", _source(NEW), re.S)
    assert head and PAGE_SHEET in head[1]
    assert PAGE_SHEET in _source("order_edit/foms_order_detail_fragment.html").split("<div")[0]
    main = (TEMPLATES.parent / "frontend/order_edit/page.css").read_text(encoding="utf-8")
    assert all(f"-{sheet}.css';" in main for sheet in SHEETS)


def test_template_keeps_no_script_or_inline_style() -> None:
    assert not re.search(r"<script|\sstyle=|\son[a-z]+=", _source(NEW))


@pytest.mark.parametrize("time", ["오전", "오후", "종일", "14:30", "", None, "<b>'\""])
def test_page_hands_over_the_saved_time(time: str | None) -> None:
    old = re.search(r'const currentTime = "([^\n]*)";', _scripts(OLD, time))
    new = re.search(r'id="edit-order-page" class="d-none" data-measurement-time="([^\n]*)"></div>', _scripts(NEW, time))
    assert old and new
    assert unescape(new[1]) == unescape(old[1]) == str(time)


def test_the_rest_draws_the_same() -> None:
    old = MOVED.sub("<자리>", _scripts(OLD, "오전"))
    assert LEFT.sub("<자리>", _scripts(NEW, "오전")).strip() == old.strip()


def test_upload_way_is_still_on_the_page() -> None:
    """걷어 낸 USE_DIRECT_UPLOAD 는 본문의 #erp-order-config 에서 읽는다."""
    given = "data-use-direct-upload=\"{{ 'true' if use_direct_upload else 'false' }}\""
    assert given in _source("order_edit/edit_order_body.html")
