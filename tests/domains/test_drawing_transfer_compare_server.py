"""전달 창이 파일마다 고른 자리와 제품을 서버가 어느 단계에서나 그대로 따른다(설계서 2026-12-30-drawing-item-link-keep §3-2).

되돌리면 실패: 도면이 한 장뿐인 재전달에서 "새 도면"으로 고른 파일이 그 도면을 밀어낸다 · 고른 도면이 아닌 자리로 간다 · 마법사
시트의 고름을 버린다 · 미리 보기와 실제로 바뀐 도면이 다르다 · 제품이 둘 이상인데 어느 제품 도면인지 묻지 않는다.
음성 대조군 — 고른 값이 없는 옛 길은 전과 같고, 자기 자리가 있는 시트는 고름을 무시하고, 제품이 하나인 주문은 묻지 않는다.
"""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.production.drawing_item_link import item_link_view
from models import Order
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  quiet · team = 시험 준비물
    acked_idents,
    key,
    last_transfer,
    login,
    make_order,
    manual_key,
    names,
    patch,
    quiet,
    sd_of,
    seed_pending,
    team,
)

U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))
STAGES = [("DRAWING", "TRANSFERRED"), ("DRAWING", "RETURNED"), ("CONFIRM", "CONFIRMED"), ("PRODUCTION", "CONFIRMED"),
          ("CONSTRUCTION", "CONFIRMED")]
every_stage = pytest.mark.parametrize("stage, status", STAGES)


def _order(team, stage: str, status: str, *, drawings: int = 3, products: int = 3, **sd) -> int:
    """마법사 시트 s0 … 의 도면을 이미 보냈고, 새 시트 s9(제품 0)는 아직 안 보낸 주문."""
    sheets = [{"id": f"s{j}", "name": f"시트{j}", "form": {}, "product_index": 0 if j == 9 else j,
               "objects": [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]} for j in [*range(drawings), 9]]
    items = [{"uid": u, "product_name": n, "quantity": 1} for u, n in ((U1, "냉장고장"), (U2, "홈바장"), (U3, "파우더장"))][:products]
    return make_order(drawings, stage=stage, assignees=[team.drawer.id], extra={
        "items": items, "drawing_status": status, "drawing_wizard": {"v": 1, "sheets": sheets, "pending": {}},
        "schedule": {"construction": {"date": "2026-12-28"}}, **sd})


def _new(oid: int, name: str, pick: str | None = None) -> dict[str, Any]:
    return {"key": manual_key(oid, name), "filename": f"{name}.pdf", **({"replace_of": pick} if pick else {})}


def _send(client, oid: int, files: list[dict], **body: Any):
    """새 전달 창처럼 보낸다 — 교체 대상(``replace_target_keys``)은 보내지 않는다."""
    return client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "note": "상판 깊이 600 → 580", "files": files, "mode": "APPEND", "is_retransfer": True,
        "ack_worked": acked_idents(oid), "ack_order_made": True, **body})


def _ok(res) -> None:
    assert res.status_code == 200, res.get_json()


def _code(res) -> tuple[int, str | None]:
    return res.status_code, ((res.get_json() or {}).get("data") or {}).get("code")


def _uids(oid: int) -> dict[str, list | None]:
    return {f["filename"].split(".")[0]: f.get("item_uids") for f in sd_of(oid)["drawing_current_files"]}


@every_stage
@pytest.mark.parametrize("mode", ["APPEND", "REPLACE"])
def test_new_drawing_is_added_even_when_there_is_only_one(client, team, quiet, stage, status, mode):
    oid = _order(team, stage, status, drawings=1)
    login(client, team.drawer)
    _ok(_send(client, oid, [_new(oid, "a", "NEW")], mode=mode))
    sd = sd_of(oid)
    assert names(sd) == ["s0.png", "a.pdf"]
    assert last_transfer(sd)["mode"] == "APPEND" and last_transfer(sd)["replace_target_numbers"] is None


def test_without_a_pick_the_only_drawing_is_still_replaced(client, team, quiet):
    """음성 대조군 — 고른 값을 안 보내는 옛 길은 전과 같이 그 한 장을 바꾼다."""
    oid = _order(team, "DRAWING", "RETURNED", drawings=1)
    login(client, team.drawer)
    _ok(_send(client, oid, [_new(oid, "a")]))
    assert names(sd_of(oid)) == ["a.pdf"] and last_transfer(sd_of(oid))["mode"] == "REPLACE"


