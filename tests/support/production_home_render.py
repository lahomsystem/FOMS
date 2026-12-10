"""생산 첫 화면을 실제로 그린 HTML — 틀 원문 글자 대신 그린 결과를 견주는 시험이 같이 쓴다(정리 계획 2026-12-09 §5).

틀 원문을 단언하면 한글 · 영어 갈래를 하나로 접는 정리(화면 글은 그대로)에도 시험이 깨진다. 여기서는 반장 계정(태블릿)으로
날짜 탭 · 남은 공정 탭을 한글로 그리고, 영어 화면이 필요한 시험을 위해 같은 화면을 영어로도 그린다.
쓰는 쪽은 ``from tests.support.production_home_render import cohort, home_pages, seeded  # noqa: F401`` 로 준비물을 같이 들인다.
"""
from __future__ import annotations

import pytest

from foms.services.production import lang
from foms.services.production.defect_board import EXTRA_ENV
from tests.domains.test_production_flow_read import cohort  # noqa: F401 — 준비물을 같이 내보낸다
from tests.domains.test_production_lang_date import HOME, _day, _get, _set_lang, seeded  # noqa: F401

#: 그리는 화면 — 이름 → 주소
PAGES = {"date": f"{HOME}?day=", "steps": f"{HOME}?tab=steps"}


@pytest.fixture
def home_pages(client, seeded, monkeypatch):  # noqa: F811
    """그린 화면 묶음 — ``{'ko': {...}, 'en': {...}}``. 이름은 ``date`` · ``steps`` · ``steps_extra``(불량 알리기 작은 창 스위치 켬)."""
    lead, _ids = seeded
    monkeypatch.setenv(lang.SWITCH_ENV, "on")
    out: dict[str, dict[str, str]] = {}
    for lg in (lang.KO, lang.EN):
        _set_lang(lead.id, lg)
        monkeypatch.delenv(EXTRA_ENV, raising=False)
        pages = {name: _get(client, lead, url=url) for name, url in PAGES.items()}
        monkeypatch.setenv(EXTRA_ENV, "on")
        pages["steps_extra"] = _get(client, lead, url=PAGES["steps"])
        monkeypatch.delenv(EXTRA_ENV, raising=False)
        out[lg] = pages
    _set_lang(lead.id, lang.KO)
    return out


def day_md(off: int) -> str:
    """날짜 띠의 날 글('12/11') — 준비물 주문의 시공일(``_day``)과 같은 날."""
    y, m, d = _day(off).split("-")
    return f"{int(m)}/{int(d)}"
