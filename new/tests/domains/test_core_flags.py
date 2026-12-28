"""기능을 켜고 끄는 값과 기기를 가르는 값. 옛 이름과 새 이름은 같은 함수를 가리킨다."""

from __future__ import annotations

import pytest
from flask import Flask

from foms.core.flags import device, switches
from foms.services import feature_flags as old_name


@pytest.mark.parametrize("module", [switches, device], ids=["스위치", "기기"])
def test_old_name_gives_the_same_object(module) -> None:
    """몸이 두 벌이면 한쪽만 고쳐져 화면과 주소가 서로 다른 답을 본다."""
    for name in module.__all__:
        assert getattr(old_name, name) is getattr(module, name), name


def test_every_old_name_has_a_new_home() -> None:
    assert set(old_name.__all__) <= {*switches.__all__, *device.__all__}


#: 켜고 끄는 값 하나로 정해지는 기능. (환경 값 이름, 값이 없을 때의 답)
ONE_SWITCH = {
    switches.is_naver_bulk_dispatch_enabled: ("FOMS_NAVER_BULK_DISPATCH_ENABLED", False),
    switches.is_naver_return_reject_enabled: ("FOMS_NAVER_RETURN_REJECT_ENABLED", False),
    switches.is_naver_cancel_approve_enabled: ("FOMS_NAVER_CANCEL_APPROVE_ENABLED", False),
    switches.is_naver_return_approve_enabled: ("FOMS_NAVER_RETURN_APPROVE_ENABLED", False),
    switches.is_item_construction_done_enabled: ("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", True),
    switches.is_production_date_split_enabled: ("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", True),
}
#: 사람마다 켜는 기능. (스위치 이름, 사람 목록 이름)
BY_PERSON = {
    switches.is_naver_workbench_enabled: ("FOMS_NAVER_WORKBENCH_ENABLED", "FOMS_NAVER_WORKBENCH_COHORT"),
    switches.is_naver_partial_claim_enabled: ("FOMS_NAVER_PARTIAL_CLAIM_ENABLED", "FOMS_NAVER_PARTIAL_CLAIM_COHORT"),
    switches.is_drawing_board_b4_enabled: ("FOMS_DRAWING_BOARD_B4_ENABLED", "FOMS_DRAWING_BOARD_B4_COHORT"),
    switches.wizard_new_order_enabled: ("ERP_MOBILE_V2_ENABLED", "FOMS_V3_SHELL_COHORT"),
}
PHONE = "Mozilla/5.0 (Linux; Android 14) Mobile Safari/537.36"
DESKTOP = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0"


def _name(value: object) -> str:
    return getattr(value, "__name__", "")


@pytest.fixture(autouse=True)
def _no_switches(monkeypatch) -> None:
    """이 PC 에 걸려 있는 값이 답을 바꾸지 않게 모두 비운다."""
    keys = [key for key, _default in ONE_SWITCH.values()] + [key for pair in BY_PERSON.values() for key in pair]
    for key in [*keys, "FOMS_WIZARD_NEW_ORDER_ENABLED"]:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def web():
    """요청만 흉내 내는 작은 앱. 쿠키 · 주소 · 머리글을 골라 요청 하나를 연다."""
    app = Flask(__name__)

    def _open(path: str = "/", headers: dict[str, str] | None = None, **cookies: str):
        cookie = "; ".join(f"{name}={value}" for name, value in cookies.items())
        return app.test_request_context(path, headers={**(headers or {}), "Cookie": cookie})

    return _open


@pytest.mark.parametrize("ask", ONE_SWITCH, ids=_name)
def test_each_switch_reads_only_its_own_name(monkeypatch, ask) -> None:
    """이름이 서로 바뀌면 반품 거부를 켰는데 취소 승인이 켜진다."""
    key, default = ONE_SWITCH[ask]
    assert ask() is default
    for other, _default in ONE_SWITCH.values():
        monkeypatch.setenv(other, "0" if other == key else "1")
    assert ask() is False
    for other, _default in ONE_SWITCH.values():
        monkeypatch.setenv(other, "1" if other == key else "0")
    assert ask() is True


