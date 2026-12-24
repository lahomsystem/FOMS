"""엣지 "같은 색 N장" 다시 세기 — 그린 때 상태 자리를 떠난 카드는 묶음에서 뺀다(앞선 일꾼이 남긴 알려진 흠, 2026-12-02).

반장 엣지 날짜 판에서 미정 포그그레이 묶음 첫 카드("같은 색 3장")를 다른 사람이 맡으면 30초 받아 오기로 그 카드가 '작업 중'이 되는데,
카드는 자리를 옮기지 않아 그 카드에 "같은 색 3장"이 남았고 '작업 중' 칸에 그대로 보였다(실화면 재현 — 반장 판 '작업 중' 칸 "같은 색 2장").
서버는 다시 그리면 그 장을 작업 중 묶음으로 옮기고 남은 미정 둘만 센다. 이제 화면도 떠난 카드를 빼고 세고(남은 둘 → 둘째 카드 "같은 색 2장"),
시작 취소로 미정에 돌아오면 다시 셋으로 센다.
되돌리면 실패: 떠난 카드에 N장 글이 남음 · 남은 카드로 글이 안 옮겨 감 · 돌아와도 안 셈.
이름은 모두 지어낸 값(박엣지 · 김엣지 · 박반장 · 손님 가람 · 구름 · 솔바람 …).
"""
from __future__ import annotations

import re

from tests.domains.test_production_edge_color_1202 import DAY, _board_seed, _cards
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, _node, _page
from db import db_session
from models import ProductionPartMark
from tests.support.production_factory_seed import put_mark
from tests.support.production_part_claim_seed import login, mark


def test_js_묶음_자리를_떠난_카드는_빼고_센다_돌아오면_다시(client, cohort, tmp_path) -> None:
    edge, _other, lead, o = _board_seed(client)
    url = HOME + "?tab=parts&part=edge" + DAY
    html = _page(client, lead, url)
    since = re.search(r'data-pp-since="([^"]+)"', html).group(1)
    by_key = {o[k].keys[0]: o[k] for k in ("gaRam", "guRum", "sol")}
    first, second, third = (by_key[c["key"]] for c in _cards(html)[1:4])  # 미정 포그그레이 묶음 차례대로
    # 박엣지가 첫 카드를 맡음(반장 화면은 받아 오기로 안다) → 그 카드는 '작업 중' 자리.
    # 엣지는 보기만(2026-12-10)이라 단추로는 못 맡는다 — 옛 기록을 직접 심는다
    assert mark(client, first, 0, "edge", "take", "none").status_code == 403
    put_mark(first, 0, "edge", "NEED", edge)
    login(client, lead)
    took = client.get(f"/api/production/part-marks?order_ids={first.id}&since={since}").get_json()
    # 다시 내려놓음 → 미정 자리로 돌아옴(직접 기록 — 시작 취소와 같은 꼴로 비운다)
    row = db_session.query(ProductionPartMark).filter_by(order_id=first.id, drawing_key=first.keys[0], part="edge").one()
    row.state, row.picked_by_user_id, row.picked_by_name, row.picked_at, row.holders = "NONE", None, None, None, []
    row.updated_by_user_id = edge.id
    db_session.commit()
    login(client, lead)
    back = client.get(f"/api/production/part-marks?order_ids={first.id}&since={since}").get_json()
    res = _node(html, tmp_path, {"href": url, "fresh": True,
                                 "gets": [{"match": "/api/production/part-marks?", "json": took},
                                          {"match": "/api/production/part-marks?", "json": back}],
                                 "steps": [{"do": "colors"}, {"do": "sync"}, {"do": "colors"}, {"do": "card", "key": first.keys[0]},
                                           {"do": "sync"}, {"do": "colors"}]})
    before, taken, again = (dict(s["colors"]) for s in res["out"] if s["do"] == "colors")
    state = next(s["card"] for s in res["out"] if s["do"] == "card")
    assert before[first.keys[0]] == "같은 색 3장" and before[second.keys[0]] == "" == before[third.keys[0]]
    assert state["state"] == "need"  # 받아 오기로 첫 카드가 '작업 중'이 됨(제자리)
    # 고치기 전: 첫 카드에 "같은 색 3장"이 남아 '작업 중' 칸에 보였다 — 이제 남은 미정 둘만 센다(다시 그리면 서버도 같은 글)
    assert taken[first.keys[0]] == "" and taken[second.keys[0]] == "같은 색 2장" and taken[third.keys[0]] == ""
    assert again[first.keys[0]] == "같은 색 3장" and again[second.keys[0]] == "" == again[third.keys[0]]  # 미정으로 돌아오면 다시 셋
