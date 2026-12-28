"""AS 화면의 주소 셋이 갈래마다 옛 코드와 똑같이 답하는지 본다."""

from __future__ import annotations

import datetime
import json

import pytest
import time_machine

from db import db_session
from foms.areas.as_board.queries import page_orders
from foms.areas.as_board.service import link_drift
from foms.services import as_dashboard_display as old_display
from foms.web.cs import as_dashboard as old_page
from models import Order, OrderAttachment
from tests.areas.as_board.list_samples import seed_orders
from tests.areas.as_board.page_samples import ask_both, check_same  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.support.session_login import login_new_user

NOW = datetime.datetime(2026, 12, 15, 3, 0, tzinfo=datetime.timezone.utc)
MISSING = 987654


@pytest.fixture(autouse=True)
def _still_clock():
    with time_machine.travel(NOW, tick=False):
        yield


@pytest.fixture
def ids(app) -> dict[str, int]:
    """목록 줄과, 담당이 적힌 주문 하나."""
    made = seed_orders(db_session)
    mine = Order(received_date="2026-12-01", customer_name="담당 있는 집", phone="010-0000-0000", address="서울",
                 product="붙박이장", status="AS_RECEIVED", is_erp_order=True, as_axis_status="RECEIVED",
                 as_received_date="2026-12-02", manager_name="홍길동", structured_data={})
    db_session.add(mine)
    db_session.commit()
    return {**made, "담당 있는 집": mine.id}


def _login(client, role: str = "ADMIN", team: str | None = "CS", **more) -> int:
    return login_new_user(client, "page_same", role, team, name="홍길동", **more)


LISTS = {
    "그냥": "",
    "완료 탭": "tab=completed",
    "영업/택배 탭": "tab=sales_delivery",
    "모르는 탭": "tab=x",
    "묶음": "bucket=pending",
    "모르는 묶음": "bucket=x",
    "다른 탭의 묶음": "tab=completed&bucket=pending",
    "상태": "status=AS_RECEIVED",
    "모르는 상태": "status=RECEIVED",
    "비용 유상": "billing=paid",
    "비용 무상": "billing=free",
    "비용 미정과 묶음": "billing=undecided&bucket=pending",
    "협력사": "partner_org=1",
    "협력사 모두": "partner_org=all",
    "협력사 글자": "partner_org=x",
    "내 것": "mine=1",
    "내 것과 상태": "mine=1&status=AS_RECEIVED&partner_org=all",
    "날짜": "date=2026-12-10",
    "조각": "foms_shell=fragment&view=x",
    "늦게 받는 표": "as_pc_table=1&tab=completed&foms_shell=fragment",
    "접수일 오름차순": "sort_dir=ASC%20",
    "방문일 내림차순": "sort_key=%20Visit",
    "방문일 오름차순": "sort_key=visit&sort_dir=asc",
    "완료일 오름차순": "sort_key=completed&sort_dir=asc",
    "모르는 정렬": "sort_key=x&sort_dir=x",
    "쪽 0": "page=0",
    "쪽 음수": "page=-3",
    "쪽 넘침": "page=9",
    "쪽 글자": "page=x",
    "빈 목록에서 넘친 쪽": "q=없는손님&page=9",
    "여럿 걸리는 검색": "q=배정&sort_dir=asc",
    "빈칸 낀 검색": "q=비용%20유상",
    "빈칸뿐인 검색": "q=%20%20",
    "검색과 탭": "q=배정&tab=sales_delivery&billing=paid",
    "번호 0 과 검색": "focus_order=0&q=배정",
    "번호 0 과 영업/택배": "focus_order=0&q=영업택배",
    "번호가 글자": "focus_order=x&q=배정",
}


@pytest.mark.parametrize("name", list(LISTS))
def test_list_same(client, ids, ask_both, name):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    _login(client)
    old, new = ask_both(f"/erp/as?{LISTS[name]}")
    check_same(old, new)
    kind = "fragment" if "foms_shell" in LISTS[name] else "page"
    assert old.status == 200 and old.drawn[-1][0] == f"as_board/{kind}.html"


