"""작업 시트 — 눌러도 아무 일이 없던 회색 단추가 까닭을 알린다(2026-11-22 터치 점검 P2).

사장님 "단추가 갑자기 안 먹는다": 검수 전 [제작 완료]가 진짜 ``disabled`` 라 누르면 아무 일도, 요청도 없었다.
규칙(공정 3칸 — 재단 · 조립 · 검수 — 을 다 켜야 제작 완료(엣지는 보기만, 2026-12-10) — 서버 ``production_complete_ready`` 도 막는다)과 회색 꼴은 그대로 두고, 진짜 disabled 를 빼고
``aria-disabled="true"`` 만 남겨 누르면 상태 줄에 남은 공정을 알린다(요청 0). 같은 꼴: 파트 계정의 잠긴 공정 칸.
쓰기 길 · 회색/파랑 판정은 ``test_production_sheet_page.py`` · ``test_production_complete_inspect_screens.py``.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.production.part_constants import WORK_PART_KEYS
from tests.support import production_words_home as home_words
from tests.support.production_home_step_panel_seed import TABLET, add_order, get_html, login, set_cookies

ROOT = Path(__file__).resolve().parents[2]
NODE_CHECK = ROOT / "tests/support/production_sheet_tap_explains_node_checks.js"
LABELS = ["재단", "조립", "검수"]  # 엣지 칸은 없다(보기만 — 사장님 2026-12-10)


def _run(tmp_path, html: str, want: dict) -> str:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    page = tmp_path / "sheet.html"
    page.write_text(html, encoding="utf-8")
    proc = subprocess.run([node, str(NODE_CHECK), str(page), json.dumps(want, ensure_ascii=False)], capture_output=True,
                          text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
    return proc.stdout


@pytest.mark.parametrize("done", [("cut",), ("cut", "assemble"), ("cut", "edge")])  # 마지막: 옛 엣지 칸이 켜져 있어도 남은 공정은 그대로
def test_회색_제작_완료를_누르면_남은_공정을_알리고_요청은_없다_3칸이면_파랑_Node(client, tmp_path, done) -> None:
    login(client, lead=True)  # 공정 칸을 손으로 체크하는 반장(설계서 2026-11-23 '승인 때 고친 것' 5)
    # 도면 0장 — 도면 있는 주문은 칸 대신 보기 줄이라 칸 이름 글이 없다(사장님 2026-11-27 "도면이 주, 작업 시트는 보기" · 그 주문의 회색
    # [제작 완료] 글은 test_production_steps_view_only_1127 의 why)
    order = add_order("가람집", 1, done=done, pngs=0)
    set_cookies(client, TABLET)
    html = get_html(client, f"/erp/production/sheet/{order.id}")
    btn = re.search(r'<button [^>]*data-foms-sheet-complete[^>]*>', html).group(0)
    assert 'aria-disabled="true"' in btn and " disabled" not in btn and "foms-prod-page__btn--off" in btn
    _run(tmp_path, html, {"mode": "complete", "order": order.id, "labels": LABELS, "done": list(done)})


def test_파트_계정의_잠긴_공정_칸을_누르면_잠금_글_요청은_없다_Node(client, tmp_path) -> None:
    login(client, "김재단", part="cut")
    order = add_order("가람집", 1, done=("cut",), pngs=0)  # 도면 0장 — 체크 칸 잠금 꼴(도면 있으면 보기 줄, 사장님 2026-11-27)
    set_cookies(client, TABLET)
    html = get_html(client, f"/erp/production/sheet/{order.id}")
    cells = re.findall(r'<button [^>]*data-foms-sheet-step="\w+"[^>]*>', html)
    assert len(cells) == 3 and 'data-foms-sheet-step="edge"' not in html and all('aria-disabled="true"' in c and " disabled" not in c and "is-locked" in c for c in cells)
    _run(tmp_path, html, {"mode": "locked", "order": order.id, "note": "공정은 도면에서 작업해요"})


def _answer(client, tmp_path, done: tuple[str, ...], press: str, answer: dict | None) -> dict:
    """공정 칸 하나를 눌렀을 때 서버가 이렇게 답하면 화면이 어떻게 되나(도면 0장 주문 — 칸을 손으로 켠다). None = 통신 끊김."""
    order = add_order("가람집", 1, done=done, pngs=0)
    set_cookies(client, TABLET)
    html = get_html(client, f"/erp/production/sheet/{order.id}")
    out = _run(tmp_path, html, {"mode": "answer", "order": order.id, "done": list(done), "press": press, "answer": answer})
    return json.loads(out.splitlines()[0])


def _saved(*on: str, **more) -> dict:
    """공정 칸을 저장한 서버의 답 — 켜진 칸은 on, 제작 완료를 누를 수 있는지는 complete_ready."""
    steps = [{"key": key, "done": key in on, "by_name": "이철호" if key in on else None} for key in WORK_PART_KEYS]
    return {"status": 200, "json": {"success": True, "data": {"steps": steps, **more}}}


def test_칸을_켜면_한_사람_이름이_붙고_다음_칸에_지금_여기(client, tmp_path) -> None:
    login(client, lead=True)
    out = _answer(client, tmp_path, ("cut",), "assemble", _saved("cut", "assemble", complete_ready=False))
    assert out["on"] and out["notes"] == ["이철호", "이철호", home_words.HERE_NOW]


def test_제작_완료_단추는_서버_답을_따르고_답에_칸이_없을_때만_켜진_칸을_센다(client, tmp_path) -> None:
    login(client, lead=True)
    held = _answer(client, tmp_path, ("cut", "assemble"), "inspect", _saved(*WORK_PART_KEYS, complete_ready=False))
    assert held["on"] and not held["ready"]  # 세 칸이 다 켜져도 서버가 아직이라고 하면 회색
    no_steps = {"status": 200, "json": {"success": True, "data": {}}}  # 끊긴 동안 눌러 나중에 보내는 것은 칸 목록이 안 온다 — 켜진 칸으로 미리 보인다
    queued = _answer(client, tmp_path, ("cut", "assemble"), "inspect", no_steps)
    assert queued["on"] and queued["ready"]
    emptied = _answer(client, tmp_path, ("cut",), "cut", no_steps)
    assert not emptied["on"] and emptied["ready"]  # 하나뿐이던 칸을 끄면 한 칸도 안 켠 주문 — 공정을 안 쓰는 주문은 제작 완료를 막지 않는다


def test_칸을_못_켜면_꺼진_채_까닭을_알리고_다시_누를_수_있다(client, tmp_path) -> None:
    login(client, lead=True)
    for answer, said, net in (({"status": 409, "json": {"success": False, "error": "보류 중인 주문이에요"}}, "보류 중인 주문이에요", "연결 좋음"),
                              (None, "연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.", "연결 끊김")):
        out = _answer(client, tmp_path, ("cut",), "assemble", answer)
        assert (out["on"], out["again"], out["ready"], out["bad"]) == (False, True, False, True)
        assert (out["said"], out["net"]) == (said, net)


def test_시트_JS_는_aria_disabled_로_막고_진짜_disabled_를_쓰지_않는다() -> None:
    js = (ROOT / "static/js/production/foms-production-sheet-page.js").read_text(encoding="utf-8")
    assert "completeBtn.disabled = !ready" not in js and "completeBtn.setAttribute('aria-disabled', 'true')" in js
    assert "e.stopPropagation();" in js and "completeBlockedText()" in js and len(js.splitlines()) <= 300
    for rel in ("templates/production/sheet.html",):  # 옆 시트는 2026-11-27 옛 보드와 함께 지움
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "disabled aria-disabled" not in text, rel
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    assert ".is-locked:disabled" not in css and '.foms-prod-page__step.is-locked[aria-disabled="true"]' in css


def test_공정_칸은_칸_하나가_누를_곳_하나이고_칸_사이_8px_네_칸_키_합은_그대로() -> None:
    """2026-11-22 터치 점검 P3 — 칸 경계 ±1~7px 누름이 이웃 칸으로 가던 것(80% 14/89 · 100% 12/112).

    원인: 칸이 틈 없이 붙어 있고 칸 안 그림 · 글 · 작은 글이 따로 누를 곳으로 잡혀, 크롬 터치 보정이 이웃 칸의 작은 안쪽 조각을
    더 맞는 곳으로 골랐다(누른 점 y 169.8 → click y 178). 고침: 안쪽 조각은 누름을 받지 않고, 칸 사이 8px(칸 56 → 50, 합 224 그대로).
    실화면 다시 쓸기: 이웃 칸 0/89 · 0/112(틈 누름은 가까운 칸으로).
    """
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    assert ".foms-prod-page__step > * { pointer-events: none; }" in css
    steps = re.search(r"^\.foms-prod-page__steps \{([^}]*)\}", css, re.M).group(1)
    cell = re.search(r"^\.foms-prod-page__step \{([^}]*)\}", css, re.M).group(1)
    gap = int(re.search(r"gap:\s*(\d+)px", steps).group(1))
    height = int(re.search(r"min-height:\s*(\d+)px", cell).group(1))
    assert gap >= 8 and height >= 48 and 4 * height + 3 * gap == 4 * 56  # 네 칸 키 합 = 예전(56 × 4) 그대로
    # 옆 시트(옛 보드) 꼴(.foms-prod-sheet .foms-prod-page__steps …)은 2026-11-27 옆 시트와 함께 지웠다
    assert ".foms-prod-sheet .foms-prod-page__step" not in css
