"""제안함 가르기 · 묶음(설계 글 ``docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md`` 일 3).

- ``lane_of`` 는 조건마다 한 가지씩(저절로 · 묶음 · 한 장씩) — DB 없이 순수 함수로 잰다.
- 묶음 만들기 — 3장 미만은 묶지 않고 · 10장에서 자르고 · 카드 한 장은 묶음 하나에만 들고 · 끝이 같은 묶음이 시작이 같은 묶음보다 먼저.
- 묶음 결정 길 ``POST /api/brain/proposals/group`` — 정상 · 묶음 밖 카드 422 · 틀림 표시는 거절 · 줄 하나가 막혀도 나머지 · 권한.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.inbox import inbox
from foms.services.brain.inbox_groups import GROUP_MAX, build_groups, group_id
from foms.services.brain.proposals import IMPORT_PROPOSER, propose_link
from foms.services.brain.scope import viewer_of
from foms.services.brain.sure import AUTO, GROUP, SINGLE, lane_of
from models import SecurityLog
from tests.support.brain_screen_support import people
from tests.support.brain_support import NOW, REASON, create
from tests.support.client_helpers import client_for_user_id as _client

LATER = NOW.replace(minute=5)
DOC = {"approved_by": "합성", "approved_at": "2026-10-20"}
WIDE, HALL, YARD = "haud/lane-wide", "haud/lane-hall", "haud/lane-yard"


def _fact(session, admin, key, name, text):
    return create(session, admin, key, item_type="fact", brand="LAHOM", name=name, text=text,
                  payload={"doc_id": key.rsplit("/", 1)[-1].replace("-", "_"), **DOC})


def _link(session, kind, start, end):
    return propose_link(session, op="link_add", kind=kind, from_key=start, to_key=end, reason=REASON,
                        proposer=IMPORT_PROPOSER, now=NOW)


@pytest.fixture
def world(app):
    """붙박이장 · 복도장 · 마당장(하우드) 제품 셋 + 라홈 사실 14개(글에 붙박이장 이름이 있다) — 적용 연결은 만들지 않았다."""
    who = people(db_session)
    admin = who["admin"]
    create(db_session, admin, WIDE, name="합성 붙박이장", brand="HAUD")
    create(db_session, admin, HALL, name="합성 복도장", brand="HAUD")
    create(db_session, admin, YARD, name="합성 마당장", brand="HAUD")
    keys = []
    for n in range(14):
        key = f"lahom/lane-fact-{n:02d}"
        _fact(db_session, admin, key, f"합성 사실 {n:02d}", "합성 붙박이장 · 합성 복도장 · 합성 마당장에 모두 맞는 말입니다.")
        keys.append(key)
    db_session.commit()
    return {"people": who, "admin": admin, "uid": {k: v.id for k, v in who.items()}, "facts": keys}


def _links(kind, starts, end):
    made = [_link(db_session, kind, start, end).id for start in starts]
    db_session.commit()
    return made


def _board(person):
    return inbox(db_session, viewer_of(person), now=LATER)


def _row(change_id):
    db_session.expire_all()
    return db_session.get(BrainChange, change_id)


# ── lane_of ─────────────────────────────────────────────────────────────
def _change(kind="applies_to", **over):
    base = dict(op="link_add", action="propose_link", link_kind=kind, item_type="fact", fields={"payload": {"before": None, "after": {}}},
                proposed_by="import", link_from="lahom/a", link_to="haud/b", gates=None)
    return SimpleNamespace(**{**base, **over})


def _bits(**over):
    base = {"proof": {"from": "item", "text": "합성"}, "choices": [], "start_type": "fact", "end_type": "product_line",
            "start_brand": "LAHOM", "end_brand": "LAHOM", "rejected_before": False}
    return {**base, **over}


def test_lane_auto_needs_every_condition():
    assert lane_of(_change(), _bits()) == AUTO
    assert lane_of(_change("uses", item_type="spec"), _bits(end_type="term")) == AUTO
    assert lane_of(_change("refines"), _bits(proof={"from": "case", "text": "합성"})) == AUTO
    assert lane_of(_change(), _bits(start_brand="LAHOM", end_brand="COMMON")) == AUTO  # 한쪽이 공통이면 같은 상표로 본다
    assert lane_of(_change(), _bits(end_brand="HAUD")) == GROUP  # 상표가 다름
    assert lane_of(_change(), _bits(end_brand=None)) == GROUP  # 끝 상표를 모름(바깥 자리)
    assert lane_of(_change(), _bits(rejected_before=True)) == GROUP  # 앞서 거절된 같은 짝
    assert lane_of(_change("at_step"), _bits(end_type="process_step")) == GROUP  # 저절로 넣는 종류가 아님


def test_lane_single_when_no_name_mark_or_unsure_and_policy_link_is_auto():
    """화면에서 근거 칸을 지웠어도 '이름 없음' 표지면 한 장씩 · [모르겠음] 누른 카드도 한 장씩 · 정책 끝/시작은 이제 저절로(12-08 결정)."""
    no_proof = {k: v for k, v in _bits().items() if k != "proof"}
    assert lane_of(_change(), {**no_proof, "no_name": True}) == SINGLE
    assert lane_of(_change(), no_proof) == GROUP  # 표지가 없고 근거 줄도 없으면(나란히 보기 카드) 걸리지 않는다
    assert lane_of(_change(gates={"decision": {"pick": "unsure"}}), _bits()) == SINGLE
    assert lane_of(_change(gates={}), _bits()) == AUTO
    assert lane_of(_change(), _bits(end_type="policy")) == AUTO
    assert lane_of(_change(item_type="policy"), _bits(start_type="policy")) == AUTO


def test_lane_single_by_kind_type_and_choices():
    for kind in ("amount", "quantity", "requires", "excludes", "supersedes", "value_from", "quantity_from"):
        assert lane_of(_change(kind), _bits()) == SINGLE, kind
    for kind_type in ("price_rule", "owner_decision", "template"):
        assert lane_of(_change(), _bits(start_type=kind_type)) == SINGLE, kind_type
        assert lane_of(_change(), _bits(end_type=kind_type)) == SINGLE, kind_type
    assert lane_of(_change(), _bits(choices=[{"key": "haud/c", "label": "합성"}])) == SINGLE  # 고를 곳이 있다
    cq = _change(proposed_by="agent:brain_cq", link_kind="copy_in")
    no_choices = {k: v for k, v in _bits().items() if k != "choices"}
    assert lane_of(cq, no_choices) == SINGLE  # 고를 곳을 세야 하는데 못 센 카드(사장님이 아닌 사람)
    assert lane_of(_change(), _bits(proof={"from": "none", "text": "합성"})) == SINGLE
    assert lane_of(_change(), {k: v for k, v in _bits().items() if k != "proof"}) == GROUP  # 나란히 보기가 대신 — 없음이 아니다
    assert lane_of(_change(), _bits(recheck={"approved_on": "2026-11-13"})) == SINGLE


def test_nameless_card_with_both_glances_is_group_never_auto():
    """사장님 12-10 '걸러 낸 뒤 묶기' — 이름 없음 + 두 글 머리 둘 다 있으면 묶음, 없으면 한 장씩, 저절로는 어떤 경우에도 아니다."""
    both = {"from": "시작 글 앞", "to": "끝 글 앞"}
    none = {"from": "none", "text": "x"}
    assert lane_of(_change(), _bits(proof=none, glance=both)) == GROUP  # (a)
    assert lane_of(_change(), {**_bits(glance=both), "proof": None, "no_name": True}) == GROUP  # 화면에서 지운 표지만 남은 꼴
    assert lane_of(_change(), _bits(proof=none)) == SINGLE  # (b) 글 머리 없음
    assert lane_of(_change(), _bits(proof=none, glance={"from": "시작 글 앞", "to": ""})) == SINGLE  # 한쪽이 빔
    assert lane_of(_change(), _bits(proof=none, glance={"from": "", "to": "끝 글 앞"})) == SINGLE
    for bits in (_bits(proof=none, glance=both), _bits(proof=None, no_name=True, glance=both)):  # (c) 같은 상표여도 저절로 아님
        assert lane_of(_change(), bits) != AUTO
    assert lane_of(_change("amount"), _bits(proof=none, glance=both)) == SINGLE  # 다른 한 장씩 조건이 먼저
    assert lane_of(_change(), _bits(proof=none, glance=both, choices=[{"key": "k", "label": "l"}])) == SINGLE
    assert lane_of(_change(), _bits(proof=none, glance=both, recheck={"approved_on": "2026-11-13"})) == SINGLE
    assert lane_of(_change(gates={"decision": {"pick": "unsure"}}), _bits(proof=none, glance=both)) == SINGLE


def test_lane_single_for_other_bins_and_ops():
    assert lane_of(_change(op="link_remove"), _bits()) == SINGLE
    assert lane_of(_change(action="link_recheck"), _bits()) == SINGLE
    assert lane_of(_change(op="update", link_kind=None), _bits()) == SINGLE
    assert lane_of(_change("copy_in", proposed_by="user:1"), _bits(end_type="template")) == SINGLE
    assert lane_of(_change("copy_in", proposed_by="user:1"), _bits(end_type="macro", proof={"from": "item", "text": "합성"})) == GROUP  # ④
    assert lane_of(_change(link_to="calc:x", proposed_by="import", link_kind="value_from"), _bits()) == SINGLE


# ── 묶음 만들기 ───────────────────────────────────────────────────────────
def test_fewer_than_three_cards_are_not_grouped(world):
    made = _links("applies_to", world["facts"][:2], WIDE)
    board = _board(world["admin"])
    assert board["groups"] == [] and {c["main"]["id"] for c in board["cards"]} == set(made)
    assert all(c["lane"] == GROUP for c in board["cards"])  # 길은 묶음이지만 짝이 모자라 한 장씩 남는다


def test_three_cards_with_the_same_end_make_one_group(world):
    made = _links("applies_to", world["facts"][:3], WIDE)
    board = _board(world["admin"])
    [group] = board["groups"]
    assert board["cards"] == [] and sorted(group["ids"]) == sorted(made) and group["count"] == 3
    assert group["by"] == "end" and group["kind"] == "applies_to" and group["key"] == WIDE and group["label"] == "합성 붙박이장"
    assert group["question"] == "아래 3가지가 모두 「합성 붙박이장」에 적용하는 규칙이 맞습니까?"
    assert group["id"] == group_id(made) and group["id"].startswith("g-")
    assert [r["n"] for r in group["rows"]] == [1, 2, 3] and {r["id"] for r in group["rows"]} == set(made)
    assert all(r["name"].startswith("합성 사실") and set(r) == {"n", "id", "name", "front"} for r in group["rows"])


def test_group_is_cut_at_ten_and_a_short_tail_stays_single(world):
    _links("applies_to", world["facts"][:12], WIDE)
    board = _board(world["admin"])
    assert [g["count"] for g in board["groups"]] == [GROUP_MAX] and len(board["cards"]) == 2
    assert sum(1 for c in board["cards"] if c["lane"] == GROUP) == 2


def test_thirteen_cards_make_ten_and_three(world):
    _links("applies_to", world["facts"][:13], WIDE)
    assert sorted(g["count"] for g in _board(world["admin"])["groups"]) == [3, 10]


def test_one_card_belongs_to_one_group_and_end_comes_before_start(world):
    first = world["facts"][0]
    end_cards = _links("applies_to", world["facts"][:3], WIDE)  # 끝이 같은 3장(첫 사실 포함)
    start_cards = _links("applies_to", [first], HALL) + _links("applies_to", [first], YARD)  # 첫 사실이 시작인 카드 둘 더
    board = _board(world["admin"])
    assert [g["by"] for g in board["groups"]] == ["end"] and sorted(board["groups"][0]["ids"]) == sorted(end_cards)
    assert {c["main"]["id"] for c in board["cards"]} == set(start_cards)  # 시작 묶음은 2장만 남아 묶이지 않는다


def test_start_group_when_one_text_applies_to_three_places(world):
    first = world["facts"][0]
    made = [_link(db_session, "applies_to", first, end).id for end in (WIDE, HALL, YARD)]
    db_session.commit()
    [group] = _board(world["admin"])["groups"]
    assert group["by"] == "start" and group["key"] == first and sorted(group["ids"]) == sorted(made)
    assert group["question"] == "「합성 사실 00」 규칙을 아래 3곳에 모두 적용하는 게 맞습니까?"
    assert {r["name"] for r in group["rows"]} == {"합성 붙박이장", "합성 복도장", "합성 마당장"}


def test_same_brand_card_with_proof_is_auto_and_never_grouped(world):
    admin = world["admin"]
    create(db_session, admin, "lahom/lane-same", name="합성 라홈 붙박이장", brand="LAHOM")
    starts = []
    for n in range(3):
        key = f"lahom/lane-same-fact-{n}"
        _fact(db_session, admin, key, f"합성 같은 상표 사실 {n}", "합성 라홈 붙박이장에 맞는 말입니다.")
        starts.append(key)
    db_session.commit()
    made = _links("applies_to", starts, "lahom/lane-same")
    board = _board(admin)
    lanes = {c["main"]["id"]: c["lane"] for c in board["cards"]}
    assert board["groups"] == [] and set(lanes) == set(made) and set(lanes.values()) == {AUTO}


def test_unsure_card_is_left_out_of_groups(world):
    from foms.services.brain.unsure import mark_unsure
    made = _links("applies_to", world["facts"][:4], WIDE)
    mark_unsure(db_session, made[0], actor=world["admin"], now=NOW)
    db_session.commit()
    [group] = _board(world["admin"])["groups"]
    assert sorted(group["ids"]) == sorted(made[1:])


def test_build_groups_is_pure_and_leaves_cards_alone():
    def card(i, start, end, **over):
        link = {"kind": "applies_to", "from": start, "to": end, "from_label": f"시작{i}", "to_label": "끝"}
        return {"id": i, "bin": "rules", "lane": GROUP, "title": f"시작{i}", "main": {"link": link, "glance": {"from": f"앞{i}", "to": "뒤"}},
                **over}
    cards = [card(1, "a", "z"), card(2, "b", "z"), card(3, "c", "z"), card(4, "d", "y", attached=[{"id": 9}]), card(5, "e", "z", lane="single")]
    before = [dict(c) for c in cards]
    out = build_groups(cards)
    assert cards == before and [g["ids"] for g in out] == [[1, 2, 3]]
    assert out[0]["rows"][0] == {"n": 1, "id": 1, "name": "시작1", "front": "앞1"}


def test_nameless_rows_carry_both_front_texts_and_named_rows_do_not():
    def card(i, **main_over):
        link = {"kind": "applies_to", "from": f"s{i}", "to": "z", "from_label": f"시작{i}", "to_label": "끝"}
        return {"id": i, "bin": "rules", "lane": GROUP, "title": f"시작{i}",
                "main": {"link": link, "glance": {"from": f"앞{i}", "to": f"뒤{i}"}, **main_over}}
    out = build_groups([card(1, no_name=True), card(2), card(3, no_name=True)])
    rows = out[0]["rows"]
    assert rows[0] == {"n": 1, "id": 1, "name": "시작1", "front": "앞1", "front_from": "앞1", "front_to": "뒤1"}  # (d)
    assert rows[1] == {"n": 2, "id": 2, "name": "시작2", "front": "앞2"}  # 이름 있는 줄은 옛 꼴 그대로
    assert rows[2]["front_to"] == "뒤3"
    start = build_groups([{**card(i, no_name=True), "main": {**card(i, no_name=True)["main"], "link": {
        "kind": "applies_to", "from": "same", "to": f"e{i}", "from_label": "같은 시작", "to_label": f"끝{i}"}}} for i in (1, 2, 3)])
    assert start[0]["by"] == "start" and start[0]["rows"][0]["front"] == "뒤1" and start[0]["rows"][0]["front_from"] == "앞1"


def test_kind_pass_groups_leftovers_of_one_kind_and_skips_taken_cards():
    def card(i, start, end, kind="applies_to"):
        link = {"kind": kind, "from": start, "to": end, "from_label": f"시작{i}", "to_label": f"끝{i}"}
        return {"id": i, "bin": "rules", "lane": GROUP, "title": f"시작{i}", "main": {"link": link, "glance": {"from": f"앞{i}", "to": f"뒤{i}"}}}
    loose = [card(i, f"s{i}", f"e{i}") for i in range(1, 13)]  # 끝 · 시작이 모두 다른 같은 종류 12장
    other = [card(20 + i, f"x{i}", f"y{i}", "uses") for i in range(2)]  # 다른 종류 2장은 3장 미만이라 안 묶임
    taken = [card(30 + i, f"t{i}", "same") for i in range(3)]  # 끝이 같아 앞 차례가 먼저 가져감
    out = build_groups(loose + other + taken)
    by = {g["by"]: g for g in out}
    assert sorted(by) == ["end", "kind"] and by["end"]["ids"] == [30, 31, 32]
    kind = by["kind"]
    assert kind["count"] == GROUP_MAX and kind["ids"] == list(range(1, 11)) and kind["key"] == "applies_to" and kind["label"] == "적용"
    assert kind["question"] == "아래 10줄 모두, 화살표 왼쪽 규칙을 오른쪽에 적용하는 게 맞습니까?"
    assert kind["rows"][0] == {"n": 1, "id": 1, "name": "시작1 → 끝1", "front": "앞1"}
    assert not {11, 12, 20, 21} & {i for g in out for i in g["ids"]}


def test_inbox_keeps_old_fields_and_adds_lane_and_groups(world):
    _links("applies_to", world["facts"][:3], WIDE)
    board = _board(world["admin"])
    assert {"cards", "counts", "groups"} <= set(board) and isinstance(board["groups"], list)
    _links("applies_to", world["facts"][3:4], HALL)
    assert {c["lane"] for c in _board(world["admin"])["cards"]} <= {AUTO, GROUP, SINGLE}


# ── 묶음 결정 길 ──────────────────────────────────────────────────────────
def _post(app, uid, body):
    """``uid`` 는 사람 번호(요청 뒤엔 사람 줄이 세션에서 떨어지므로 번호로만 든다)."""
    return _client(app, uid).post("/api/brain/proposals/group", json=body)


def _group_audit(change_id, action):
    rows = db_session.scalars(select(SecurityLog).where(SecurityLog.action == action, SecurityLog.target_id == change_id)).all()
    return [r.detail for r in rows]


@pytest.fixture
def board(world):
    made = _links("applies_to", world["facts"][:4], WIDE)
    [group] = _board(world["admin"])["groups"]
    return {**world, "ids": made, "group": group}


def test_group_route_applies_every_line_and_leaves_the_group_id_in_the_audit(app, board):
    resp = _post(app, board["uid"]["admin"], {"ids": board["ids"], "seen_ms": 8000})
    body = resp.get_json()
    assert resp.status_code == 200 and body["success"] is True and body["error"] is None
    data = body["data"]
    assert data["group"] == board["group"]["id"] and data["count"] == 4 and data["failed"] == [] and data["rejected"] == []
    assert [a["id"] for a in data["applied"]] == board["ids"]
    assert all(_row(i).status == "applied" for i in board["ids"])
    for change_id in board["ids"]:
        [detail] = _group_audit(change_id, "BRAIN_APPLY") or [None]
        assert detail["group"] == board["group"]["id"] and detail["bulk"] == 1 and detail["ms_share"] == 2000


def test_group_route_wrong_lines_go_through_reject(app, board):
    wrong = board["ids"][1]
    resp = _post(app, board["uid"]["admin"], {"ids": board["ids"], "wrong": [wrong], "seen_ms": 4000})
    data = resp.get_json()["data"]
    assert resp.status_code == 200 and data["rejected"] == [{"id": wrong, "code": "other"}]
    assert [a["id"] for a in data["applied"]] == [i for i in board["ids"] if i != wrong]
    row = _row(wrong)
    assert row.status == "rejected" and row.reject_code == "other" and row.gates["decision"]["note"] == "묶음에서 틀림 표시"
    [detail] = _group_audit(wrong, "BRAIN_REJECT")
    assert detail["group"] == board["group"]["id"] and detail["ms"] == 1000


def test_group_route_422_when_ids_are_not_inside_one_group(app, board, world):
    other = _links("applies_to", world["facts"][8:9], HALL)  # 묶음에 들지 못한 카드
    for ids in ([*board["ids"][:2], other[0]], other, [board["ids"][0], 999999]):
        resp = _post(app, board["uid"]["admin"], {"ids": ids})
        assert resp.status_code in (404, 422), ids
    resp = _post(app, board["uid"]["admin"], {"ids": [*board["ids"][:2], other[0]]})
    assert resp.status_code == 422 and resp.get_json()["success"] is False and resp.get_json()["data"]["code"] == "BRAIN_GROUP"
    assert all(_row(i).status == "open" for i in [*board["ids"], *other])  # 아무것도 쓰지 않았다
    assert _post(app, board["uid"]["admin"], {"ids": board["ids"], "wrong": [other[0]]}).status_code == 422  # 틀림 표시도 고른 카드 안에서만


def test_group_route_422_when_the_group_is_too_small_or_stale(app, world):
    two = _links("applies_to", world["facts"][:2], WIDE)
    assert _post(app, world["uid"]["admin"], {"ids": two}).status_code == 422  # 서버가 센 묶음이 아니다


def test_group_route_shape_errors(app, board):
    assert _post(app, board["uid"]["admin"], {"ids": []}).status_code == 400
    assert _post(app, board["uid"]["admin"], {}).status_code == 400
    assert _post(app, board["uid"]["admin"], {"ids": board["ids"], "wrong": "x"}).status_code == 400
    assert _post(app, board["uid"]["admin"], {"ids": board["ids"], "extra": 1}).status_code in (200, 400)


def test_group_route_one_failing_line_leaves_the_rest(app, board):
    first = board["ids"][0]
    row = _row(first)
    row.base_version = 7  # 기준 판이 어긋난 줄 하나
    db_session.commit()
    resp = _post(app, board["uid"]["admin"], {"ids": board["ids"]})
    data = resp.get_json()["data"]
    assert resp.status_code == 200
    assert [a["id"] for a in data["applied"]] == board["ids"][1:] and data["failed"] == [{"id": first, "code": "BRAIN_BASE_CHANGED"}]
    assert _row(first).status == "open" and all(_row(i).status == "applied" for i in board["ids"][1:])


@pytest.mark.parametrize("name", ["sales_mgr", "cs_staff", "viewer", "off_admin"])
def test_group_route_gives_404_to_people_who_cannot_decide(app, board, name):
    resp = _post(app, board["uid"][name], {"ids": board["ids"]})
    if name == "off_admin":  # 꺼진 계정은 로그인부터 막힌다
        assert resp.status_code == 401
    else:
        assert resp.status_code == 404 and resp.get_json() == {"success": False, "data": None, "error": "찾을 수 없습니다."}
    assert all(_row(i).status == "open" for i in board["ids"])


def test_group_route_approver_who_cannot_see_the_cards_gets_404(app, board):
    resp = _post(app, board["uid"]["dr_mgr"], {"ids": board["ids"]})
    assert resp.status_code == 404 and all(_row(i).status == "open" for i in board["ids"])
