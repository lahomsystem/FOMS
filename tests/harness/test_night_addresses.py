"""밤마다 견주는 구역이 실제 서버에서 쓸 주소를 제대로 내는지 본다(`AreaProfile.stage_addresses` · `tools/qa/real_orders.py`)."""
from __future__ import annotations

import re

import pytest

from tools.qa.area_profiles import AreaProfile, area_names, profile_of
from tools.qa.before_after import Visit, read_list
from tools.qa.real_orders import plan
from tools.qa.stage_same import URLS, listed

#: 준비물 자료의 번호가 든 주소. 실제 서버에는 그 번호가 없어 404 끼리 견주게 된다.
NUMBERED = re.compile(r"/\d+(?=[/?]|$)|[?&](?:o|order|focus_order|\w*_id)=\d")


def needs_real_numbers(profile: AreaProfile) -> bool:
    """목록의 읽기 주소에 준비물 번호가 들었거나, 그냥 열 주소가 하나도 없는 구역."""
    visits = [Visit.parse(line) for run in profile.api for line in read_list(str(URLS / run.urls))]
    return not listed(profile) or any(NUMBERED.search(visit.path) for visit in visits if visit.method == "GET" and visit.status != 404)


def test_an_area_with_numbers_in_its_list_finds_real_ones():
    missing = [name for name in area_names() if needs_real_numbers(profile_of(name)) and not profile_of(name).stage_addresses]
    assert not missing, f"실제 서버의 번호를 고르는 stage_addresses 가 없는 구역: {missing}"


def a_server_with(*numbers: int):
    """주문 목록마다 이 번호들을 보여 주는 서버."""
    return lambda _path: (200, "".join(f'<a href="/edit/{number}">' for number in numbers))


def test_every_shape_is_opened_and_the_orders_take_turns():
    paths = plan("/list", "/edit/{order}", "/show/{order}?tab=log", most=7)(a_server_with(11, 12, 13))
    assert paths[0] == "/list" and len(paths) == len(set(paths)) == 7
    assert {path for path in paths if path.startswith("/edit/")} == {"/edit/11", "/edit/12", "/edit/13"}


def test_a_server_without_orders_is_not_called_the_same():
    with pytest.raises(RuntimeError, match="주문이 하나도 없어"):
        plan("/edit/{order}")(lambda _path: (200, "<p>없음"))


def test_other_orders_come_first_the_next_night(monkeypatch):
    nights = []
    for night in (700, 701):
        monkeypatch.setattr("tools.qa.real_orders.tonight", lambda night=night: night)
        nights.append(set(plan("/edit/{order}", most=5)(a_server_with(*range(1, 101)))))
    assert not nights[0] & nights[1]
