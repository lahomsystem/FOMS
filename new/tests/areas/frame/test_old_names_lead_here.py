"""스위치를 켜면 옛 함수가 새 함수를 부르고, 끄면 부르지 않는다."""

import inspect

import pytest

from foms.areas.frame import filters, gnav, menu, menu_items, split_view
from foms.services import erp_template_filters, foms_split_view, gnav_contract
from foms.services.common import menu_choice

PAIRS = [
    (gnav_contract, gnav, "wants_gnav_fragment gnav_orders_layout_parent"),
    (foms_split_view, split_view,
     "build_split_master_cards build_split_side_items resolve_tablet_rail_active_id build_tablet_rail_items"),
    (menu_choice, menu_items, "team_key_of countable_menu_ids first_default_ids read_choice normalize_choice"),
    (menu_choice, menu,
     "clear_cache team_defaults_fingerprint team_default_ids team_defaults_snapshot allowed_menu_ids visible_menu_ids "
     "visible_menu_ids_for_current_user version_matches save_team_defaults"),
    (erp_template_filters, filters,
     "split_count_filter split_list_filter strip_product_w_filter eval_spec_width_mm spec_w300_filter format_phone_filter "
     "format_phone_no_prefix spec_w300_value item_spec_w300_display item_spec_w300_value schedule_datetime_display "
     "payment_confirmed_bool coerce_deposit_amount lahom_deposit_gold queue_card_schedule_filter meas_daypart"),
]
CASES = [pytest.param(old, new, name, id=name) for old, new, names in PAIRS for name in names.split()]


def call(function):
    """넘겨야 하는 값마다 서로 다른 표를 넣어 부른다. 자리가 바뀌어 넘어가면 들통난다."""
    given = {name: f"<{name}>" for name in inspect.signature(function).parameters}
    keywords = {name for name, one in inspect.signature(function).parameters.items() if one.kind is one.KEYWORD_ONLY}
    function(*[value for name, value in given.items() if name not in keywords], **{name: given[name] for name in keywords})
    return given


@pytest.mark.parametrize(("old", "new", "name"), CASES)
def test_switch_on_calls_the_new_one(app, monkeypatch, old, new, name):
    monkeypatch.setenv("FOMS_NEW_AREAS", "frame")
    shape, got = inspect.signature(getattr(new, name)), []
    monkeypatch.setattr(new, name, lambda *args, **more: got.append(shape.bind(*args, **more).arguments))
    with app.test_request_context("/erp/dashboard?view=nav-fragment", headers={"X-FOMS-GNAV": "1"}):
        given = call(getattr(old, name))
    assert len(got) == 1
    extra = {
        "wants_gnav_fragment": {"header": "1", "view": "nav-fragment"},
        "gnav_orders_layout_parent": {"wants_fragment": True},
        "build_split_side_items": {"here": "/erp/dashboard"},
        "build_tablet_rail_items": {"here": "/erp/dashboard"},
    }
    assert got[0] == {**given, **extra.get(name, {})}


@pytest.mark.parametrize(("old", "new", "name"), [case for case in CASES if case.id in {
    "wants_gnav_fragment", "resolve_tablet_rail_active_id", "first_default_ids", "clear_cache", "format_phone_filter"}])
def test_switch_off_stays_with_the_old_one(app, monkeypatch, old, new, name):
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)
    monkeypatch.setattr(new, name, lambda *_args, **_more: pytest.fail("꺼 두었는데 새 함수를 불렀다"))
    with app.test_request_context("/erp/dashboard"):
        call(getattr(old, name))
