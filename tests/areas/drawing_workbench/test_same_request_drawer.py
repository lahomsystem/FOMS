"""요청 서랍을 열고 [확인]을 누를 때 새 주소가 옛 주소와 같은 답을 주고 같은 것을 남기는지 견준다."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

import foms.areas.drawing_workbench.queries.request_drawer as new_queries
import foms.areas.drawing_workbench.service.request_drawer as new
import foms.areas.drawing_workbench.service.request_drawer_rows as row_rules
import foms.areas.drawing_workbench.service.tablet_pc_same as new_tablet
import foms.services.drawing.request_drawer as old
import foms.services.drawing.tablet_pc_same as old_tablet
from db import db_session
from models import NotificationUserState, Order, PartnerOrg
from tests.areas.drawing_workbench import drawer_world as world
from tests.areas.drawing_workbench.drawer_sides import DrawerSides, sql_count
from tests.areas.drawing_workbench.drawer_world import CANCELLED, DAY, FACTORY, REMAKE, REVISION, URGENT

SWITCH = "FOMS_DRAWING_REQUEST_DRAWER"


# ---- 누가 보나 -------------------------------------------------------------------------------------
@pytest.mark.parametrize(("team", "role", "status"), [
    ("DRAWING", "STAFF", 200), ("DRAWING", "MANAGER", 200), (None, "ADMIN", 200), ("SALES", "STAFF", 403),
    ("CS", "MANAGER", 403), ("PRODUCTION", "STAFF", 403), ("DRAWING", "VIEWER", 403)])
def test_who(drawer: DrawerSides, team: str | None, role: str, status: int) -> None:
    """도면팀 직원과 관리자만 본다. 도면팀이어도 보기만 하는 계정은 못 본다."""
    who = world.person("홍길동", team, role)
    if status == 200:
        assert drawer.get(who) == {"today": "2026-03-10", "watch": role == "ADMIN", "items": []}
        return
    assert drawer.get(who, status)["said"]["error"] == "도면팀만 볼 수 있습니다."
    drawer.dismiss(who, {"note_ids": [1]}, status)


def test_not_logged_in(drawer: DrawerSides) -> None:
    drawer.get(None, 401)
    drawer.dismiss(None, {"note_ids": [1]}, 401)


@pytest.mark.parametrize("value", ["0", "off", "", None])
def test_switch_off(drawer: DrawerSides, staff: Any, monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv(SWITCH)
    else:
        monkeypatch.setenv(SWITCH, value)
    drawer.get(staff.me, 404)
    drawer.dismiss(staff.admin, {"note_ids": [1]}, 404)


@pytest.mark.parametrize("on", ["1", "0", None])
@pytest.mark.parametrize("changed", [
    {}, {"team": "SALES"}, {"role": "ADMIN", "team": None}, {"role": " admin ", "team": "CS"}, {"role": None}, {"is_active": False},
    {"is_active": None}, {"partner_org_id": 3}, {"role": "ADMIN", "partner_org_id": 3}, {"role": "ADMIN", "is_active": False},
    {"role": "VIEWER"}])
def test_applies(monkeypatch: pytest.MonkeyPatch, changed: dict[str, Any], on: str | None) -> None:
    """서랍과 태블릿의 PC 화면은 같은 사람에게 보이고, 스위치는 따로다. 적지 않은 스위치는 꺼진 것이다."""
    assert new_tablet.MARKER_CLASS == old_tablet.MARKER_CLASS
    user = SimpleNamespace(**{"role": "STAFF", "team": "DRAWING", "is_active": True, "partner_org_id": None, **changed})
    for one, two, env, other in ((old, new, SWITCH, old_tablet.SWITCH_ENV), (old_tablet, new_tablet, old_tablet.SWITCH_ENV, SWITCH)):
        monkeypatch.delenv(env, raising=False)
        if on is not None:
            monkeypatch.setenv(env, on)
        monkeypatch.setenv(other, "0" if on == "1" else "1")
        assert two.applies(user) is one.applies(user)
        assert two.applies(None) is one.applies(None) is False
        assert two.applies(user) is False or on == "1"


# ---- 도면팀이 여는 서랍 -----------------------------------------------------------------------------
def test_member_sees_every_kind(drawer: DrawerSides, staff: Any) -> None:
    """공장 요청 · 수정 요청 · 고친 요청 · 취소 · 긴급 · 재시공 · AS 가 한 서랍에 나온다."""
    me, sales, maker = staff.me, staff.sales, staff.maker
    undone = world.revision(sales, 400)
    first = world.order(5, me, drawing_fix={"requests": [world.factory("r1", maker, 100)]}, drawing_transfer_history=[
        world.revision(sales, 300, edited_at=world.text_at(350), edited_by_user_id=sales.id), world.cancel(sales, 450, undone)])
    again = world.order(-20, me, stage="CONSTRUCTION", remake=world.remake("RECEIVED", "2026-03-15"))
    visit = world.order(1, None, as_drawing={"rounds": [world.as_round("r1", "WAITING", sales, 500)]},
                        schedule={"as_visit": {"date": "2026-03-12"}})
    gone = world.order(5, me, deleted=True)
    ids = {"factory": world.note(FACTORY, first, 101, maker, me),
           "first": world.note(REVISION, first, 301, sales, me, read_at=310),
           "edit": world.note(REVISION, first, 351, sales, me, title="도면 수정요청 고침"),
           "hidden": world.note(REVISION, first, 401, sales, me),
           "cancel": world.note(CANCELLED, first, 451, sales, me, read_at=460),
           "urgent": world.note(URGENT, None, 460, staff.other, me), "remake": world.note(REMAKE, again, 470, sales, me),
           "as": world.note(world.AS_ASK, visit, 501, sales, me), "gone": world.note(FACTORY, gone, 100, maker, me)}
    for kind in ("ERP_ORDER_CHANGED", "DRAWING_CUSTOMER_CONFIRMED", "DRAWING_DEADLINE_DUE"):
        world.note(kind, first, 600, sales, me)
    world.note(FACTORY, first, 100, maker, staff.other)
    data = drawer.get(me)
    found = {row["id"]: row for row in data["items"]}
    assert data["watch"] is False
    assert set(found) == {ids[name] for name in ("factory", "edit", "cancel", "urgent", "remake", "as")}
    assert [found[ids[name]]["src"] for name in ("factory", "edit", "urgent", "remake", "as")] == [
        "factory", "sales", "urgent", "remake", "as"]
    assert found[ids["edit"]]["note_ids"] == [ids["first"], ids["edit"]]
    assert found[ids["cancel"]]["note_ids"] == [ids["hidden"], ids["cancel"]]
    assert found[ids["as"]]["visit"] == "2026-03-12"
    assert found[ids["cancel"]]["text"] == "그대로 하기로 함" and found[ids["urgent"]]["open_url"]


def test_member_sql(drawer: DrawerSides, staff: Any) -> None:
    """알림에서 한 번, 주문에서 한 번 읽는다. 주문이 없으면 주문은 읽지 않는다."""
    world.note(URGENT, None, 10, staff.sales, staff.me)
    assert drawer.get(staff.me)["items"]
    seen = drawer._ask("GET", "/erp/api/drawing-workbench/request-drawer", staff.me, 200)
    assert sql_count(seen, "FROM notifications") == 1 and sql_count(seen, "FROM orders") == 0
    world.note(URGENT, world.order(2), 20, staff.sales, staff.me)
    seen = drawer._ask("GET", "/erp/api/drawing-workbench/request-drawer", staff.me, 200)
    assert sql_count(seen, "FROM notifications") == 1 and sql_count(seen, "FROM orders") == 1
    assert dict(seen["headers"])["Cache-Control"] == "private, no-store"


def test_old_notes_are_left_out(drawer: DrawerSides, staff: Any) -> None:
    """45일이 지난 알림은 읽지 않는다. START 는 지금보다 이틀 앞이다."""
    kept = world.note(URGENT, None, -43 * DAY, staff.sales, staff.me, staff.other)
    world.note(URGENT, None, -43 * DAY - 1, staff.sales, staff.me, staff.other, title="지난 것")
    assert set(drawer.rows(staff.me)) == set(drawer.rows(staff.admin)) == {kept}


def test_broken_pieces(drawer: DrawerSides, staff: Any) -> None:
    """주문 기록의 조각이 엉뚱한 꼴이어도 줄이 나온다."""
    broken = world.order(None, None, drawing_transfer_history={}, drawing_fix=[], drawing_assignees="글", as_drawing=[], remake=[],
                         schedule={"as_visit": "글"}, shipment={"as_log": {}}, as_lifecycle=[])
    ids = [world.note(kind, broken, sec, staff.sales, staff.me)
           for sec, kind in enumerate((FACTORY, REVISION, CANCELLED, REMAKE, world.AS_ASK))]
    assert set(drawer.rows(staff.me)) == set(ids)


WHOLE = {"drawing_transfer_history": [{"action": "TRANSFER"}], "drawing_fix": {"requests": []}, "drawing_assignees": [{"id": 1}],
         "as_drawing": {"rounds": []}, "remake": {"cycles": []}, "schedule": {"as_visit": {"date": "2026-03-12"}},
         "shipment": {"as_log": [{"at": "2026-03-01"}]}, "as_lifecycle": {"cycles": []}}
WRONG = {**dict.fromkeys(WHOLE, "글"), "assignments": "글", "schedule": {"as_visit": "글"}, "shipment": {"as_log": "글"}}


def test_pieces_read(drawer: DrawerSides, staff: Any) -> None:
    """주문과 알림에서 읽어 온 칸이 하나하나 같다. 꼴이 다른 조각은 빈 것으로, 지운 주문은 없는 것으로 친다."""
    whole, wrong, gone, marked = (world.order(5, staff.me, **pieces) for pieces in (WHOLE, WRONG, {"deleted": True}, {}))
    db_session.get(Order, marked).status = "DELETED"
    db_session.commit()
    ids = {whole, wrong, gone, marked}
    read = new_queries.load_orders(db_session, ids, row_rules.SD_PIECES)
    assert read == old._orders(db_session, ids) and set(read) == {whole, wrong}
    assert all(read[whole].get(name) for name in _names_of(WHOLE)) and not any(read[wrong].get(name) for name in _names_of(WRONG))
    for sec, state in enumerate(("read_at", "ack_at", "archived_at")):
        world.note(URGENT, whole, sec, staff.sales, staff.me, **{state: 50})
    found = new_queries.load_notes(db_session, staff.me.id, row_rules.TYPES)
    assert len(found) == 3 and found == old._notes(db_session, staff.me.id)


def _names_of(pieces: dict[str, Any]) -> set[str]:
    """주문 기록의 조각이 서랍에서 쓰이는 이름."""
    names = {"drawing_transfer_history": "history", "drawing_fix": "fix", "schedule": "as_visit", "shipment": "as_log"}
    return {names.get(name, name) for name in pieces}


# ---- 관리자가 보는 도면팀 서랍 -----------------------------------------------------------------------
def test_admin_reads_team_notes_once(drawer: DrawerSides, staff: Any) -> None:
    oid = world.order(5, staff.me, drawing_fix={"requests": [world.factory("w1", staff.maker, 100)]})
    both = world.note(FACTORY, oid, 100, staff.maker, staff.me)
    world.mark(both, staff.other, read_at=300, ack_at=310)
    alone = world.note(URGENT, oid, 200, staff.sales, staff.other)
    world.note(URGENT, oid, 210, staff.sales, staff.sales)
    data = drawer.get(staff.admin)
    rows = {row["id"]: row for row in data["items"]}
    assert data["watch"] is True and set(rows) == {both, alone}
    assert rows[both]["unseen"] is False and rows[alone]["unseen"] is True


def test_admin_team_is_only_working_people(drawer: DrawerSides, staff: Any) -> None:
    """쉬는 사람 · 협력사 계정 · 보기만 하는 계정이 받은 알림은 관리자 서랍에 없다."""
    org = PartnerOrg(name="CLAUDE-TEST-협력사")
    db_session.add(org)
    db_session.commit()
    away = [world.person("김철수", "DRAWING", is_active=False), world.person("김철수", "DRAWING", "PARTNER", partner_org_id=org.id),
            world.person("김철수", "DRAWING", "VIEWER"), world.person("김철수", "SALES")]
    for sec, who in enumerate(away):
        world.note(URGENT, None, sec * 500, staff.sales, who, title=f"긴급 {sec}")
    shown = world.note(URGENT, None, 9000, staff.sales, world.person("김철수", "DRAWING", "MANAGER"))
    assert set(drawer.rows(staff.admin)) == {shown}


@pytest.mark.parametrize(("gap", "title", "together"), [(1, "긴급", True), (130, "긴급", False), (1, "다른 글", False)])
def test_admin_twin_notes(drawer: DrawerSides, staff: Any, gap: int, title: str, together: bool) -> None:
    """사람마다 따로 만든 같은 알림은 한 줄이다. 같은 줄의 읽음은 합친다."""
    oid = world.order(5)
    mine = world.note(URGENT, oid, 600, staff.sales, staff.me, title="긴급", read_at=700)
    theirs = world.note(URGENT, oid, 600 + gap, staff.sales, staff.other, title=title, ack_at=700)
    elsewhere = world.note(URGENT, world.order(5), 600, staff.sales, staff.other, title="긴급")
    rows = drawer.rows(staff.admin)
    assert elsewhere in rows and len({mine, theirs} & set(rows)) == (1 if together else 2)
    assert rows[theirs]["unseen"] is not together


@pytest.mark.parametrize("states", [
    ({"archived_at": 700}, {"archived_at": 800}), ({"archived_at": 800}, {"archived_at": 700}), ({"archived_at": 700}, {}),
    ({}, {"archived_at": 700}), ({}, {})])
def test_admin_archived_by_all(drawer: DrawerSides, staff: Any, states: tuple[dict[str, float], ...]) -> None:
    """도면팀 모두가 보관했을 때만 보관한 줄이고, 때는 가장 먼저 보관한 때다. 그 뒤에 보낸 AS 도면은 다시 보인다."""
    oid = world.order(5, as_drawing={"rounds": [world.as_round("r1", "TRANSFERRED", staff.sales, 0, world.act(
        "TRANSFER", staff.me, 750, files=[{"key": "k"}]))]})
    sent = world.note(world.AS_ASK, oid, 1, staff.sales)
    plain = world.note(URGENT, world.order(5), 2, staff.sales)
    for who, state in zip((staff.me, staff.other), states, strict=True):
        world.mark(sent, who, **state)
        world.mark(plain, who, **state)
    rows = drawer.rows(staff.admin)
    assert (plain in rows) is not all(states)
    assert rows[sent]["as_box"] is True


def test_admin_merged_states(drawer: DrawerSides, staff: Any) -> None:
    """합친 줄에 든 읽음 · 확인 · 보관한 때가 하나하나 같다. 2분 칸의 끝과 다음 칸의 처음은 다른 줄이다."""
    states = ({"read_at": 50, "ack_at": 60}, {}, {"read_at": 40, "ack_at": 70, "archived_at": 80}, {"archived_at": 90})
    for number, (first, second) in enumerate((one, two) for one in states for two in states):
        both = world.note(URGENT, None, number * 240, staff.sales, staff.me, title=f"함께 {number}", **first)
        world.mark(both, staff.other, **second)
        world.mark(both, staff.admin, archived_at=95)
    unread = world.note(URGENT, None, 6000, staff.sales, staff.me, staff.admin, title="보기만 함")
    world.note(URGENT, None, 7000, staff.sales, staff.admin, title="관리자만 받음", archived_at=95)
    for sec in (12000, 12119, 12120, 12121):
        world.note(URGENT, None, sec, staff.sales, staff.me, title="칸")
    team = [staff.me.id, staff.other.id]
    found = new._team_notes(db_session, team, staff.admin.id)
    assert found == old._team_notes(db_session, team, staff.admin.id) and len(found) == 19 and unread
    assert sum("dismissed_at" in line for line in found) == 16


def test_admin_note_limit(drawer: DrawerSides, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """관리자 서랍은 정한 수까지만 줄을 만들고, 이미 있는 줄에는 끝까지 상태를 더한다."""
    for module in (old, new, new_queries):
        monkeypatch.setattr(module, "MAX_NOTES", 2)
    old_one, middle, last = (world.note(URGENT, None, sec, staff.sales, staff.me, title=f"긴급 {sec}") for sec in (0, 500, 1000))
    world.mark(middle, staff.other, read_at=900)
    assert set(drawer.rows(staff.admin)) == {middle, last} and old_one
    assert drawer.rows(staff.admin)[middle]["unseen"] is False
    assert set(drawer.rows(staff.me)) == {middle, last}
    drawer.dismiss(staff.admin, {"note_ids": [middle, last]})


def test_admin_without_team(drawer: DrawerSides) -> None:
    """도면팀 사람이 하나도 없으면 알림을 읽지 않는다."""
    boss = world.person("홍길동", None, "ADMIN")
    world.note(URGENT, None, 0, None, boss)
    assert drawer.get(boss) == {"today": "2026-03-10", "watch": True, "items": []}


# ---- [확인] ----------------------------------------------------------------------------------------
def _late(staff: Any, due_in: int = -3) -> int:
    oid = world.order(due_in, staff.me, drawing_fix={"requests": [world.factory("d1", staff.maker, 100)]})
    return world.note(FACTORY, oid, 100, staff.maker, staff.me, staff.other)


def _states(who: Any) -> list[tuple[int, bool, bool]]:
    return [(s.notification_id, s.read_at is not None, s.archived_at is not None) for s in db_session.query(
        NotificationUserState).filter_by(user_id=who.id).order_by(NotificationUserState.notification_id)]


@pytest.mark.parametrize("name", ["me", "admin"])
def test_dismiss_late_row(drawer: DrawerSides, staff: Any, name: str) -> None:
    """시공일이 지난 줄은 누른 사람의 서랍에서만 빠지고, 남은 날이 있는 줄은 그대로다."""
    late, later = _late(staff), _late(staff, 3)
    who = getattr(staff, name)
    assert drawer.rows(who)[late]["late"] is True and drawer.rows(who)[later]["late"] is False
    seen = drawer.dismiss(who, {"note_ids": [late, later]})
    assert seen["said"] == {"success": True, "data": {"count": 2}, "error": None}
    assert seen["counted"] == [[who.id]] and "NOTIFICATION_ARCHIVED" in seen["saved"]["security_logs"]
    assert seen["saved"]["notification_events"].count("'archive'") == 2
    assert _states(who) == [(late, True, True), (later, True, True)]
    assert _states(staff.other) == [(late, False, False), (later, False, False)]
    assert set(drawer.rows(who)) == {later} and set(drawer.rows(staff.other)) == {late, later}


def test_dismiss_again_writes_nothing(drawer: DrawerSides, staff: Any) -> None:
    late = _late(staff)
    drawer.dismiss(staff.admin, {"note_ids": [late]})
    seen = drawer.dismiss(staff.admin, {"note_ids": [late]})
    assert seen["said"]["data"] == {"count": 1} and seen["saved"]["notification_events"].count("'archive'") == 1


def test_dismiss_keeps_first_read(drawer: DrawerSides, staff: Any) -> None:
    """이미 읽은 때는 그대로 두고 보관한 때만 적는다."""
    nid = world.note(URGENT, world.order(-3), 0, staff.sales, staff.me, read_at=50)
    drawer.dismiss(staff.me, {"note_ids": [nid]})
    state = db_session.query(NotificationUserState).filter_by(notification_id=nid).one()
    assert (state.read_at, state.archived_at) == (world.at(50), world.NOW)


@pytest.mark.parametrize("name", ["me", "admin"])
@pytest.mark.parametrize("status", ["WAITING", "RETURNED", "TRANSFERRED", "CONFIRMED", "CANCELLED"])
def test_dismiss_as_row(drawer: DrawerSides, staff: Any, name: str, status: str) -> None:
    """AS 줄은 도면을 보낸 뒤에만 치운다. 치운 뒤 도면을 다시 보내면 줄이 돌아오고 또 치울 수 있다."""
    sent = [world.act("TRANSFER", staff.me, 600, files=[{"key": "k"}])] if status in ("TRANSFERRED", "CONFIRMED") else []
    oid = world.order(-30, as_drawing={"rounds": [world.as_round("r1", status, staff.sales, 0, *sent)]})
    nid = world.note(world.AS_ASK, oid, 1, staff.sales, staff.me, archived_at=300)
    who = getattr(staff, name)
    refused = status in ("WAITING", "RETURNED")
    seen = drawer.dismiss(who, {"note_ids": [nid]}, 409 if refused else 200)
    if refused:
        assert "아직 끝나지 않은 AS" in seen["said"]["error"] and seen["counted"] == []
    states = dict((nid, done) for nid, _read, done in _states(who))
    assert states == ({} if refused and name == "admin" else {nid: True})
    rows = drawer.rows(who)
    assert (nid in rows) is (status != "CANCELLED")
    assert status == "CANCELLED" or rows[nid]["as_box"] is False


@pytest.mark.parametrize("name", ["me", "admin"])
def test_dismiss_sent_as_twice(drawer: DrawerSides, staff: Any, name: str) -> None:
    """[확인]한 뒤 다시 보낸 AS 도면은 이미 보관한 줄이어도 새로 치운다. AS 가 아닌 보관한 줄은 그대로 둔다."""
    acts = [world.act("TRANSFER", staff.me, 600, files=[{"key": "k"}])]
    oid = world.order(5, as_drawing={"rounds": [world.as_round("r1", "TRANSFERRED", staff.sales, 0, *acts)]})
    who = getattr(staff, name)
    nid = world.note(world.AS_ASK, oid, 1, staff.sales, *({staff.me.id: staff.me, who.id: who}.values()), archived_at=300)
    plain = world.note(URGENT, world.order(5), 2, staff.sales, *({staff.me.id: staff.me, who.id: who}.values()), archived_at=300)
    assert drawer.rows(who)[nid]["as_box"] is True
    drawer.dismiss(who, {"note_ids": [nid, plain]})
    at = {s.notification_id: s.archived_at for s in db_session.query(NotificationUserState).filter_by(user_id=who.id)}
    assert at == {nid: world.NOW, plain: world.at(300)}
    assert drawer.rows(who)[nid]["as_box"] is False


@pytest.mark.parametrize("name", ["me", "admin"])
def test_dismiss_touches_only_asked_rows(drawer: DrawerSides, staff: Any, name: str) -> None:
    """안 끝난 AS 줄이 있어도 다른 줄은 치운다. 보낸 뒤에 이미 [확인]한 AS 줄은 때를 다시 적지 않는다."""
    who, late = getattr(staff, name), _late(staff)
    to = {staff.me.id: staff.me, who.id: who}.values()
    waiting = world.note(world.AS_ASK, world.order(5, staff.me, as_drawing={"rounds": [
        world.as_round("r1", "WAITING", staff.sales, 0)]}), 1, staff.sales, *to)
    sent = {sec: world.note(world.AS_ASK, world.order(5, as_drawing={"rounds": [world.as_round(
        "r1", "TRANSFERRED", staff.sales, sec, world.act("TRANSFER", staff.me, sec, files=[{"key": "k"}]))]}), sec, staff.sales, *to,
        archived_at=300) for sec in (100, -8 * DAY)}
    before = drawer.rows(who)
    assert before[waiting]["mine"] is (name == "me") and not any(before[nid]["as_box"] for nid in sent.values())
    drawer.dismiss(who, {"note_ids": [late, *sent.values()]})
    at = {s.notification_id: s.archived_at for s in db_session.query(NotificationUserState).filter_by(user_id=who.id)}
    assert [at[nid] for nid in (late, *sent.values())] == [world.NOW, world.at(300), world.at(300)] and at[waiting] is None


@pytest.mark.parametrize("name", ["me", "admin"])
def test_as_box_lasts_a_week(drawer: DrawerSides, staff: Any, name: str) -> None:
    """보낸 지 이레가 안 된 AS 줄만 AS 칸에 남는다."""
    ids = [world.note(world.AS_ASK, world.order(5, as_drawing={"rounds": [world.as_round(
        "r1", "TRANSFERRED", staff.sales, sec, world.act("TRANSFER", staff.me, sec))]}), sec, staff.sales, staff.me)
        for sec in (-5 * DAY + 60, -5 * DAY - 60)]
    rows = drawer.rows(getattr(staff, name))
    assert [rows[nid]["as_box"] for nid in ids] == [True, False]


@pytest.mark.parametrize("body", [None, [], {}, {"note_ids": []}, {"note_ids": "1"}, {"note_ids": ["1"]}, {"note_ids": [True]}, {"note_ids": [1, "2"]},
                                  {"note_ids": [1.0]}, {"note_ids": list(range(1, 202))}])
def test_dismiss_bad_body(drawer: DrawerSides, staff: Any, body: Any) -> None:
    assert drawer.dismiss(staff.me, body, 400)["said"]["error"] == "확인할 알림이 없습니다."


def test_dismiss_not_mine(drawer: DrawerSides, staff: Any) -> None:
    """받지 않은 알림과 서랍에 없는 종류는 치우지 못한다."""
    theirs = world.note(URGENT, None, 0, staff.maker, staff.sales)
    other_kind = world.note("ERP_ORDER_CHANGED", world.order(), 0, staff.sales, staff.other)
    for who in (staff.me, staff.admin):
        assert drawer.dismiss(who, {"note_ids": [theirs, other_kind]}, 404)["said"]["error"] == "알림을 찾을 수 없습니다."
    drawer.dismiss(staff.me, {"note_ids": list(range(1, 201))}, 404)
    drawer.dismiss(staff.me, {"note_ids": [theirs]}, 403, headers={})


def test_dismiss_fails(drawer: DrawerSides, staff: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """기록하다 넘어지면 보관한 것도 되돌린다."""
    late = _late(staff)

    def fail(*_args: Any, **_more: Any) -> None:
        raise RuntimeError("멎음")

    for module in (old, new):
        monkeypatch.setattr(module, "record_event", fail)
    drawer.client.application.config["PROPAGATE_EXCEPTIONS"] = False
    seen = drawer.dismiss(staff.me, {"note_ids": [late]}, 500)
    assert "되돌림" in seen["steps"] and _states(staff.me) == [(late, False, False)] and seen["counted"] == []
