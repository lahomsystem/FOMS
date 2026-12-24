"""출고 조각: 마우스 PC 에는 터치 전용 표면(위 줄 · 잔여 자수 띠 · 하루치 출고표)을 싣지 않는다(2026-12-10).

세 표면은 CSS 가 ``(pointer: coarse)`` 가로 태블릿에서만 보이게 하고 그 밖에서는 늘 숨긴다. 마우스 PC(``foms_ptr=fine``)가
받아도 화면에 안 나오는 글이라 그리지 않는다 — 스테이징 출고 조각 전송 크기 13,735B(예산 12,300B)를 줄인 고침.
태블릿 · 쿠키 없음(모름)은 지금처럼 다 그린다. 이름은 모두 지어낸 값이다.

되돌리면 실패: 마우스 PC 조각에 세 표면이 다시 실림 · 태블릿이나 쿠키 없는 요청에서 하나라도 빠짐 · PC 표가 이름판 자료를 잃음.
"""
from __future__ import annotations

import pytest

from tests.domains.test_shipment_load_split_screens import _fragment, _login, _order

PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
TOUCH_ONLY = ('class="foms-ship-pcbar"', 'id="foms-ship-cap-strip"', 'class="foms-tablet-shipgrid-wrap')


def test_mouse_pc_fragment_skips_touch_only_surfaces(client, monkeypatch):
    _login(client, monkeypatch, username="ptr-pc")
    oid = _order("가짜피씨", f2=False)
    html = _fragment(client, PC)
    for token in TOUCH_ONLY:
        assert token not in html, token
    assert f'id="shipment-row-{oid}"' in html  # PC 표는 그대로
    assert "data-ship-people=" in html  # PC 표 이름판 자료(tablet-ship-assign.js 가 읽는다)


@pytest.mark.parametrize("cookies", [TABLET, {}])
def test_touch_or_unknown_pointer_keeps_touch_surfaces(client, monkeypatch, cookies):
    _login(client, monkeypatch, username=f"ptr-{cookies.get('foms_ptr', 'none')}")
    _order("가짜태블릿", f2=False)
    html = _fragment(client, cookies)
    for token in TOUCH_ONLY:
        assert token in html, token
