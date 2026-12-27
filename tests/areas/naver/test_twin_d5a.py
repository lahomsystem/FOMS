"""옆 창의 값이 보는 사람의 역할과 켠 기능에 따라 옛 코드와 똑같이 달라지는지 견준다."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import g

from db import db_session
from foms.areas.naver_desk.routes import workbench
from foms.areas.naver_desk.service import badge_count, page_view
from foms.services.integrations.naver_commerce import triage_count
from foms.services.sales_commission.settings import load_settings, save_freelancer
from foms.web.admin import naver_ingest
from models import ExternalOrderLink, User
from tests.areas.naver.samples import link, order
from tests.support.naver_twin import DB, pair

SWITCHES = ("RETURN_REJECT", "CANCEL_APPROVE", "RETURN_APPROVE")


def _viewer(role: str) -> int:
    made = User(username="viewer", password="x", name="홍길동", role=role, team="SALES", is_active=True)
    db_session.add(made)
    db_session.flush()
    return made.id


def _panes(twin: Any, name: str, ids: list[int | None], user_id: int, **options: Any) -> list[dict[str, Any]]:
    """연결 줄마다 만든 옆 창의 값. 칸 차례까지 견주도록 JSON 글로 바꾼다."""
    def run(function: Callable) -> Callable:
        return lambda session: json.dumps(
            [function(session, session.get(ExternalOrderLink, one) if one else None, **options) for one in ids],
            ensure_ascii=False, default=str)

    old, new = pair(f"naver_ingest:{name}")
    seen = twin.same((run(old), run(new)), DB, request={"path": "/admin/naver-ingest/triage"}, user_id=user_id)
    return json.loads(seen.result.get_data(as_text=True))


@pytest.mark.parametrize("role", ["ADMIN", "MANAGER", "STAFF"])
def test_옆_창의_권한이_역할마다_똑같다(twin, role):
    user_id = _viewer(role)
    measured = link(order("MEASURE"), "N-1", 1, "CANCEL_DONE").id
    loose = link(None, "N-2", 1, "RETURN_REQUEST", kind="RETURN").id
    db_session.commit()
    canceled, waiting, empty = _panes(twin, "_pane_context", [measured, loose, None], user_id)
    assert canceled["ghost_discard"]["can_discard"] is (role == "ADMIN")
    assert ("관리자만" in canceled["ghost_discard"]["discard_block"]) is (role != "ADMIN")
    for pane in (canceled, waiting, empty):
        assert pane["claim_approve_can_act"] is (role in ("ADMIN", "MANAGER"))
        assert pane["return_reject_can_manage"] is (role == "ADMIN")
    assert canceled["selected"]["edit_url"].endswith("?open=erp-order") and waiting["selected"]["edit_url"] == ""
    assert canceled["selected"]["undo_needs_reason"] and not waiting["selected"]["undo_needs_reason"]
    assert empty["selected"] is None and empty["selected_group"] is None


@pytest.mark.parametrize("on", [*SWITCHES, None])
def test_옆_창이_켠_기능만_연다(twin, monkeypatch, on):
    for name in SWITCHES:
        monkeypatch.setenv(f"FOMS_NAVER_{name}_ENABLED", "1" if name == on else "0")
    user_id, opened = _viewer("ADMIN"), link(None, "N-1", 1, "RETURN_REQUEST", kind="RETURN").id
    db_session.commit()
    pane = _panes(twin, "_pane_context", [opened], user_id)[0]
    assert {name: pane[f"{name.lower()}_enabled"] for name in SWITCHES} == {name: name == on for name in SWITCHES}


@pytest.mark.parametrize("cohort", ["me", "other"])
def test_일부만_고르는_계획은_그_기능을_켠_사람에게만_준다(twin, monkeypatch, cohort):
    user_id = _viewer("STAFF")
    ids = [link(None, "N-1", item).id for item in (1, 2)]
    db_session.commit()
    monkeypatch.setenv("FOMS_NAVER_PARTIAL_CLAIM_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_PARTIAL_CLAIM_COHORT", str(user_id if cohort == "me" else user_id + 1))
    pane, empty = _panes(twin, "_pane_context", [ids[0], None], user_id)
    assert pane["partial_claim_enabled"] is empty["partial_claim_enabled"] is (cohort == "me")
    assert empty["cancel_plan"] is None and empty["return_plan"] is None
    for name in ("cancel_plan", "return_plan"):
        rows = pane[name]["rows"] if pane[name] else []
        assert sorted(row["link_id"] for row in rows) == (ids if cohort == "me" else [])


def test_목록에_없는_집을_열면_똑같이_알린다(twin):
    user_id, opened = _viewer("STAFF"), link(None, "N-1", 1).id
    db_session.commit()
    for shown, offlist in (([opened], False), ([opened + 1], True)):
        pane = _panes(twin, "_pane_context", [opened], user_id, visible=[{"link_ids": shown}])[0]
        assert pane["selected_offlist"] is offlist


@pytest.mark.parametrize(("options", "found"), [({}, True), ({"with_candidates": False}, False)])
def test_읽기만_하는_화면은_붙일_주문을_찾지_않는다(twin, options, found):
    user_id = _viewer("STAFF")
    order()
    opened = link(None, "N-1", 1).id
    db_session.commit()
    detail = _panes(twin, "_triage_pane", [opened], user_id, **options)[0]
    assert bool(detail["candidates"]) is found


def test_결제와_처리_기록과_담당자를_똑같이_싣는다(twin):
    user_id, owner = _viewer("STAFF"), order()
    owner.manager_name = " 이영희 "
    opened = link(owner, "N-1", 1)
    opened.triage_state = {"fulfillment": {"dispatched_at": "2026-09-09T01:00:00"}}
    raw = opened.raw_snapshot
    opened.raw_snapshot = {**raw, "productOrder": {**raw["productOrder"], "expectedSettlementAmount": 91000}}
    ids = [opened.id, link(order(), "N-2", 1).id]
    db_session.commit()
    detail, bare = _panes(twin, "_triage_pane", ids, user_id)
    assert detail["fulfillment"] == {"dispatched_at": "2026-09-09T01:00:00"} and bare["fulfillment"] == {}
    assert (detail["foms"]["manager_name"], bare["foms"]["manager_name"]) == ("이영희", None)
    assert detail["payment"]["expected_settlement_amount"] == 91000


@pytest.fixture
def cold_badges() -> Iterator[None]:
    """옛 배지와 새 배지가 기억한 수를 비운다."""
    for module in (triage_count, badge_count):
        module.reset_triage_count_cache_for_tests()
    yield
    for module in (triage_count, badge_count):
        module.reset_triage_count_cache_for_tests()


def _page(twin: Any, user_id: int, query: str) -> str:
    """작업대 화면 전체의 HTML. 옛 함수와 새 함수가 한 글자도 다르지 않아야 한다."""
    return twin.same("naver_ingest:_render_workbench", DB, request={"path": f"/admin/naver-ingest/triage{query}"},
                     user_id=user_id).result.get_data(as_text=True)


@pytest.mark.parametrize("role", ["ADMIN", "STAFF"])
@pytest.mark.parametrize(("query", "opened"), [
    ("", None), ("?f=claim", "끝난 집"), ("?s=due", None), ("?link_id={끝난 집}", "끝난 집"), ("?link_id=999999", None),
    ("?f=claim&link_id={처음 온 집}", "처음 온 집"), ("?tab=all", None)])
def test_작업대_화면_전체가_똑같다(twin, new_pages, cold_badges, role, query, opened):
    user_id = _viewer(role)
    made = {"처음 온 집": link(None, "N-1", 1), "받은 집": link(None, "N-2", 1, "RETURN_REQUEST", kind="RETURN"),
            "끝난 집": link(order("MEASURE"), "N-3", 1, "CANCEL_DONE"), "실패한 집": link(None, "N-4", 1)}
    made["실패한 집"].triage_state = {"fulfillment": {"last_error": "보내지 못했습니다", "last_error_at": "2026-09-12T02:00:00"}}
    ids = {name: one.id for name, one in made.items()}
    db_session.commit()
    page = _page(twin, user_id, query.format(**ids))
    in_work = "tab=all" not in query
    assert ('id="wb-pane"' in page) is in_work
    if opened:
        assert re.search(r'id="wb-pane"[^>]* data-row-link-ids="(\d+)"', page)[1] == str(ids[opened])


def test_프리랜서에게는_전체_내역만_똑같이_보인다(twin, new_pages, cold_badges):
    user_id = _viewer("STAFF")
    link(None, "N-1", 1).triage_state = {"fulfillment": {"last_error": "보내지 못했습니다"}}
    save_freelancer(db_session, user_id, {"match_name": "홍길동", "start_month": "2020-01", "tax_type": "NONE", "active": True},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    page = _page(twin, user_id, "?tab=work")
    assert 'id="wb-pane"' not in page and "보내지 못했습니다" not in page
    assert page_view.work_tab_count(None, freelancer=True) == 0


BANDS = {"ghosts": "_ghost_view", "partial_claims": "_partial_claim_view", "origin_cleanup": "_origin_cleanup_view",
         "bulk_dispatch": "_bulk_dispatch_view", "refresh_all": "_refresh_all_view", "refresh_running": "_refresh_running_view"}


@pytest.mark.parametrize("bulk", ["1", "0"])
@pytest.mark.parametrize("role", ["ADMIN", "STAFF"])
@pytest.mark.parametrize("query", ["", "?link_id=abc", "?tab=all", "?tab=all&link_id={opened}"])
def test_템플릿에_넘기는_값이_똑같고_띠는_볼_자리에만_준다(twin, cold_badges, monkeypatch, query, role, bulk):
    monkeypatch.setenv("FOMS_NAVER_BULK_DISPATCH_ENABLED", bulk)
    for name in BANDS.values():
        twin.swap(f"naver_ingest:{name}", lambda _db, name=name: {"읽은 것": name})
    for module in (naver_ingest, workbench):
        monkeypatch.setattr(module, "render_template", lambda _name, **values: json.dumps(
            values, ensure_ascii=False, default=str, sort_keys=True))
    user_id, opened = _viewer(role), link(None, "N-1", 1).id
    db_session.commit()
    values = json.loads(_page(twin, user_id, query.format(opened=opened)))
    in_work = "tab=all" not in query
    shown = {name for name, reader in BANDS.items() if values[name] == {"읽은 것": reader}}
    assert shown == (set(list(BANDS)[:4]) if in_work else set()) | (set(list(BANDS)[4:]) if role == "ADMIN" else set())
    assert (values["selected"] is not None) is in_work
    assert values["naver_bulk_dispatch_enabled"] is (bulk == "1") and values["work_truncated"] is False


@pytest.mark.parametrize(("query", "kept"), [("", 1), ("?s=due", None)])
def test_작업대가_센_수를_배지가_다시_세지_않는다(app, twin, cold_badges, monkeypatch, query, kept):
    def fail(*_args: Any, **_options: Any) -> Any:
        pytest.fail("목록을 다시 만들었다")

    def draw(_name: str, **_values: Any) -> str:
        monkeypatch.setattr(badge_count, "work_groups", fail)
        return str(badge_count._workbench_group_count(None))

    monkeypatch.setattr(workbench, "render_template", draw)
    link(None, "N-1", 1)
    link(None, "N-2", 1, "CANCEL_DONE")
    db_session.commit()
    with app.test_request_context(f"/admin/naver-ingest/triage{query}"):
        g.current_user = None
        assert workbench.render_workbench(db_session) == "1"
    # 차례가 다르면 잘리는 집도 달라, 기본 차례로 센 수만 다음 요청의 배지에 넣어 둔다.
    assert badge_count._read_cache(badge_count._CACHE_KEY) == kept


def test_견주는_함수가_정말_새_파일의_것이다():
    for name in ("_pane_context", "_triage_pane", "_render_workbench"):
        assert pair(f"naver_ingest:{name}")[1] .__module__ == workbench.__name__
