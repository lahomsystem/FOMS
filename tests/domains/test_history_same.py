"""과거 이력 화면의 옛 코드와 새 코드가 같은 자료에 똑같이 답하는지.

글자뿐 아니라 응답 머리, 화면에 넘긴 값, DB 에 보낸 SQL 과 값, 담아 두는 값의 열쇠까지 견준다.

새 화면은 템플릿 안에 있던 스타일과 스크립트를 파일로 옮겼다. 그래서 화면 글은 옮긴 것(MOVED)과 이어진 빈칸만 빼고 견준다.
"""

from __future__ import annotations

import datetime
import re
from itertools import product
from typing import Any, NamedTuple

import pytest
from flask import template_rendered
from sqlalchemy import event

from db import db_session, engine
from foms.platform import area_switch
from foms.services import context_processors
from foms.services.common import dashboard_cache, menu_choice
from foms.services.common.fragment_revalidation import SHADOW_HEADER, SHADOW_KEY_PREFIX
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import Order, OrderAttachment, OrderFreelancerLink, PartnerOrg
from tests.domains.test_auth_finance import _login, _make_user
from tests.support.fragver_fake_redis import FakeRedis

URL = "/erp/history/"
SHADOW_ROUTE = "erp_history_dashboard"
#: 값이 부를 때마다 달라지는 머리글(때 · 걸린 시간 · 요청 번호 · 서명한 때가 든 쿠키). 이름이 있는지만 견준다.
CHANGING_HEADERS = {
    "Server-Timing", "X-FOMS-REQ-DIAG", "X-FOMS-EPT-B7-RENDER-MS", "X-FOMS-EPT-B7-PHASES", "X-Request-ID", "Set-Cookie",
    "Date",
}
#: 바로 앞에 같은 주소로 받은 꼬리표(ETag)로 바꿔 보낸다. 옛 화면과 새 화면은 글이 달라 꼬리표도 다르다.
OWN_TAG = "<앞서 받은 꼬리표>"
#: 화면 글에서 나오는 머리글. 글은 따로 견준다.
OF_BODY = {"Content-Length", "ETag"}
#: 끝난 지 60일을 재는 기준 시각. 부를 때마다 다르다.
CLOCK = re.compile(r"(\d{4}-\d\d-\d\d) \d\d:\d\d:\d\d\.\d{6}")
#: 견줄 값이 아닌 것. 시공팀인지는 옛 화면만 넘긴다(그리기 전에 다른 곳으로 보내므로 늘 거짓이다).
NOT_GIVEN = {"session", "is_construction_team"}
#: 새 템플릿 → 옛 템플릿.
OLD_TEMPLATES = {
    "history/page.html": "orders/history_dashboard.html",
    "history/fragment.html": "orders/partials/history_dashboard_fragment.html",
}
#: 스타일과 스크립트를 싣는 줄. 화면마다 꼭 한 번 나온다. 앞은 옛것, 뒤는 새것이다.
MOVED = (
    (re.compile(r'<link rel="stylesheet" href="[^"]*css/contexts/history/history-tablet\.css[^"]*">\s*<style>\s*\.history-chevron.*?</style>', re.S),
     re.compile(r'<link rel="stylesheet" href="[^"]*dist/history\.css[^"]*">')),
    (re.compile(r'<script>\s*\(function \(\) \{(?:(?!</script>).)*bindHistoryChevrons.*?</script>'
                r'\s*<script src="[^"]*js/orders/history-mobile\.js[^"]*" defer></script>'
                r'\s*<script src="[^"]*js/foms/history-mobile\.js[^"]*" defer></script>', re.S),
     re.compile(r'<script src="[^"]*dist/history\.js[^"]*" defer></script>')),
)
#: 옆 창 스크립트는 `history-main-row` 라는 이름을 보고 창을 연다. 새 화면에는 그 창이 없어 줄의 이름을 바꾸고 창 주소를 뺐다.
SHEET_ROW = re.compile(r'<tr class="history-main-row" (data-order-id="\d+")\s+data-foms-sheet-url="[^"]*tablet-sheet/\d+"')
#: CSS 로 옮긴 `style=`. 옛 표의 이 두 자리에만 있다.
MOVED_STYLES = re.compile(
    r'(?:(?<=<td data-col-key="address" class="text-truncate") style="max-width: 200px;"'
    r'|(?<=<td data-col-key="product" class="text-truncate") style="max-width: 150px;")')
