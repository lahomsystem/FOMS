"""생산 도면 펜 기록 — 스위치 꺼짐 화면(test_production_pen_record_screen 에서 나눔, 2026-12-22 500줄 문턱).

스위치가 꺼지면 새 마크업 · 새 CSS/JS 태그가 0 이고, 도면 보기 머리 줄 · 아래 줄이 바탕 커밋(881aca26c)과 한 글자도 같다.
"""
from __future__ import annotations

from flask import url_for

from foms.services.production import pen_record
from tests.domains.test_production_pen_record_screen import (  # noqa: F401 — cohort 는 fixture
    BASE_VIEWER, NEW_MARKERS, _fake_server, _home, _seed, _sheet_note, _stable, cohort,
)
from tests.support.asset_urls import hashed_asset_ref


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 — 지금과 한 글자도 같다
# --------------------------------------------------------------------------- #
def test_꺼짐_화면은_새_마크업_0_이고_도면_보기가_바탕과_같다(client, cohort, monkeypatch) -> None:
    monkeypatch.delenv(pen_record.SWITCH_ENV, raising=False)
    _seed(client)
    plain = _home(client)
    _fake_server(monkeypatch)  # 서버가 note 를 실어도 스위치가 꺼지면 화면은 그대로
    noted = _home(client)
    assert BASE_VIEWER in plain and BASE_VIEWER in noted
    for marker in NEW_MARKERS:
        assert marker not in plain and marker not in noted, marker
    assert _stable(plain) == _stable(noted)
    # 보기 · 확대 JS 는 켬 · 꺼짐 같은 파일(2026-11-29 아래 줄 [크게] · [도면 수정 요청] — test_production_viewer_bottom_1129)
    assert hashed_asset_ref("js/production/foms-production-parts-viewer.js") in plain
    assert hashed_asset_ref("js/production/foms-production-parts-zoom.js") in plain


def test_꺼짐_작업_시트도_딱지_0(client, cohort, monkeypatch, app) -> None:
    monkeypatch.delenv(pen_record.SWITCH_ENV, raising=False)
    seed = _seed(client)
    with app.test_request_context():
        url = url_for("erp_production_page.erp_production_sheet_page", order_id=seed.id)
    plain = client.get(url).get_data(as_text=True)
    _sheet_note(monkeypatch)
    noted = client.get(url).get_data(as_text=True)
    assert 'data-foms-sheet-dwg-th="0"' in plain
    for marker in NEW_MARKERS:
        assert marker not in noted, marker
    assert _stable(plain) == _stable(noted)
