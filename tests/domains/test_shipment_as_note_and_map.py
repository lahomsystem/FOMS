"""출고 화면 AS 손보기(2026-12-08) — AS 내용 칸 · AS 순서 · 출고 지도 (DB 불필요)."""
from pathlib import Path
from types import SimpleNamespace

from foms.api.shipment.ship_map import AS_PIN, SHIP_PIN, decorate_ship_items, parse_ship_marks
from foms.services.shipment.as_note import as_note_choices, as_note_text
from tests.support.ship_assign_paths import apply_shipment_settings
from foms.services.shipment_dashboard_display import sort_shipment_rows

from tests.support.asset_urls import asset_url_call

ROOT = Path(__file__).resolve().parents[2]


def _as_sd(cycle_id="c2", **shipment):
    return {
        "as_lifecycle": {"current_cycle_id": cycle_id, "cycles": [{"cycle_id": "c1"}, {"cycle_id": "c2"}]},
        "shipment": dict(shipment),
    }


# ── AS 내용 칸 ────────────────────────────────────────────────────
def test_as_note_saved_with_current_cycle_and_cleared_by_blank():
    sd = apply_shipment_settings(_as_sd(), {"as_note": "  문짝 교체\r\n경첩 2개  "})
    assert sd["shipment"]["as_note"] == {"text": "문짝 교체\n경첩 2개", "cycle_id": "c2"}
    assert as_note_text(sd) == "문짝 교체\n경첩 2개"
    cleared = apply_shipment_settings(sd, {"as_note": ""})
    assert "as_note" not in cleared["shipment"]


def test_as_note_hidden_when_new_as_cycle_opens():
    sd = _as_sd(as_note={"text": "지난 건", "cycle_id": "c1"})
    assert as_note_text(sd) == ""


def test_as_note_choices_current_cycle_newest_first_plain_text():
    sd = _as_sd(as_log=[
        {"type": "reception", "ts": "2026-12-01T09:00:00", "text": "<div>접수 글</div>", "cycle_id": "c2"},
        {"type": "memo", "ts": "2026-12-04T09:00:00", "text": "메모 글", "cycle_id": "c2"},
        {"type": "memo", "ts": "2026-12-05T09:00:00", "text": "지운 글", "cycle_id": "c2", "deleted": True},
        {"type": "memo", "ts": "2026-11-01T09:00:00", "text": "지난 건 글", "cycle_id": "c1"},
    ])
    assert as_note_choices(sd) == [
        {"label": "12/04 메모", "text": "메모 글"},
        {"label": "12/01 접수", "text": "접수 글"},
    ]


def test_as_note_choices_drop_text_already_inside_another():
    sd = _as_sd(as_log=[
        {"type": "reception", "ts": "2026-12-07T10:00:00", "text": "22년 시공\n도어 개폐 불량\n유상 AS 안내 완료", "cycle_id": "c2"},
        {"type": "reception", "ts": "2026-12-07T09:00:00", "text": "도어 개폐 불량\n유상 AS 안내 완료", "cycle_id": "c2"},
        {"type": "memo", "ts": "2026-12-06T09:00:00", "text": "도어  개폐 불량", "cycle_id": "c2"},
        {"type": "memo", "ts": "2026-12-05T09:00:00", "text": "같은 글", "cycle_id": "c2"},
        {"type": "memo", "ts": "2026-12-04T09:00:00", "text": "같은 글", "cycle_id": "c2"},
    ])
    assert as_note_choices(sd) == [
        {"label": "12/07 접수", "text": "22년 시공\n도어 개폐 불량\n유상 AS 안내 완료"},
        {"label": "12/05 메모", "text": "같은 글"},
    ]


