"""파트 카드 규칙 — 손 체크 두 경우(B5′) · 제작 완료 규칙(B1)이 부르는 곳마다 같은 답 · 검수 순서(B11) — API 시험.

설계서 2026-11-23-production-self-claim-and-factory2 §4-2 · §4-3 · §4-7 + 승인 때 고친 것 2 · 3(P1).

되돌리면 실패: 카드를 쓴 파트의 손 체크를 켜기(3/5 에서 켜짐) · 막힘 글 바꾸기 · 손으로 켠 칸 위에 카드 쓰기 · 카드로 다 끝낸 칸
끄기 · 완료 판정을 부르는 곳 하나라도 칸 규칙만 보기 · 검수를 앞 파트 전에 열기 · 관리자는 검수 순서를 건너뛰기 · 검수 완료 장의
앞 파트 완료 취소 · 완료 물음을 검수 아닌 쓰기에서 주기.
대조군: 카드를 안 쓴 주문은 공정 칸 체크 · 제작 완료가 지금 그대로(같은 글 · 버전 +1 · 이벤트 하나) · 카드를 안 쓴 파트는
반장이 바로 체크 · 다른 장은 검수가 열린다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.production.part_constants import PRODUCTION_PART_KEYS, WORK_PART_KEYS
from foms.services.production.part_progress import complete_ready
from foms.services.production_sheet_view import build_production_sheet_view
from models import ProductionPartMark, SecurityLog, User
from tests.support.production_part_claim_seed import (
    BULK,
    check_step,
    code,
    events,
    finish,
    fresh,
    login,
    make_order,
    make_user,
    mark,
    row,
    step,
)
from tests.support.production_roles import BEFORE_LAST
from tests.support.production_steps_read import steps_read


def _seed(oid: int, key: str, part: str, state: str, *, holder: str | None = None, done_by: str | None = None) -> None:
    now = now_utc_naive()
    db_session.add(ProductionPartMark(order_id=oid, drawing_key=key, part=part, state=state, picked_by_name=holder,
                                      picked_at=now if holder else None, done_by_name=done_by,
                                      done_at=now if done_by else None, updated_at=now))
    db_session.commit()


# --------------------------------------------------------------------------- #
# §4-2 손 체크 — 카드를 한 장도 안 쓴 파트 = 칸이 기준
# --------------------------------------------------------------------------- #
def test_part_without_cards_hand_check_is_the_basis_and_blocks_its_cards(client):
    # 2026-11-27 "도면이 주, 작업 시트는 보기": 도면이 1장이라도 있으면 칸 켜기는 누구든 409(test_production_steps_view_only_1127) —
    # 손 체크 칸 쓰기(via · 이벤트)는 도면 0장 주문으로 보고, "칸이 기준 · 그 파트 카드를 막음"은 손으로 켜 둔 옛 칸(도면 1장)으로 본다
    zero = make_order(0)
    login(client, make_user("박반장", lead=True))  # 반장(관리자가 체크한 생산팀 — 승인 때 고친 것 5)
    on = check_step(client, zero.id, "cut", True)
    assert on.status_code == 200, on.get_json()
    cut = step(zero.id, "cut")
    assert (cut["done"], cut["by_name"], cut["via"]) == (True, "박반장", "sheet")
    payload = events(zero.id, "PRODUCTION_STEP_CHECKED")[-1].payload
    assert (payload["via"], payload["by_name"], payload["done"]) == ("sheet", "박반장", True)
    assert on.get_json()["data"]["parts"]["cut"]["uses_cards"] is False and on.get_json()["data"]["sheets"] == 0
    assert code(check_step(client, make_order(1).id, "cut", True)) == "STEP_PER_SHEET"  # 도면 1장 = 켜기 막힘
    order = make_order(1, steps_done=("cut",))  # 손으로 켜 둔 옛 칸(박반장)

    login(client, make_user("김재단", part="cut"))
    take = mark(client, order, 0, "cut", "take", "none")  # 칸 먼저 → 카드 409
    assert take.status_code == 409 and code(take) == "STEP_SET_BY_HAND"
    assert take.get_json()["error"] == "박반장이 작업 시트에서 재단 칸을 작업 완료 처리했어요. 다시 해야 하면 박반장에게 말해 주세요."
    bulk = client.post(BULK, json={"part": "cut", "seen": "none",
                                   "items": [{"order_id": order.id, "drawing_key": k} for k in order.keys]})
    assert [s["reason"] for s in bulk.get_json()["data"]["skipped"]] == ["STEP_SET_BY_HAND"]
    assert db_session.query(ProductionPartMark).filter_by(order_id=order.id).count() == 0

    login(client, make_user("박반장2", lead=True))
    assert check_step(client, order.id, "cut", False).status_code == 200
    assert "via" not in step(order.id, "cut")
    login(client, make_user("김재단2", part="cut"))
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200  # 칸을 끄면 카드가 열린다


def test_cards_all_released_turns_part_back_to_hand_check(client):
    """카드를 쓰다가 모두 맡기 취소(NONE 만 남음) = 카드를 안 쓴 파트(손 체크 판정으로 돌아감). 2026-11-27 "도면이 주, 작업 시트는
    보기" 뒤로는 도면이 있으면 손 체크 켜기 자체가 막혀(옛 단언 200 → 409 STEP_PER_SHEET), 카드를 다시 누르는 길만 남는다."""
    order = make_order(1)
    login(client, make_user("김재단", part="cut"))
    assert mark(client, order, 0, "cut", "take", "none").status_code == 200
    assert mark(client, order, 0, "cut", "release", "need").status_code == 200
    login(client, make_user("박반장", lead=True))
    got = steps_read(client, order.id)
    assert got["parts"]["cut"]["uses_cards"] is False  # NONE 만 남음 = 안 쓴 파트
    assert code(check_step(client, order.id, "cut", True)) == "STEP_PER_SHEET"