MOVES = {
    "지도": ("open_map=1&q=영업택배", "dashboard=as"),
    "지도와 묶음": ("open_map=1&bucket=%20pending%20", "bucket=pending"),
    "지도와 모르는 묶음": ("open_map=1&bucket=x", "dashboard=as"),
    "영업/택배": ("q=영업%20/%20택배&billing=paid&sort_dir=ASC", "sort_dir=asc"),
    "영업/택배 내 것": ("q=영업택배&mine=1&sort_dir=x", "mine=1"),
    "하나뿐인 이름, 완료": ("q=기사님이%20끝낸%20건", "tab=completed"),
    "하나뿐인 이름, 영업/택배": ("q=전달끝어긋남&sort_dir=asc", "tab=sales_delivery"),
    "하나뿐인 이름, 미완료": ("q=미결%20뒤%20옛%20방문일&tab=completed&billing=paid", "billing=paid"),
    "하나뿐인 이름, 내 것": ("q=담당있는집&mine=1", "mine=1"),
}


@pytest.mark.parametrize("name", list(MOVES))
def test_move_same(client, ids, ask_both, name):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    _login(client)
    query, expected = MOVES[name]
    old, new = ask_both(f"/erp/as?{query}")
    check_same(old, new)
    assert old.status == 302 and expected in old.move_to


def test_blank_status_move_same(client, ids, ask_both):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """상태가 빈 주문으로 넘길 때는 상태 거르기를 비워 둔다."""
    db_session.get(Order, ids["담당 있는 집"]).status = ""
    db_session.commit()
    _login(client)
    old, new = ask_both("/erp/as?q=담당있는집")
    check_same(old, new)
    assert old.status == 302 and "status=&" in old.move_to


@pytest.mark.parametrize(("name", "more", "status"), [
    ("기사님이 끝낸 건", "", 302),
    ("기사님이 끝낸 건", "&from_alert=1&q=배정&billing=paid&status=AS_COMPLETED", 302),
    ("기사님이 끝낸 건", "&from_alert=2&sort_dir=asc", 302),
    ("기사님이 끝낸 건", "&tab=completed&sort_dir=asc", 200),
    ("배정", "&tab=completed&mine=1", 302),
    ("배정", "&tab=sales_delivery&q=영업택배", 200),
    ("미결", "&from_alert=1", 200),
    ("미결", "&billing=paid&bucket=pending", 200),
    ("없는 주문", "", 200),
])
def test_focus_same(client, ids, ask_both, name, more, status):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    _login(client)
    old, new = ask_both(f"/erp/as?focus_order={ids.get(name, MISSING)}{more}")
    check_same(old, new)
    assert old.status == status


@pytest.mark.parametrize("query", ["page=2", "page=9", "page=9&q=붙박이장", "page=2&sort_key=visit&sort_dir=asc"])
def test_many_pages_same(client, app, ask_both, query):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """백 건이 넘어 두 쪽이 될 때."""
    seed_orders(db_session, copies=5)
    db_session.commit()
    _login(client)
    old, new = ask_both(f"/erp/as?{query}")
    check_same(old, new)
    assert (old.drawn[-1][1]["page"], old.drawn[-1][1]["total_pages"]) == (2, 2)
    assert 0 < len(old.drawn[-1][1]["rows"]) < 100


def test_nobody_knows_mine_same(client, ids, ask_both, monkeypatch):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """내 것을 가릴 조건이 하나도 없으면 빈 목록이다."""
    _login(client)
    for module in (old_page, page_orders):
        monkeypatch.setattr(module, "build_mine_sql_filter", lambda user: [])
    old, new = ask_both("/erp/as?mine=1")
    check_same(old, new)
    assert old.drawn[-1][1]["total_orders"] == 0