#: 접힌 상세 줄. 옛 표는 style 로, 새 표는 hidden 으로 숨긴다.
FOLDED = ' style="display:none;" aria-hidden="true">'
ACCOUNTS = [
    ("ADMIN", None), ("MANAGER", "CS"), ("STAFF", "SALES"), ("STAFF", "DRAWING"),
    ("STAFF", "PRODUCTION"), ("STAFF", "CONSTRUCTION"), ("VIEWER", None), ("FREELANCER", "SALES"),
]
WORDS = ["", "김가나", "ㄱㄱㄴ", "이력구 가짜시", "#1", "010-1234-5678", "없는말", "ㅋㅋㅋ", "  김가나  "]
STAGES = ["", "MEASURE", "DRAWING", "COMPLETED", "없는단계"]
DATES = ["", "&date_from=2026-03-01", "&date_to=2026-03-01", "&date_from=2026-03-01&date_to=2026-03-02"]
FLAGS = ["", "&from_dashboard=1", "&from_search=1", "&mine=1", "&mine=0", "&view=fragment", "&page=0", "&page=2",
         "&page=99", "&page=x", "&stage=%20MEASURE%20&date_from=%202026-03-01%20",
         "&search=김가나", "&from_search=1&mine=1", "&view=fragment&mine=1&date_from=2026-03-01"]


class Answer(NamedTuple):
    """한 번 불러 나온 모든 것."""

    status: int
    body: bytes
    headers: list[tuple[str, str]]
    given: list[tuple[str, str]]
    sql: list[tuple[str, str]]
    cached: list[tuple[str, str]]
    session: dict[str, Any]


def _doc(name: str, manager: str, **extra: Any) -> dict[str, Any]:
    parties = {"customer": {"name": name, "phone": "010-1234-5678"}, "manager": {"name": manager}}
    return {"parties": parties, "items": [{"product_name": "가짜장", "price": 1_000_000}], **extra}


def _docs(manager: str) -> list[Any]:
    """돈과 날짜가 여러 꼴로 적힌 주문 문서."""
    built = {"schedule": {"construction": {"date": "2025-03-10"}}}
    return [
        _doc("김가나", manager, **built, payment={"deposit": 300_000}),
        _doc("김가나", manager, payment={"deposit": 1_500_000}, schedule=None),
        _doc("박다라", manager, payment={"deposit": "20만 0000원"}, schedule={"construction": None}),
        _doc("박다라", manager, payment={}, workflow=None),
        _doc("김가나", manager, items=[{"product_name": "거저 준 장", "price": 0}]),
        _doc("박다라", "남의담당", items=[{"product_name": "글로 적은 값", "price": "1,000,000"}], payment={"deposit": 100}),
        _doc("박다라", "남의담당", payment={"deposit": 0}, workflow={"stage": "MEASURE"}),
        {"parties": {"customer": {"name": "값없는고객"}}, "payment": {"deposit": 50_000}},
        {"parties": {"customer": {"name": "돈없는고객"}}, "schedule": {"construction": {"date": ""}}},
        {},
        None,
    ]


