"""생산 태블릿 — 카드가 판에서 빠질 때 뜬 알림 글도 6초 뒤 숨는다(사장님 2026-12-01 답 97 "6초 뒤 사라지게", UI 다시 평가 R2).

재단 판에서 카드를 끝내거나 담으면 그 카드가 판에서 빠지고(내 공정에 담김 · 화면을 다시 받아 '오늘 끝낸 것'으로 감) 알림 글은 화면
아래 가운데로 간다. 다른 알림 글(누른 카드 가까이)은 6초 뒤 숨는데 이 글만 안 숨어 다음 카드 단추([기본][재단 시작])를 가렸다.

* 누른 때 이미 빠짐([재단 시작] → 내 공정): 아래 가운데 그대로 뜨고 6초 뒤 .is-out(글은 그대로).
* 띄운 뒤 빠짐('내 공정' [재단 완료] → 화면을 다시 받아 바꿔 끼움): 아래 가운데로 옮겨도 걸어 둔 6초 숨김이 그대로 간다.
* 대조군: 카드가 안 빠지는 판(반장 [재단 시작])은 지금처럼 누른 카드 가까이 → 6초 뒤 숨김.
* 꼴: 숨김 규칙은 .is-near 없이도 먹는다(터치 화면만 — PC 는 지금 그대로). 자리 · 글은 안 바뀐다.

JS 는 서버가 그린 진짜 화면 위에서 Node 로 돌리고(tests/support/production_flow_node_checks.js — 6초 일은 붙잡았다가 {do:'later'}),
서버 답은 진짜 API 응답 JSON 이다. 되돌리면 실패: 빠진 카드의 알림 글에 .is-out 이 안 붙는다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.domains.test_production_flow_read import _order, _take, cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, _body, _node, _page, _people, _post
from tests.support.production_part_claim_seed import HOME_MINE
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
PARTS_CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8").replace("\r\n", "\n")
NEAR_JS = (ROOT / "static/js/production/foms-production-parts-near.js").read_text(encoding="utf-8").replace("\r\n", "\n")
HOLD = 6000  # parts-near.js HIDE_MS — 그보다 긴 미룬 일만 붙잡는다


def _cls(step: dict) -> set[str]:
    return set((step["screen"]["status_cls"] or "").split())


def test_note_of_a_card_taken_off_the_board_hides_after_six_seconds(client, cohort, tmp_path):
    kim, _oh, _edge, _lead = _people()
    order = _order("정하늘", 2, day=None)
    url = HOME + "?tab=parts&day=none"
    html = _page(client, kim, url)
    took = _post(client, kim, _body(order, 0, "take", "none"))
    res = _node(html, tmp_path, {"href": url, "posts": [took], "observe": True, "hold": HOLD, "steps": [
        {"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}, {"do": "later"}]})
    ran, later = res["out"][1], res["out"][2]
    assert ran["screen"]["cards"] == [order.keys[1]]  # 담은 카드는 판에서 빠졌다(내 공정으로)
    assert ran["screen"]["status"] == later["screen"]["status"] == f"{label('cut')} 시작했어요 · 내 공정에 담았어요"  # 글은 그대로
    assert not _cls(ran) & {"is-near", "is-below", "is-out"}  # 6초 전: 화면 아래 가운데에 보인다(자리 그대로)
    assert "is-out" in _cls(later) and "is-near" not in _cls(later)  # 6초 뒤: 숨는다(옛: 그대로 남아 다음 카드 단추를 가렸다)


def test_note_that_moves_down_when_the_screen_reloads_still_hides(client, cohort, tmp_path):
    kim, _oh, _edge, _lead = _people()
    order = _order("정하늘", 2, day=1)
    _take(client, kim, order, 0)
    _take(client, kim, order, 1)
    html = _page(client, kim, HOME_MINE)
    done = _post(client, kim, _body(order, 0, "done", "need", seen_me="held", seen_by=kim.id))
    after_done = _page(client, kim, HOME_MINE)
    res = _node(html, tmp_path, {"href": HOME_MINE, "posts": [done], "gets": [{"match": HOME_MINE, "html": after_done}],
                                 "observe": True, "hold": HOLD,
                                 "steps": [{"do": "click", "key": order.keys[0], "act": "done"}, {"do": "run"}, {"do": "later"}]})
    ran, later = res["out"][1], res["out"][2]
    assert ran["screen"]["done"] == [order.keys[0]] and res["left"] == []  # 화면을 다시 받아 그 카드는 '오늘 끝낸 것'으로 갔다
    assert ran["screen"]["status"] == later["screen"]["status"] == f"{label('cut')} 완료했어요"
    assert not _cls(ran) & {"is-near", "is-out"}  # 누른 카드가 빠져 아래 가운데로(R2 — 들어온 다른 카드 위에 안 남는다)
    assert "is-out" in _cls(later)  # 걸어 둔 6초 숨김이 그대로 간다(옛: 옮기며 숨김을 놓쳐 남았다)


def test_control_card_that_stays_keeps_the_near_note_and_hides_too(client, cohort, tmp_path):
    _kim, _oh, _edge, lead = _people()
    order = _order("정하늘", 2, day=None)
    url = HOME + "?day=none&tab=parts&part=cut"
    html = _page(client, lead, url)
    took = _post(client, lead, _body(order, 0, "take", "none"))
    counts = client.get(HOME + "?view=counts").get_json()
    res = _node(html, tmp_path, {"href": url, "posts": [took], "gets": [{"match": "view=counts", "json": counts}],
                                 "observe": True, "hold": HOLD,
                                 "steps": [{"do": "click", "key": order.keys[0], "act": "take"}, {"do": "run"}, {"do": "later"}]})
    ran, later = res["out"][1], res["out"][2]
    assert ran["screen"]["cards"] == list(order.keys) and ran["screen"]["status"] == f"{label('cut')} 시작했어요"  # 반장 판 = 카드가 안 빠진다
    assert "is-near" in _cls(ran) and "is-out" not in _cls(ran)  # 지금처럼 누른 카드 가까이
    assert {"is-near", "is-out"} <= _cls(later)  # 6초 뒤 숨김 — 전과 같다


def test_hide_rule_does_not_need_the_near_class_and_stays_touch_only():
    rules = re.findall(r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", PARTS_CSS, flags=re.S))
    out = [body for sel, body in rules if sel.strip() == ".foms-prod-home > .foms-prod-home__status.is-out"]
    assert out and "display: none" in out[0]  # 아래 가운데 글(.is-near 없음)도 숨는다
    coarse = PARTS_CSS[PARTS_CSS.index("@media (pointer: coarse) {\n  .foms-prod-home > .foms-prod-home__status.is-near"):]
    assert ".foms-prod-home > .foms-prod-home__status.is-out { display: none; }" in coarse[:coarse.index("\n}\n")]  # 터치 화면만
    assert ".foms-prod-home__status.is-near.is-out" not in PARTS_CSS  # 옛 규칙(가까이 뜬 글만 숨김)은 없다
    assert "if (last && last.card && !live) { reset(box); said = box.textContent; later(box); return; }" in NEAR_JS
    assert "var HIDE_MS = 6000;" in NEAR_JS  # 다른 알림 글과 같은 6초
