"""날짜 묶음 · 날짜 완료 표시 순수 함수 시험(설계서 2026-12-17-split-date-production §2 · §3 · §5 · §13)."""

from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from foms.services.production import date_groups as dg
from foms.services.production.complete_order import mark_remaining_dates
from foms.services.production.part_constants import MARK_STATE_DONE, MARK_STATE_NEED, PRODUCTION_PART_KEYS
from foms.services.production.part_progress import complete_state, part_progress

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
USER = SimpleNamespace(id=41, name="윤검수")
#: 품목 uid 는 36자(uuid 꼴)여야 읽힌다.
U1, U2, U3, U4, U5, U6 = (f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 7))


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


def _item(uid, name, date=None, **extra):
    item = {"uid": uid, "product_name": name, **extra}
    if date is not None:
        item["construction_date"] = date
    return item


def _file(key, *uids):
    entry = {"key": key, "filename": f"{key}.png"}
    if uids:
        entry["item_uids"] = list(uids)
    return entry


def _sd(items, files, order_date="2026-12-16"):
    return {"items": items, "drawing_current_files": files,
            "schedule": {"construction": {"date": order_date}}}


def _sd_6385():
    """6385 꼴 — 제품 넷이 12/16, 둘이 12/17. k9 는 어느 제품에도 안 이어진 도면."""
    items = [_item(U1, "붙박이장", "2026-12-16"), _item(U2, "신발장", "2026-12-16"),
             _item(U3, "화장대", "2026-12-16"), _item(U4, "책상", "2026-12-16"),
             _item(U5, "드레스룸", "2026-12-17"), _item(U6, "수납장", "2026-12-17")]
    files = [_file("k1", U1), _file("k2", U2, U3), _file("k3", U5), _file("k4", U6), _file("k9")]
    return _sd(items, files)


def _marks(*keys, state=MARK_STATE_DONE):
    return [SimpleNamespace(part=p, drawing_key=k, state=state, picked_by_name=None)
            for k in keys for p in PRODUCTION_PART_KEYS]


# ---- 묶음 정하기(§2) --------------------------------------------------------------------------
def test_6385_shape_two_groups():
    groups = dg.date_groups(_sd_6385())
    assert [g.day for g in groups] == ["2026-12-16", "2026-12-17"]
    first, second = groups
    assert first.uids == (U1, U2, U3, U4)
    assert first.names == ("붙박이장", "신발장", "화장대", "책상")
    assert second.uids == (U5, U6)
    # 보이는 도면 = 그 날 제품 도면 + 안 이어진 도면(도면 번호 순)
    assert first.keys == ("k1", "k2", "k9")
    assert second.keys == ("k3", "k4", "k9")
    # 완료에 드는 도면 — 안 이어진 도면은 마지막 날만(§13-2)
    assert first.need_keys == ("k1", "k2") and not first.last
    assert second.need_keys == ("k3", "k4", "k9") and second.last
    assert dg.is_date_split(_sd_6385())


def test_empty_item_date_inherits_order_date():
    sd = _sd([_item(U1, "가", None), _item(U2, "나", "2026-12-18")],
             [_file("k1", U1), _file("k2", U2)], order_date="2026-12-16, 2026-12-17")
    groups = dg.date_groups(sd)
    assert [(g.day, g.uids) for g in groups] == [("2026-12-16", (U1,)), ("2026-12-18", (U2,))]


def test_cancelled_and_no_drawing_items_excluded():
    items = [_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-16"),
             _item(U3, "취소", "2026-12-17", cancel={"reason": "other"}),
             _item(U4, "운임추가", "2026-12-18", no_drawing=True), _item(U5, "다", "2026-12-19")]
    groups = dg.date_groups(_sd(items, [_file("k1", U1), _file("k5", U5)]))
    assert [(g.day, g.uids) for g in groups] == [("2026-12-16", (U1, U2)), ("2026-12-19", (U5,))]


@pytest.mark.parametrize("other", [
    _item(U2, "취소", "2026-12-17", cancel={"reason": "other"}),
    _item(U2, "철거비", "2026-12-17", no_drawing="true"),
])
def test_other_day_only_cancelled_or_no_drawing_is_not_split(other):
    assert dg.date_groups(_sd([_item(U1, "가", "2026-12-16"), other], [_file("k1", U1)])) == []


