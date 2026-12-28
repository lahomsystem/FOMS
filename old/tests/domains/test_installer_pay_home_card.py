"""시공 홈 '받으실 돈' 칸(설계서 2026-12-19 §3.6) — 계정이 붙은 기사님에게만 보이고, 셈이 터져도 홈은 200."""
from __future__ import annotations

from db import db_session
from foms.services.installer_pay import home_card as construction_home_card  # 시공 홈이 부르는 칸
from tests.support.crew_pay_paths import SETTINGS_KEY, home_card
from models import SystemSetting
from tests.domains.test_item_construction_screens import _env  # noqa: F401 — autouse fixture

CARD = {"label": "12월 지금까지 받으실 돈", "net": "1,234,000", "badge": {"kind": "wait", "text": "셈하는 중"}}


def _link(user_id: int | None) -> None:
    workers = [{"name": "홍길동", "aliases": [], "tax_type": None, "user_id": user_id}]
    db_session.add(SystemSetting(setting_key=SETTINGS_KEY, setting_value={"workers": workers, "phone_level": "all"}, version=1))
    db_session.commit()


def _spy(monkeypatch, result=CARD, boom=False) -> list[int]:
    calls: list[int] = []

    def fake(db, user_id, name):
        calls.append(user_id)
        if boom:
            raise RuntimeError("셈 실패")
        return result

    monkeypatch.setattr(construction_home_card, "_card", fake)
    return calls


def _home_with(client, monkeypatch, *, linked: bool) -> str:
    from tests.domains.test_item_construction_screens import _login
    user = _login(client, role="STAFF", team="CONSTRUCTION")
    _link(user.id if linked else user.id + 999)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    from tests.domains.test_item_construction_screens import _PHONE, _PHONE_UA, URL, _cookies
    _cookies(client, _PHONE)
    res = client.get(URL, headers=_PHONE_UA)
    assert res.status_code == 200
    return res.get_data(as_text=True)


def test_계정이_붙은_기사님_홈에는_칸이_있고_내_시공비로_간다(client, monkeypatch) -> None:
    _spy(monkeypatch)
    html = _home_with(client, monkeypatch, linked=True)
    assert 'class="fld-paycard"' in html and 'href="/erp/my-installer-pay"' in html
    assert "12월 지금까지 받으실 돈" in html and "1,234,000원" in html and "셈하는 중" in html
    assert html.index("전체 목록으로 보기") < html.index("fld-paycard") < html.index("fld-listlink--dayoff")


def test_계정이_안_붙은_사람은_칸도_셈도_없다(client, monkeypatch) -> None:
    calls = _spy(monkeypatch)
    html = _home_with(client, monkeypatch, linked=False)
    assert 'class="fld-paycard"' not in html and "전체 목록으로 보기" in html
    assert calls == []   # view 를 아예 계산하지 않는다


def test_셈이_예외를_내도_홈은_200이고_칸만_숨는다(client, monkeypatch) -> None:
    calls = _spy(monkeypatch, boom=True)
    html = _home_with(client, monkeypatch, linked=True)   # _home_with 안에서 200 확인
    assert calls and 'class="fld-paycard"' not in html and "전체 목록으로 보기" in html


def test_이번_달_일이_없는_기사님도_칸이_0원으로_보인다(client, monkeypatch) -> None:
    from tests.support.crew_pay_paths import phone_view
    monkeypatch.setattr(phone_view, "_live_person", lambda db, month, keys: None)
    from tests.domains.test_item_construction_screens import _login
    user = _login(client, role="STAFF", team="CONSTRUCTION")
    _link(user.id)
    card = home_card.home_pay_card(db_session, user)
    assert card is not None and card["net"] == "0"
    assert card["label"].endswith("지금까지 받으실 돈") and card["badge"] == {"kind": "wait", "text": "셈하는 중"}
