"""생산 공정에 관한 실제 글자를 손으로 적어 두는 단 한 곳.

다른 생산 화면 시험은 ``tests/support/production_roles.py`` 의 구실 이름(첫 작업 · 마지막 작업 · 아무 작업)으로 부른다.
그래서 공정 규칙이 바뀌면 여기가 먼저 빨개진다. 앱 상수를 앱 상수와 견주면 아무것도 못 잡으니 값은 손으로 적는다.
"""
from __future__ import annotations

import datetime
import re

from foms.services.datetime_kst import get_today_kst
from foms.services.production import part_constants as constants
from foms.services.production.steps import PRODUCTION_STEP_DEFS, VIEW_ONLY_STEP_KEYS
from tests.support import production_roles as roles
from tests.support import production_words_complete as complete
from tests.support import production_words_home as home
from tests.support.production_find import has_row, row_of
from tests.support.production_open_home import HOME, cohort, open_home  # noqa: F401
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_orders import first_open_day, lead, plain_order, put_mark, user_of, worker
from tests.support.production_part_claim_seed import current_runs, login, mark, row
from tests.support.production_press import claim, done, give, start, unclaim

#: 공정 열쇠 · 한글 이름 · 차례.
PARTS = (("cut", "재단"), ("edge", "엣지"), ("assemble", "조립"), ("inspect", "검수"))
FIX_HERE = "공정 규칙이 정말로 바뀐 것이면 여기 한 곳만 고치십시오. 그런 적이 없다면 앱이 잘못 바뀐 것입니다."
#: 줄에 붙으면 특별한 주문이라는 표시(바뀜 · 보류 · 도면 바뀜 · 다른 공장 · 바로가기로 고름).
SPECIAL = {"is-chg", "is-hold", "is-revise", "is-elsewhere", "is-focus"}
LATENESS = {"is-late", "is-tight"}


def test_part_keys_names_and_order():
    named = tuple((key, constants.PRODUCTION_PART_LABELS[key]) for key in constants.PRODUCTION_PART_KEYS)
    assert named == PARTS, f"공정의 열쇠 · 이름 · 차례가 달라졌습니다. {FIX_HERE}"
    assert PRODUCTION_STEP_DEFS == PARTS, f"주문에 적는 공정 칸의 열쇠 · 이름 · 차례가 달라졌습니다. {FIX_HERE}"


def test_view_only_part_is_edge():
    assert constants.VIEW_ONLY_PARTS == ("edge",), f"보기만 하는 공정이 달라졌습니다. {FIX_HERE}"
    assert VIEW_ONLY_STEP_KEYS == {"edge"}, f"공정 칸에서 세지 않는 공정이 달라졌습니다. {FIX_HERE}"


def test_parts_that_take_basic_and_color_labels():
    assert constants.BASIC_ALLOWED_PARTS == ("cut", "assemble"), \
        f"'기본'(조립은 '조립 없음')을 쓸 수 있는 공정이 달라졌습니다. {FIX_HERE}"
    assert constants.COLOR_LABEL_PARTS == ("cut", "edge"), f"색 이름표를 다는 공정이 달라졌습니다. {FIX_HERE}"


def test_role_names_point_at_these_parts():
    pointed = (roles.FIRST_WORK, roles.NEXT_WORK, roles.LAST_WORK, roles.ANY_WORK)
    assert pointed == ("cut", "assemble", "inspect", "assemble"), f"첫 · 둘째 · 마지막 · 아무 작업 공정이 달라졌습니다. {FIX_HERE}"
    assert roles.VIEW_ONLY == ("edge",), f"보기만 하는 공정이 달라졌습니다. {FIX_HERE}"
    assert roles.label(roles.LAST_WORK) == "검수", f"마지막 작업 공정의 이름이 달라졌습니다. {FIX_HERE}"
    after = {key: roles.rest_after(key) for key, _ in PARTS}
    assert after == {"cut": ("assemble", "inspect"), "edge": ("assemble", "inspect"), "assemble": ("inspect",),
                     "inspect": ()}, f"공정 뒤에 남는 작업 공정이 달라졌습니다. {FIX_HERE}"


def _row_classes(client, url: str) -> dict[int, set[str]]:
    """날짜 판에 선 주문 줄들의 class — 주문 번호별."""
    resp = client.get(url)
    assert resp.status_code == 200, url
    tags = re.findall(r'<(?:a|div)\s+class="([^"]*)"[^<>]*?data-foms-home-dayrow="(\d+)"', resp.get_data(as_text=True))
    return {int(oid): set(classes.split()) for classes, oid in tags}