# --------------------------------------------------------------------------- #
# §4-2 손 체크 — 카드를 한 장이라도 쓴 파트 = 카드가 기준
# --------------------------------------------------------------------------- #
def test_card_part_three_of_five_hand_check_is_refused_without_writing(client):
    """사장님 예: 도면 5장 중 3장만 재단 완료 — 반장이 칸을 눌러도 체크 안 됨, 남은 2장은 할 일 그대로."""
    order = make_order(5)
    login(client, make_user("김재단", part="cut"))
    for j in range(3):
        assert finish(client, order, j, "cut").status_code == 200
    version = fresh(order.id).mutation_version
    step_events = len(events(order.id, "PRODUCTION_STEP_CHECKED"))
    login(client, make_user("박반장", lead=True))
    resp = check_step(client, order.id, "cut", True)
    body = resp.get_json()
    assert resp.status_code == 409 and body["success"] is False
    assert body["error"] == "도면 2장이 미완료예요. 남은 도면을 완료하면 자동으로 작업 완료 처리돼요."
    assert body["data"] == {"code": "PART_USES_CARDS", "part": "cut", "left": 2, "total": 5}
    assert step(order.id, "cut")["done"] is False and fresh(order.id).mutation_version == version
    assert len(events(order.id, "PRODUCTION_STEP_CHECKED")) == step_events
    assert db_session.query(SecurityLog).filter_by(action="PRODUCTION_STEP_CHECKED", target_id=order.id).count() == 0
    got = steps_read(client, order.id)
    assert got["parts"]["cut"] == {"uses_cards": True, "done": False, "done_n": 3, "total_n": 5, "via": None, "left_n": 2}
    blocked = client.post(f"/api/orders/{order.id}/production/complete", json={})
    assert blocked.status_code == 409
    assert blocked.get_json()["message"] == "미완료가 있어요 — 재단 2장 · 조립 5장 · 검수 5장"  # 엣지는 보기만이라 안 센다(2026-12-10)


