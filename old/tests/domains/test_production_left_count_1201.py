"""생산 파트 계정 태블릿 판 '남은 도면 N' = 진짜 남은 장 · 일괄 단추 '미정 N장 모두 기본'(사장님 2026-12-01 답 100
"숫자를 진짜 남은 장으로", UI 다시 평가 R5).

'남은 도면 N'이 그 파트 일이 이미 끝난 장(남이 끝낸 것 포함)까지 셌다(판 8장 중 끝난 것 5장인데 '남은 도면 8'). 옆 단추
"남은 2장 모두 기본"의 '남은'은 아무도 안 잡은 장이라 같은 낱말이 한 줄에서 두 뜻이었다.

* 숫자: 판 카드 가운데 그 파트 일이 끝난 장(완료 · 기본 · 손 체크 — 누가 했든. 판 순서가 '완료' 묶음으로 뒤에 세우는 것과 같은
  셈)을 뺀다. 담당이 있어 작업 중인 장 · 아무도 안 잡은 장 · 막힌 장은 남은 장이다. 서버 counts.left · 쓰기 뒤 parts.js · 담으면
  빠지는 flow.js 가 같은 셈으로 고친다.
* 단추: "남은 N장 모두 기본" → "미정 N장 모두 기본"(조립도 "미정 N장 모두 조립 없음"). 숫자 · 숨김 규칙 그대로.
* 대조군: 반장 · 관리자 판 '전체 도면 N'은 지금처럼 모든 카드. '완료 N' 칸은 지금처럼 내가 끝낸 장.

JS 는 서버가 그린 진짜 화면 위에서 Node 로 돌리고 서버 답은 진짜 API 응답이다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re

from tests.domains.test_production_flow_read import _done, _order, _take, cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME, _body, _node, _page, _people, _post
from tests.domains.test_production_parts_screen import _first_pane, _parts_block, _seed_day
from tests.support.production_open_home import open_home
from tests.support.production_orders import worker


def _chip(html: str) -> tuple[str, str, str]:
    """판 첫 칸(data-pp-view="all") 글 · 숫자 칸 이름 · 숫자."""
    m = re.search(r'data-pp-view="all"[^>]*>\s*([^<]+?)\s*<small data-pp-count="(\w+)">(\d+)</small>', html)
    assert m, "no first chip"
    return m.group(1), m.group(2), m.group(3)


def test_part_tablet_board_counts_only_sheets_still_to_do(client, cohort):
    me, park = worker("cut", name="김재단"), worker("cut", name="박재단")
    _seed_day(me, park)  # 판(내 카드 d0 은 내 공정): 박재단 작업 중 · 김재단 완료 · 박재단 기본 · 안 봄
    block = _parts_block(_first_pane(open_home(client, me)))
    assert block.count("data-pp-card ") == 4
    assert _chip(block) == ("남은 도면", "left", "2")  # 옛: '남은 도면 4'(끝난 두 장 — 내 완료 · 남의 기본까지 셌다)
    assert 'data-pp-count="done">1<' in block  # '완료' 칸은 그대로(내가 끝낸 장)
    assert '<span>미정 <span data-pp-count="unseen">1</span>장<span data-pp-all hidden> 모두</span> 기본</span>' in block
    assert "<span>남은 <span" not in block  # 같은 줄에 '남은' 두 뜻 없음


def test_control_lead_board_keeps_every_card_in_its_count(client, cohort):
    me, park = worker("cut", name="김재단"), worker("cut", name="박재단")
    _seed_day(me, park)
    boss = worker(None, name="정반장", role="ADMIN", team=None)
    block = _parts_block(_first_pane(open_home(client, boss, part="cut")))
    assert _chip(block) == ("전체 도면", "all", str(block.count("data-pp-card ")))  # 모든 카드(끝난 장 포함) — 지금 그대로
    assert block.count("data-pp-card ") == 5 and 'data-pp-count="left"' not in block


def test_js_basic_and_take_lower_the_left_count(client, cohort, tmp_path):
    kim, oh, _edge, _lead = _people()
    order = _order("정하늘", 4, day=None)
    _take(client, oh, order, 0)
    _done(client, oh, order, 0)  # 남이 끝낸 장
    _take(client, oh, order, 1)  # 남이 작업 중인 장
    url = HOME + "?tab=parts&day=none"
    html = _page(client, kim, url)
    assert _chip(html) == ("남은 도면", "left", "3")  # 끝난 1장 뺌(옛 4)
    basic = _post(client, kim, _body(order, 2, "basic", "none"))
    took = _post(client, kim, _body(order, 3, "take", "none"))
    res = _node(html, tmp_path, {"href": url, "posts": [basic, took], "steps": [
        {"do": "screen"}, {"do": "click", "key": order.keys[2], "act": "basic"}, {"do": "run"},
        {"do": "click", "key": order.keys[3], "act": "take"}, {"do": "run"}]})
    out = res["out"]
    assert out[0]["screen"]["all_chip"] == "3"
    assert out[2]["sent"] == 1 and out[2]["screen"]["all_chip"] == "2"  # [기본] = 끝난 장 — 카드는 판에 남고 숫자만 준다(옛: 그대로)
    assert out[4]["sent"] == 1 and sorted(out[4]["screen"]["cards"]) == sorted(order.keys[:3])
    assert out[4]["screen"]["all_chip"] == "1"  # 담은 장은 판에서 빠져 하나 준다