@pytest.mark.parametrize("ask", BY_PERSON, ids=_name)
def test_each_person_list_reads_only_its_own_name(monkeypatch, ask) -> None:
    key, people = BY_PERSON[ask]
    for other_key, other_people in BY_PERSON.values():
        monkeypatch.setenv(other_key, "1")
        monkeypatch.setenv(other_people, "7")
    monkeypatch.setenv(people, "3")
    assert (ask(3), ask(7), ask(None)) == (True, False, False)
    monkeypatch.setenv(key, "0")
    assert ask(3) is False


def test_blank_switch_is_off_even_when_the_default_is_on(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "")
    assert switches.is_item_construction_done_enabled() is False
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", " On ")
    assert switches.is_item_construction_done_enabled() is True


def test_switch_or_new_mobile_screen(monkeypatch) -> None:
    """값을 넣으면 그 값이 이긴다. 빈 글은 넣지 않은 것과 같다."""
    def _ask(active: bool) -> bool:
        return switches.env_bool_or_mobile_v2("FOMS_WIZARD_NEW_ORDER_ENABLED", mobile_v2_active=active)

    for unset in (None, "  "):
        if unset is not None:
            monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", unset)
        assert (_ask(True), _ask(False)) == (True, False)
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "0")
    assert _ask(True) is False
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", " Yes ")
    assert _ask(False) is True


def test_person_list_name_comes_from_the_switch_name(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "3")
    for flag in ("FOMS_NAVER_WORKBENCH", "FOMS_NAVER_WORKBENCH_ENABLED"):
        assert switches.is_enabled_for_user(flag, 3) is True
        assert switches.is_enabled_for_user(flag, 4) is False


def test_everyone_gets_the_wizard_when_its_switch_is_on(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "1")
    assert switches.wizard_new_order_enabled(None) is True


def test_shell_is_remembered_for_one_request_only(monkeypatch, web) -> None:
    """한 요청 안에서는 사람마다 처음 답을 쓰고, 다음 요청과 요청 밖에서는 다시 읽는다."""
    ask = switches.resolve_shell_variant_cached
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "1")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "3")
    assert ask(3) == "v2"
    with web():
        assert (ask(3), ask(4)) == ("v2", "legacy")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "4")
        assert (ask(3), ask(4)) == ("v2", "legacy")
    assert (ask(3), ask(4)) == ("legacy", "v2")
    with web():
        assert (ask(3), ask(4)) == ("legacy", "v2")
    assert (switches.is_mobile_v2_shell("v2"), switches.is_mobile_v2_shell("legacy")) == (True, False)


def test_outside_a_request_everything_is_drawn() -> None:
    """뒤에서 도는 일이 화면을 그릴 때다. 기기를 모르니 다 그린다."""
    assert device.pointer_hint() == ""
    answers = device.surface_gate_context()
    assert list(answers) == [
        "coarse_pointer_surfaces",
        "wide_only_surfaces",
        "mobile_width_surfaces",
        "desktop_queue_surfaces",
        "wide_viewport_surfaces",
    ]
    assert set(answers.values()) == {True}


@pytest.mark.parametrize(("sent", "hint"), [("fine", "fine"), ("coarse", "coarse"), ("FINE", ""), ("none", ""), ("", "")])
def test_pointer_cookie(web, sent: str, hint: str) -> None:
    with web(foms_ptr=sent):
        assert device.pointer_hint() == hint
        assert device.wants_coarse_pointer_surfaces() is (hint != "fine")