@pytest.fixture()
def world(app) -> dict[str, Any]:
    """누구의 주문인지 · 단계 · 받은 날 · 문서 꼴이 고루 섞인 주문."""
    partner = PartnerOrg(name="가짜협력사")
    db_session.add(partner)
    db_session.flush()
    kinds = [(True, "MEASURE"), (False, "MEASURED"), (False, "REGIONAL_MEASURED"), (True, "DRAWING"),
             (False, "COMPLETED"), (True, "COMPLETED"), (False, "DELETED"), (False, None), (False, ""), (False, "이름없는상태")]
    ids = []
    for number, ((is_erp, status), doc) in enumerate(product(kinds, _docs("맡은사람"))):
        order = Order(
            received_date="2026-03-01", customer_name="김가나" if number % 3 else "박다라", phone="010-1234-5678",
            address="가짜시 이력구 1", product="가짜장", status="RECEIVED" if status is None else status, is_erp_order=is_erp,
            manager_name="맡은사람" if number % 2 else "남의담당", structured_data=doc,
            erp_stage_code=status if is_erp else None, partner_org_id=partner.id if number % 5 == 0 else None,
            created_at=datetime.datetime(2026, 2, 28) + datetime.timedelta(hours=number),
        )
        db_session.add(order)
        db_session.flush()
        ids.append(order.id)
    db_session.commit()
    return {"ids": ids, "partner": partner.id}


@pytest.fixture()
def ask(app, client, monkeypatch):
    """같은 요청을 옛 코드와 새 코드에 보내 모두 같은지 보고, 그 답을 돌려준다."""
    seen: list[tuple[str, str]] = []
    given: list[tuple[str, str]] = []
    counted: list[tuple[str, str]] = []
    warm: list[bool] = []
    tags: dict[tuple[str, str], str] = {}
    monkeypatch.setenv("FOMS_FRAGMENT_SHADOW_REVALIDATION_ENABLED", "1")
    for limiter in app.extensions["limiter"]:  # 천 번 넘게 불러도 '너무 많이 불렀다'는 답끼리 견주지 않게.
        monkeypatch.setattr(limiter, "enabled", False)
    # 차림표 기본값은 30초만 기억한다. 견주는 도중에 그 시간이 끝나면 한쪽만 다시 읽으므로, 시험하는 동안은 계속 기억하게 한다.
    monkeypatch.setattr(menu_choice, "_TTL_SEC", 86_400.0)
    # 관리자 머리글의 직원 목록은 60초만 기억한다. 같은 까닭으로 붙잡아 둔다.
    monkeypatch.setattr(context_processors, "_ADMIN_SWITCH_USERS_TTL_SEC", 86_400.0)
    menu_choice.clear_cache()

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        if "area_switches" in str(parameters):
            return
        # 마지막으로 들어온 때는 부를 때마다 다르다.
        seen.append((statement, "" if "SET last_login" in statement else CLOCK.sub(r"\1", str(parameters))))

    def draw(_app: Any, template: Any, context: dict[str, Any], **_rest: Any) -> None:
        drawn = OLD_TEMPLATES.get(template.name, template.name)
        given.extend((f"{drawn}: {name}", _plain(value)) for name, value in sorted(context.items()) if name not in NOT_GIVEN)

    def once(url: str, areas: str, headers: dict[str, str], signed_in: dict[str, Any], redis: FakeRedis | None = None) -> Answer:
        redis = redis or FakeRedis()
        monkeypatch.setenv(area_switch.LOCAL_ENV, areas)
        monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda: redis)
        monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
        # 담을 때 남기는 글에 화면 이름 · 조각 이름 · 열쇠 · 담아 둘 초가 들어 있다.
        monkeypatch.setattr(dashboard_cache.logger, "debug", lambda text, *words, **_rest: counted.append((text, str(words))))
        monkeypatch.setattr(dashboard_cache, "record_slice_observation", lambda name, result, _ms: counted.append((name, result)))
        with client.session_transaction() as session:
            session.clear()
            session.update(signed_in)
        seen.clear()
        given.clear()
        counted.clear()
        if headers.get("If-None-Match") == OWN_TAG:
            headers = {**headers, "If-None-Match": tags[url, areas]}
        got = client.get(url, headers=headers)
        tags[url, areas] = got.headers.get("ETag", "")
        assert 0 <= float(got.headers.get("X-FOMS-EPT-B7-RENDER-MS", 0)) < 60_000  # 값은 늘 달라 못 견주니, 말이 되는지만 본다.
        sql = list(seen)
        with client.session_transaction() as session:
            after = {name: value for name, value in session.items() if name != "last_seen_touch_ts"}
        stored = [(key, _without_digest(key, value)) for key, value in sorted(redis.kv.items())]
        return Answer(got.status_code, _page(got.data, areas), _steady(got.headers), list(given), sql, [*counted, *stored], after)

    def both(url: str, *, is_stored: bool = False, **headers: str) -> Answer:
        with client.session_transaction() as session:
            signed_in = dict(session)
        if not warm:  # 처음 한 번만 적거나 담아 두는 값(출고 설정 · 직원 목록)을 채워 옛것과 새것의 처지를 같게 한다.
            once(f"{URL}?q=김가나&from_dashboard=1", "", {}, signed_in)
            warm.append(True)
        stored = FakeRedis() if is_stored else None  # 옛 코드가 담아 둔 것을 새 코드가 이어 쓰는 처지.
        old, new = (once(url, areas, headers, signed_in, stored) for areas in ("", "history"))
        for field in ("status", "body", "given") if is_stored else Answer._fields:
            assert getattr(new, field) == getattr(old, field), f"{url}: {field}"
        return new

    event.listen(engine, "before_cursor_execute", note)
    template_rendered.connect(draw, app)
    yield both
    template_rendered.disconnect(draw, app)
    event.remove(engine, "before_cursor_execute", note)
    menu_choice.clear_cache()