def test_card_part_all_done_step_cannot_be_turned_off_by_hand(client):
    order = make_order(2)
    login(client, make_user("김재단", part="cut"))
    finish(client, order, 0, "cut")
    assert finish(client, order, 1, "cut").get_json()["data"]["order_step"]["done"] is True
    assert step(order.id, "cut")["via"] == "part_marks"
    login(client, make_user("박반장", lead=True))
    resp = check_step(client, order.id, "cut", False)
    assert resp.status_code == 409 and code(resp) == "STEP_SET_BY_CARDS"
    assert step(order.id, "cut")["done"] is True


def test_old_step_without_via_on_card_part_is_judged_by_cards(client):
    """3판 전 옛 칸(``via`` 없음)이 켜져 있어도 카드를 쓴 파트면 카드가 기준 — 완료 판정 · 손 체크 모두."""
    order = make_order(3, steps_done=PRODUCTION_PART_KEYS, by_name="옛사람")
    _seed(order.id, order.keys[0], "cut", "DONE", done_by="김재단")
    assert "via" not in step(order.id, "cut")
    login(client, make_user("박반장", lead=True))
    got = steps_read(client, order.id)
    assert got["complete_ready"] is False and got["parts"]["cut"]["left_n"] == 2
    assert code(check_step(client, order.id, "cut", True)) == "PART_USES_CARDS"
    assert client.post(f"/api/orders/{order.id}/production/complete", json={}).status_code == 409


def test_control_order_without_cards_step_check_is_unchanged(client):
    """대조군: 카드를 안 쓴 주문 — 켜고 끌 때마다 200 · 버전 +1 · 이벤트 하나(지금 그대로 — 도면 0장 주문, 도면이 있으면 켜기가 막힌다
    — 사장님 2026-11-27 "도면이 주, 작업 시트는 보기")."""
    order = make_order(0)
    login(client, make_user("박반장", lead=True))
    for done in (True, False, True):
        before = fresh(order.id).mutation_version
        assert check_step(client, order.id, "cut", done).status_code == 200
        assert fresh(order.id).mutation_version == before + 1
    assert [e.payload["done"] for e in events(order.id, "PRODUCTION_STEP_CHECKED")] == [True, False, True]
    refused = check_step(client, order.id, "edge", True)  # 엣지 칸은 보기만 — 손으로도 못 켠다(2026-12-10)
    assert refused.status_code == 403 and code(refused) == "STEP_VIEW_ONLY"
    assert fresh(order.id).mutation_version == before + 1 and len(events(order.id, "PRODUCTION_STEP_CHECKED")) == 3


# --------------------------------------------------------------------------- #
# §4-3 제작 완료 — 부르는 곳마다 같은 답
# --------------------------------------------------------------------------- #
_ALL = PRODUCTION_PART_KEYS
ROWS = {
    # 이름: (확정 도면 장 수, 손으로 켠 칸, 카드 표시 {파트: 완료 장 수} — 그 밖 장은 없음, 되는가)
    "no_cards_no_steps": (2, (), {}, True),
    "no_cards_some_steps": (2, ("cut", "edge"), {}, False),
    "no_cards_four_steps": (2, _ALL, {}, True),
    # 엣지는 보기만(2026-12-10) — 엣지 칸 · 엣지 카드가 비어 있어도 제작 완료가 되고, 옛 엣지 기록이 덜 끝났어도 막지 않는다
    "no_cards_without_edge": (2, WORK_PART_KEYS, {}, True),
    "cards_without_edge": (2, (), {"cut": 2, "assemble": 2, "inspect": 2}, True),
    "cards_old_edge_rows_unfinished_do_not_block": (2, (), {"cut": 2, "assemble": 2, "inspect": 2, "edge": 1}, True),
    "cards_four_done_mixed": (2, ("edge",), {"cut": 2, "assemble": 2, "inspect": 2}, True),
    "cards_one_short": (2, _ALL, {"cut": 2, "edge": 2, "assemble": 2, "inspect": 1}, False),
    # 도면이 n → 0장이 된 주문의 옛 판 줄은 '카드를 쓴'에 안 든다(part_progress.parts_in_use — 2026-11-28 ⓑ 검토 3) = 카드를 안 쓴 주문 규칙
    "old_rows_zero_drawings": (0, (), {"cut": 1}, True),
    "old_rows_zero_drawings_some_steps": (0, ("cut",), {"cut": 1}, False),
}