def test_plain_order_draws_without_special_marks(client, monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    near, far, waiting = plain_order(), plain_order(day=14), plain_order(day=14, started=False)
    assert first_open_day() == get_today_kst() + datetime.timedelta(days=1), \
        f"생산 첫 화면이 처음 펴는 날이 내일이 아닙니다. {FIX_HERE}"
    login(client, lead())
    for device in (TABLET, PC):
        set_cookies(client, device)
        first = _row_classes(client, HOME)
        assert set(first) == {near.id}, "첫 화면에는 처음 펴는 날의 주문만 서야 합니다."
        assert not first[near.id] & SPECIAL, f"가장 단순한 주문에 특별 표시가 붙었습니다: {first[near.id] & SPECIAL}"
        later = _row_classes(client, f"{HOME}?tab=date&day=later")
        assert set(later) == {far.id, waiting.id}, "먼 날 주문 두 건이 '그 뒤' 판에 서야 합니다."
        for classes in later.values():
            marks = classes & (SPECIAL | LATENESS)
            assert not marks, f"시공이 넉넉히 남은 주문에 표시가 붙었습니다: {marks}"


def test_people_and_press_helpers_work(client):
    alone, other, boss = worker(), worker(), lead()
    order = plain_order(sheets=3)
    assert claim(client, alone, order).status_code == 200
    assert done(client, None, order).status_code == 200
    assert row(order.id, order.keys[0], roles.ANY_WORK).state == "DONE"

    assert give(client, boss, order, 1, to=alone).status_code == 200
    assert give(client, None, order, 1, to=other, holder=alone).status_code == 200
    assert row(order.id, order.keys[1], roles.ANY_WORK).picked_by_user_id == other.id

    many = worker(parts=[roles.FIRST_WORK, roles.LAST_WORK])
    assert claim(client, many, order, 2, roles.FIRST_WORK).status_code == 200

    put_mark(order, 2, roles.ANY_WORK, "NEED", alone)
    assert done(client, alone, order, 2).status_code == 200

    waiting = plain_order(started=False)
    assert start(client, boss, waiting).status_code == 200
    assert current_runs(waiting.id) == 1


def test_each_stage_shows_its_own_words(client, cohort):  # noqa: F811
    """단계를 골라 만든 주문은 첫 화면 줄에 자기 단계의 글만 보인다."""
    drawing, confirm = plain_order(stage="DRAWING"), plain_order(stage="CONFIRM")
    waiting, working = plain_order(started=False), plain_order()
    made, visit = plain_order(stage="CONSTRUCTION"), plain_order(stage="AS_RECEIVED")
    dropped = plain_order(cancelled=True)
    html = open_home(client, lead(), tab="date", device=PC)
    said = {drawing: home.STAGE_DRAWING, confirm: "컨펌 기다림", waiting: home.STAGE_WAITING,
            made: complete.COMPLETE}
    for order, words in {**said, working: None}.items():
        own = row_of(html, order)
        assert [other for other in said.values() if other in own] == ([words] if words else []), own
    # AS · 취소 줄은 표지가 달라 row_of 가 자르지 않는다. 표지부터 다음 줄 앞까지를 본다.
    revisit = html.split(f'data-foms-home-revisit="{visit.id}"', 1)[1].split('class="fpc-r ', 1)[0]
    assert "AS 기사" in revisit and visit.name in revisit, revisit
    assert not has_row(html, visit) and not has_row(html, dropped)
    gone = html.split(f'data-foms-home-cancel="{dropped.id}"', 1)[1].split('class="fpc-r ', 1)[0]
    assert home.ORDER_CANCELLED in gone and dropped.name in gone, gone


def test_unclaim_really_releases(client):
    """시작 취소를 누르면 맡은 사람 칸이 빈다. 남의 것은 반장이 ``holder`` 를 적어 취소하고, 그 사람만 빠진다."""
    who, mate, boss = worker(), worker(), lead()
    order = plain_order(sheets=2)

    def holder_of(sheet: int) -> int | None:
        """그 장을 맡고 있는 사람 번호."""
        found = row(order.id, order.keys[sheet], roles.ANY_WORK)
        return found.picked_by_user_id if found else None

    assert claim(client, who, order, 0).status_code == 200
    assert claim(client, None, order, 1).status_code == 200
    assert unclaim(client, None, order, 0).status_code == 200
    assert (holder_of(0), holder_of(1)) == (None, who.id)
    login(client, mate)
    assert mark(client, order, 1, roles.ANY_WORK, "join", "need").status_code == 200  # 같이 작업
    assert unclaim(client, boss, order, 1, holder=mate).status_code == 200  # 둘 가운데 mate 만 뺀다
    assert holder_of(1) == who.id
    assert unclaim(client, boss, order, 1, holder=who).status_code == 200
    assert holder_of(1) is None


def test_lead_can_hold_several_parts(client):
    """``lead(parts=...)`` 는 공정 여러 개를 맡은 반장이고, ``user_of`` 는 그 사람의 계정 줄을 준다."""
    boss = lead(parts=[roles.FIRST_WORK, roles.LAST_WORK])
    assert user_of(boss).id == boss.id
    assert user_of(boss).production_parts == [roles.FIRST_WORK, roles.LAST_WORK]
    assert claim(client, boss, plain_order(), 0, roles.FIRST_WORK).status_code == 200