def _page(body: bytes, areas: str) -> bytes:
    """견줄 화면 글. 파일로 옮긴 스타일과 스크립트를 빼고, 이어진 빈칸은 하나로 줄인다."""
    text = body.decode()
    if "erp-history-mobile-shell" in text:
        for old, new in MOVED:
            text, count = (new if areas else old).subn("", text)
            assert count == 1, f"{areas or '옛 화면'}: 옮긴 것이 {count}번 나온다"
        if not areas:
            text = SHEET_ROW.sub(r'<tr class="history-row" \1', MOVED_STYLES.sub("", text)).replace(FOLDED, " hidden>")
    return re.sub(r"\s+", " ", text).strip().encode()


def _without_digest(key: str, value: Any) -> Any:
    """지켜보기 값('화면 글의 지문|판')에서는 지문을 뺀다. 화면 글이 다르니 지문도 다르다."""
    return str(value).partition("|")[2] if key.startswith(f"{SHADOW_KEY_PREFIX}:{SHADOW_ROUTE}:") else value


def _plain(value: Any) -> str:
    """화면에 넘긴 값을 견줄 글로. 주문 같은 물건은 종류만 남긴다. 그 속은 화면에 그려진 글로 견준다."""
    if isinstance(value, dict):
        return str({name: _plain(part) for name, part in value.items()})
    if isinstance(value, (list, tuple)):
        return str([_plain(part) for part in value])
    return repr(value) if value is None or isinstance(value, (str, int, float)) else type(value).__name__


def _steady(headers: Any) -> list[tuple[str, str]]:
    """머리글을 이름 차례로. 부를 때마다 달라지는 것과 화면 글의 길이 · 지문은 이름만 남긴다."""
    return sorted((name, "" if name in CHANGING_HEADERS | OF_BODY else value) for name, value in headers)


def _fill_items(order_ids: list[int]) -> None:
    """주문마다 제품을 둘씩 넣고, 앞의 제품에는 규격과 사진을 채운다."""
    full = {"product_name": "가짜장", "quantity": 2, "width": 1200, "depth": 600, "height": 2400, "color": "흰색", "misc": "창가 <안쪽>"}
    for order in db_session.query(Order).filter(Order.id.in_(order_ids)):
        order.structured_data = {**(order.structured_data or {}), "items": [full, {"quantity": 0}]}
        db_session.add(OrderAttachment(
            order_id=order.id, filename="가짜사진.jpg", file_type="image", category="measurement", item_index=0,
            storage_key=f"orders/{order.id}/fake.jpg",
        ))
    db_session.commit()


