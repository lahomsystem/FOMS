"""새 구역을 달아도 옛 화면과 막는 문이 그대로인지. 구역이 늘면 함께 살핀다."""

from __future__ import annotations

import inspect
from typing import Any

import pytest
from flask import Flask
from werkzeug.routing import Rule

from db import db_session
from foms.platform import area_switch, new_areas
from foms.platform.area_rehearsal import _paths
from models import PartnerOrg
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_new_areas import ROOT, _new_views, _small_app, add_area, modes  # noqa: F401 — fixture
from tests.support.freelancer_production_home_seed import designate
from tools.qa.feature_server import Server

VIEWS = [(area, endpoint) for area in new_areas.area_names() for endpoint in _new_views(area)]
#: 새로 쓰기 전부터 있던 화면 폴더. 새 구역의 화면은 ``templates/<구역>/`` 에 두므로 이름이 같으면 옛 파일과 섞인다.
OLD_TEMPLATES = frozenset({
    "admin", "auth", "brain", "channel", "construction", "cs", "drawing", "installer_pay", "macros", "measurement", "notices",
    "orders", "partials", "partner", "production", "sales_commission", "shipment", "wdcalculator",
})
BLUEPRINT = """from flask import Blueprint
def page(**_blanks): return 'new'
pages = Blueprint('sample_pages', __name__)
BLUEPRINTS = (pages,)
"""
REPLACES = "NEW_VIEWS = {'old_page': page}\n"


def _asks(app: Flask, endpoint: str) -> list[tuple[str, str]]:
    """그 화면을 부르는 (방법, 주소) 모두."""
    return [(method, next(_paths(rule))) for rule in app.url_map.iter_rules(endpoint) for method in _methods(rule)]


def _methods(rule: Rule) -> list[str]:
    return sorted((rule.methods or set()) - {"HEAD", "OPTIONS"})


@pytest.fixture()
def answers(client, modes):  # noqa: F811 — fixture
    """같은 주소를 옛 코드와 새 코드에 물어 (상태 코드, 넘겨 주는 곳)을 차례로 돌려준다."""

    def ask(area: str, method: str, path: str) -> list[tuple[int, str | None]]:
        out = []
        for mode in ("old", "all"):
            modes[area] = mode
            answer = client.open(path, method=method)
            out.append((answer.status_code, answer.location))
        return out

    return ask


@pytest.fixture()
def staff_of() -> dict[str, Any]:
    """막히는 곳이 저마다 다른 계정."""

    def partner() -> Any:
        org = PartnerOrg(name="가짜 협력사")
        db_session.add(org)
        db_session.flush()
        user = _make_user("STAFF", None)
        user.role, user.partner_org_id = "PARTNER", org.id
        db_session.commit()
        return user

    def freelancer() -> Any:
        user = _make_user("STAFF", "SALES")
        designate(user, "가짜프리")
        return user

    return {"협력사": partner, "시공": lambda: _make_user("STAFF", "CONSTRUCTION"), "외주 영업": freelancer}


@pytest.mark.parametrize(("area", "endpoint"), VIEWS)
def test_new_view_is_closed_to_strangers_like_the_old_one(app, answers, area, endpoint) -> None:
    for method, path in _asks(app, endpoint):
        old, new = answers(area, method, path)
        assert new == old, f"{method} {path}"


@pytest.mark.parametrize("who", ["협력사", "시공", "외주 영업"])
@pytest.mark.parametrize(("area", "endpoint"), VIEWS)
def test_new_view_blocks_the_same_people(app, client, answers, staff_of, area, endpoint, who) -> None:
    _login(client, staff_of[who]())
    for method, path in _asks(app, endpoint):
        if method == "GET":
            old, new = answers(area, method, path)
            assert new == old, path


def _install(add_area: Any, routes: str) -> tuple[Flask, str | None]:  # noqa: F811 — fixture
    """견본 구역을 더해 단 작은 앱과, 달지 못했으면 그 까닭."""
    small = _small_app()
    small.add_url_rule("/orders/<path:rest>", "old_order", lambda rest: "old")
    small.add_url_rule("/shelf/<int:number>", "old_shelf", lambda number: "old")
    small.add_url_rule("/desk/", "old_desk", lambda: "old")
    add_area("a_sample", "TITLE = '견본'", BLUEPRINT + routes)
    new_areas.install_new_areas(small)
    return small, new_areas.failures(small).get("a_sample")


def test_new_address_of_a_replacing_area_follows_the_switch(app, add_area, modes) -> None:  # noqa: F811 — fixture
    small, broken = _install(add_area, REPLACES + "pages.add_url_rule('/brand-new', view_func=page)")
    asked = []
    for mode in ("old", "admin", "all", "old"):
        modes["a_sample"] = mode
        asked.append(small.test_client().get("/brand-new").status_code)
    assert (broken, asked) == (None, [404, 404, 200, 404])


