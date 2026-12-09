"""설치 시공비 — 분류를 '이름 + 높이'로(12-10 사장님 결정, 설계서 §5.1.3 · §5.2.2).

- 이름으로 붙박이장인데 높이가 1500 이하면 하프장, 넘거나 높이를 모르면 붙박이장 그대로.
- 높이는 규격 줄(``spec_rows[].spec_height`` · ``h``) 가운데 가장 큰 값, 줄에서 못 읽으면 품목 ``spec_height``.
- 담당자가 정한 분류(``CategoryPick``)는 높이로 바꾸지 않는다.
- 설정 ``height_rules`` 는 처음 값이 있고, 모양이 틀리면 저장을 거절한다.
- 마감한 달은 높이 · 조건이 바뀌어도 숫자가 그대로다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.installer_pay import settings as ips
from foms.services.installer_pay.classify import height_category
from foms.services.installer_pay.item_picks import CategoryPick
from foms.services.installer_pay.lines import build_lines
from foms.services.installer_pay.order_input import item_height_mm, order_from_structured
from models import Order
from tests.domains._installer_pay_support import CONFIG, D, M, ROSTER, calc, it, lines_of, od
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — ctx · fakes 는 준비물
    RATE,
    URL,
    _check_all,
    _close,
    _view,
    ctx,
    fakes,
    settings_payload,
)


def _category(height_mm, *, name="붙박이장", config=CONFIG):
    c = calc([od(1, it("1", 3, name=name, height_mm=height_mm))], config=config)
    (line,) = lines_of(c)
    return line


# --------------------------------------------------------------------------- #
# 분류
# --------------------------------------------------------------------------- #
def test_built_in_at_1400_is_half_cabinet_with_half_rate():
    line = _category(1400)
    assert line.category == "하프장"
    assert line.unit_price == CONFIG["price_versions"][0]["rates"]["하프장"]


@pytest.mark.parametrize("height, expected", [(1500, "하프장"), (1501, "붙박이장"), (1600, "붙박이장"),
                                              (None, "붙박이장")])
def test_height_boundary_and_missing_height(height, expected):
    assert _category(height).category == expected


def test_height_rule_only_touches_its_from_category():
    assert _category(1000, name="하프장").category == "하프장"
    assert height_category("상부장", 1000) == "상부장"
    assert height_category(None, 1000) is None


def test_rules_come_from_config_and_empty_rules_turn_it_off():
    off = {**CONFIG, "height_rules": []}
    assert _category(1400, config=off).category == "붙박이장"
    custom = {**CONFIG, "height_rules": [{"from": "붙박이장", "to": "하프장", "max_height": 1200}]}
    assert _category(1300, config=custom).category == "붙박이장"
    assert _category(1200, config=custom).category == "하프장"


def test_category_pick_is_not_changed_by_height():
    item = it("1", 3, name="맞춤 가구", height_mm=1400)   # 이름 규칙에 없는 이름 — 담당자가 붙박이장으로 정함
    pick = CategoryPick(day=D, order_id=1, item_ref="1", category="붙박이장")
    result = build_lines(M, [od(1, item)], roster=ROSTER, config=CONFIG, category_picks=[pick])
    (line,) = result.product_lines
    assert line.category == "붙박이장"


# --------------------------------------------------------------------------- #
# 높이 읽기
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("item, expected", [
    ({"spec_rows": [{"spec_height": "1400"}, {"h": "1600"}, {"spec_height": ""}]}, 1600),
    ({"spec_rows": [{"spec_height": 1450.4}, {"spec_height": "1,200"}]}, 1450),
    ({"spec_rows": [{"spec_height": "약 1400"}], "spec_height": "2300"}, 2300),   # 줄에서 못 읽으면 품목 칸
    ({"spec_height": " 2300 "}, 2300),
    ({"spec_rows": [{"spec_height": "높음"}]}, None),
    ({"spec_rows": [{"spec_height": True}, {"spec_height": "0"}, {"spec_height": "-5"}]}, None),
    ({"spec_height": ""}, None),
    ({}, None),
    ("문자열", None),
])
def test_item_height_mm(item, expected):
    assert item_height_mm(item) == expected


def test_order_from_structured_fills_largest_spec_row_height():
    sd = {"items": [{"product_name": "붙박이장",
                     "spec_rows": [{"spec_width": "1000", "spec_height": "1400"},
                                   {"spec_width": "1000", "spec_height": "1450"}]},
                    {"product_name": "붙박이장"}],
          "schedule": {"construction": {"date": D}}}
    order = order_from_structured(1, sd, units_of=lambda item: 3, workers_of=lambda item: (("김일",), True))
    assert [x.height_mm for x in order.items] == [1450, None]


# --------------------------------------------------------------------------- #
# 설정
# --------------------------------------------------------------------------- #
def test_default_settings_have_the_built_in_height_rule(app):
    _version, value = ips.load_settings(db_session)
    assert value["height_rules"] == [{"from": "붙박이장", "to": "하프장", "max_height": 1500}]


def test_height_rules_are_saved_and_kept_when_missing(app):
    rules = [{"from": "붙박이장", "to": "하프장", "max_height": "1300"}]
    _v, saved = ips.save_settings(db_session, {"height_rules": rules}, base_version=0, actor_user_id=1)
    db_session.commit()
    assert saved["height_rules"] == [{"from": "붙박이장", "to": "하프장", "max_height": 1300}]
    _v, saved = ips.save_settings(db_session, {}, base_version=1, actor_user_id=1)   # 칸이 없으면 처음 값
    db_session.commit()
    assert saved["height_rules"][0]["max_height"] == 1500


@pytest.mark.parametrize("rules", [
    [{"from": "붙박이장", "to": "하프장", "max_height": 0}],
    [{"from": "붙박이장", "to": "하프장", "max_height": 5001}],
    [{"from": "붙박이장", "to": "하프장", "max_height": 1.5}],
    [{"from": "붙박이장", "to": "하프장", "max_height": True}],
    [{"from": "붙박이장", "to": "하프장", "max_height": "높이"}],
    [{"from": "붙박이장", "to": "붙박이장", "max_height": 1500}],
    [{"from": "", "to": "하프장", "max_height": 1500}],
    [{"from": "붙박이장", "to": "하프장", "max_height": 1500}, {"from": "붙박이장", "to": "상부장", "max_height": 900}],
    "문자열",
])
def test_bad_height_rules_are_rejected(app, rules):
    with pytest.raises(ips.InstallerPaySettingsError):
        ips.save_settings(db_session, {"height_rules": rules}, base_version=0, actor_user_id=1)
    assert ips.load_settings(db_session)[0] == 0


# --------------------------------------------------------------------------- #
# 마감한 달은 그대로
# --------------------------------------------------------------------------- #
def _categories(view, worker="가가"):
    person = next(p for p in view["people"] if p["worker_key"] == worker)
    return [ln["category"] for d in person["days"] for ln in d["lines"]]


def _set_height(order_id, height):
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["items"][0]["spec_height"] = height
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_closed_month_keeps_category_after_height_and_rule_change(ctx):
    client = ctx.client
    payload = settings_payload(user_id=ctx.user.id)
    payload["price_versions"][0]["rates"]["하프장"] = RATE * 2
    assert client.put(f"{URL}/settings", json={"base_version": 1, "settings": payload}).status_code == 200
    assert _categories(_view(client)) == ["붙박이장"]
    _set_height(ctx.orders[0], "1400")
    open_view = _view(client)
    assert _categories(open_view) == ["하프장"]   # 열린 달은 곧바로 다시 셈한다
    _check_all(client)
    assert _close(client).status_code == 201
    closed = _view(client)

    _set_height(ctx.orders[0], "2000")
    payload["height_rules"] = []
    assert client.put(f"{URL}/settings", json={"base_version": 2, "settings": payload}).status_code == 200
    again = _view(client)
    assert again["closed"] is True and _categories(again) == ["하프장"]
    assert again["summary"] == closed["summary"]
    assert [(p["worker_key"], p["total"]) for p in again["people"]] == \
           [(p["worker_key"], p["total"]) for p in open_view["people"]]