def _log_in(client, world: dict[str, Any], role: str, team: str | None) -> None:
    is_freelancer = role == "FREELANCER"
    user = _make_user("STAFF" if is_freelancer else role, team)
    user.name = "맡은사람"
    db_session.commit()
    if is_freelancer:
        save_freelancer(
            db_session, user.id,
            {"match_name": "맡은사람", "start_month": "2020-01", "tax_type": "NONE", "active": True},
            base_version=load_settings(db_session)[0], actor_user_id=None,
        )
        db_session.add_all(
            OrderFreelancerLink(order_id=order_id, user_id=user.id, relation="CREATOR") for order_id in world["ids"][::2]
        )
        db_session.commit()
    _login(client, user)


def _addresses(world: dict[str, Any]) -> list[str]:
    choices = [f"q={words}&stage={stage}" for words, stage in product(WORDS, STAGES)]
    choices += [f"q={words}&stage={stage}{dates}" for words, stage, dates in product(WORDS[:2], STAGES[:2], DATES)]
    choices += [f"q={words}{flag}" for words, flag in product(WORDS[:3], FLAGS)]
    return choices + [f"q={words}{flag}&partner_org={world['partner']}" for words, flag in product(WORDS[:2], FLAGS[:4])]


@pytest.mark.parametrize("role, team", ACCOUNTS)
def test_list_is_the_same(client, ask, world, role, team) -> None:
    _log_in(client, world, role, team)
    answers = [ask(f"{URL}?{address}") for address in _addresses(world)]
    if team == "CONSTRUCTION":
        assert {answer.status for answer in answers} == {302}
        return
    # 같은 것이 빈 화면끼리 같은 것이 아닌지: 찾은 화면 · 빈 화면이 함께 있어야 한다.
    bodies = [answer.body.decode() for answer in answers if answer.status == 200]
    assert any("이력구" in body for body in bodies) and any("이력구" not in body for body in bodies)
    # 프리랜서는 늘 자기 주문만 보므로 주문 화면으로 돌려보내지 않는다.
    assert any(answer.status == 302 for answer in answers) == (role != "FREELANCER")
    assert any(answer.cached for answer in answers)


