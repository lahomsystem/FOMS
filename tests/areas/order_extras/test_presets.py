"""추가 항목 프리셋: 고르기는 직원 누구나, 만들고 지우기는 관리자만."""

from __future__ import annotations

import pytest

from db import db_session
from foms.areas.order_extras.service.presets import MAX_PRESETS, PresetError, clean_presets
from models import User
from tests.security.partner_fixtures import _client, _user, world  # noqa: F401 — 불러오면 쓸 수 있다
from tests.support.policy_fixtures import policy_on  # noqa: F401 — 불러오면 쓸 수 있다

URL = "/api/order-extras/presets"
ITEM = {"label": "운임비", "amount": 50000}


def _as(app, user_id):
    return _client(app, db_session.get(User, user_id))


def test_admin_saves_and_staff_picks(app, world, policy_on):  # noqa: F811 — 위에서 불러온 준비를 받는다
    admin = _as(app, world["admin"])
    first = admin.get(URL).get_json()["data"]
    assert first["items"] == []
    assert first["can_edit"] is True
    saved = admin.post(URL, json={"items": [ITEM], "version": first["version"]})
    assert saved.status_code == 200, saved.get_json()
    seen = _as(app, world["staff"]).get(URL).get_json()["data"]
    assert seen["items"] == [ITEM]
    assert seen["can_edit"] is False
    assert seen["version"] == saved.get_json()["data"]["version"]


@pytest.mark.parametrize("role", ["STAFF", "MANAGER"])
def test_others_cannot_save(app, world, role):  # noqa: F811 — 위에서 불러온 준비를 받는다
    client = _as(app, _user(role=role).id)
    assert client.post(URL, json={"items": [ITEM], "version": 0}).status_code == 403
    assert client.get(URL).get_json()["data"]["items"] == []


def test_partner_and_stranger_are_kept_out(app, world):  # noqa: F811 — 위에서 불러온 준비를 받는다
    assert _as(app, world["partner_a"]).post(URL, json={"items": [ITEM], "version": 0}).status_code in (302, 401, 403)
    stranger = app.test_client()
    assert stranger.get(URL).status_code in (302, 401)
    assert stranger.post(URL, json={"items": [ITEM], "version": 0}).status_code in (302, 401)


def test_late_save_does_not_wipe_the_other_admins_list(app, world):  # noqa: F811 — 위에서 불러온 준비를 받는다
    admin = _as(app, world["admin"])
    version = admin.get(URL).get_json()["data"]["version"]
    assert admin.post(URL, json={"items": [ITEM], "version": version}).status_code == 200
    late = admin.post(URL, json={"items": [], "version": version})
    assert late.status_code == 409
    assert admin.get(URL).get_json()["data"]["items"] == [ITEM]


def test_label_never_breaks_the_saved_line():
    assert clean_presets([{"label": " 운임비 :\n지방 ", "amount": 0}]) == [{"label": "운임비 지방", "amount": 0}]
    assert clean_presets([ITEM, dict(ITEM)]) == [ITEM]


@pytest.mark.parametrize("raw", [
    None, ["글"], [{"label": " "}], [{"label": "가" * 41}], [{"label": "가", "amount": -1}], [{"label": "가", "amount": "5"}],
    [{"label": "가", "amount": True}], [{"label": f"항목{n}"} for n in range(MAX_PRESETS + 1)],
])
def test_bad_list_is_refused(raw):
    with pytest.raises(PresetError):
        clean_presets(raw)


@pytest.mark.parametrize(("mobile", "starts_hidden"), [(False, False), (True, True)])
def test_new_order_on_pc_shows_the_row_before_any_price(app, mobile, starts_hidden):
    """PC 는 출고가가 0원인 새 주문에서도 첫 줄이 보인다. 그 아래 [프리셋]과 [+ 추가]도 처음부터 보여야 한다."""
    html = app.jinja_env.get_template("order_extras/extra_items.html").render(mobile=mobile)
    opening = html[html.index('<div id="erp-extra-items"'):].split(">", 1)[0]
    assert opening.endswith(" hidden") is starts_hidden
