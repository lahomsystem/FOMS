"""최종 도면 올리기 '기존 유지'(사장님 2026-12-22 "최종 컨펌 도면을 최종으로 바로 올리게").

고객컨펌 단계에서 영업이 확정한 뒤 몸 ``keep_current: true``(``mode: APPEND`` · 파일 없음)로 보내면 지금 도면을 새 파일 없이 그대로
최종으로 올린다(:func:`~foms.services.orders.final_drawing_gate.keep_current_files`).

E. 고객컨펌 단계 — 진행률이 다 참 · 도면 목록 그대로 · 첨부 행이 늘지 않음 · 이력 줄 ``final_upload`` · ``keep_current``.
   이미 모두 최종이면 400 ``KEEP_CURRENT_ALREADY``(할 일 없음 — 이력 줄을 또 쌓지 않는다).
F. 고객컨펌 전(도면 단계) · 바로 반영 단계는 400 — 아무것도 안 쓴다(음성 대조군).
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders.final_drawing_gate import final_drawing_progress
from models import OrderAttachment
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  quiet · team = 시험 준비물
    last_transfer,
    login,
    make_order,
    quiet,
    sd_of,
    team,
)


def _keep(client, oid: int):
    return client.post(f"/api/orders/{oid}/transfer-drawing", json={"keep_current": True, "mode": "APPEND", "note": ""})


def _code(res) -> str | None:
    return ((res.get_json() or {}).get("data") or {}).get("code")


def _seed_attachments(oid: int) -> int:
    """지금 도면의 첨부 행(처음 전달 때 생긴 것)을 심는다 — 다시 올려도 늘면 안 된다."""
    for f in sd_of(oid)["drawing_current_files"]:
        db_session.add(OrderAttachment(order_id=oid, filename=f["filename"], file_type="image", category="drawing",
                                       storage_key=f["key"], file_size=0))
    db_session.commit()
    return _attachment_count(oid)


def _attachment_count(oid: int) -> int:
    db_session.expire_all()
    return db_session.query(OrderAttachment).filter_by(order_id=oid).count()


def test_keep_current_makes_every_current_drawing_final(client, quiet, team):
    oid = make_order(3, stage="CONFIRM", assignees=(team.drawer.id,), manual=(2,))   # 펜 시트 둘 + 손 파일 하나
    rows = _seed_attachments(oid)
    before = sd_of(oid)
    assert final_drawing_progress(before)["ready"] is False
    login(client, team.drawer)

    res = _keep(client, oid)

    assert res.status_code == 200, res.get_json()
    body = res.get_json()
    assert body["final_upload"] is True and body["final_progress"]["ready"] is True
    after = sd_of(oid)
    assert after["drawing_current_files"] == before["drawing_current_files"]        # 도면 목록 그대로(겹침 없음)
    assert after["drawing_status"] == "CONFIRMED"
    assert _attachment_count(oid) == rows                                            # 첨부 행 안 늘어남
    line = last_transfer(after)
    assert line["final_upload"] is True and line["keep_current"] is True and line["mode"] == "APPEND"
    assert [f["key"] for f in line["files"]] == [f["key"] for f in before["drawing_current_files"]]
    assert line["files"][0]["sheet_id"] == "s0" and "sheet_id" not in line["files"][2]
    assert final_drawing_progress(after) == {"total": 3, "uploaded": 3, "missing": 0, "ready": True}

    again = _keep(client, oid)                                                       # 이미 모두 최종 — 할 일 없음
    assert again.status_code == 400 and _code(again) == "KEEP_CURRENT_ALREADY", again.get_json()
    assert sd_of(oid)["drawing_transfer_history"] == after["drawing_transfer_history"]


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_keep_current_is_refused_before_customer_confirm_or_in_hotfix(client, quiet, team, stage):
    oid = make_order(2, stage=stage, assignees=(team.drawer.id,))
    before = sd_of(oid)
    login(client, team.drawer)

    res = _keep(client, oid)

    assert res.status_code == 400 and _code(res) == "KEEP_CURRENT_NOT_FINAL", res.get_json()
    assert "고객컨펌이 끝난 주문에서만" in res.get_json()["message"]
    after = sd_of(oid)
    assert after["drawing_transfer_history"] == before["drawing_transfer_history"]
    assert after["drawing_current_files"] == before["drawing_current_files"]