@pytest.mark.parametrize(
    ("sent", "wanted"),
    [("991", False), ("992", True), ("1", False), ("0", True), ("-5", True), ("", True), ("932.5", True), ("abc", True)],
)
def test_long_side_of_the_screen(web, sent: str, wanted: bool) -> None:
    with web(foms_scr=sent):
        assert device.wants_wide_only_surfaces() is wanted
        assert device.surface_gate_context()["wide_only_surfaces"] is wanted


@pytest.mark.parametrize(
    ("pointer", "window", "mobile", "queue", "wide"),
    [
        ("fine", "wide", False, True, True),
        ("fine", "tall", False, True, True),
        ("fine", "narrow", True, True, True),
        ("coarse", "wide", False, False, True),
        ("coarse", "tall", True, True, True),
        ("coarse", "narrow", True, True, False),
        ("", "wide", True, True, True),
        ("coarse", "", True, True, True),
        ("fine", "", True, True, True),
    ],
)
def test_three_answers_by_pointer_and_window(web, pointer, window, mobile, queue, wide) -> None:
    with web(foms_ptr=pointer, foms_vw=window):
        answers = device.surface_gate_context()
    names = ("mobile_width_surfaces", "desktop_queue_surfaces", "wide_viewport_surfaces")
    assert tuple(answers[name] for name in names) == (mobile, queue, wide)


def test_given_request_wins_over_the_current_one(web) -> None:
    with web(foms_ptr="coarse", foms_vw="wide", foms_scr="800") as given:
        tablet = given.request
    with web(foms_ptr="fine", foms_vw="narrow", foms_scr="1920"):
        assert device.pointer_hint(tablet) == "coarse"
        assert device.wants_coarse_pointer_surfaces(tablet) is True
        assert device.wants_wide_only_surfaces(tablet) is False
        assert device.wants_mobile_width_surfaces(tablet) is False
        assert device.wants_desktop_queue_surfaces(tablet) is False
        assert device.wants_wide_viewport_surfaces(tablet) is True


@pytest.mark.parametrize(("sent", "wanted"), [("1", True), ("0", False), ("true", False)])
def test_measurement_image_gets_the_pc_table(web, sent: str, wanted: bool) -> None:
    with web(headers={"X-FOMS-PC-TABLE": sent}, foms_ptr="coarse", foms_vw="wide"):
        assert device.wants_desktop_queue_surfaces() is wanted


@pytest.mark.parametrize(
    ("path", "headers", "phone"),
    [
        ("/add", {"User-Agent": PHONE}, True),
        ("/add", {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0)"}, True),
        ("/add", {"User-Agent": DESKTOP}, False),
        ("/add", {}, False),
        ("/add", {"User-Agent": DESKTOP, "Sec-CH-UA-Mobile": "?1"}, True),
        ("/add", {"User-Agent": DESKTOP, "Sec-CH-UA-Mobile": "?0"}, False),
        ("/add?wizard=YES", {"User-Agent": DESKTOP}, True),
        ("/add?wizard=true", {"User-Agent": DESKTOP}, True),
        ("/add?wizard=1", {"User-Agent": DESKTOP}, True),
        ("/add?wizard=0", {"User-Agent": DESKTOP}, False),
        ("/add?wizard=0", {"User-Agent": PHONE}, True),
    ],
)
def test_who_gets_the_step_by_step_order_form(monkeypatch, web, path, headers, phone) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "1")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "3")
    with web(path, headers=headers) as opened:
        assert device.prefers_mobile_wizard_client(opened.request) is phone
        assert device.should_render_new_order_wizard(3, opened.request) is phone
        assert device.should_render_new_order_wizard(4, opened.request) is False


@pytest.mark.parametrize("word", ["android", "webos", "iPhone", "iPod", "BlackBerry", "IEMobile", "Opera Mini", "Mobile"])
def test_phone_words_in_the_browser_name(web, word: str) -> None:
    with web(headers={"User-Agent": f"X/1.0 {word} Y"}) as opened:
        assert device.prefers_mobile_wizard_client(opened.request) is True