def _row_order(name: str) -> int:
    n, on, done, _ready = ROWS[name]
    order = make_order(n, steps_done=on)
    for part, count_done in done.items():
        keys = order.keys[:count_done] if n else ("gone/old.png",)
        for key in keys:
            _seed(order.id, key, part, "DONE", done_by="가짜완료")
    return order.id


@pytest.mark.parametrize("name", list(ROWS))
def test_every_caller_gives_the_same_completion_answer(client, name):
    ready = ROWS[name][3]
    admin = make_user("관리", team="CS", role="ADMIN")
    probe = _row_order(name)
    marks = db_session.query(ProductionPartMark).filter_by(order_id=probe).all()
    assert complete_ready(fresh(probe).structured_data, marks) is ready
    login(client, admin)
    assert steps_read(client, probe)["complete_ready"] is ready
    viewer = db_session.get(User, admin.id)
    assert build_production_sheet_view(db_session, fresh(probe), viewer, full=True)["complete_ready"] is ready

    expected = 200 if ready else 409
    calls = {
        "complete": lambda oid: client.post(f"/api/orders/{oid}/production/complete", json={}),
        "status": lambda oid: client.post("/api/update_order_status", json={"order_id": oid, "status": "CONSTRUCTION"}),
        "field": lambda oid: client.post("/api/update_order_field",
                                         json={"order_id": oid, "field": "status", "value": "CONSTRUCTION"}),
    }
    for label, call in calls.items():
        oid = _row_order(name)
        resp = call(oid)
        assert resp.status_code == expected, (label, resp.get_json())
        assert (fresh(oid).erp_stage_code == "CONSTRUCTION") is ready, label
        if not ready:
            assert resp.get_json()["code"] == "STEPS_INCOMPLETE", label
    oid = _row_order(name)
    bulk = client.post("/api/bulk_update_order_status", json={"order_ids": [oid], "status": "CONSTRUCTION"}).get_json()
    assert (bulk.get("blocked_steps_incomplete") or []) == ([] if ready else [oid])


def test_zero_drawings_old_rows_only_order_message_is_the_step_rule(client):
    """옛 판 줄만 남은 0장 주문 = 카드를 안 쓴 주문 글(지금 글 그대로 — 옛 글 "도면이 없어요 — …" 대신, ⓑ 검토 3)."""
    login(client, make_user("가짜생산", lead=True))  # [제작 완료] API = 반장 · 관리자 · 검수 담당(2026-11-29 답 54)
    resp = client.post(f"/api/orders/{_row_order('old_rows_zero_drawings_some_steps')}/production/complete", json={})
    assert resp.get_json()["message"] == "검수까지 끝나야 제작 완료할 수 있어요. (남은 공정: 조립 · 검수)"