@every_stage
def test_each_file_goes_where_it_was_picked(client, team, quiet, stage, status):
    oid = _order(team, stage, status, drawing_factory={"sheets": {"s2": 2}, "files": {}, "at": "2026-12-01T00:00:00+00:00"})
    login(client, team.drawer)
    _ok(_send(client, oid, [_new(oid, "c", key(oid, "s2")), _new(oid, "n", "NEW"), _new(oid, "a", key(oid, "s0"))]))
    sd = sd_of(oid)
    assert names(sd) == ["a.pdf", "s1.png", "c.pdf", "n.pdf"]
    assert last_transfer(sd)["mode"] == "REPLACE" and last_transfer(sd)["replace_target_numbers"] == [1, 3]
    assert last_transfer(sd)["replace_target_keys"] == [key(oid, "s0"), key(oid, "s2")]   # 이력 화면이 옛 도면의 이름과 그림을 보인다
    assert _uids(oid) == {"a": [U1], "s1": None, "c": [U3], "n": None}   # 바뀐 도면의 제품만 이어받는다
    if status == "CONFIRMED":
        assert sheet_factory(sd, sd["drawing_current_files"][2]) == 2


@every_stage
def test_a_drawing_whose_sheet_was_deleted_can_be_replaced(client, team, quiet, stage, status):
    """마법사에서 지운 시트의 도면은 보내면 저절로 빠진다. 그 도면을 바꾸겠다고 골랐으면 그 자리와 제품을 이어받는다."""
    login(client, team.drawer)
    for sheets, files in ((["s9"], []), ([], ["a"])):
        oid = _order(team, stage, status)
        seed_pending(oid, *sheets)
        wizard = dict(sd_of(oid)["drawing_wizard"])
        patch(oid, drawing_wizard={**wizard, "sheets": [s for s in wizard["sheets"] if s["id"] != "s1"]},
              drawing_current_files=[{**f, "item_uids": [U2]} if f["sheet_id"] == "s1" else f for f in sd_of(oid)["drawing_current_files"]])
        old = key(oid, "s1")
        _ok(_send(client, oid, [_new(oid, name, old) for name in files], pending_sheet_ids=sheets, sheet_targets=dict.fromkeys(sheets, old)))
        assert names(sd_of(oid)) == ["s0.png", "a.pdf" if files else "s9-v2.png", "s2.png"]
        assert sd_of(oid)["drawing_current_files"][1]["item_uids"] == [U2]


@every_stage
def test_the_second_of_two_piled_drawings_can_be_replaced(client, team, quiet, stage, status):
    """같은 시트의 옛 도면이 두 장 쌓인 주문. 시트의 새 판은 첫 장을, 파일은 고른 둘째 장을 바꾼다."""
    oid = _order(team, stage, status)
    files = sd_of(oid)["drawing_current_files"]
    patch(oid, drawing_current_files=[*files, {**files[1], "key": key(oid, "s1-old")}])
    seed_pending(oid, "s1")
    login(client, team.drawer)
    _ok(_send(client, oid, [_new(oid, "a", key(oid, "s1-old"))], pending_sheet_ids=["s1"]))
    assert names(sd_of(oid)) == ["s0.png", "s1-v2.png", "s2.png", "a.pdf"]


@every_stage
def test_replacing_all_keeps_the_numbers(client, team, quiet, stage, status):
    """전체 교체에서 대기 시트와 파일을 섞어 보내도, 이어받는 도면의 번호 차례로 놓인다."""
    oid = _order(team, stage, status)
    seed_pending(oid, "s1")
    login(client, team.drawer)
    files = [_new(oid, "n", "NEW"), _new(oid, "c", key(oid, "s2")), _new(oid, "a", key(oid, "s0"))]
    _ok(_send(client, oid, files, pending_sheet_ids=["s1"], mode="REPLACE_ALL"))
    assert names(sd_of(oid)) == ["a.pdf", "s1-v2.png", "c.pdf", "n.pdf"]


@every_stage
def test_a_wrong_pick_is_refused_and_nothing_is_written(client, team, quiet, stage, status):
    oid = _order(team, stage, status)
    seed_pending(oid, "s1", "s9")
    before = sd_of(oid)
    login(client, team.drawer)
    s0, s1 = key(oid, "s0"), key(oid, "s1")
    for files, body in (([_new(oid, "a", "없는 도면")], {}), ([_new(oid, "a", "없는 도면")], {"mode": "REPLACE_ALL"}),
                        ([_new(oid, "a", s0), _new(oid, "b", s0)], {}),
                        ([_new(oid, "a", s1)], {"pending_sheet_ids": ["s1"]}),
                        ([_new(oid, "a", s0)], {"pending_sheet_ids": ["s9"], "sheet_targets": {"s9": s0}}),
                        ([], {"pending_sheet_ids": ["s9"], "sheet_targets": {"s9": "없는 도면"}})):
        assert _code(_send(client, oid, files, **body)) == (400, "PICK_TARGET"), (files, body)
    assert sd_of(oid) == before


