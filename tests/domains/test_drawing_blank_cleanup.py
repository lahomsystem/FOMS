"""이미 뜬 빈 도면 카드 치우기(설계서 docs/specs/2026-12-16-blank-drawing-sheets_SPEC.md (A) 3).

판정 · 옮기기 · 되돌리기 서비스(:mod:`foms.services.orders.drawing_blank_cleanup`)와 도구의 미리 보기 CSV 를 본다.
준비물은 :mod:`tests.domains.test_drawing_confirm_partial` 의 주문 · 사용자 만들기를 쓴다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import csv
import json

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.orders import drawing_blank_cleanup as cleanup
from foms.services.orders.drawing_confirm_partial_view import build_confirm_result_view
from models import Order
from tests.domains.test_drawing_confirm_partial import _confirmed_order, _sd, _user

LINE = [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]
PRESET_ONLY = [{"id": "t1", "type": "text", "text": "[SR]\n"}]


def _key(oid, name):
    return f"orders/{oid}/drawing_wizard/exports/{name}.png"


def _seed(sheets, *, extra_files=(), status=None):
    """확정 주문 하나 — ``sheets`` = [(시트 id, objects)] 차례대로 지금 도면이 된다."""
    oid, _, _ = _confirmed_order()
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_wizard"] = {"sheets": [{"id": sid, "name": f"{sid} 이름", "objects": objs} for sid, objs in sheets]}
    sd["drawing_current_files"] = [{"key": _key(oid, sid), "filename": f"{sid}.png", "sheet_id": sid}
                                   for sid, _ in sheets] + [dict(f) for f in extra_files]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    if status:
        order.status = status
        order.erp_stage_code = status
    db_session.commit()
    return oid


def _keys(oid):
    return [f["key"] for f in _sd(oid).get("drawing_current_files") or []]


def test_preview_changes_nothing_and_counts(client):
    actor = _user("blank_prev")
    oid = _seed([("s1", LINE), ("s2", PRESET_ONLY), ("s3", [])])
    before = copy.deepcopy(_sd(oid))
    scans = cleanup.preview(db_session, [oid])
    assert _sd(oid) == before
    assert scans[0].targets == [_key(oid, "s2"), _key(oid, "s3")]
    summary = cleanup.summarize(scans)
    assert summary["orders_to_apply"] == 1 and summary["files_to_exclude"] == 2
    verdicts = {r["sheet_id"]: r["verdict"] for r in scans[0].rows}
    assert verdicts == {"s1": "drawn", "s2": "blank", "s3": "blank"}
    assert actor.id


def test_preview_csv_has_no_customer_fields(client, tmp_path):
    from tools.ops.exclude_blank_drawing_sheets import write_csv
    oid = _seed([("s1", LINE), ("s2", [])])
    path = tmp_path / "p.csv"
    write_csv(str(path), cleanup.preview(db_session, [oid]))
    with open(path, encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert list(rows[0]) == list(cleanup.CSV_FIELDS)
    assert "부분고객" not in path.read_text(encoding="utf-8-sig")


def test_apply_moves_blank_with_reason_and_keeps_drawn(client):
    actor = _user("blank_apply")
    oid = _seed([("s1", LINE), ("s2", PRESET_ONLY), ("s3", LINE)])
    version = db_session.get(Order, oid).mutation_version
    doc = cleanup.apply(db_session, actor, [oid])
    sd = _sd(oid)
    assert _keys(oid) == [_key(oid, "s1"), _key(oid, "s3")]
    moved = sd["drawing_excluded_files"]
    assert [m["key"] for m in moved] == [_key(oid, "s2")]
    assert moved[0]["excluded_reason"] == "blank_sheet" and moved[0]["excluded_batch"] == doc["batch_id"]
    assert doc["orders"][0]["excluded_keys"] == [_key(oid, "s2")]
    assert db_session.get(Order, oid).mutation_version == version + 1
    view = build_confirm_result_view(sd)
    assert view["excluded"][0]["reason"] == "그림 없는 장"


def test_apply_skips_zero_left_finished_and_sheetless(client):
    actor = _user("blank_skip")
    zero = _seed([("s1", []), ("s2", PRESET_ONLY)])
    done = _seed([("s1", LINE), ("s2", [])], status="COMPLETED")
    hand = _seed([("s1", LINE)], extra_files=[{"key": "orders/x/hand.png", "filename": "hand.png"},
                                              {"key": "orders/x/gone.png", "filename": "gone.png", "sheet_id": "nope"}])
    before = {oid: copy.deepcopy(_sd(oid)) for oid in (zero, done, hand)}
    scans = {s.order_id: s for s in cleanup.preview(db_session, [zero, done, hand])}
    assert scans[zero].skip == "zero_left" and scans[done].skip == "order_finished"
    assert {r["verdict"] for r in scans[hand].rows} == {"no_sheet_id", "sheet_missing"}
    doc = cleanup.apply(db_session, actor, [zero, done, hand])
    assert doc["orders"] == []
    for oid, sd in before.items():
        assert _sd(oid) == sd


def test_revert_restores_original_order(client, tmp_path):
    actor = _user("blank_revert")
    oid = _seed([("s1", []), ("s2", LINE), ("s3", PRESET_ONLY), ("s4", LINE)])
    original = _keys(oid)
    doc = cleanup.apply(db_session, actor, [oid])
    assert _keys(oid) == [_key(oid, "s2"), _key(oid, "s4")]
    path = tmp_path / "r.json"
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    result = cleanup.revert(db_session, actor, json.loads(path.read_text(encoding="utf-8")))
    assert result["reverted"] == [oid]
    assert _keys(oid) == original
    assert "drawing_excluded_files" not in _sd(oid)


def test_revert_skips_order_changed_since_apply(client):
    actor = _user("blank_changed")
    oid = _seed([("s1", LINE), ("s2", [])])
    doc = cleanup.apply(db_session, actor, [oid])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_current_files"].append({"key": _key(oid, "new"), "filename": "new.png"})
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    after_change = copy.deepcopy(_sd(oid))
    result = cleanup.revert(db_session, actor, doc)
    assert result["changed"] == [oid] and result["reverted"] == []
    assert _sd(oid) == after_change
