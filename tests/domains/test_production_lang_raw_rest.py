"""생산 화면 영어 보기 — 사람이 적은 글 표지('남은 공정' · '바뀐 것' · '찾기' · '불량' 탭 · 작업 시트, 설계서 §2-2 · test_production_lang_raw 꼴).

불량 사유 낱말(파손 · 기타 · 자재 불량 · 가공 오류)을 손님 이름 · 품목 · 색 · 영업 담당 · 보류 사유 · 주소 · 특이사항 · 불량 메모 · 바뀐 것 메모로 넣은
주문을 영어 화면에 그리면: 그 글은 표지(translate="no") 안에 한글로 남고, 표지 밖에는 사람 글이 문장 자리로 든 것(보류 사유 "On hold · 파손")만
한글로 남는다. 같은 낱말이 우리 글 자리(불량 사유 칩 · 사유 표)에서는 영어다. 한글 계정은 표지가 없다(마크업 그대로).
되돌리면 실패: 표지를 빼면 화면 글 바꾸기(tr_html · FomsProdLang.tree)가 사람 글을 영어로 바꿀 수 있다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production import lang
from foms.services.production.defect_board import SWITCH_ENV as BOARD_SWITCH
from foms.services.production.defect_board_read import kst_day_start_utc
from models import Order, OrderEvent
from tests.domains.test_production_defect_board_resolve import _defect
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_lang_date import HOME, _get, _set_lang
from tests.domains.test_production_lang_raw import _order as _raw_order, _Split
from tests.support.production_open_sheet import SHEET
from tests.support.production_part_claim_seed import make_user

HANGUL = re.compile(r"[가-힣]+")
REASONS = {"파손", "기타", "자재", "불량", "가공", "오류"}


@pytest.fixture
def human(client, cohort, monkeypatch):  # noqa: F811
    monkeypatch.setenv(BOARD_SWITCH, "on")
    lead = make_user("박반장", lead=True)
    plain = _raw_order("파손", "기타", "자재 불량", "가공 오류")
    held = _raw_order("기타", "파손", "가공 오류", "자재 불량", hold="파손")
    for seed, note in ((plain, "자재 불량"), (held, "기타")):
        order = db_session.get(Order, seed.id)
        sd = dict(order.structured_data)
        sd.update(notes=note, site={"address_full": "파손"})
        sd["drawing_transfer_history"] = [{"action": "TRANSFER", "note": "기타", "files": [], "files_count": 0, "by_user_id": None,
                                           "by_user_name": "가공 오류", "changed": {"replaced": [1]},
                                           "transferred_at": (now_utc_naive() - datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")}]
        order.structured_data, order.address = sd, "파손"
        db_session.add(OrderEvent(order_id=order.id, event_type="CUSTOMER_CONFIRMED", payload={"from": "CONFIRM", "to": "PRODUCTION"},
                                  created_at=now_utc_naive() - datetime.timedelta(days=15)))
    db_session.commit()
    base = kst_day_start_utc(get_today_kst())
    _defect(plain.id, base + datetime.timedelta(hours=2), reason="파손", memo="기타", reported_by_name="가공 오류")
    return lead, plain, held


def _split_from(html: str, start_marker: str, end_marker: str) -> tuple[str, str]:
    start = html.index(start_marker)
    body = html[start:html.index(end_marker, start)]
    # 출고 패킹 칸(출고 쪽 공용 조각 — 이번 범위 밖, 작업 시트에 있으면 그 단추 · 서랍 통째 뺀다)
    body = re.sub(r'<button type="button" class="foms-prod-page__btn foms-pk-prod".*?foms-packing\.js[^>]*></script>', " ", body, flags=re.S)
    p = _Split()
    p.feed(body)
    return " ".join(p.inside), " ".join(p.outside)


@pytest.mark.parametrize("tab", ["steps", "changes", "all", "defects"])
def test_english_tabs_keep_human_words_inside_markers(client, human, monkeypatch, tab):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, _plain, _held = human
    _set_lang(lead.id, "en")
    html = _get(client, lead, url=f"{HOME}?tab={tab}")
    inside, outside = _split_from(html, '<section class="foms-prod-home', "</main>")
    left = set(HANGUL.findall(outside)) - {"한"}
    # 문장 자리로 든 사람 글만 밖에 남는다: 보류 사유 '파손'("On hold · 파손") · 불량 줄 알린 사람 머리 '가공 오류'는 표지 안
    assert left <= {"파손"} if tab == "steps" else left == set(), (tab, left)
    assert REASONS & set(HANGUL.findall(inside)), tab  # 사람 글은 표지 안에 한글로
    if tab == "defects":
        assert '<span class="fdf-tag is-break">Damage</span>' in html  # 대조군: 같은 낱말이 우리 글 자리(사유 표)에서는 영어
    if tab == "steps":
        assert 'data-foms-sheet-defect-reason="파손">Damage</button>' in html or 'data-foms-defect-open' in html


def test_english_sheet_keeps_human_words_inside_markers(client, human, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, plain, held = human
    _set_lang(lead.id, "en")
    for seed in (plain, held):
        html = _get(client, lead, url=f"{SHEET}/{seed.id}")
        inside, outside = _split_from(html, '<section class="foms-prod-page"', "tablet-domain-sheets.js")

        assert set(HANGUL.findall(outside)) - {"한"} == set(), set(HANGUL.findall(outside))
        assert {"파손", "기타"} <= set(HANGUL.findall(inside))
        assert 'data-foms-sheet-defect-reason="파손">Damage</button>' in html or "data-foms-defect-open" in html


def test_korean_account_has_no_markers(client, human, monkeypatch):
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    lead, plain, _held = human
    for url in (f"{HOME}?tab=steps", f"{HOME}?tab=changes", f"{HOME}?tab=all", f"{HOME}?tab=defects", f"{SHEET}/{plain.id}"):
        assert 'translate="no"' not in _get(client, lead, url=url), url