@every_stage
def test_a_sheet_without_its_own_place_follows_the_pick(client, team, quiet, stage, status):
    login(client, team.drawer)
    for pick, want, mode in (("s1", ["s0.png", "s9-v2.png", "s2.png"], "REPLACE"),
                             ("NEW", ["s0.png", "s1.png", "s2.png", "s9-v2.png"], "APPEND")):
        oid = _order(team, stage, status)
        seed_pending(oid, "s9")
        _ok(_send(client, oid, [], pending_sheet_ids=["s9"], sheet_targets={"s9": pick if pick == "NEW" else key(oid, pick)}))
        sd = sd_of(oid)
        assert names(sd) == want and last_transfer(sd)["mode"] == mode
        sent = next(f for f in sd["drawing_current_files"] if f["key"] == key(oid, "s9-v2"))
        assert sent["sheet_id"] == "s9"                                    # 옛 도면의 시트를 물려받지 않는다
        assert sent["item_uids"] == ([U2] if pick == "s1" else [U1])       # 바꾼 도면의 제품, 새 도면이면 시트의 제품
        assert not (sd.get("drawing_factory") or {}).get("files")


@every_stage
def test_a_sheet_with_its_own_place_ignores_the_pick(client, team, quiet, stage, status):
    login(client, team.drawer)
    for pick in ("NEW", "s2"):
        oid = _order(team, stage, status)
        seed_pending(oid, "s1")
        _ok(_send(client, oid, [], pending_sheet_ids=["s1"], sheet_targets={"s1": pick if pick == "NEW" else key(oid, pick)}))
        assert names(sd_of(oid)) == ["s0.png", "s1-v2.png", "s2.png"]


@pytest.mark.parametrize("targets", ["글", ["s9"], {"s9": None}, {"s9": ""}, {"딴 시트": "NEW"}])
def test_an_unreadable_sheet_pick_is_no_pick(client, team, quiet, targets):
    oid = _order(team, "DRAWING", "TRANSFERRED")
    seed_pending(oid, "s9")
    login(client, team.drawer)
    _ok(_send(client, oid, [], pending_sheet_ids=["s9"], sheet_targets=targets, is_retransfer=False))
    assert names(sd_of(oid)) == ["s0.png", "s1.png", "s2.png", "s9-v2.png"]


#: (보낼 대기 시트, 시트마다 고른 자리, 파일마다 고른 자리). 숫자는 지금 도면 차례다.
CHOICES = [
    ([], {}, [0]), ([], {}, ["NEW"]), ([], {}, [2, "NEW", 0]), ([], {}, [1, 1]), ([], {}, ["없는 도면"]),
    (["s1"], {}, []), (["s1"], {"s1": 0}, ["NEW"]), (["s1"], {}, [1]),
    (["s9"], {"s9": 1}, []), (["s9"], {"s9": "NEW"}, [0]), (["s9"], {"s9": 0}, [0]), (["s1", "s9"], {"s9": 2}, [0]),
]


@every_stage
@pytest.mark.parametrize("mode", ["APPEND", "REPLACE", "REPLACE_ALL"])
def test_preview_matches_what_is_sent(client, team, quiet, stage, status, mode):
    login(client, team.drawer)
    for sheets, sheet_picks, picks in CHOICES:
        oid = _order(team, stage, status)
        seed_pending(oid, *sheets)

        def target(pick: Any) -> str:
            return key(oid, f"s{pick}") if isinstance(pick, int) else pick

        plan = client.get(f"/api/orders/{oid}/drawing/fix/progress", query_string={
            "sheet": sheets, "sheetpick": [f"{s}:{target(p)}" for s, p in sheet_picks.items()], "pick": [target(p) for p in picks],
            "mode": mode, "retransfer": "1"}).get_json()["data"]["plan"]
        old = sd_of(oid)["drawing_current_files"]
        res = _send(client, oid, [_new(oid, f"f{i}", target(p)) for i, p in enumerate(picks)], mode=mode,
                    pending_sheet_ids=sheets, sheet_targets={s: target(p) for s, p in sheet_picks.items()})
        case = (sheets, sheet_picks, picks)
        assert (plan["error"] is None) is (res.status_code == 200), (case, plan, res.get_json())
        if plan["error"]:
            assert plan["error"] == res.get_json()["message"], case
            continue
        now = sd_of(oid)["drawing_current_files"]
        assert len(plan["changed"]["replaced"]) + len(plan["changed"]["added"]) == len(sheets) + len(picks), case
        kept = {f["key"] for f in now}
        gone = [no for no, f in enumerate(old, 1) if f["key"] not in kept]
        assert sorted(plan["changed"]["replaced"] + plan["changed"]["removed"]) == gone, case
        assert not {now[no - 1]["key"] for no in plan["changed"]["added"]} & {f["key"] for f in old}, case
        if stage in ("PRODUCTION", "CONSTRUCTION"):
            assert plan["changed"] == last_transfer(sd_of(oid))["changed"], case