def _device(client, monkeypatch, user_id: int, *, phone: bool) -> None:
    """폰이면 폰 화면을 켜고 쿠키도 폰으로, 아니면 PC 로 맞춘다."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.delenv("FOMS_V3_AS_THUMB_ENABLED", raising=False)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user_id) if phone else "")
    client.set_cookie("foms_ptr", "coarse" if phone else "fine")
    client.set_cookie("foms_vw", "narrow" if phone else "wide")


@pytest.mark.parametrize(("role", "team", "phone"), [
    ("STAFF", "CONSTRUCTION", False),  # 폰으로 열면 기사님 화면이 나온다(맨 아래 시험)
    *((role, team, phone) for phone in (True, False)
      for role, team in (("MANAGER", "SALES"), ("VIEWER", "CS"), ("STAFF", None), ("STAFF", "ACCOUNTING"))),
])
def test_viewer_same(client, ids, ask_both, monkeypatch, role, team, phone):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """보는 사람과 기기에 따라. 시공팀에게는 사진이 없고, 작은 그림 자리는 폰에만 켜진다."""
    installer = {"as_installer": True} if team == "CONSTRUCTION" else {}
    _device(client, monkeypatch, _login(client, role, team, **installer), phone=phone)
    for query in ("", "bucket=pending&foms_shell=fragment"):
        old, new = ask_both(f"/erp/as?{query}")
        check_same(old, new)
        values = old.drawn[-1][1]
        assert values["can_view_as_photos"] is (team != "CONSTRUCTION")
        assert values["rows"] and all(row["as_thumb_enabled"] is phone for row in values["rows"])


@pytest.mark.parametrize("address", ["", "/card-detail/{}", "/timeline/{}"])
def test_freelancer_same(client, ids, ask_both, monkeypatch, address):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """프리랜서에게는 줄이 가리키는 다른 주문 가운데 읽을 수 없는 것을 가린다."""
    freelancer = _login(client, "STAFF", "SALES")
    for module in (old_display, link_drift):
        monkeypatch.setattr(module, "is_list_freelancer", lambda viewer: viewer.id == freelancer)
        monkeypatch.setattr(module, "user_can_read_order", lambda _viewer, _order: False)
    old, new = ask_both("/erp/as" + (address.format(ids["배정"]) if address else "?tab=sales_delivery"))
    check_same(old, new)
    values = old.drawn[-1][1] if not address else {"rows": [old.drawn[0][1]["r"]]}
    assert [row["sales_delivery_link"] for row in values["rows"] if row["id"] == ids["배정"]] == [None]


def test_partner_cookie_same(client, ids, ask_both):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """협력사와 내 것은 쿠키로도 고른다."""
    _login(client)
    client.set_cookie("foms_partner_org", "1")
    client.set_cookie("erp_mine_only", "1")
    check_same(*ask_both("/erp/as"))


def test_installer_phone_same(client, ids, ask_both, monkeypatch):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """AS 담당 기사님 폰은 주소 값을 읽기 전에 기사님 화면으로 답한다."""
    _device(client, monkeypatch, _login(client, "STAFF", "CONSTRUCTION", as_installer=True), phone=True)
    old, new = ask_both("/erp/as?open_map=1")
    assert old.status == 200 and old.drawn[-1][0] == "cs/as_installer.html"
    assert new == old


@pytest.mark.parametrize("address", ["card-detail", "timeline"])
@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"])
@pytest.mark.parametrize("query", ["", "?readonly=1", "?readonly=0"])
def test_pieces_same(client, ids, ask_both, address, role, query):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    """기록 창과 카드 펼침 조각. 기록에 붙은 사진도 줄마다 묶인다."""
    order_id = ids["AS 내용 둘과 기록"]
    for no, (log_id, key, small, kind) in enumerate([
        ("a", "as/1.jpg", "as/1_t.jpg", None), ("a", "as/2.jpg", None, "drawing"), ("b", "", None, None),
        (None, "as/3.jpg", None, None), ("b", "as/4.pdf", None, None),
    ]):
        db_session.add(OrderAttachment(
            order_id=order_id, filename="" if no == 1 else f"{no}.jpg", storage_key=key, thumbnail_key=small,
            file_type="document" if key.endswith("pdf") else "image", category="as", as_log_id=log_id, as_kind=kind,
            created_at=datetime.datetime(2026, 12, 9 - no)))
    db_session.commit()
    _login(client, role)
    old, new = ask_both(f"/erp/as/{address}/{order_id}{query}")
    check_same(old, new)
    assert old.status == 200
    shown = json.dumps(old.drawn[0][1]["r"]["as_round_chart_view"], default=str, ensure_ascii=False)
    assert "as/1_t.jpg" in shown and "as/3.jpg" not in shown


@pytest.mark.parametrize("address", ["card-detail", "timeline"])
@pytest.mark.parametrize("why", ["없는 번호", "AS 가 없음", "지운 주문"])
def test_missing_piece_same(client, ids, ask_both, address, why):  # noqa: F811 — 위에서 받은 준비물을 쓴다
    order_id = MISSING
    if why != "없는 번호":
        order_id = ids["미결"]
        order = db_session.get(Order, order_id)
        if why == "지운 주문":
            order.deleted_at = NOW
        else:
            order.status, order.as_axis_status, order.as_received_date = "RECEIVED", None, None
            order.structured_data = {}
        db_session.commit()
    _login(client)
    old, new = ask_both(f"/erp/as/{address}/{order_id}")
    check_same(old, new)
    assert old.status == 404
