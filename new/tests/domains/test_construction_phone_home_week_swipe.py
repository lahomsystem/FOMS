"""폰 시공 첫 화면 — 위 날짜 바를 빼고 주간 띠를 좌우로 밀어 주를 바꾸며, 오늘이 아닌 날엔 [오늘] 단추(시안 weekcal 가, 2026-12-13).

도우미와 자료 틀은 test_item_construction_screens.py 것을 그대로 쓴다.
"""
from __future__ import annotations

from pathlib import Path

from tests.domains.test_item_construction_screens import (  # noqa: F401 — _env 는 autouse fixture
    URL,
    _PHONE,
    _PHONE_UA,
    _cookies,
    _d,
    _env,
    _login,
)

ROOT = Path(__file__).resolve().parents[2]


def _home(client, monkeypatch, query: str = "") -> str:
    user = _login(client)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    _cookies(client, _PHONE)
    return client.get(URL + query, headers=_PHONE_UA).get_data(as_text=True)


def test_today_has_no_date_bar_and_no_today_button(client, monkeypatch) -> None:
    body = _home(client, monkeypatch)
    assert 'class="fld-home"' in body
    assert "fld-week__head" not in body and "이번 주" not in body  # 위 날짜 바(12월 7일 ~ 13일 이번 주)는 없다
    assert "data-fld-week " in body or "data-fld-week>" in body or 'data-fld-week aria' in body
    assert "data-fld-week-prev" in body and "data-fld-week-next" in body  # 밀기가 누를 숨긴 링크
    assert "data-fld-today" not in body  # 오늘을 보고 있으면 [오늘] 단추가 없다
    nav = body[body.index('class="fld-week"'):body.index("</nav>", body.index('class="fld-week"'))]
    assert nav.count('class="fld-week__page"') == 3  # 밀면 옆 주가 따라 들어온다
    assert nav.count('aria-hidden="true">') >= 2 and nav.count("fld-week__day--selected") == 1


def test_other_day_shows_today_button_linking_today(client, monkeypatch) -> None:
    body = _home(client, monkeypatch, "?date=" + _d(9))
    assert "data-fld-today" in body
    start = body.index("data-fld-today")
    tag = body[body.rindex("<a", 0, start):body.index("</a>", start)]
    assert "date=" + _d(0) in tag and "오늘" in tag and 'aria-label="오늘로 돌아가기"' in tag
    row = body[body.index('class="fld-dayrow"'):]
    assert row.index("fld-dayrow__title") < row.index("fld-dayrow__count") < row.index("data-fld-today")


def test_week_swipe_script_contract() -> None:
    js = (ROOT / "static/js/construction/foms-field-home.js").read_text(encoding="utf-8")
    assert "WEEK_SWIPE_PX = 60" in js and "LEAVE_MS = 220" in js
    assert "[data-fld-week-prev]" in js and "[data-fld-week-next]" in js
    assert "d.dx > 0 ? '[data-fld-week-prev]'" in js  # 오른쪽으로 밀면 지난 주
    assert "swallowClickUntil" in js  # 민 뒤의 누름은 날짜 링크로 안 간다
    css = (ROOT / "static/css/components/foms-field-construction.css").read_text(encoding="utf-8")
    assert "touch-action: pan-y" in css and ".fld-week.is-leaving .fld-week__track" in css
    # 띠 칸 = 시안 Main.dc.html 145~151줄(높이 76 · 숫자 20px 800 · 고른 날 #6c5ce7)
    assert "height: 76px" in css and "font-size: calc(20px * var(--foms-fs, 1))" in css and "background: #6c5ce7" in css
    assert ".fld-week__head" not in css
    assert "border: 1px solid #d9d2f5" in css and "border-radius: 15px" in css  # [오늘] 단추 = 시안 그대로