# ── AS 순서 ──────────────────────────────────────────────────────
def test_as_seq_accepts_only_valid_shape():
    sd = apply_shipment_settings(_as_sd(), {"as_seq": {"date": "2026-12-09", "n": "2"}})
    assert sd["shipment"]["as_seq"] == {"date": "2026-12-09", "n": 2}
    for bad in ({"date": "2026-12-09", "n": 0}, {"date": "12/09", "n": 1}, "x", None):
        assert "as_seq" not in apply_shipment_settings(sd, {"as_seq": bad})["shipment"]


def _row(oid, is_as, worker="김시공", seq=None):
    shipment = {"construction_workers": [worker]}
    if seq:
        shipment["as_seq"] = seq
    return SimpleNamespace(id=oid, is_erp_order=True, manager_name="", schedule_row_is_as=is_as,
                           construction_workers=[worker], structured_data={"shipment": shipment})


def test_sort_puts_as_rows_by_saved_seq_for_that_day_only():
    rows = [
        _row(1, True, seq={"date": "2026-12-09", "n": 2}),
        _row(2, True, seq={"date": "2026-12-09", "n": 1}),
        _row(3, True, seq={"date": "2026-12-08", "n": 1}),  # 다른 날 순서 → 맨 뒤
        _row(4, False),
    ]
    sort_shipment_rows(rows, target_date="2026-12-09")
    assert [r.id for r in rows] == [4, 2, 1, 3]
    sort_shipment_rows(rows)  # 날짜 없으면 예전처럼 id 순
    assert [r.id for r in rows] == [4, 1, 2, 3]


# ── 출고 지도 ────────────────────────────────────────────────────
def test_parse_ship_marks_keeps_table_numbers_and_as_flag():
    assert parse_ship_marks("12-1, 40-2a,bad,7-,x-3") == {12: (1, False), 40: (2, True)}
    assert parse_ship_marks(None) == {}


def test_decorate_labels_numbers_and_pin_colors():
    items = [{"id": 12, "customer_name": "홍길동"}, {"id": 40, "customer_name": "김AS"}]
    orders = {
        12: SimpleNamespace(id=12, status="RECEIVED", structured_data={"shipment": {"construction_time": "오전 9시"}}),
        40: SimpleNamespace(id=40, status="AS", structured_data={}),
    }
    decorate_ship_items(items, orders, {12: (1, False), 40: (2, True)})
    assert items[0]["customer_name"] == "1 홍길동" and items[0]["measurement_time"] == "오전 9시"
    assert (items[0]["manager_bg_color"], items[0]["manager_text_color"]) == SHIP_PIN
    assert items[1]["customer_name"] == "AS 2 김AS" and items[1]["ship_as"] is True
    assert (items[1]["manager_bg_color"], items[1]["manager_text_color"]) == AS_PIN
    assert items[1]["manager_bg_source"] == "palette"
    assert (items[1]["pin_prefix"], items[1]["pin_name"]) == ("AS 2", "김AS")


def test_map_pin_counts_only_name_toward_length_limit():
    script = "js/measurement/map-view-kakao.js"
    assert "m.pin_prefix ? m.pin_name : m.customer_name" in (ROOT / "static" / script).read_text(encoding="utf-8")
    page = (ROOT / "templates/measurement/map_view.html").read_text(encoding="utf-8")
    assert asset_url_call(script) in page


def test_dashboard_wires_map_button_as_note_and_seq():
    main = (ROOT / "templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    for hook in ("data-ship-map-open", "data-as-seq-fast", "data-as-note-open", "data-as-seq-move", "data-as-grp=",
                 "js/shipment/shipment-as-note.js"):
        assert hook in main, hook
    js = (ROOT / "static/js/shipment/shipment-as-note.js").read_text(encoding="utf-8")
    assert "jQuery" not in js and "$(" not in js
    assert len(js.splitlines()) < 300
    assert "dashboard=shipment" in js or "dashboard: 'shipment'" in js
    css = (ROOT / "static/css/contexts/shipment/dashboard-table-extras.css").read_text(encoding="utf-8")
    for sel in (".ship-as-note", ".ship-as-seq__btn", ".ship-as-modal__box"):
        assert sel in css, sel
