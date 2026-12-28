"""[제작 완료] 검수 게이트 — 화면 쪽(사용자 결정 2026-11-21, ``test_production_complete_requires_inspect.py`` 에서 나눔).

모든 [제작 완료] 단추가 같은 완료 API 로 가고, 시트 두 곳은 뷰 모델의 같은 판정(``complete_ready``)으로 회색 · 파랑을
그린다. 공정 칸을 쓴 주문만 막는다(11-21 사용자 "공정 칸을 쓴 주문만 막기") — 한 칸도 안 켠 주문은 파랑(규칙 밖).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.production.part_constants import WORK_PART_KEYS
from foms.services.production.steps import production_steps_missing
from tests.domains.test_production_complete_requires_inspect import (
    _all_off,
    _complete,
    _fresh,
    _login,
    _order,
    _read,
    _user,
)
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_open_sheet import SHEET
from tests.support.production_roles import LAST_WORK, label
from tests.support.production_steps_seed import inspected_steps
from tests.support.production_steps_read import steps_read

REFUSAL_CHECK = Path(__file__).resolve().parents[2] / "tests/support/production_complete_refusal_node_checks.js"
SHEETS_JS = "static/js/foms/tablet-domain-sheets.js"
OFFLINE = "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요."


# --------------------------------------------------------------------------- #
# 6. 화면 — 모든 [제작 완료] 단추가 같은 API 를 부르고, 시트 두 곳은 같은 함수로 회색
# --------------------------------------------------------------------------- #
def test_모든_제작_완료_단추는_같은_완료_API_로_간다() -> None:
    """작업 시트 · '내 공정' 판(tablet-domain-sheets.js)이 /production/complete — 서버 거절 하나가 전부를 막는다.
    (옛 보드 칸반 카드 · PC 상세 · 폰 큐는 2026-11-27 지웠다.)"""
    assert '"/production/complete"' in _read("static/js/foms/tablet-domain-sheets.js")


def _complete_presses(client, tmp_path, cases: list[dict], write: list) -> dict:
    """작업 시트의 [제작 완료]를 경우마다 새로 눌러 본다 — 서버 답은 경우가 정한 것."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    _login(client, _user(part=None, lead=True))  # 반장
    oid = _order(production={"steps": inspected_steps()})
    set_cookies(client, TABLET)
    path = tmp_path / "sheet.html"
    path.write_text(client.get(f"{SHEET}/{oid}").get_data(as_text=True), encoding="utf-8")
    want = json.dumps({"order_id": oid, "cases": cases, "write": write}, ensure_ascii=False)
    proc = subprocess.run([node, str(REFUSAL_CHECK), str(path), want], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return json.loads(proc.stdout)


def test_거절_글이_엉뚱한_연결_끊김_글로_덮이지_않는다(client, tmp_path) -> None:
    """409 는 서버 글을 그대로 보인다 — '연결이 끊겼어요' 는 진짜 연결 실패에서만. 관리자는 사유를 적고 한 번 더 보낸다."""
    sheet = ["static/js/foms/foms-reason-sheet.js", "static/js/foms/foms-admin-override.js", SHEETS_JS]
    refused = [409, {"success": False, "code": "STEPS_INCOMPLETE", "message": "검수까지 끝나야 해요(서버 글)"}]
    again = [409, {"success": False, "code": "STEPS_INCOMPLETE", "message": "두 번째 서버 글"}]
    case = lambda replies, role="STAFF", scripts=sheet: {"scripts": scripts, "role": role, "replies": replies, "reason": "급해요"}  # noqa: E731
    got = _complete_presses(client, tmp_path, [
        case([refused]), case([[409, {"success": False, "error": "error 칸 글"}]]), case([[409, {"success": False}]]),
        case([refused], scripts=[SHEETS_JS]), case([None]), case([refused, again], role="ADMIN"),
        case([refused, [200, {"success": True}]], role="ADMIN")],
        [refused, [409, {"success": False}]])
    plain, forced = got["pressed"][:5], got["pressed"][5:]
    assert [p["alerts"] for p in plain] == [
        [refused[1]["message"]], ["error 칸 글"], ["처리하지 못했어요"], [refused[1]["message"]], [OFFLINE]]
    assert all(p["posts"] == [{}] and p["asked"] is None and p["reload"] == 0 for p in plain)
    resent = [{}, {"admin_override": True, "override_reason": "급해요"}]
    assert forced == [{"alerts": ["두 번째 서버 글"], "posts": resent, "reload": 0, "asked": "관리자 권한으로 진행"},
                      {"alerts": [], "posts": resent, "reload": 1, "asked": "관리자 권한으로 진행"}]
    # 공용 쓰기 래퍼(카드 · PC 시트의 [제작 완료])도 서버 글이 먼저다 — '충돌' 글은 서버 글이 없을 때만
    assert got["write"] == [refused[1]["message"], "다른 요청과 충돌했습니다. 새로고침 후 다시 시도하세요."]


def test_일괄_화면이_막힌_주문을_알린다() -> None:
    js = _read("static/js/orders/dashboard/erp-dashboard-detail-dom.js")
    assert "data.blocked_steps_incomplete && data.blocked_steps_incomplete.length" in js


def test_시트_두_곳은_뷰_모델의_같은_판정으로_그린다() -> None:
    """작업 시트는 뷰 모델 판정(complete_ready)으로 그린다(옆 시트는 2026-11-27 옛 보드와 함께 지움)."""
    page = _read("templates/production/sheet.html")
    assert "{% set _inspected = order.complete_ready %}" in page
    assert "steps_done >= (order.steps | length)" not in page  # 템플릿이 스스로 세지 않는다
    assert f"{label(LAST_WORK)}까지 끝나면 눌러요" in page


def test_공정_API_는_같은_함수의_답을_싣는다(client) -> None:
    _login(client, _user(part=None, lead=True))  # 반장
    oid = _order(production={"steps": inspected_steps(upto="assemble")})
    got = steps_read(client, oid)
    assert got["complete_ready"] is False
    done = client.post(f"/api/orders/{oid}/production/steps", json={"key": "inspect", "done": True}).get_json()["data"]
    assert done["complete_ready"] is True and done["done_count"] == 4
    undone = client.post(f"/api/orders/{oid}/production/steps", json={"key": "cut", "done": False}).get_json()["data"]
    assert undone["complete_ready"] is False


def test_모두_켰다가_모두_끄면_규칙_밖으로_돌아간다(client) -> None:
    """칸을 하나 켜면 공정을 쓴 주문(막힘), 제작 칸 셋을 다 켜면 풀림(엣지는 보기만이라 켜지 않는다), 모두 다시 끄면 안 쓴 주문으로 돌아가 그대로 완료된다."""
    _login(client, _user(part=None, lead=True))  # 반장
    oid = _order(production={"steps": _all_off()})

    def _toggle(key: str, done: bool) -> bool:
        resp = client.post(f"/api/orders/{oid}/production/steps", json={"key": key, "done": done})
        assert resp.status_code == 200, resp.get_data(as_text=True)
        return resp.get_json()["data"]["complete_ready"]

    assert steps_read(client, oid)["complete_ready"] is True
    keys = WORK_PART_KEYS
    assert [_toggle(k, True) for k in keys] == [False, False, True]
    assert [_toggle(k, False) for k in keys] == [False, False, True]
    assert client.post(f"/api/orders/{oid}/production/steps", json={"key": "edge", "done": True}).status_code == 403  # 엣지 칸은 못 켠다
    assert production_steps_missing(_fresh(oid).structured_data) == []

    resp = _complete(client, oid)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    assert _fresh(oid).erp_stage_code == "CONSTRUCTION"