def test_zero_drawings_not_split():
    sd = _sd_6385()
    sd["drawing_current_files"] = []
    assert dg.date_groups(sd) == []


def test_first_date_groups_items():
    """제품 A "16", 제품 B "16,17" — 첫 날이 같으니 나누지 않는다."""
    sd = _sd([_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-16,2026-12-17")], [_file("k1", U1)])
    assert dg.date_groups(sd) == []


# ---- 음성 대조군 — 지금과 똑같다(§5) ------------------------------------------------------------
def _same_day_sd():
    return _sd([_item(U1, "가", "2026-12-16"), _item(U2, "나", "2026-12-16")], [_file("k1", U1), _file("k9")])


def _no_item_dates_sd():
    return _sd([_item(U1, "가"), _item(U2, "나")], [_file("k1", U1), _file("k2", U2)],
               order_date="2026-12-16,2026-12-17")


@pytest.mark.parametrize("make", [_same_day_sd, _no_item_dates_sd])
def test_negative_control_matches_whole_order(make):
    sd = make()
    before = copy.deepcopy(sd)
    assert dg.date_groups(sd) == []
    assert dg.date_done_map(sd) == {}
    assert mark_remaining_dates(sd, USER) == [] and sd == before
    marks = _marks("k1")
    assert complete_state(sd, marks) == complete_state(sd, marks, keys=None)
    assert dg.group_files({"id": 1}, sd["drawing_current_files"]) == sd["drawing_current_files"]
    assert dg.key_day(sd, "k1") is None


def test_flag_off_matches_today(monkeypatch):
    monkeypatch.setenv(FLAG, "0")
    sd = _sd_6385()
    sd["production"] = {"date_done": {"2026-12-16": {"uids": [U1, U2, U3, U4], "keys": ["k1", "k2"]}}}
    before = copy.deepcopy(sd)
    assert dg.date_groups(sd) == []
    assert dg.date_done_entry(sd, "2026-12-16") is None  # 이미 쓴 표시는 무시
    assert mark_remaining_dates(sd, USER) == [] and sd == before


# ---- 완료 판정(§7 · §13-2 · §13-3) -------------------------------------------------------------
def test_unlinked_drawing_counts_only_for_last_group():
    sd = _sd_6385()
    first, second = dg.date_groups(sd)
    marks = _marks("k1", "k2") + _marks("k3", "k4", "k9", state=MARK_STATE_NEED)
    assert dg.group_complete_state(sd, marks, first)["ready"] is True  # k9 가 안 끝나도 16일은 된다
    assert dg.group_complete_state(sd, marks, second)["ready"] is False
    marks = _marks("k1", "k2", "k3", "k4") + _marks("k9", state=MARK_STATE_NEED)
    state = dg.group_complete_state(sd, marks, second)
    assert state["ready"] is False and state["left"]["cut"] == 1  # 17일은 k9 까지
    assert dg.group_complete_state(sd, _marks("k1", "k2", "k3", "k4", "k9"), second)["ready"] is True


def test_keys_filter_progress_and_empty_scope():
    sd = _sd_6385()
    marks = _marks("k1") + _marks("k2", state=MARK_STATE_NEED)
    progress = part_progress(sd, marks, "cut", keys=["k1", "k2"])
    assert (progress["done_n"], progress["total_n"], progress["left_keys"]) == (1, 2, ["k2"])
    # 묶음 몫이 0장이면 남은 장이 없어 완료(공정 칸으로 떨어지지 않는다)
    assert part_progress(sd, marks, "cut", keys=[])["done"] is True
    assert complete_state(sd, marks, keys=[])["ready"] is True
    assert complete_state(sd, marks)["ready"] is False


def test_cardless_order_keeps_order_rule():
    sd = _sd_6385()
    first = dg.date_groups(sd)[0]
    def rule(state):  # 판정은 주문 규칙 그대로 — 장 수(sheets)만 그 날 몫으로 센다
        return state["ready"], state["missing_steps"], state["uses_cards"]

    assert rule(dg.group_complete_state(sd, [], first)) == rule(complete_state(sd, []))  # 칸을 하나도 안 켰으면 막지 않는다
    assert dg.group_complete_state(sd, [], first)["ready"] is True
    sd["production"] = {"steps": [{"key": "cut", "done": True}]}
    assert rule(dg.group_complete_state(sd, [], first)) == rule(complete_state(sd, []))
    assert dg.group_complete_state(sd, [], first)["ready"] is False


# ---- 표시 쓰기 · 살아 있음(§3) ------------------------------------------------------------------
def test_write_alive_and_auto_release():
    sd = copy.deepcopy(_sd_6385())
    first = dg.date_groups(sd)[0]
    entry = dg.write_date_done(sd, first, USER, at_iso="2026-12-16T05:10:00")
    assert entry == {"at": "2026-12-16T05:10:00", "by": 41, "by_name": "윤검수", "uids": [U1, U2, U3, U4],
                     "keys": ["k1", "k2"], "source": "button", "batch": None}
    assert dg.date_done_entry(sd, "2026-12-16") == entry
    assert dg.date_done_map(sd) == {"2026-12-16": entry, "2026-12-17": None}
    assert [g.day for g in dg.remaining_groups(sd)] == ["2026-12-17"]
    # 안 이어진 새 도면은 앞 날 표시를 풀지 않는다(완료 조건 밖)
    sd["drawing_current_files"].append(_file("k10"))
    assert dg.date_done_entry(sd, "2026-12-16") == entry
    # 그 날 제품 도면이 새로 들어오면 저절로 풀린다
    sd["drawing_current_files"].append(_file("k11", U4))
    assert dg.date_done_entry(sd, "2026-12-16") is None


def test_moved_item_releases_and_vanished_day_ignored():
    sd = copy.deepcopy(_sd_6385())
    dg.write_date_done(sd, dg.date_groups(sd)[1], USER)
    sd["items"][0]["construction_date"] = "2026-12-17"  # u1 을 17일로 옮김
    assert dg.date_done_entry(sd, "2026-12-17") is None
    for item in sd["items"]:
        item["construction_date"] = "2026-12-16"  # 17일 묶음이 사라짐 → 나눔 주문 아님
    assert dg.date_done_entry(sd, "2026-12-17") is None and dg.date_done_map(sd) == {}


def test_clear_date_done():
    sd = copy.deepcopy(_sd_6385())
    for group in dg.date_groups(sd):
        dg.write_date_done(sd, group, USER, source=dg.SOURCE_AUTO, batch="advance-2026-12-16")
    assert dg.clear_date_done(sd, ["2026-12-16", "2099-01-01"]) == ["2026-12-16"]
    assert list(sd["production"]["date_done"]) == ["2026-12-17"]
    assert dg.clear_date_done(sd) == ["2026-12-17"] and sd["production"]["date_done"] == {}
    assert dg.clear_date_done(sd) == []


def test_mark_remaining_dates_writes_final_for_open_days():
    sd = copy.deepcopy(_sd_6385())
    kept = dg.write_date_done(sd, dg.date_groups(sd)[0], USER)
    assert mark_remaining_dates(sd, USER) == ["2026-12-17"]
    table = sd["production"]["date_done"]
    assert table["2026-12-16"] == kept
    assert table["2026-12-17"]["source"] == "final" and table["2026-12-17"]["keys"] == ["k3", "k4", "k9"]
    assert dg.remaining_groups(sd) == []


# ---- 화면 도우미(F4 · F5 가 쓴다) ---------------------------------------------------------------
def test_group_files_and_key_day():
    sd = _sd_6385()
    first, second = dg.date_groups(sd)
    files = sd["drawing_current_files"]
    assert [f["key"] for f in dg.group_files({"date_group": first}, files)] == ["k1", "k2", "k9"]
    assert [f["key"] for f in dg.group_files({"date_group": {"keys": list(second.keys)}}, files)] == ["k3", "k4", "k9"]
    assert dg.group_files({"id": 1}, files) is files
    assert dg.key_day(sd, "k3") == "2026-12-17"
    assert dg.key_day(sd, "k9") == "2026-12-16"
    assert dg.key_day(sd, "nope") is None
