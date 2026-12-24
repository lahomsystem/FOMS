"""엣지가 첫 파트인 여러 파트 계정의 '내 공정' 단추(2026-12-15 운영 박영태 2공장 — 엣지 · 조립 · 검수)."""

from __future__ import annotations

from tests.support.production_home_step_panel_seed import get_html as _get
from tests.support.production_open_home import HOME, cohort, open_home  # noqa: F401 — 픽스처
from tests.support.production_orders import worker
from tests.support.production_part_claim_seed import login, make_order, mark

PARTS = HOME + "?tab=parts"


def test_edge_first_account_my_steps_keeps_finish_buttons_on_work_part_cards(client, cohort):
    """엣지 · 조립 · 검수 계정(첫 파트 = 보기만 하는 엣지)의 '내 공정' — 담은 조립 카드에 [조립 시작 취소][조립 완료]가 있다
    (2026-12-15 운영 박영태 2공장: 판 머리가 엣지라 writable · view_only 가 꺼져 단추가 통째로 빠졌다)."""
    order = make_order(1)
    me = worker(name="박세파", parts=["edge", "assemble", "inspect"])
    login(client, me)
    assert mark(client, order, 0, "assemble", "take", "none").status_code == 200
    html = open_home(client, me, tab="mine")
    at = html.index(f'data-key="{order.keys[0]}"')
    card = html[html.rindex("<article", 0, at):html.index("</article>", at)]
    assert 'data-pp-act="release">조립 시작&nbsp;취소</button>' in card and 'data-pp-act="done">조립 완료</button>' in card
    assert 'data-flow-parts="edge assemble inspect"' in html  # 머리 파트 목록은 그대로
    edge = open_home(client, me, part="edge")  # 대조군: 엣지 날짜 판은 지금처럼 보기만
    assert 'data-pp-pick="edge" aria-current="page">엣지</a>' in edge and 'data-pp-act="done"' not in edge


def test_edge_first_account_date_tab_opens_the_first_work_part(client, cohort):
    """날짜 탭 처음 = 일하는 첫 파트(조립) 판 — 엣지는 공정에서 뺐다(사장님 2026-12-15 "엣지는 공정을 없앴잖아"). 엣지는 골라야 보인다."""
    order = make_order(1)
    html = open_home(client, worker(name="박세파2", parts=["edge", "assemble", "inspect"]))
    assert 'data-pp-pick="assemble" aria-current="page">조립</a>' in html and order.keys[0] in html
    assert 'data-pp-act="take">조립 시작</button>' in html
    only_edge = worker(name="박엣지만", parts=["edge"])  # 대조군: 엣지만 맡은 계정은 엣지 판(보기만) 그대로
    login(client, only_edge)
    assert 'data-pp-act="' not in _get(client, PARTS).split('class="pp-overlays"')[0]