def test_preview_of_a_final_upload_replaces_the_only_drawing_like_the_transfer(client, team, quiet):
    """최종 도면 올리기에서 방식도 자리도 안 정하면 한 장뿐인 도면을 바꾼다. 미리 보기도 바뀐다고 알려야 한다."""
    oid = _order(team, "CONFIRM", "CONFIRMED", drawing_current_files=[])
    old = {"key": manual_key(oid, "up"), "filename": "up.pdf"}
    patch(oid, drawing_current_files=[old])
    seed_pending(oid, "s9")
    login(client, team.drawer)
    plan = client.get(f"/api/orders/{oid}/drawing/fix/progress?sheet=s9").get_json()["data"]["plan"]
    assert plan["changed"] == {"replaced": [1], "added": [], "removed": []}
    _ok(_send(client, oid, [], pending_sheet_ids=["s9"], mode="", is_retransfer=False))
    assert names(sd_of(oid)) == ["s9-v2.png"]


def test_preview_drops_what_no_screen_reads(client, team, quiet):
    oid = _order(team, "PRODUCTION", "CONFIRMED")
    login(client, team.drawer)
    plan = client.get(f"/api/orders/{oid}/drawing/fix/progress?sheet=s1&mode=APPEND").get_json()["data"]["plan"]
    assert set(plan) == {"error", "changed", "changed_line", "warnings", "order_made"}


def test_every_order_with_two_products_says_which_drawing_is_whose(client, team, quiet):
    oid = _order(team, "DRAWING", "TRANSFERRED")
    seed_pending(oid, "s1", "s9")
    order, sd = db_session.get(Order, oid), sd_of(oid)
    sd["items"][2]["cancel"] = {"at": "2026-12-20T00:00:00"}
    assert item_link_view(order, sd) == {
        "items": [{"ref": U1, "name": "냉장고장", "day": ""}, {"ref": U2, "name": "홈바장", "day": ""}],
        "files": {key(oid, "s0"): [U1], key(oid, "s1"): [U2], key(oid, "s2"): []},
        "sheets": {"s1": [U2], "s9": [U1]}, "split": False}
    sd["items"][1]["cancel"] = {"at": "2026-12-20T00:00:00"}
    assert item_link_view(order, sd) is None   # 남은 제품이 하나면 물을 것이 없다


@every_stage
def test_a_file_without_a_product_is_refused(client, team, quiet, stage, status):
    oid = _order(team, stage, status)
    seed_pending(oid, "s9")
    before = sd_of(oid)
    login(client, team.drawer)
    files = [_new(oid, "a", "NEW")]
    res = _send(client, oid, files, item_links={})
    assert _code(res) == (400, "PICK_ITEM") and res.get_json()["message"] == "올린 도면마다 어느 제품 도면인지 골라 주세요."
    assert sd_of(oid) == before
    _ok(_send(client, oid, files, pending_sheet_ids=["s9"], sheet_targets={"s9": "NEW"},
              item_links={manual_key(oid, "a"): [U2, U3], "s9": [U3], key(oid, "s0"): [U2]}))   # 시트는 번호로 적어도 된다
    assert _uids(oid) == {"s0": [U2], "s1": None, "s2": None, "a": [U2, U3], "s9-v2": [U3]}


def test_paths_that_do_not_ask_are_not_refused(client, team, quiet):
    """음성 대조군 — ``item_links`` 를 안 보내는 길과 제품이 하나인 주문은 막지 않는다."""
    login(client, team.drawer)
    oid = _order(team, "DRAWING", "TRANSFERRED")
    _ok(_send(client, oid, [_new(oid, "a", "NEW")]))
    assert _uids(oid)["a"] is None
    one = _order(team, "DRAWING", "TRANSFERRED", drawings=1, products=1)
    _ok(_send(client, one, [_new(one, "a", "NEW")], item_links={}))
    assert _uids(one)["a"] == [U1]
