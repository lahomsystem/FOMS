"""팀별 · 사람별 보이는 메뉴 고르기 — 단위 1: 지금(켜기 전) 메뉴를 찍어 둔 기준표.

설계서 docs/specs/2026-12-20-team-menu-choice_SPEC.md 4-1 · 9절 시험 1 · 10절 단위 1.

사용자 축(팀 8 × 역할 4 × 시공팀이면 AS 탭 보임 여부 참/거짓)마다, 주문 메뉴 열한 줄 가운데 어느 줄이 어느 자리에
보이는지를 지금 코드에서 재서 ``DAY_ONE`` 표에 못 박는다. 앱 코드는 고치지 않았다.

다섯 자리(``SLOTS``):

* ``mobile_drawer``  — 폰 셸 더보기(``templates/partials/shared/erp_mobile_shell.html`` 의 ``_drawer_items``:
  ``_allowed_ids`` 에 든 줄 + 정산 · 명세서 더하기).
* ``mobile_primary`` — 폰 셸 아래 탭(``_primary_items``). 집합만 본다(차례는 이번 범위 밖).
* ``pc_sub_nav``     — PC 둘째 줄(``erp_sub_nav.html``). 렌더한 링크 주소를 줄 id 로 바꿔 센다.
* ``pc_top_menu``    — PC 위 메뉴에 주문 탭을 넣는 경우(``inject_menu`` 의 시공팀). 넣지 않으면 빈 집합.
* ``tablet_rail``    — 태블릿 왼쪽 줄(``build_tablet_rail_items``). 계산기는 열한 줄 밖이라 뺀다.
* ``split_side``     — 나눠 보기 왼쪽 줄(``build_split_side_items``). 계산기는 뺀다.

재는 방법: 템플릿 둘(폰 셸 · PC 둘째 줄)은 **진짜 템플릿을 그린다.** 폰 셸은 맨 끝의 ``foms_app_shell.html`` 포함만
작은 대역으로 바꿔 ``_primary_items`` · ``_drawer_items`` 의 id 를 찍는다(고르는 줄 0~120 은 그대로 돈다).
PC 위 메뉴 · 태블릿 · 나눠 보기는 함수를 직접 부른다(템플릿이 아니라 파이썬이 정한다).

프리랜서 · 협력사(PARTNER)는 이 표 밖이다. 권한(``policy_can``)은 진짜 정책 그대로 쓰고, AS 탭 보임 여부
(``account_sees_as_tab``)만 두 갈래로 바꿔 끼운다.

지금(단위 2) 상태: 판정 함수 ``visible_menu_ids`` 가 새로 생겼지만 그리는 다섯 자리는 아직 안 바꿨다(단위 3~5). 그래서
"지금 코드 == ``DAY_ONE``"(그리는 자리) 과 "새 판정 함수 == ``expected_after_diffs()``"(``EXPECTED_DIFFS`` = 켜는 날 달라지는 것)
두 가지를 함께 본다. 그리는 자리를 새 함수로 갈아 끼운 단위는 앞쪽 시험을 "그리는 자리 == ``expected_after_diffs()``" 로 바꾼다.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Iterator
from unittest.mock import patch

from flask import g, render_template
from jinja2 import ChoiceLoader, DictLoader

import foms.services.common.menu_choice as menu_choice
import foms.services.context_processors as context_processors
from foms.services.foms_split_view import build_split_side_items, build_tablet_rail_items
from models import User
from tests.domains.menu_choice_day_one_table import DAY_ONE, EXPECTED_DIFFS, expected_after_diffs  # noqa: F401
from tests.support.frame_paths import app_shell_template, menu_code

#: 주문 메뉴 열한 줄(설계서 3절 차례).
MENU_IDS: tuple[str, ...] = (
    "dashboard", "measurement", "drawing_workbench", "production", "shipment", "as",
    "construction", "completion", "history", "settlement", "partner_statements",
)
TEAMS: tuple[str | None, ...] = (
    "CS", "SALES", "DRAWING", "PRODUCTION", "CONSTRUCTION", "SHIPMENT", "ACCOUNTING", None,
)
ROLES: tuple[str, ...] = ("ADMIN", "MANAGER", "STAFF", "VIEWER")
SLOTS: tuple[str, ...] = (
    "mobile_drawer", "mobile_primary", "pc_sub_nav", "pc_top_menu", "tablet_rail", "split_side",
)

#: 폰 셸의 맨 끝 포함(앱 셸 · 서랍 마크업)만 갈아 끼우는 대역 — 앞쪽 고르는 줄은 진짜 템플릿이 그대로 돈다.
_SHELL_STUB = (
    "PRIMARY={{ _primary_items | map(attribute='id') | join(',') }};"
    "DRAWER={{ _drawer_items | map(attribute='id') | join(',') }}"
)


def user_keys() -> list[tuple[str | None, str, bool]]:
    """표에 오르는 사용자 열쇠 ``(팀, 역할, AS 탭 보임)``. AS 탭 보임은 시공팀만 참/거짓 둘, 나머지는 거짓 하나."""
    keys: list[tuple[str | None, str, bool]] = []
    for team in TEAMS:
        for role in ROLES:
            keys.append((team, role, False))
            if team == "CONSTRUCTION":
                keys.append((team, role, True))
    return keys


def _make_user(team: str | None, role: str, index: int) -> User:
    """저장하지 않는 사용자 객체(메뉴 판정은 team · role · id · is_active 만 읽는다)."""
    return User(id=900000 + index, username=f"menu_day_one_{index}", role=role, team=team, is_active=True)


@contextmanager
def _shell_stub(app: Any) -> Iterator[None]:
    """폰 셸이 포함하는 앱 셸을 id 만 찍는 대역으로 바꿔 끼운다(끝나면 원래 로더로)."""
    original = app.jinja_env.loader
    app.jinja_env.loader = ChoiceLoader([DictLoader({app_shell_template(): _SHELL_STUB}), original])
    try:
        yield
    finally:
        app.jinja_env.loader = original


def _stub_ids(text: str, key: str) -> frozenset[str]:
    match = re.search(rf"{key}=([^;]*)", text)
    return frozenset(i for i in (match.group(1).split(",") if match else []) if i in MENU_IDS)


def _href_to_id(href: str) -> str | None:
    """PC 둘째 줄의 링크 주소 → 메뉴 id(주소 첫머리로 갈라 센다)."""
    path = href.split("?", 1)[0].rstrip("/")
    table = (
        ("/erp/dashboard", "dashboard"), ("/erp/measurement", "measurement"),
        ("/erp/drawing-workbench", "drawing_workbench"), ("/erp/production", "production"),
        ("/erp/shipment", "shipment"), ("/erp/as", "as"), ("/erp/construction", "construction"),
        ("/erp/completion", "completion"), ("/erp/history", "history"),
        ("/erp/settlement", "settlement"), ("/erp/partner-statements", "partner_statements"),
    )
    for prefix, menu_id in table:
        if path == prefix or path.startswith(prefix + "/"):
            return menu_id
    return None


def _render_mobile(app: Any) -> tuple[frozenset[str], frozenset[str]]:
    with _shell_stub(app):
        text = render_template("partials/shared/erp_mobile_shell.html")
    return _stub_ids(text, "DRAWER"), _stub_ids(text, "PRIMARY")


def _render_sub_nav() -> frozenset[str]:
    html = render_template("partials/shared/erp_sub_nav.html")
    hrefs = re.findall(r'<a class="erp-pro-nav-item[^"]*"\s+href="([^"]*)"', html)
    ids = {_href_to_id(h) for h in hrefs}
    assert None not in ids, ("메뉴 id 로 못 바꾼 링크", hrefs)
    return frozenset(ids)  # type: ignore[arg-type]


def _top_menu_order_tabs() -> frozenset[str]:
    menu = context_processors.inject_menu()["menu"]
    return frozenset(i["id"] for i in menu.get("main_menu", []) if i.get("id") in MENU_IDS)


def _rail_ids(items: list[dict[str, Any]]) -> frozenset[str]:
    return frozenset(i["id"] for i in items if i["id"] in MENU_IDS)


def compute_user_menu_ids(app: Any, team: str | None, role: str, sees_as: bool, *, index: int = 0) -> dict[str, frozenset[str]]:
    """사용자 하나가 지금 다섯 자리에서 보는 주문 메뉴 id 집합(자리 → 집합).

    Args:
        app: Flask 앱(``app`` 시험 도구).
        team: 팀(``None`` = 팀 없음).
        role: ADMIN · MANAGER · STAFF · VIEWER.
        sees_as: 시공팀이 AS 탭을 보는지(``account_sees_as_tab`` 을 이 값으로 바꿔 끼움. 시공팀 아니면 늘 거짓).
        index: 사용자 번호(겹치지 않게).

    Returns:
        ``SLOTS`` 여섯 자리(폰 셸은 서랍 · 아래 탭 둘)에서 각각 본 id 집합.
    """
    user = _make_user(team, role, index)

    def _sees_as(u: Any, db: Any = None) -> bool:
        return bool(sees_as) and (getattr(u, "team", None) or "") == "CONSTRUCTION"

    menu_choice.clear_cache()
    with patch.object(context_processors, "account_sees_as_tab", _sees_as), \
            patch.object(menu_code(), "account_sees_as_tab", _sees_as):  # 폰 셸은 새 판정 함수가 그린다(단위 3)
        with app.test_request_context("/erp/dashboard"):
            g.current_user = user
            drawer, primary = _render_mobile(app)
            return {
                "mobile_drawer": drawer,
                "mobile_primary": primary,
                "pc_sub_nav": _render_sub_nav(),
                "pc_top_menu": _top_menu_order_tabs(),
                "tablet_rail": _rail_ids(build_tablet_rail_items(user, "/erp/dashboard")),
                "split_side": _rail_ids(build_split_side_items(user, active_id="dashboard")),
            }


def compute_all(app: Any) -> dict[tuple[str | None, str, bool], dict[str, frozenset[str]]]:
    """표에 오르는 사용자 전부의 결과."""
    return {
        key: compute_user_menu_ids(app, *key, index=i)
        for i, key in enumerate(user_keys())
    }


# ---------------------------------------------------------------------------
# 시험
# ---------------------------------------------------------------------------
def test_day_one_table_covers_every_user_and_slot() -> None:
    assert list(DAY_ONE) == user_keys()
    for key, slots in DAY_ONE.items():
        assert tuple(slots) == SLOTS, key
        assert all(ids <= set(MENU_IDS) for ids in slots.values()), key
    assert len(DAY_ONE) == 36  # 7팀 × 4역할 + 시공팀 4역할 × AS 참/거짓


def test_menu_ids_today_equal_day_one_table(app) -> None:
    """지금 코드가 다섯 자리에서 내는 메뉴 id 가 못 박은 표와 같다(사용자마다 따로 대조)."""
    # 그리는 자리 가운데 새 판정 함수로 갈아 끼운 자리(폰 셸 — 단위 3)는 "기준표 + 켜는 날 달라지는 것", 아직 안 갈아 끼운 자리는 켜기 전 그대로.
    switched = ("mobile_drawer", "mobile_primary", "pc_sub_nav", "pc_top_menu")  # PC 둘째 줄 · PC 위 메뉴는 단위 4
    after = expected_after_diffs()
    rails = ("tablet_rail", "split_side")  # 태블릿 · 나눠 보기 왼쪽 줄도 새 판정 함수로 갈아 끼웠다(단위 5)
    expected = {key: {slot: (after if slot in switched or slot in rails else DAY_ONE)[key][slot] for slot in SLOTS}
                for key in DAY_ONE}
    actual = compute_all(app)
    wrong = {
        (key, slot): (sorted(actual[key][slot]), sorted(expected[key][slot]))
        for key in expected for slot in SLOTS
        if actual[key][slot] != expected[key][slot]
    }
    assert wrong == {}


def test_measuring_function_reacts_to_user_and_as_flag(app) -> None:
    """음성 대조군 — 재는 함수가 사용자 · AS 갈래에 실제로 반응한다(늘 같은 값을 내는 고장 방지)."""
    plain = compute_user_menu_ids(app, "CONSTRUCTION", "STAFF", False)
    with_as = compute_user_menu_ids(app, "CONSTRUCTION", "STAFF", True)
    other = compute_user_menu_ids(app, "CS", "STAFF", False)
    for slot in ("mobile_drawer", "mobile_primary", "pc_sub_nav", "pc_top_menu"):
        assert "as" not in plain[slot] and "as" in with_as[slot], slot
    for slot in ("tablet_rail", "split_side"):  # 태블릿 왼쪽 줄도 이제 AS 조건 맞는 시공팀에게 AS 칸이 있다(설계서 4-2 라)
        assert "as" not in plain[slot] and "as" in with_as[slot], slot
    assert plain != other and len(other["mobile_drawer"]) > len(plain["mobile_drawer"])
    assert compute_user_menu_ids(app, "ACCOUNTING", "STAFF", False)["pc_sub_nav"] > other["pc_sub_nav"]  # 정산 권한


def test_expected_after_diffs_applies_additions_and_removals() -> None:
    key = ("PRODUCTION", "STAFF", False)
    diff = {"가": {key: {"mobile_drawer": (frozenset({"settlement"}), frozenset({"dashboard", "history"}))}}}
    table = expected_after_diffs(diffs=diff)
    assert table[key]["mobile_drawer"] == (DAY_ONE[key]["mobile_drawer"] | {"settlement"}) - {"dashboard", "history"}
    assert table[key]["pc_sub_nav"] == DAY_ONE[key]["pc_sub_nav"]
    assert table[("CS", "STAFF", False)] == DAY_ONE[("CS", "STAFF", False)]
    assert expected_after_diffs(diffs={}) == DAY_ONE  # 차이를 안 주면 기준표 그대로


def test_expected_diffs_touch_only_named_users_and_never_empty() -> None:
    """차이 표 점검 — 열쇠 · 자리가 실제 있고, 더함은 원래 없던 줄 · 뺌은 원래 있던 줄이다(헛 차이 방지)."""
    assert len(EXPECTED_DIFFS) == 7
    for name, per_user in EXPECTED_DIFFS.items():
        assert per_user, name
        for key, per_slot in per_user.items():
            assert key in DAY_ONE, (name, key)
            for slot, (added, removed) in per_slot.items():
                assert slot in SLOTS and (added or removed), (name, key, slot)
                assert not (added & DAY_ONE[key][slot]) and removed <= DAY_ONE[key][slot], (name, key, slot)


@contextmanager
def _visible_for(app: Any, team: str | None, role: str, sees_as: bool, index: int) -> Iterator[tuple[str, ...] | None]:
    """새 판정 함수 ``visible_menu_ids`` 가 이 사용자에게 내는 값(요청 안, AS 보임 여부만 바꿔 끼움)."""
    user = _make_user(team, role, index)

    def _sees_as(u: Any, db: Any = None) -> bool:
        return bool(sees_as) and (getattr(u, "team", None) or "") == "CONSTRUCTION"

    menu_choice.clear_cache()
    with patch.object(menu_code(), "account_sees_as_tab", _sees_as):
        with app.test_request_context("/erp/dashboard"):
            g.current_user = user
            yield menu_choice.visible_menu_ids(user)


def test_new_function_matches_expected_table_for_every_user(app) -> None:
    """새 판정 함수 ``visible_menu_ids`` 가 서른여섯 사용자 모두에게 '기준표 + 켜는 날 달라지는 것' 과 같은 줄을 낸다.

    폰 서랍 · PC 둘째 줄 · 태블릿 · 나눠 보기 네 자리는 같은 집합이어야 하고, 폰 아래 탭 · PC 위 메뉴는 그 부분집합이다.
    """
    expected = expected_after_diffs()
    wrong: dict[Any, Any] = {}
    for index, key in enumerate(user_keys()):
        with _visible_for(app, *key, index) as ids:
            got = set(ids or ())
        want = expected[key]
        for slot in ("mobile_drawer", "pc_sub_nav", "tablet_rail", "split_side"):
            if got != want[slot]:
                wrong[(key, slot)] = (sorted(got), sorted(want[slot]))
        for slot in ("mobile_primary", "pc_top_menu"):
            if not want[slot] <= got:
                wrong[(key, slot)] = (sorted(got), sorted(want[slot]))
    assert wrong == {}