# --------------------------------------------------------------------------- #
# §4-7 검수 순서 — 장마다 · 관리자도 같다
# --------------------------------------------------------------------------- #
def test_inspect_opens_per_sheet_after_cut_and_assemble_without_edge(client):
    order = make_order(2)
    inspector = make_user("윤검수", part="inspect")
    login(client, inspector)
    early = mark(client, order, 0, "inspect", "take", "none")
    assert early.status_code == 409 and code(early) == "INSPECT_NOT_READY"
    assert early.get_json()["data"]["left"] == [{"part": "cut", "holder": None},
                                                {"part": "assemble", "holder": None}]  # 엣지는 앞 조건이 아니다(2026-12-10)
    login(client, make_user("관리", team="CS", role="ADMIN"))
    assert code(mark(client, order, 0, "inspect", "take", "none")) == "INSPECT_NOT_READY"  # 관리자도 막힌다
    assert mark(client, order, 0, "cut", "basic", "none").status_code == 200  # 재단 기본 = 완료
    finish(client, order, 0, "assemble")  # 엣지는 안 눌러도(누를 수도 없다) 검수가 열린다
    login(client, inspector)
    assert mark(client, order, 0, "inspect", "take", "none").status_code == 200  # 1장째는 열림(2장째는 그대로)
    assert code(mark(client, order, 1, "inspect", "take", "none")) == "INSPECT_NOT_READY"


def test_old_inspect_claim_can_be_released_but_not_finished_or_taken_over(client):
    """규칙 전 검수 맡음은 지우지 않는다 — 완료 · 담당 바꾸기는 준비될 때까지 막히고, 맡기 취소는 된다."""
    order = make_order(1)
    holder = make_user("윤검수", part="inspect")
    _seed(order.id, order.keys[0], "inspect", "NEED", holder="윤검수")
    db_session.query(ProductionPartMark).filter_by(order_id=order.id).update({"picked_by_user_id": holder.id})
    db_session.commit()
    login(client, make_user("강검수", part="inspect"))
    other = mark(client, order, 0, "inspect", "takeover", "need", seen_by=holder.id)
    assert other.status_code == 409 and code(other) == "INSPECT_NOT_READY"
    login(client, holder)
    assert code(mark(client, order, 0, "inspect", "done", "need")) == "INSPECT_NOT_READY"
    assert mark(client, order, 0, "inspect", "release", "need").status_code == 200
    assert row(order.id, order.keys[0], "inspect").state == "NONE"


def test_hand_checked_parts_count_for_inspect(client):
    order = make_order(1, steps_done=BEFORE_LAST)  # 엣지 칸은 비어 있어도 된다(2026-12-10)
    login(client, make_user("윤검수", part="inspect"))
    assert mark(client, order, 0, "inspect", "take", "none").status_code == 200


def test_inspected_sheet_blocks_undo_of_an_earlier_part(client):
    order = make_order(1)
    login(client, make_user("관리", team="CS", role="ADMIN"))
    for part in WORK_PART_KEYS:
        finish(client, order, 0, part)
    undo = mark(client, order, 0, "assemble", "undo", "done")
    assert undo.status_code == 409 and code(undo) == "INSPECT_DONE_FIRST"
    assert undo.get_json()["error"].startswith("관리가 이 장 검수를 완료했어요. 조립 완료를 취소하려면")
    assert mark(client, order, 0, "inspect", "undo", "done").status_code == 200
    assert mark(client, order, 0, "assemble", "undo", "done").status_code == 200  # 검수 완료를 먼저 취소하면 된다


def test_order_ready_only_after_the_inspect_card_that_completes_the_order(client):
    order = make_order(1)
    login(client, make_user("관리", team="CS", role="ADMIN"))
    for part in BEFORE_LAST:
        assert finish(client, order, 0, part).get_json()["data"]["order_ready"] is None
    assert mark(client, order, 0, "inspect", "take", "none").get_json()["data"]["order_ready"] is None
    done = mark(client, order, 0, "inspect", "done", "need").get_json()["data"]
    assert done["order_ready"] == {"order_id": order.id}
    again = mark(client, order, 0, "inspect", "done", "need").get_json()["data"]  # 멱등 다시 보냄도 같은 물음
    assert again["changed"] is False and again["order_ready"] == {"order_id": order.id}