@pytest.mark.parametrize("role, team", [("ADMIN", None), ("STAFF", "SALES"), ("FREELANCER", "SALES")])
def test_phone_and_pictures_are_the_same(client, ask, world, monkeypatch, role, team) -> None:
    """휴대폰 · 태블릿 화면까지 함께 그리는 사람. 규격 · 색상 · 사진이 채워진 주문도 섞는다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _fill_items(world["ids"][:12])
    _log_in(client, world, role, team)
    text = "".join(ask(f"{URL}?{address}").body.decode() for address in (
        "", "q=김가나&from_dashboard=1", "q=김가나&from_search=1", "q=없는말&from_dashboard=1", "search=김가나&from_dashboard=1", "mine=1",
        "stage=MEASURE&page=2", "stage=AS&date_from=2026-03-01&date_to=2026-03-02", "date_to=2026-03-01&from_search=1&stage=COMPLETED",
    ))
    assert all(part in text for part in ("erp-history-mobile-v2", "foms-queue-card-v2", "가짜사진.jpg", "창가"))
    # 프리랜서는 조건이 없어도 자기 주문이 나와, 찾기를 권하는 빈 화면을 보지 않는다.
    assert ("erp-history-mobile-empty" in text) == (role != "FREELANCER")


def test_shell_piece_is_the_same(client, ask, world) -> None:
    """셸이 갈아 끼우는 조각과 그 주소 머리글."""
    _log_in(client, world, "ADMIN", None)
    for address in ("q=김가나&from_dashboard=1", "stage=MEASURE&page=2", ""):
        answer = ask(f"{URL}?{address}&view=fragment", **{"X-FOMS-ERP-SHELL": "1"})
        assert answer.status == 200 and "X-FOMS-Canonical-URL" in dict(answer.headers)
    # 꼬리표(ETag)를 받은 조각을 다시 부르면, 그대로인지 묻는 말에 두 코드가 같게 답한다.
    piece = f"{URL}?stage=MEASURE&view=fragment"
    assert "ETag" in dict(ask(piece, **{"X-FOMS-ERP-SHELL": "1"}).headers)
    assert ask(piece, **{"X-FOMS-ERP-SHELL": "1", "If-None-Match": OWN_TAG}).status in (200, 304)


def test_shell_piece_key_is_the_same(client, ask, world, monkeypatch) -> None:
    """조각이 그대로인지 가리는 열쇠. 주소의 값 하나하나와 '내 담당'이 들어 있어, 담아 두는 이름까지 옛것과 같다."""
    _log_in(client, world, "STAFF", "SALES")
    addresses = (
        "search=김가나&from_dashboard=1", "q=김가나&from_search=1", "date_from=2026-03-01", "date_to=2026-03-02",
        "stage=MEASURE&mine=1", "stage=MEASURE&mine=0", "stage=MEASURE&page=2", f"stage=MEASURE&partner_org={world['partner']}",
    )
    for address in addresses:
        assert SHADOW_HEADER in dict(ask(f"{URL}?{address}&view=fragment", **{"X-FOMS-ERP-SHELL": "1"}).headers), address
    # 모르는 값이 섞이면 열쇠를 만들지 않고, 지켜보기를 끄면 아무것도 붙이지 않는다.
    assert SHADOW_HEADER not in dict(ask(f"{URL}?stage=MEASURE&몰라=1&view=fragment", **{"X-FOMS-ERP-SHELL": "1"}).headers)
    monkeypatch.delenv("FOMS_FRAGMENT_SHADOW_REVALIDATION_ENABLED")
    assert SHADOW_HEADER not in dict(ask(f"{URL}?{addresses[2]}&view=fragment", **{"X-FOMS-ERP-SHELL": "1"}).headers)


@pytest.mark.parametrize("role, team", [("ADMIN", None), ("STAFF", "SALES")])
def test_team_in_the_address_is_the_same(client, ask, world, role, team) -> None:
    """주문 화면에 있는지 볼 때, 주소의 팀은 관리자에게는 듣지 않고 직원에게만 듣는다."""
    _log_in(client, world, role, team)
    for wanted in ("CS", "SALES", "DRAWING", "PRODUCTION"):
        ask(f"{URL}?q=김가나&team={wanted}&mine=0")


def test_new_code_reads_what_old_code_stored(client, ask, world) -> None:
    """스위치를 켠 순간, 옛 코드가 담아 둔 값을 새 코드가 그대로 받아 쓴다."""
    _log_in(client, world, "STAFF", "SALES")
    for address in ("q=김가나", "stage=MEASURE&page=2", "q=없는말", "mine=1&date_from=2026-03-01"):
        answer = ask(f"{URL}?{address}&from_dashboard=1", is_stored=True)
        assert ("page_rows", "hit") in answer.cached


def test_no_way_to_know_my_orders_is_the_same(client, ask, world, monkeypatch) -> None:
    """누구 주문인지 가릴 조건이 하나도 없으면, 모두 보여 주지 않고 한 건도 보여 주지 않는다."""
    _log_in(client, world, "STAFF", "SALES")
    for module in ("foms.web.orders.history", "foms.areas.history.queries.history"):
        monkeypatch.setattr(f"{module}.build_mine_sql_filter", lambda _user: [])
    for address in ("mine=1&q=김가나", "mine=1"):
        assert dict(ask(f"{URL}?{address}").given)["orders/history_dashboard.html: total_orders"] == "0"


def test_signed_out_is_the_same(ask, world) -> None:
    assert ask(URL).status in (302, 401)
