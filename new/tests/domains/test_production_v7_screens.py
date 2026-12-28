"""생산 화면 7판 — 화면 시험(설계서 docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md §5 · §6 · §7 · §10).

순수 규칙은 ``test_production_drawing_arrival.py``. 여기는 실제 응답 HTML: 파트 계정 기다림 묶음이 카드 위(§5-3), PC 장 순서 ·
기다림 줄 까닭 한 줄 · 늦음 색이 도면 마감(§6 · §7), 내 공정 안내 · 지난 시공 빨강(§5-4), 바뀐 것 회귀(§5-5), 찾기 묶음 머리 ·
순서 · 까닭 줄(§5-6), 작업 시트 도면 칸 글(§5-7). 큰 시험 파일(500줄 래칫) 옆에 따로 둔다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from models import Order, OrderEvent
from tests.domains.test_production_pc_viewer import _seed
from tests.support.production_find import pane_of, row_of
from tests.support.production_open_home import PC, cohort, open_home  # noqa: F401 (cohort 는 픽스처)
from tests.support.production_open_sheet import SHEET, open_sheet
from tests.support.production_orders import lead, plain_order, put_mark, worker
from tests.support.production_part_claim_seed import login
from tests.support.production_roles import FIRST_WORK, LAST_WORK, NEXT_WORK
from tests.support.production_words_factory import TAB_CHANGES

ROOT = Path(__file__).resolve().parents[2]


def _admin():
    return worker(None, name="관리자", team="CS", role="ADMIN")


def _sheet_order(name: str, stage: str, off: int, *, files: int = 0, **sd_extra):
    """영업 담당이 이가짜이고 제작 기록이 없는 주문(지어낸 이름). ``files`` 는 넘어온 도면 그림 장수."""
    drawings = [{"key": f"orders/x/{name}{j}.png", "filename": f"{name}{j}.png", "view_url": f"/files/view/{name}{j}.png"}
                for j in range(files)]
    extra = {"parties": {"customer": {"name": name}, "manager": {"name": "이가짜"}},
             "drawing_current_files": drawings, "production": None, **sd_extra}
    return plain_order(0, day=off, name=name, stage=stage, started=False, extra=extra)


def test_파트_계정_기다림_묶음은_카드_위_머리에_마감_칩에_까닭(client, cohort) -> None:  # noqa: F811
    """§5-3: 반장 장과 같은 순서(기다림 → 도면 카드 → 제작 완료). 머리에 그날 마감(오늘 시공은 마감이 지나 빨강),
    칩 둘째 줄에 막힌 까닭 · 담당. 제목 · 카드 · 칸 단추는 그대로."""
    me, park = worker(FIRST_WORK, name="김재단"), worker(FIRST_WORK, name="박재단")
    a, b = plain_order(3, day=1, started=False), plain_order(2, day=1, started=False)  # 아직 제작 대기
    wait = plain_order(0, day=1, stage="DRAWING", extra={"production": None})  # 도면 단계라 제작 기록이 없다
    put_mark(a, 0, FIRST_WORK, "NEED", me)  # 내가 맡은 장
    put_mark(a, 1, FIRST_WORK, "NEED", park)
    put_mark(a, 2, FIRST_WORK, "DONE", me)
    put_mark(b, 0, FIRST_WORK, "BASIC", park)
    html = open_home(client, me)
    pane = pane_of(html, get_today_kst() + datetime.timedelta(days=1))
    block = pane.split('class="fph-parts"')[1].split('class="fph-pane__now"')[0]
    assert block.index('class="fph-pane__g pp-wait-g"') < block.index("data-pp-grid")
    head = block.split('class="fph-pane__g pp-wait-g"')[1].split("</h3>")[0]
    assert '<small><span class="is-late">마감 ' in head and "지났어요</span> · 도면이 오면 여기 나와요</small>" in head
    assert f'<a class="fph-wi has-why pp-wait" href="{SHEET}/{wait.id}">' in block
    assert '<span class="fph-wi__why"><b class="is-none">도면 담당 없음</b></span>' in block
    assert block.count("data-pp-card ") == 4  # 카드는 그대로(내가 담은 1장만 '내 공정' 탭으로 — 2026-11-28 흐름)


def test_PC_장은_태블릿과_같은_순서_기다림_줄에_까닭_한_줄_늦음은_도면_마감(client, cohort) -> None:  # noqa: F811
    """§6 · §7: PC 장 = 태블릿 장과 같은 순서(기다림 → 만들 것 → 제작 완료, 미리 보기 없음) · 같은 제목 글 · 기다림 묶음 머리
    마감, 기다림 줄(pc_mini) ③ 칸 안에 까닭 · 담당 한 줄(칸 · 폭 그대로), 기다림 줄 늦음 · 빠듯 = 도면 마감."""
    _seed()
    late = _sheet_order("가늦음", "DRAWING", 1, drawing_status="RETURNED", drawing_assignees=[{"id": 1, "name": "장가짜"}])
    key = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    pane = open_home(client, _admin(), tab=None, view="day", day=key, device=PC)
    assert pane.index(">도면·컨펌 기다림 1 <small>") < pane.index(">만들 것 2</h3>")  # 가재단(재단 중) · 라대기(제작 대기)
    assert "미리 보기" not in pane and "나엣지" not in pane  # 그날 시공 주문만
    assert '<span class="fph-dwst is-late">도면 2/3 내려옴</span>' in pane
    assert '<small><span class="is-late">마감 ' in pane and "지났어요</span> · 도면이 오면 아래로 내려가요</small>" in pane
    row = pane.split(f'data-foms-home-dayrow="{late.id}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert '<span class="fpc-why"><b>도면 수정 중</b> · <span>도면 장가짜</span> · <span>영업 이가짜</span></span>' in row
    head = pane.split(f'data-foms-home-dayrow="{late.id}"', 1)[0].rsplit("<div ", 1)[1]
    assert "fpc-r--mini is-late" in head  # 내일 시공 = 마감(어제 이전) 지남
    # 상태 칸은 마감 대비 늦음만, 까닭은 ③ 칸에 한 번(사장님 "같은 말은 한 번", 2026-11-22 §7 고침)
    assert re.search(r"<small>늦음 — 도면 마감 \d+일 지남</small>", row) and row.count("도면 수정 중") == 1
    # 마감이 아직 먼 기다림 줄은 색 없음(옛 W ≤ 5 표라면 빠듯이었다)
    calm = _sheet_order("나여유", "DRAWING", 10, drawing_assignees=[{"id": 1, "name": "장가짜"}])
    far = (get_today_kst() + datetime.timedelta(days=10)).isoformat()
    far_pane = open_home(client, None, tab=None, view="day", day=far, device=PC)
    head = far_pane.split(f'data-foms-home-dayrow="{calm.id}"', 1)[0].rsplit("<div ", 1)[1]
    assert "is-late" not in head and "is-tight" not in head
    # PC 줄 · 칸 틀은 그대로(여섯 칸 · 네 칸) — 까닭 줄은 ③ 칸 안에만
    css = (ROOT / "static/css/contexts/production/pc.css").read_text(encoding="utf-8")
    assert ".fpc-why { font-size: calc(14px * var(--foms-fs, 1));" in css and ".fpc-why b.is-none { color: var(--fpc-danger-ink); }" in css


def test_7판_CSS_는_목업_덩이_그대로_글자는_배율을_따르고_무채색이_없다() -> None:
    """§5 '꾸밈': 목업 '7판에서 더한 것' 덩이(색은 토큰) · 새 글자 calc(Npx * var(--foms-fs, 1)) · 상태 색 넷(늦음 · 빠듯 · 다 내려옴 · 여유)."""
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    block = css.split("/* ── 7판: 도면 내려옴")[1].split("/* ── 내 공정: 곧 올 것")[0]
    for line in (".fph-sd__mid { display: flex; flex-direction: column; justify-content: center; gap: 3px; min-width: 0; }",
                 ".fph-sd__dw.is-late, .fph-dwst.is-late { color: var(--fph-dw-late); }",
                 ".fph-sd__dw.is-soon, .fph-dwst.is-soon { color: var(--fph-dw-soon); }",
                 ".fph-sd__dw.is-ok, .fph-dwst.is-ok { color: var(--fph-dw-ok); }",
                 ".fph-wi__why b.is-none { color: var(--fph-danger); }"):
        assert line in block, line
    import re
    for size in re.findall(r"font-size:\s*([^;]+);", block):
        assert re.fullmatch(r"calc\(\d+px \* var\(--foms-fs, 1\)\)", size.strip()), size
    assert "style=" not in (ROOT / "templates/production/partials/home_date_macros.html").read_text(encoding="utf-8")


def test_PC_여러_시공일_기다림_줄_늦음은_띠와_같은_날(client, cohort) -> None:  # noqa: F811
    """출고일이 여럿(납작 칸 = 열흘 뒤, 다른 제품 날 = 내일)이면 두 날 장에 다 서고, 장마다 그 장의 날로 판정 · 표시한다(사장님
    2026-11-25 "출고 일정 = 제작 일정" · 검토 "장마다 그 날", 예전 §4-6 은 납작 칸) — 내일 장은 마감 지남 · 늦음, 열흘 뒤 장은 여유.
    ① 칸은 그 장의 날 + 외 1(PC 설계서 §6-3 결정 5). 띠 두 줄의 도면 글도 줄마다 그 날."""
    flat = (get_today_kst() + datetime.timedelta(days=10)).isoformat()
    near = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    order = _sheet_order("가여럿", "DRAWING", 10, drawing_assignees=[{"id": 1, "name": "장가짜"}],
                         items=[{"product_name": "붙박이장", "construction_date": near}])
    oid = order.id
    pane = open_home(client, _admin(), tab=None, view="day", day=flat, device=PC)
    head = pane.split(f'data-foms-home-dayrow="{oid}"', 1)[0].rsplit("<div ", 1)[1]
    row = pane.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert "is-late" not in head and "is-tight" not in head and "늦음" not in row  # 열흘 뒤 장 = 열흘 뒤로 판정
    assert "<small>외 1</small>" in row and "<span>D-10</span>" in row  # ① 칸은 그 장의 날 + 외 n
    near_pane = open_home(client, None, tab=None, view="day", day=near, device=PC)  # 내일 장에도 선다 — 내일로 판정
    head = near_pane.split(f'data-foms-home-dayrow="{oid}"', 1)[0].rsplit("<div ", 1)[1]
    row = near_pane.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert "is-late" in head and "늦음 — 도면 마감" in row and "<span>내일</span>" in row and "<small>외 1</small>" in row
    strip = open_home(client, None, tab=None, device=PC)
    near_btn = strip.split(f'data-foms-home-daybtn="{near}"')[1].split("</a>")[0]
    assert "fph-sd__dw is-late" in near_btn and "마감" not in near_btn  # 띠는 색만(사장님 2026-11-26)
    assert "fph-sd__dw is-late" not in strip.split(f'data-foms-home-daybtn="{flat}"')[1].split("</a>")[0]


def test_내_공정_안내에_도면_마감_지난_집_수_줄_시공_칸은_지난_날이면_빨강(client, cohort) -> None:  # noqa: F811
    """§5-4: 셈 = 안 내려옴 · 시공일 ≥ 오늘 · 마감 < 오늘(시공일이 이미 지난 옛 주문은 안 셈). 줄 시공 칸 is-past + 'n일 지남'."""
    old = plain_order(0, day=-3, name="지난집", done=(FIRST_WORK,))  # 조립 줄(엣지는 보기만) · 시공 3일 지남
    plain_order(0, day=4, name="앞날집")
    plain_order(0, day=1, name="늦은도면", stage="DRAWING")  # 내일 시공 = 마감 지남 → 셈
    plain_order(0, day=-2, name="옛날컨펌", stage="CONFIRM")  # 시공일 지남 → 안 셈
    plain_order(0, day=12, name="여유도면", stage="DRAWING")  # 마감 전 → 안 셈
    html = open_home(client, lead(), tab="steps")
    assert "fph-stepnote" not in html  # 태블릿 안내 줄은 뺐다(사장님 2026-11-26) — 도면 마감 지난 집 수는 PC 안내 줄이 그대로 보여 준다
    pc = open_home(client, None, tab="steps", device={"foms_ptr": "fine"})  # 화면 너비 쿠키 없이 마우스만
    assert "제작 대기 <b>0</b>건 · 도면 마감 지난 주문 <b>1</b>건 · 검수까지 끝난 것 <b>0</b>건" in pc
    asm = html.split(f'data-foms-home-stepq="{NEXT_WORK}"')[1].split(f'data-foms-home-stepq="{LAST_WORK}"')[0]
    row = row_of(asm, old)
    assert '<span class="fph-qr__due is-past">시공<b>' in row and "<small>3일 지남</small></span>" in row
    cut = html.split(f'data-foms-home-stepq="{FIRST_WORK}"')[1].split(f'data-foms-home-stepq="{NEXT_WORK}"')[0]
    assert 'class="fph-qr__due">시공<b>' in cut and "is-past" not in cut.split("fph-q__nextlist")[0]
    # PC 안내 글도 같은 셈
    assert "도면 마감 지난 주문 <b>1</b>건" in open_home(client, None, tab="steps", device=PC)


def test_바뀐_것은_컨펌_단계_시공일_변경을_안_치고_생산_진입_뒤만_친다(client) -> None:
    """§5-5 회귀(목업 '류하은'): 코드는 그대로 — D20(만들 주문만) · D22(생산 진입 바닥선)가 이미 그렇다."""
    from tests.domains.test_production_home_changes import _order as _changed_order

    boss = lead()
    order = _changed_order("CONFIRM", "류하은", 5)  # 단계 진입 20일 전 — 창은 그때부터(바닥선은 생산 진입 뒤에만)
    db_session.add(OrderEvent(order_id=order.id, event_type="CONSTRUCTION_DATE_CHANGED",
                              payload={"from": "2026-11-28", "to": "2026-11-30"},
                              created_at=now_utc_naive() - datetime.timedelta(hours=3)))
    db_session.commit()
    zero = f">{TAB_CHANGES} <small>0</small></a>"
    html = open_home(client, boss, tab="changes", device=None)
    assert zero in html and "data-foms-home-inbox=" not in html
    # 생산으로 내려옴(고객 컨펌 → 생산) — 그 앞 변경은 여전히 안 친다(D22 바닥선). 요청 뒤라 주문을 다시 읽는다
    order = db_session.get(Order, order.id)
    sd = dict(order.structured_data)
    sd["workflow"] = {"stage": "PRODUCTION"}
    order.structured_data, order.erp_stage_code, order.status = sd, "PRODUCTION", "PRODUCTION"
    db_session.add(OrderEvent(order_id=order.id, event_type="CUSTOMER_CONFIRMED", payload={"from": "CONFIRM", "to": "PRODUCTION"},
                              created_at=now_utc_naive() - datetime.timedelta(hours=2)))
    db_session.commit()
    html = open_home(client, None, tab="changes", device=None)
    assert zero in html and "data-foms-home-inbox=" not in html
    # 생산 진입 뒤 바뀌면 1
    db_session.add(OrderEvent(order_id=order.id, event_type="CONSTRUCTION_DATE_CHANGED",
                              payload={"from": "2026-11-30", "to": "2026-12-01"},
                              created_at=now_utc_naive() - datetime.timedelta(hours=1)))
    db_session.commit()
    html = open_home(client, None, tab="changes", device=None)
    assert f'>{TAB_CHANGES} <small class="is-hot">1</small></a>' in html and html.count("data-foms-home-inbox=") == 1 and "류하은" in html


def test_찾기_묶음_머리_도면_글_순서_기다림_줄_까닭(client, cohort) -> None:  # noqa: F811
    """§5-6: 머리 = 날짜 · 건수 · 바뀜 뒤 도면 한 줄(띠와 같은 글 · 색), 순서 = 기다림 → 생산 → 제작 완료(같은 칸 안 지금 순서),
    기다림 줄 셋째 줄 = 까닭 · 담당(주소 찾기는 data-q 에 그대로). PC 찾기도 같은 머리 · 순서."""
    done = plain_order(0, day=1, name="가완료", stage="CONSTRUCTION", started=False)
    made = plain_order(0, day=1, name="나생산", extra={"site": {"address_full": "나생산 사는 곳"}})
    wait = plain_order(0, day=1, name="다도면", stage="DRAWING", extra={
        "parties": {"customer": {"name": "다도면"}, "manager": {"name": "박가짜"}}, "site": {"address_full": "다도면 사는 곳"}})
    html = open_home(client, lead(), tab="all", device=None)
    key = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    grp = html.split(f'data-foms-home-grp="{key}"')[1].split("data-foms-home-grp=")[0]
    assert '<span class="fph-dwst is-late">도면 2/3 마감 지남</span>' in grp.split("</button>")[0]
    assert grp.index(f"{SHEET}/{wait.id}") < grp.index(f"{SHEET}/{made.id}") < grp.index(f"{SHEET}/{done.id}")
    job = grp.split(f"{SHEET}/{wait.id}")[1].split("</a>")[0]
    assert '<span class="foms-prod-home__pr is-why"><b class="is-none">도면 담당 없음</b> · <span>영업 박가짜</span></span>' in job
    assert "다도면 사는 곳" in job.split('data-q="')[1].split('"')[0]  # 주소로 찾기는 그대로
    made_job = grp.split(f"{SHEET}/{made.id}")[1].split("</a>")[0]
    assert "나생산 사는 곳" in made_job and "is-why" not in made_job  # 내려온 줄은 주소 그대로
    pc = open_home(client, None, tab="all", device=PC)
    pgrp = pc.split(f'data-foms-home-grp="{key}"')[1].split("data-foms-home-grp=")[0]
    assert '<span class="fph-dwst is-late">도면 2/3 마감 지남</span>' in pgrp.split("</button>")[0]
    order = [pgrp.index(f'data-foms-home-dayrow="{o.id}"') for o in (wait, made, done)]
    assert order == sorted(order)


def test_작업_시트_안_내려온_주문은_도면_칸에_까닭_담당_마감(client, cohort) -> None:  # noqa: F811
    """§5-7: 그림이 없으면 빈 자리 글을 바꾸고, 그림이 있으면(영업 확인 · 고객 컨펌) 그림 위 띠로 같은 글. 내려온 주문은 그대로.
    '알림 보냄' 줄은 P3 자리라 지금은 안 그린다."""
    fix = _sheet_order("가고침", "DRAWING", 1, drawing_status="RETURNED", drawing_assignees=[{"id": 1, "name": "장가짜"}])
    sales = _sheet_order("나확인", "DRAWING", 12, files=2, drawing_status="TRANSFERRED",
                         drawing_assignees=[{"id": 1, "name": "장가짜"}])
    nobody = _sheet_order("다없음", "CONFIRM", 1, drawing_status="PENDING")
    made = _sheet_order("라생산", "PRODUCTION", 1)
    body = open_sheet(client, lead(), fix, device=None)
    box = body.split('class="foms-prod-page__nodwg is-wait" data-foms-sheet-dwwait>')[1].split("</div>")[0]
    assert box.startswith('<b>도면이 아직 안 내려왔어요</b><span>도면 수정 중 · 도면 장가짜 · 영업 이가짜</span><span class="is-late">마감 ')
    assert "지났어요</span>" in box and "<small>" not in box and "알림 보냄" not in body
    assert "도면 전달본이 아직 없어요." not in body
    body = open_sheet(client, None, sales, device=None)
    band = body.split('class="foms-prod-page__dwband" data-foms-sheet-dwwait>')[1].split("</div>")[0]
    assert "<span>영업 확인 기다림 · 도면 장가짜 · 영업 이가짜</span><span>마감 " in band  # 여유 = 색 없음
    assert "data-foms-sheet-dwg-main" in body  # 그림은 그대로
    body = open_sheet(client, None, nobody, device=None)
    assert '<span><em class="is-none">도면 담당 없음</em> · 영업 이가짜</span>' in body
    body = open_sheet(client, None, made, device=None)
    assert "data-foms-sheet-dwwait" not in body and "도면 전달본이 아직 없어요." in body
    # PC 시트도 같은 템플릿
    assert "data-foms-sheet-dwwait" in open_sheet(client, None, fix, device=PC)


def test_작업_시트_도면_칸_글은_쿼리를_늘리지_않는다(client, cohort) -> None:  # noqa: F811
    """§8 표: 작업 시트는 P3(알림 기록 읽기) 전까지 쿼리 그대로 — 안 내려온 주문 · 내려온 주문 같은 수."""
    from sqlalchemy import event

    from db import engine

    login(client, lead())
    wait = _sheet_order("가기다림", "DRAWING", 3, drawing_assignees=[{"id": 1, "name": "장가짜"}]).id
    made = _sheet_order("나생산", "PRODUCTION", 3).id
    counts = {}
    for name, oid in (("wait", wait), ("made", made)):
        client.get(f"{SHEET}/{oid}")
        seen = {"q": 0}

        def _before(*_a, **_k):
            seen["q"] += 1

        event.listen(engine, "before_cursor_execute", _before)
        try:
            assert client.get(f"{SHEET}/{oid}").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", _before)
        counts[name] = seen["q"]
    assert counts["wait"] == counts["made"], counts


def _css_token(css: str, name: str) -> str:
    m = re.search(rf"{re.escape(name)}:\s*(#[0-9a-fA-F]{{6}});", css)
    assert m, name
    return m.group(1).lower()


#: 도면 마감 상태 색 — 2026-11-22 실화면 검토 뒤 값. 바꾸려면 아래 거리 · 대비 규칙을 다시 재고 이 표와 같이 고친다.
#: G6(2026-11-29 '상태 넷 + 경고 하나'): 빠듯은 늦음과 같은 경고 빨강 — 토큰 이름만 남아 늦음 값을 가리킨다(옛 호박 #68550d · 어두운 칸 #fcd34d).
DEADLINE_TOKENS = {"--fph-dw-late": "#b91c1c", "--fph-dw-ok": "#047857", "--fph-brand-dark": "#4a55b8"}
DARK_TOKENS = {"--fpp-dw-late-on-dark": "#fca5a5"}


def test_도면_마감_색_넷은_짝마다_정상_10_색약_6_이상이고_글_대비_4_5_이상() -> None:
    """상태 색 규칙(ΔE2000 ≥ 10 정상 · ≥ 6 녹색맹 · 적색맹 흉내, 글 대비 ≥ 4.5)을 값과 함께 못 박는다(소스 계약).
    목업 빠듯 주황 #b45309 는 늦음 빨강과 녹색맹 흉내 5.8 이라 실화면에서 같은 빨강으로 읽혔다(2026-11-22)."""
    from itertools import combinations

    from tests.support.color_contrast import blend, contrast_ratio, hex_rgb, pair_distances

    home = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    sheet = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    assert {k: _css_token(home, k) for k in DEADLINE_TOKENS} == DEADLINE_TOKENS
    assert {k: _css_token(sheet, k) for k in DARK_TOKENS} == DARK_TOKENS
    assert "--fph-dw-soon: var(--fph-dw-late);" in home and "--fpp-dw-soon-on-dark: var(--fpp-dw-late-on-dark);" in sheet  # 빠듯 = 경고(G6)
    colors = {k: hex_rgb(v) for k, v in DEADLINE_TOKENS.items()}
    for a, b in combinations(colors, 2):
        normal, deu, pro = pair_distances(colors[a], colors[b])
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    # 글이 놓이는 바탕: 띠 흰 · 고른 띠 줄 · 장 · 찾기 바탕(넷 다). 칩(여러 날 장의 '마감 M/D' — 기다림 칸 · 파트 기다림 칩)은
    # 주문 하나의 상태(늦음 · 빠듯 · 여유)만 놓인다 — '다 옴' 은 줄 · 묶음 글에만 있다.
    wide = [_css_token(home, k) for k in ("--fph-surface", "--fph-brand-50", "--fph-bg")]
    chips = [_css_token(home, "--fph-raised"), _css_token(home, "--fph-hold-50")]  # 기다림 칸 = 막힘 주황(G6 — --fph-wait-50 은 --fph-hold-50 을 가리킨다)
    for name, rgb in colors.items():
        for back in wide + (chips if name != "--fph-dw-ok" else []):
            assert contrast_ratio(rgb, hex_rgb(back)) >= 4.5, (name, back)
    # 어두운 도면 칸(작업 시트): 늦음 · 빠듯 · 그 밖(흰 글 85%) 짝 거리, 칸 · 띠 바탕 대비
    dwg = hex_rgb(_css_token(sheet, "--fpp-dwg"))
    band = blend((0, 0, 0), 0.28, dwg)
    dark = {k: hex_rgb(v) for k, v in DARK_TOKENS.items()}
    dark["plain"] = blend((255, 255, 255), 0.85, dwg)
    for a, b in combinations(dark, 2):
        normal, deu, pro = pair_distances(dark[a], dark[b])
        assert normal >= 10 and deu >= 6 and pro >= 6, (a, b, round(normal, 1), round(deu, 1), round(pro, 1))
    for name, rgb in dark.items():
        assert contrast_ratio(rgb, dwg) >= 4.5 and contrast_ratio(rgb, band) >= 4.5, name
    assert "#fdba74" not in sheet and "#b45309" not in home  # 옛 빠듯 색이 돌아오면 실패