def test_closed_address_does_not_show_its_own_login_check(app, add_area, modes) -> None:  # noqa: F811 — fixture
    small, _ = _install(add_area, REPLACES + "pages.before_request(lambda: ('login', 401))\n"
                                             "pages.add_url_rule('/brand-new', view_func=page)")
    assert small.test_client().get("/brand-new").status_code == 404
    modes["a_sample"] = "all"
    assert small.test_client().get("/brand-new").status_code == 401


def test_area_that_only_adds_is_always_open(app, add_area) -> None:  # noqa: F811 — fixture
    small, broken = _install(add_area, "pages.app_context_processor(dict)\npages.add_url_rule('/brand-new', view_func=page)")
    assert broken is None
    assert small.test_client().get("/brand-new").text == "new"
    assert "a_sample" not in small.extensions["area_switch"]


def test_area_without_addresses_still_has_a_switch(app, add_area, modes) -> None:  # noqa: F811 — fixture
    small = _small_app()
    add_area("a_sample", "TITLE = '견본'", "")
    new_areas.install_new_areas(small)
    with small.app_context():
        assert ("a_sample", "견본", "old") in area_switch.switches()
        assert not area_switch.has_page("a_sample") and area_switch.has_page("settlement")
        area_switch.turn(db_session, "a_sample", "all")
        modes["a_sample"] = "all"
        assert area_switch.uses_new("a_sample")


def test_area_with_nothing_to_turn_says_so_and_gets_no_switch(app, add_area, modes) -> None:  # noqa: F811 — fixture
    small = _small_app()
    add_area("a_sample", "TITLE = '견본'\nHAS_SWITCH = False", "")
    new_areas.install_new_areas(small)
    modes["a_sample"] = "all"
    with small.app_context():
        assert new_areas.failures(small) == {} and not area_switch.uses_new("a_sample")
        assert "a_sample" not in [area for area, _, _ in area_switch.switches()]


@pytest.mark.parametrize("address", ["/old_page", "/orders/summary", "/orders/<int:number>", "/shelf/<name>", "/desk"])
@pytest.mark.parametrize("replaces", [REPLACES, ""], ids=["갈아 끼움", "보태기만"])
def test_new_address_may_not_take_an_old_one(app, add_area, address, replaces) -> None:  # noqa: F811 — fixture
    small, broken = _install(add_area, f"{replaces}pages.add_url_rule('{address}', view_func=page)")
    assert broken and address in broken
    assert small.test_client().get("/old_page").text == "old"
    assert "sample_pages" not in small.blueprints


@pytest.mark.parametrize("address", ["/shelf/top", "/orders", "/desk/drawer"])
def test_neighbouring_address_is_fine(app, add_area, address) -> None:  # noqa: F811 — fixture
    _, broken = _install(add_area, f"pages.add_url_rule('{address}', view_func=page)")
    assert broken is None


@pytest.mark.parametrize("hook", [
    "before_app_request(lambda: 'stolen')", "after_app_request(lambda answer: answer)", "teardown_app_request(print)",
    "app_context_processor(dict)", "app_errorhandler(404)(page)", "app_template_filter('won')(str)", "app_template_global('won')(str)",
    "app_url_defaults(print)", "app_url_value_preprocessor(print)", "record(lambda state: state.app.teardown_appcontext(print))",
])
def test_replacing_area_may_not_touch_every_page(app, add_area, hook) -> None:  # noqa: F811 — fixture
    small, broken = _install(add_area, f"{REPLACES}pages.{hook}")
    assert broken and "모든 화면에 걸리는 고리" in broken
    assert small.test_client().get("/old_page").text == "old"


def test_area_that_only_adds_may_not_answer_for_old_pages(app, add_area) -> None:  # noqa: F811 — fixture
    small, broken = _install(add_area, "pages.before_app_request(lambda: 'stolen')")
    assert broken and "모든 화면에 걸리는 고리" in broken
    assert small.test_client().get("/old_page").text == "old"


def test_area_name_is_not_an_old_template_folder() -> None:
    assert OLD_TEMPLATES <= {folder.name for folder in (ROOT / "templates").iterdir()}, "없어진 폴더는 목록에서도 뺀다"
    assert not OLD_TEMPLATES & set(new_areas.area_names())


def test_feature_tool_finds_added_addresses_too() -> None:
    views = Server(["my_tasks", "settlement"]).views
    assert views["GET /api/my-tasks"] == "foms/areas/my_tasks/routes/board.py (my_tasks_list)"
    assert any(where.startswith("foms/areas/settlement/") for where in views.values())
    assert all(where.startswith("foms/areas/") for where in views.values())


def test_views_are_really_checked(app) -> None:
    """주소를 하나도 만들지 못해 말없이 지나가는 일이 없게 한다."""
    assert VIEWS and all(_asks(app, endpoint) for _, endpoint in VIEWS)
    assert all(inspect.isfunction(app.view_functions[endpoint]) for _, endpoint in VIEWS)
