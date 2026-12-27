"""도면 작업실 새 판(B4) 고치기 묶음(2026-12-16) — 보내지 않은 도면 · 최종 도면 늦음 · 처음 고르는 칸 ·
시공 끝난 주문의 수정 요청 빼기 · 평소 말 문구.

JS 셈은 node 로 data.js 를 직접 돌려 확인하고(양성 · 음성 대조군), 그리는 글은 소스에서 잠근다.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.support.drawing_workbench_paths import BOARD_STYLE_SOURCE

ROOT = Path(__file__).resolve().parents[2]
NODE_CHECK = ROOT / "tests/support/workbench_board_data_node_checks.js"
DATA_JS = "static/js/drawing/workbench-board-data.js"
RENDER_JS = "static/js/drawing/workbench-board-render.js"

META = {
    "today": "2026-12-16", "role": "DRAWING", "can_assign": True,
    "weekdays": ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18",
                 "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"],
    "off_days": ["2026-12-19", "2026-12-20", "2026-12-25", "2026-12-26", "2026-12-27"],
}


def _row(rid, st="IN_PROGRESS", day="2026-12-18", **kw):
    base = {"id": rid, "c": f"고객{rid}", "sales": "", "dr": "김한비", "st": st, "as": 0, "day": day, "dl": day,
            "late": False, "r": "", "f": 0, "u": 0, "chg": False, "pend": 0, "mine": False, "url": f"/x/{rid}"}
    base.update(kw)
    return base


def _run(rows, state=None, meta=None):
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    payload = json.dumps({"rows": rows, "meta": meta or META, "state": state or {}}, ensure_ascii=False)
    proc = subprocess.run([node, str(NODE_CHECK), payload], capture_output=True, text=True, encoding="utf-8",
                          timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ---- 1. 보내지 않은 도면이 있는 확정 대기는 작업중 칸에 보인다 ----
def test_unsent_drawings_move_transferred_row_to_in_progress_and_show_by_default():
    out = _run([_row(1, "TRANSFERRED", pend=2, mine=True), _row(2, "TRANSFERRED"), _row(3, "TRANSFERRED", pend=1, **{"as": 2})])
    sts = {r["id"]: r["st"] for r in out["rows"]}
    assert sts == {1: "IN_PROGRESS", 2: "TRANSFERRED", 3: "TRANSFERRED"}   # 음성: 안 보낸 도면 없음 · AS 줄은 그대로
    assert sorted(out["visibleIds"]) == [1, 2, 3]                          # 단계는 처음에 모두 켬(2026-12-16)
    hidden = _run([_row(1, "TRANSFERRED", pend=2), _row(2, "TRANSFERRED")], state={"hide": {"TRANSFERRED": True}})
    assert hidden["visibleIds"] == [1]                                     # 확정 대기를 꺼도 안 보낸 도면 줄은 보인다
    assert out["counts"]["IN_PROGRESS"] == 1 and out["counts"]["TRANSFERRED"] == 2
    assert out["rows"][0]["mine"] is True                                  # 도면팀 차례라 '내 일'이 그대로 선다


def test_unsent_drawings_tag_and_next_text_in_source():
    render = _read(RENDER_JS)
    assert "'<span class=\"tag t-pend\">보낼 도면 ' + Number(r.pend) + '장</span>'" in render
    assert "저장해 둔 도면 ' + Number(r.pend) + '장을 영업에게 보내 주세요" in render
    css = _read(BOARD_STYLE_SOURCE)
    assert ".b4-root .t-pend { background: var(--pro-b); color: var(--pro-t); }" in css


# ---- 2. 최종 도면 기다림은 마감이 지나면 지연 표시 ----
def test_final_wait_gets_late_flag_but_ready_does_not():
    rows = [_row(1, "FINAL_WAIT", late=True), _row(2, "READY", late=True), _row(3, "FINAL_WAIT", late=False),
            _row(4, "TRANSFERRED", late=True)]
    flags = {r["id"]: r["lateFlag"] for r in _run(rows)["rows"]}
    assert flags == {1: True, 2: False, 3: False, 4: False}


# ---- 3. 처음 화면에서 고르는 칸 ----
def test_first_day_is_late_tile_when_drawing_team_has_overdue_work():
    out = _run([_row(1, "IN_PROGRESS", day="2026-12-14"), _row(2, "IN_PROGRESS", day="2026-12-18")])
    assert out["day"] == "late" and out["lateIds"] == [1]


def test_first_day_skips_late_tile_when_only_sales_turn_is_overdue():
    # 지난 칸에 영업 차례(확정 대기)만 있다 — 도면팀 일이 아니니 그 칸을 고르지 않고, 건수가 있는 첫 칸(12/18)을 고른다.
    out = _run([_row(1, "TRANSFERRED", day="2026-12-14"), _row(2, "IN_PROGRESS", day="2026-12-18")], state={"hide": {}})
    assert out["lateIds"] == [1] and out["day"] == "2026-12-18"


def test_first_day_is_first_tile_with_count_from_today():
    out = _run([_row(1, "WAITING", day="2026-12-22"), _row(2, "IN_PROGRESS", day="2026-12-23")])
    assert out["day"] == "2026-12-22"
    out = _run([_row(1, "WAITING", day="2026-12-16")])
    assert out["day"] == "2026-12-16"                                      # 오늘에 건수가 있으면 오늘


def test_first_day_is_today_when_everything_is_empty():
    assert _run([])["day"] == "2026-12-16"
    assert _run([_row(1, "TRANSFERRED", day="2026-12-18")],
                state={"hide": {"TRANSFERRED": True}})["day"] == "2026-12-16"   # 보이는 줄이 없을 때도 오늘


def test_saved_day_is_kept():
    out = _run([_row(1, "IN_PROGRESS", day="2026-12-14")], state={"day": "2026-12-17"})
    assert out["day"] == "2026-12-17"


# ---- 4. 시공까지 끝난 주문의 '수정 요청됨' 은 기본 큐에서 뺀다 ----
from tests.support.drawing_workbench_paths import _row_queue_scope  # noqa: E402


def _scope(stage, *, status="RETURNED", search=None, include_confirmed=False):
    sd = {"drawing_status": status, "workflow": {"stage": stage}}
    o = SimpleNamespace(partner_org_id=None, structured_data=sd, erp_stage_code=stage)
    return _row_queue_scope(o, sd, include_confirmed, search)[-1]


@pytest.mark.parametrize("stage", ["COMPLETED", "완료", "CS"])
def test_finished_orders_with_old_revision_request_leave_default_queue(stage):
    assert _scope(stage) is False


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION"])
def test_revision_request_before_finish_stays_in_default_queue(stage):
    assert _scope(stage) is True                                           # 음성 대조군: 시공 끝나기 전엔 단계와 상관없이 그대로


def test_finished_order_found_by_search_still_shows():
    assert _scope("COMPLETED", search=object()) is True                    # 검색으로 찾은 완료 주문(AS 도면 길)은 그대로


# ---- 5. 평소 말 문구 ----
def test_plain_wording_replaces_chopped_phrases():
    data = _read(DATA_JS)
    for old in ("도면 담당 전달 진행", "도면 담당 수정본 재전달 필요", "반영 체크", "주문 담당 확정 대기", "대기 '"):
        assert old not in data and old not in _read(RENDER_JS), old
    for new in ("다 그리면 영업에게 보내 주세요", "고친 도면을 다시 보내 주세요", "btn: '수정 요청 보기'"):
        assert new in data, new
