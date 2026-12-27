"""주문 고치기 화면에서 예전 주문서의 스크립트를 걷어 낸 뒤에도 나머지가 옛 화면과 같은지 본다."""

from __future__ import annotations

import re
from html import unescape
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import render_template

from app import app

TEMPLATES = Path(__file__).resolve().parents[3] / "templates"
OLD = "orders/edit_order.html"
NEW = "order_edit/edit_order.html"
#: 옛 첫 스크립트에서 파일로 옮긴 앞 절반.
MOVED = re.compile(r"<script>\s*var USE_DIRECT_UPLOAD.*?(?=\n *// 계산기 탭: 매칭된 견적 로드)", re.S)
#: 그 자리에 새로 둔 표시와, 뒤 절반을 여는 줄.
LEFT = re.compile(r'(?:\{#[^\n]*#\}\n)?<div id="edit-order-page"[^\n]*</div>\n<script>\n[^\n]*DOMContentLoaded[^\n]*', re.S)


def _source(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


def _scripts(name: str, time: str | None) -> str:
    """화면 맨 아래 스크립트 자리를 그린다. 주문서 스크립트 묶음과 본문은 다른 시험이 본다."""
    block = _source(name).split("{% block scripts %}")[1].split("{% endblock %}")[0]
    block = re.sub(r"\{% include [^%]*%\}", "", block)
    order = SimpleNamespace(id=1, measurement_time=time)
    with app.test_request_context("/edit/1"):
        return app.jinja_env.from_string(block).render(order=order, use_direct_upload=True)


def test_only_the_front_half_left_the_template() -> None:
    old, taken = MOVED.subn("<자리>", _source(OLD))
    new, put = LEFT.subn("<자리>", _source(NEW))
    assert (taken, put) == (1, 1)
    assert new.replace("order_edit/", "orders/partials/") == old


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
