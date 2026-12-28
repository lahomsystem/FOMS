"""foms/core 의 회사 값이 옛 상수와 같고, 템플릿에서도 읽히는지 확인한다."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from flask import Flask, render_template_string
from jinja2 import DictLoader

from foms.api import erp_orders_structured, share
from foms.areas.as_board.routes.page import brand_marks
from foms.core import company
from foms.platform import new_areas
from foms.services import channel_as_message, kakao_alimtalk, order_draft_blank
from foms.services.brain import display as brain_display
from foms.services.cs_agent import (
    brain_prompt,
    channel_read,
    handoff_learning_gates,
    knowledge_doc,
    loop,
    report,
    send,
    state,
)
from foms.services.integrations.naver_commerce import constants as naver_constants
from foms.services.orders import estimate_defaults, initial_workflow_stage
from tests.support.as_board_paths import source as as_source
from tests.support.channel_push_paths import measure_message

_ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def _as_company(number: int) -> Iterator[None]:
    token = company.company_id.set(number)
    try:
        yield
    finally:
        company.company_id.reset(token)


def _labels() -> dict[str, str]:
    return {brand.code: brand.label for brand in company.current_company().brands}


# --- 브랜드 ------------------------------------------------------------------

def test_channel_numbers_match_the_old_table():
    brands = company.current_company().brands

    assert {brand.channel_id: brand.code for brand in brands} == channel_read.CHANNEL_BRANDS


@pytest.mark.parametrize("old_labels", [report.BRAND_LABELS, share._BRAND_LABEL], ids=["report", "share"])
def test_brand_labels_match_the_old_tables(old_labels):
    assert _labels() == old_labels


def test_brand_labels_match_the_knowledge_screen_besides_the_shared_one():
    old = dict(brain_display.BRAND_LABELS)
    del old[brain_display.BRAND_COMMON]

    assert _labels() == old


def test_brand_codes_match_the_old_lists_in_order():
    codes = tuple(brand.code for brand in company.current_company().brands)

    assert frozenset(codes) == knowledge_doc.KNOWN_BRANDS
    assert codes == loop.BRANDS == kakao_alimtalk._BRANDS


def test_open_hours_match_the_old_table():
    brands = company.current_company().brands

    assert {brand.code: brand.open_hours for brand in brands} == state.BRAND_HOURS


def test_brand_logos_are_the_files_the_old_screens_show():
    card = as_source("templates/cs/partials/as_card_macros.html")
    marks = {}
    if "brand.logo_url" in card:  # 새 화면은 브랜드 표에서 만든 주소를 그대로 싣는다
        with Flask("logos", static_folder=str(_ROOT / "static")).test_request_context():
            marks = {mark["code"]: mark["logo_url"] for mark in brand_marks()}
    for brand in company.current_company().brands:
        assert (_ROOT / "static" / brand.logo).is_file()
        assert f"filename='{brand.logo}'" in card or marks.get(brand.code) == f"/static/{brand.logo}"


def test_ai_brand_is_one_of_the_brands_and_matches_the_old_names():
    now = company.current_company()
    ai = now.ai_brand

    assert any(ai is brand for brand in now.brands)
    assert {ai.code: ai.label} == brain_prompt.ENABLED_BRANDS
    assert ai.label == send.SEND_BOT_NAME
    # 이미 쌓인 DB 열쇠에는 브랜드가 소문자로 들어 있다
    assert handoff_learning_gates.CARD_PREFIX.split("/")[1].split("-")[0] == ai.code.lower()


# --- 발주사 · 화면 이름 -------------------------------------------------------

@pytest.mark.parametrize("old_name", [
    naver_constants.DEFAULT_ORDERER_NAME,
    order_draft_blank._DEFAULT_ORDERER,
    kakao_alimtalk._DEFAULT_ORDERER,
    channel_as_message._DEFAULT_ORDERER,
    measure_message._DEFAULT_ORDERER,
], ids=["naver", "draft", "alimtalk", "as_message", "measure_message"])
def test_default_orderer_matches_the_old_constants(old_name):
    assert company.current_company().default_orderer == old_name


@pytest.mark.parametrize(("suffix", "ours"), [("", True), (" 협력점", False)], ids=["same", "only-contains"])
def test_default_orderer_is_the_name_the_old_code_compares_whole(suffix, ours):
    name = company.current_company().default_orderer + suffix

    stage = initial_workflow_stage.resolve_initial_workflow_stage(orderer=name)
    back_to_received = erp_orders_structured._is_lahom_like_orderer({"parties": {"orderer": {"name": name}}})

    assert (stage == "RECEIVED", back_to_received) == (ours, ours)


def test_factory2_label_matches_the_old_estimate_supplier():
    assert company.current_company().factory2_label == estimate_defaults.ESTIMATE_COMPANY_INFO_FACTORY2["name"]


def test_screen_names_match_the_old_order_screen():
    """상담팀 짧은 이름은 파이썬 상수가 없어 옛 화면의 안내 글에서 읽어 온다."""
    old_screen = (_ROOT / "templates/orders/partials/erp_order_tab.html").read_text(encoding="utf-8")
    now = company.current_company()

    factory2_hint = re.search(r'title="(\S+?)은 (\S+?)·영업팀·관리자만', old_screen)
    regional_hint = re.search(r'title="지방주문은 (\S+?)·관리자만', old_screen)

    assert factory2_hint.groups() == (now.factory2_label, now.cs_team_short)
    assert regional_hint.group(1) == now.cs_team_short


# --- 템플릿에서 읽기 ----------------------------------------------------------

_PAGE = '{% from "names.html" import names %}{{ names() }}|{{ current_company().default_orderer }}'
_MACRO = "{% macro names() %}{{ current_company().factory2_label }}{% endmacro %}"


@pytest.fixture
def bare_app(monkeypatch):
    """새 구역이 하나도 없는 앱."""
    monkeypatch.setattr(new_areas, "area_names", lambda: ())
    app = Flask(__name__)
    app.jinja_env.loader = DictLoader({"names.html": _MACRO})
    new_areas.install_new_areas(app)
    return app


def test_templates_and_macros_read_the_company_of_the_moment(bare_app, monkeypatch):
    other = company.Company(
        id=2, brand_keyword="가상", brand_label="가상", other_label="일반", series_rules=(),
        sliding_model_names=(), default_orderer="가상발주", factory2_label="가상둘째")
    monkeypatch.setitem(company._COMPANIES, 2, other)
    now = company.current_company()

    with bare_app.app_context():
        first = render_template_string(_PAGE)
        with _as_company(2):
            second = render_template_string(_PAGE)

    assert first == f"{now.factory2_label}|{now.default_orderer}"
    assert second == "가상둘째|가상발주"


def test_an_unknown_company_number_stops_the_screen_too(bare_app):
    with bare_app.app_context(), _as_company(999):
        with pytest.raises(LookupError):
            company.current_company()
        with pytest.raises(LookupError):
            render_template_string(_PAGE)
