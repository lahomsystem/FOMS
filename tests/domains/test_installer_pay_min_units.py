"""설치 시공비 — 하루 최소 자수(단가표 판마다) · 추가 항목 단위 · 옛 이름 지키기(설계서 §5.2.2, 2026-12-10).

- 판마다 ``min_day_units`` 가 다르면 그날 쓰는 판의 값으로 채운다. 값이 없는 판은 5.
- 설정 저장: 0.5자 단위 0.5~20 만 받는다. 추가 항목 ``unit`` 은 비우면 '건', 10자까지.
- 기사님 옛 이름(aliases)은 화면 칸이 없어도 저장하면 그대로 남는다.
저장소가 공개라 단가 숫자는 모두 지어낸 값이다.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

from db import db_session
from foms.services.installer_pay import settings as ips
from foms.services.installer_pay.days import DEFAULT_MIN_DAY_UNITS, day_min_units
from foms.services.installer_pay.statements import add_filled_units
from tests.domains._installer_pay_support import CONFIG, calc, day_of, it, od

EARLY, LATE = "2026-12-01", "2026-12-03"


def _two_versions(late_min) -> dict:
    """12-02 부터 하루 최소 자수만 다른 판을 하나 더 둔 설정."""
    first = CONFIG["price_versions"][0]
    return {**CONFIG, "price_versions": [first, {**first, "effective_date": "2026-12-02", "min_day_units": late_min}]}


def test_each_version_fills_up_to_its_own_minimum():
    config = _two_versions(3)
    assert day_min_units(config, EARLY) == Fraction(DEFAULT_MIN_DAY_UNITS)   # 값이 없는 판은 5
    assert day_min_units(config, LATE) == Fraction(3)
    c = calc([od(1, it("a", 2, dates=(EARLY,))), od(2, it("b", 2, dates=(LATE,)))], config=config)
    early, late = day_of(c, "김일", EARLY), day_of(c, "김일", LATE)
    assert (early.min_units, early.fill) == (Fraction(5), 30_000)   # (5 - 2) × 지어낸 단가 10,000
    assert (late.min_units, late.fill) == (Fraction(3), 10_000)     # (3 - 2) × 10,000
    c = calc([od(1, it("a", 3, dates=(LATE,)))], config=config)
    assert day_of(c, "김일", LATE).fill is None                     # 3자를 채웠으니 채움 없음


def test_half_unit_minimum():
    c = calc([od(1, it("a", 4, dates=(LATE,)))], config=_two_versions(4.5))
    assert day_of(c, "김일", LATE).fill == 5_000                    # (4.5 - 4) × 10,000


def test_filled_units_use_each_days_minimum_and_old_snapshots_fall_back_to_five():
    person = {"days": [{"units": 2, "fill": 1, "min_units": 3}, {"units": 2, "fill": 1}, {"units": 2, "fill": None, "min_units": 3}]}
    add_filled_units(person)
    assert [d["units_filled"] for d in person["days"]] == [3.0, 5.0, 2.0]
    assert person["units_filled"] == 10.0


def _payload(version: dict | None = None, workers=None) -> dict:
    ver = {"effective_date": "2026-01-01", "rates": {"붙박이장": 111},
           "extras": [{"key": "e1", "label": "추가", "unit_price": 5}]}
    ver.update(version or {})
    return {"price_versions": [ver], "category_rules": [{"contains": "붙박이", "category": "붙박이장"}],
            "workers": workers if workers is not None else [{"name": "가나다", "aliases": ["가나", "나다라"], "tax_type": "NONE"}],
            "origin": {"address": "어딘가", "lat": None, "lng": None}}


@pytest.mark.parametrize("given, kept", [(None, 5), ("", 5), (3, 3), (4.5, 4.5), ("2.5", 2.5), (20, 20), (0.5, 0.5)])
def test_min_day_units_is_saved(app, given, kept):
    _v, saved = ips.save_settings(db_session, _payload({"min_day_units": given}), base_version=0, actor_user_id=1)
    assert saved["price_versions"][0]["min_day_units"] == kept


@pytest.mark.parametrize("bad", [0, -1, 25, 20.5, 4.3, True, "abc", [5]])
def test_bad_min_day_units_are_rejected(app, bad):
    with pytest.raises(ips.InstallerPaySettingsError) as exc:
        ips.save_settings(db_session, _payload({"min_day_units": bad}), base_version=0, actor_user_id=1)
    assert exc.value.status == 400 and "최소 자수" in str(exc.value)


def test_extra_unit_defaults_to_geon_and_is_limited_to_ten_chars(app):
    extras = [{"key": "e1", "label": "추가", "unit_price": 5},
              {"key": "e2", "label": "사다리", "unit_price": 7, "unit": "  대 "}]
    _v, saved = ips.save_settings(db_session, _payload({"extras": extras}), base_version=0, actor_user_id=1)
    assert [x["unit"] for x in saved["price_versions"][0]["extras"]] == [ips.DEFAULT_EXTRA_UNIT, "대"]
    assert ips.DEFAULT_EXTRA_UNIT == "건"
    too_long = [{"key": "e1", "label": "추가", "unit_price": 5, "unit": "가" * 11}]
    with pytest.raises(ips.InstallerPaySettingsError):
        ips.save_settings(db_session, _payload({"extras": too_long}), base_version=0, actor_user_id=1)


def test_aliases_survive_a_save_and_old_versions_keep_their_stamp(app):
    old = {"effective_date": "2026-01-01", "rates": {"붙박이장": 111},
           "extras": [{"key": "e1", "label": "추가", "unit_price": 5, "free_amount": False}],
           "as_items": [], "by_user_id": 7, "at": "2026-01-01T09:00:00"}
    previous = {**_payload(), "price_versions": [old]}
    # 화면은 옛 이름 칸 없이, 저장된 옛 이름을 그대로 다시 보낸다(installer-pay-settings-extra.js).
    resaved = ips.normalize_settings(db_session, _payload(), previous=previous, actor_user_id=99)
    assert resaved["workers"][0]["aliases"] == ["가나", "나다라"]
    # 새 칸(min_day_units · unit)이 없던 판을 그대로 다시 저장해도 '바뀐 판'으로 보지 않는다.
    ver = resaved["price_versions"][0]
    assert (ver["by_user_id"], ver["at"]) == (7, "2026-01-01T09:00:00")
    assert ver["min_day_units"] == 5 and ver["extras"][0]["unit"] == "건"
    changed = ips.normalize_settings(db_session, _payload({"min_day_units": 4}), previous=previous, actor_user_id=99)
    assert changed["price_versions"][0]["by_user_id"] == 99
