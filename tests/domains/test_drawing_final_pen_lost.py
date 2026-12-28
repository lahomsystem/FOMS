"""펜으로 적어 저장한 최종 도면이 다른 전달에 덮여 말없이 빠지지 않는다(2026-12-28 운영 사고, ``final_pen_guard``).

펜으로 최종 저장한 바로 뒤 [도면 전달]을 눌렀더니 며칠 전 마법사 대기 도면이 함께 나가 펜으로 적은 그림을 덮었다.

A. 고객컨펌(최종 도면 올림) · 생산 단계(바로 반영)에서 펜 도면이 빠지면 409 ``PEN_FINAL_LOST`` — 아무것도 안 쓴다.
B. 물어본 열쇠를 실으면 지나간다. 다른 열쇠로는 못 지나간다.
C. 펜 도면이 남는 전달 · 펜으로 다시 저장하는 전달 · 고객컨펌 전 전달은 묻지 않는다(음성 대조군).
D. 전달 창은 펜으로 저장하기 전에 만든 대기 도면만 골라 두지 않는다.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from foms.services.orders.final_pen_guard import mark_older_than_pen, pen_lost_warnings
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401  quiet · team = 시험 준비물
    key,
    login,
    make_order,
    patch,
    quiet,
    sd_of,
    seed_pending,
    send,
    team,
)


def _pen_key(oid: int, stamp: str = "20261227_233807", no: int = 1) -> str:
    return f"orders/{oid}/drawing/{stamp}_abcd1234_drawing{no}_final_pen.png"


def _order_with_pen(drawer, stage: str = "CONFIRM", **more) -> int:
    """1번(``s0``)이 펜 최종 도면이고 2번(``s1``)은 마법사 도면인 주문."""
    oid = make_order(2, stage=stage, assignees=(drawer.id,), **more)
    files = [{"key": _pen_key(oid), "filename": "도면1_최종.png", "sheet_id": "s0"}, sd_of(oid)["drawing_current_files"][1]]
    patch(oid, drawing_current_files=files)
    return oid


def _data(res) -> dict:
    return (res.get_json() or {}).get("data") or {}


@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION"])
@pytest.mark.parametrize("path", ["drawing", "pending"])
def test_losing_a_pen_drawing_is_asked_first(client, quiet, team, stage, path):
    oid = _order_with_pen(team.drawer, stage)
    login(client, team.drawer)
    if path == "pending":
        seed_pending(oid, "s0")
    before = sd_of(oid)

    res = send(client, path, oid, "s0")

    assert res.status_code == 409 and _data(res)["code"] == "PEN_FINAL_LOST", res.get_json()
    assert [(w["no"], w["ident"]) for w in _data(res)["warnings"]] == [(1, f"pen:{_pen_key(oid)}")]
    assert res.get_json()["message"] == "1번 도면은 펜으로 적어 저장한 최종 도면입니다. 지금 보내면 펜으로 적은 내용이 빠집니다."
    assert sd_of(oid) == before

    wrong = send(client, path, oid, "s0", ack_worked=["pen:다른 도면", "sheet:s0"])
    assert wrong.status_code == 409 and sd_of(oid) == before

    sent = send(client, path, oid, "s0", ack_worked=[f"pen:{_pen_key(oid)}"])
    assert sent.status_code == 200, sent.get_json()
    assert [f["key"] for f in sd_of(oid)["drawing_current_files"]] == [key(oid, "s0-v2"), key(oid, "s1")]


def test_replacing_everything_is_asked(client, quiet, team):
    oid = _order_with_pen(team.drawer)
    login(client, team.drawer)
    res = send(client, "drawing", oid, "s1", mode="REPLACE_ALL")
    assert res.status_code == 409 and _data(res)["code"] == "PEN_FINAL_LOST", res.get_json()


def test_keeping_the_pen_drawing_is_not_asked(client, quiet, team):
    oid = _order_with_pen(team.drawer)
    login(client, team.drawer)
    assert send(client, "drawing", oid, "s1").status_code == 200
    assert [f["key"] for f in sd_of(oid)["drawing_current_files"]] == [_pen_key(oid), key(oid, "s1-v2")]


def test_before_customer_confirm_is_not_asked(client, quiet, team):
    oid = _order_with_pen(team.drawer, "DRAWING", extra={"drawing_status": "TRANSFERRED"})
    login(client, team.drawer)
    assert send(client, "drawing", oid, "s0").status_code == 200


def test_saving_with_the_pen_again_is_not_asked():
    old = [{"key": _pen_key(7), "sheet_id": "s0"}]
    new = [{"key": _pen_key(7, "20261228_010000"), "sheet_id": "s0"}]
    assert pen_lost_warnings(old, new, new) == []
    plain = [{"key": key(7, "s0-v3"), "sheet_id": "s0"}]
    assert [w["no"] for w in pen_lost_warnings(old, plain, plain)] == [1]


def test_only_pending_made_before_the_pen_save_is_marked():
    current = [{"key": _pen_key(7), "sheet_id": "s0"}, {"key": key(7, "20261101_000000_a"), "sheet_id": "s1"}]

    def pending(sheet: str, stamp: str) -> dict:
        return {"sheet_id": sheet, "key": f"orders/7/drawing_wizard/exports/{stamp}_x_1.png"}

    made = [pending("s0", "20261223_053941"), pending("s0", "20261228_020000"), pending("s1", "20261001_000000"), pending("s9", "20261001_000000"),
            {"sheet_id": "s0", "key": "orders/7/drawing_wizard/exports/시각없음.png"}]
    assert [p["older_than_pen"] for p in mark_older_than_pen(made, current)] == [True, False, False, False, False]
    assert "older_than_pen" not in made[0]                      # 받은 목록은 건드리지 않는다


def test_transfer_window_leaves_the_older_pending_unchecked(client, quiet, team):
    oid = _order_with_pen(team.drawer)
    seed_pending(oid, "s0", "s1", version="v2")
    sd = sd_of(oid)["drawing_wizard"]
    sd["pending"]["s0"]["key"] = f"orders/{oid}/drawing_wizard/exports/20261223_053941_aa_s0.png"
    sd["pending"]["s1"]["key"] = f"orders/{oid}/drawing_wizard/exports/20261223_053941_bb_s1.png"
    patch(oid, drawing_wizard=sd)
    login(client, team.drawer)

    html = client.get(f"/erp/drawing-workbench/{oid}").get_data(as_text=True)

    assert 'value="s0" data-older-than-pen="1">' in html
    assert 'value="s1" data-older-than-pen="" checked>' in html
    assert html.count("펜으로 저장하기 전 도면입니다") == 2          # 대기 패널 한 번 · 전달 창 한 번
    assert "js/drawing/pen-final-ask" in html or "dist/drawing-base-pen-final" in html   # 새 화면은 묶은 파일 이름이 다르다
