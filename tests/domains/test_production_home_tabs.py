"""생산팀 첫 화면 탭 "날짜"(안 3)·"내 공정"·"바뀐 것" — 설계서 §12.3 (2026-11-09 D13 · 2026-11-10 D17·D18).

날짜: 왼쪽 2주 띠(지난 7일 · 오늘부터 11일 · 그 뒤) + 아래 지난 시공일·시공일 없음, 오른쪽은 고른 날 한 장
     (만들 것 큰 줄 · 도면 기다림/제작 완료 작은 칸 · 다음 만들 것 미리 보기). 제목 줄에 글자 크기 손잡이.
내 공정: 공정 4탭 숫자 = 그 공정이 첫 미완인 제작 중 주문, [<공정> 끝] 단추, 보류는 단추 없이 '보류', 아래 "곧 올 것".
바뀐 것: 받은함(미확인 변경 + 취소 주문) [확인했어요].
"""

from __future__ import annotations

import copy
import datetime
import re
from pathlib import Path

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import (
    production_home_inbox,
    production_home_step_queues,
)
from models import Order
from tests.support import production_words_work as work_words
from tests.support.asset_urls import asset_url_call
from tests.support.production_open_home import HOME, PC, TABLET, get_home, open_home
from tests.support.production_orders import PlainOrder, first_open_day, lead, plain_order
from tests.support.production_roles import FIRST_WORK, LAST_WORK, NEXT_WORK, VIEW_ONLY, label, rest_after
from tests.support.production_words_complete import STAGE_FINISHED
from tests.support.production_words_factory import TAB_CHANGES
from tests.support.production_words_home import (
    DRAWING_CONFIRM_WAIT,
    NO_SHIP_DAY,
    STAGE_DRAWING,
    STAGE_WAITING,
    TAB_DATE,
    TAB_FIND,
    TAB_REMAINING,
    older_hidden,
    past_ship_days,
    tomorrow_sub,
    working_stage,
)

ROOT = Path(__file__).resolve().parents[2]
#: 일을 하는 공정 모두 · 보기만 하는 공정까지 넣은 공정 모두(차례대로).
WORK = (FIRST_WORK, *rest_after(FIRST_WORK))
PARTS = (FIRST_WORK, *VIEW_ONLY, *rest_after(FIRST_WORK))


def _order(name: str, day: int | None, *, stage: str = "PRODUCTION", started: bool = False, done: tuple[str, ...] = (),
           hold: bool = False, cancelled: bool = False) -> PlainOrder:
    """도면 없는 가장 단순한 주문에 이 시험이 보는 상태(다른 단계 · 시공일 없음 · 보류 · 취소)만 얹는다."""
    made = plain_order(0, day=day or 0, started=started, name=name, done=done)
    order = db_session.get(Order, made.id)
    sd = copy.deepcopy(order.structured_data)
    sd["workflow"]["stage"] = order.status = order.erp_stage_code = stage
    if day is None:
        sd["schedule"]["construction"]["date"] = order.erp_construction_date = None
    if hold:
        sd["production"]["hold"] = {"active": True, "reason": "자재 대기"}
    if cancelled:
        order.status, order.deleted_at = "DELETED", now_utc_naive()
    order.structured_data = sd
    db_session.commit()
    return made


def _pane(html: str, key: str) -> str:
    """오른쪽 한 장(여는 태그 포함) — 다음 장 앞까지."""
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def test_날짜_탭은_2주_띠와_고른_날_한_장을_그린다(client) -> None:
    boss = lead()
    today = get_today_kst()
    # 띠의 날 줄은 내일부터 — 오늘 나가는 주문은 '지난 7일' 장(사장님 2026-11-25 "당일은 이미 시공 중 … 내일 부터")
    _order("내일엣지", 1, started=True, done=(FIRST_WORK,))
    _order("내일도면", 1, stage="DRAWING")
    _order("모레완료", 2, stage="CONSTRUCTION")
    _order("오늘대기", 0)
    _order("사흘뒤대기", 3)
    _order("사흘전대기", -3)
    _order("오래된주문", -20)
    _order("날짜미정", None, stage="DRAWING")
    _order("먼날주문", 30, stage="DRAWING")

    html = open_home(client, boss, tab=None, device=None)  # 기기 쿠키가 아직 없는 첫 요청
    # 첫 화면 = 날짜 탭. 제목 줄: 탭 넷 + 글자 크기 손잡이(①), 옛 "이번 주" 탭 없음
    assert 'data-foms-home-tab="date"' in html and "data-foms-home-date" in html
    assert "data-foms-fs-ctl" in html and ">이번 주<" not in html
    for tab in (f">{TAB_DATE}</a>", f">{TAB_REMAINING} <small>1</small></a>", f">{TAB_CHANGES} <small>0</small></a>", f">{TAB_FIND}</a>"):
        assert tab in html, tab
    assert "전체 9건" not in html  # 태블릿은 제목 옆 날짜 · 전체 건수 글이 없다(사장님 2026-11-26)
    pc = open_home(client, None, tab=None, device=PC)
    assert "전체 9건" in pc  # PC 는 그대로 — 머리 숫자 = 실제 총계
    # 띠: 지난 7일(오늘까지) + 내일부터 11일 + 그 뒤 = 13줄, 아래 지난 출고일·출고일 없음 = 단추 15. 오늘 날 줄은 없다
    assert html.count('data-foms-home-daybtn="') == 15
    today_key = today.isoformat()
    assert f'data-foms-home-daybtn="{today_key}"' not in html and ">출고일 2주<small>" in html
    first_key = first_open_day().isoformat()
    first_btn = html.split(f'data-foms-home-daybtn="{first_key}"')[1].split("</a>")[0]
    assert 'aria-current="true"' in first_btn and "<b>1</b><small> / 2</small>" in first_btn
    assert "<rect" not in first_btn and "fph-sd__bar" not in first_btn  # 태블릿 띠는 막대를 뺐다(사장님 2026-11-26) — 글 · 숫자만
    pc_btn = pc.split(f'data-foms-home-daybtn="{first_key}"')[1].split("</a>")[0]
    # PC 도 막대: 만드는 중(담당 없음 = 미정, 11-29 답 67 줄과 같은 셈) + 도면 기다림
    assert '<rect class="is-w"' in pc_btn and '<rect class="is-x"' in pc_btn and '<rect class="is-p"' not in pc_btn
    # 날 단추 = 진짜 링크(스크립트 전에 눌러도 그 날로 간다) · 셸 조각 교체 제외(날 고르기 JS 가 받는다)
    next_key = (today + datetime.timedelta(days=2)).isoformat()
    next_btn = re.search(rf'<a [^>]*data-foms-home-daybtn="{next_key}"[^>]*>', html).group(0)
    assert f'href="{HOME}?day={next_key}"' in next_btn and 'data-foms-erp-no-shell="1"' in next_btn
    # 오른쪽: 고른 날(처음 = 내일) 장 하나만 그린다(11-14) — 다른 날 장은 껍데기도 내용도 없다
    assert html.count('data-foms-home-daypane="') == 1 and html.count('class="fph-pane__h"') == 1
    assert f'data-foms-home-daypane="{first_key}">' in html
    for other in ("모레완료", "오래된주문", "먼날주문", "날짜미정", "오늘대기"):
        assert other not in html, other
    pane = _pane(html, first_key)
    # 제목 작은 글 끝 = 도면 x/n 내려옴(띠와 같은 색 — 내일 시공 도면 주문은 마감이 지나 빨강, 설계서 2026-11-22 §5-2)
    assert '출고 2건 · 만들 것 1 · <span class="fph-dwst is-late">도면 1/2 내려옴</span>' in pane
    # 조립에 담당이 아무도 없어 큰 글 "조립 미정"(UI 평가 B2, 2026-11-28 — 옛 "조립 작업 중"). 엣지는 보기 전용이라 재단 다음이 곧 조립(2026-12-10)
    assert "내일엣지" in pane and f'<span class="fph-dr__sg">{label(NEXT_WORK)} {work_words.NOBODY}' in pane
    assert working_stage(NEXT_WORK) not in pane and "내일도면" in pane
    assert pane.count("fph-dr__st is-done") == 1 and pane.count("fph-dr__st is-now") == 1  # 재단 끝 · 조립 지금
    # 순서 = 기다림(안 내려옴) → 만들 것(내려옴) → 제작 완료, 그날 주문만(미리 보기 · 밀린 것 없음)
    assert pane.index(f">{DRAWING_CONFIRM_WAIT} 1 <small>") < pane.index(">만들 것 1</h3>")
    assert "미리 보기" not in pane and "사흘뒤대기" not in pane and "사흘전대기" not in pane and "모레완료" not in pane
    # 띠: 시공 있는 줄마다 막대 밑 도면 글(지난 7일 · 그 뒤 포함, §5-1 · §14 답 2), 시공 없는 줄 · 아래 단추는 글 없음
    assert '<span class="fph-sd__dw is-late">도면 1/2</span>' in first_btn
    recent_btn = html.split('data-foms-home-daybtn="recent"')[1].split("</a>")[0]
    assert '<span class="fph-sd__dw is-ok">도면 2/2 다 내려옴</span>' in recent_btn  # 사흘전대기 + 오늘대기
    later_btn = html.split('data-foms-home-daybtn="later"')[1].split("</a>")[0]
    assert '<span class="fph-sd__dw is-calm">도면 0/1</span>' in later_btn
    empty_key = (today + datetime.timedelta(days=4)).isoformat()
    empty_btn = html.split(f'data-foms-home-daybtn="{empty_key}"')[1].split("</a>")[0]
    assert "fph-sd__dw" not in empty_btn and '<span class="fph-sd__mid"></span>' in empty_btn  # 태블릿: 막대도 도면 글도 없는 날은 빈 가운데 칸만(숫자 자리를 지킨다)
    for key in ("past", "none"):
        assert "fph-sd__dw" not in html.split(f'data-foms-home-daybtn="{key}"')[1].split("</a>")[0], key
    # 다른 날 = 같은 주소 + view=day 조각: 그 날 장 하나만(셸 · 띠 · 머리 없음), 머리글로 받은 날을 알린다
    frag = get_home(client, None, tab=None, day=next_key, view="day", device=None)
    assert frag.status_code == 200 and frag.headers["X-FOMS-HOME-DAY"] == next_key
    assert frag.headers["Cache-Control"] == "no-store"
    body = frag.get_data(as_text=True)
    assert body.count('data-foms-home-daypane="') == 1 and f'data-foms-home-daypane="{next_key}">' in body
    assert "fph-strip" not in body and "data-foms-prod-home" not in body and "<!DOCTYPE" not in body and "<script" not in body
    assert "모레완료" in body and "fph-wi is-done" in body and "내일엣지" not in body
    # 묶음 장: 지난 7일(오늘 출고 포함) · 지난 시공일(7일 넘음) · 그 뒤 · 시공일 없음 — 각각 조각으로
    def day(key: str) -> str:
        return open_home(client, None, tab=None, day=key, view="day", device=None)
    assert "사흘전대기" in day("recent") and "오늘대기" in day("recent") and "오래된주문" in day("past")
    assert "먼날주문" in day("later") and "날짜미정" in day("none")
    # 금액 없음(D7) · 작업 시트로 감
    assert "/erp/production/sheet/" in pane

    # ?day= 로 고른 날이 열린다. 모르는 값(오늘 열쇠 포함 — 오늘 날 줄이 없다)이면 내일(조각도 같다 — 머리글이 고른 날과
    # 달라 JS 가 실패로 본다)
    picked = open_home(client, None, tab=None, day="none", device=None)
    assert 'data-foms-home-daypane="none">' in picked and f'data-foms-home-daypane="{first_key}"' not in picked
    assert f'data-foms-home-daypane="{first_key}">' in open_home(client, None, tab=None, day="뭐지", device=None)
    for unknown in ("뭐지", today_key):
        piece = get_home(client, None, tab=None, day=unknown, view="day", device=None)
        assert piece.headers["X-FOMS-HOME-DAY"] == first_key, unknown
    # 다른 탭에서 view=day 는 조각이 아니라 그 탭 페이지(날짜 · 도면 카드 탭만 날 조각이 있다)
    steps = get_home(client, None, tab="steps", view="day", device=None)
    assert "X-FOMS-HOME-DAY" not in steps.headers and 'data-foms-home-tab="steps"' in steps.get_data(as_text=True)


def test_바뀐_것_탭은_받은함에_취소_주문과_확인_단추(client) -> None:
    _order("만드는주문", 2, started=True, done=(FIRST_WORK,))
    _order("취소된주문", 2, cancelled=True)

    html = open_home(client, lead(), tab="changes", device=None)
    assert 'data-foms-home-tab="changes"' in html and "fph-inbox--page" in html
    # 받은함: 취소 주문(묘비) + [확인했어요](change-ack 계약)
    assert "취소된주문" in html and "주문 취소" in html
    assert 'data-kanban-action="change-ack"' in html
    assert "js/foms/tablet-domain-sheets.js" in html
    # 다른 탭은 그 JS 를 싣지 않는다
    assert "js/foms/tablet-domain-sheets.js" not in open_home(client, None, tab=None, device=None)


def test_내_공정_탭은_첫_미완_공정으로_줄을_세우고_보류는_단추가_없다(client) -> None:
    # [끝]은 쓰기 팀 + 태블릿(foms_ptr=coarse)에서만(쿠키 없는 첫 요청 · PC 는 안 그림, 설계서 2026-11-21-production-pc-viewer §4)
    _order("엣지차례", 3, started=True, done=(FIRST_WORK,))
    _order("재단차례", 4, started=True)
    _order("보류중", 5, started=True, hold=True)
    _order("아직대기", 6)
    _order("다끝남", 2, started=True, done=PARTS)
    _order("도면중", 8, stage="DRAWING")

    html = open_home(client, lead(), tab="steps", device=TABLET)
    assert 'data-foms-home-tab="steps"' in html
    assert f'data-foms-home-steptab="{FIRST_WORK}" aria-selected="true" aria-controls="fph-q-{FIRST_WORK}">{label(FIRST_WORK)} <small>2</small>' in html
    # 엣지는 보기 전용 공정이라 '남은 공정' 탭이 재단 · 조립 · 검수 셋이다(2026-12-10)
    assert f'data-foms-home-steptab="{NEXT_WORK}" aria-selected="false" aria-controls="fph-q-{NEXT_WORK}">{label(NEXT_WORK)} <small>1</small>' in html
    assert re.findall(r'data-foms-home-steptab="([^"]*)"', html) == list(WORK)
    assert f">{label(LAST_WORK)} <small>0</small>" in html and "도장" not in html
    # 줄: 재단 칸에 재단차례(단추) + 보류중(단추 없이 보류), 조립 칸에 엣지차례(재단만 끝난 주문)
    cut_q = html.split(f'data-foms-home-stepq="{FIRST_WORK}"')[1].split(f'data-foms-home-stepq="{NEXT_WORK}"')[0]
    assert "재단차례" in cut_q and "보류중" in cut_q and "엣지차례" not in cut_q
    assert cut_q.count("data-foms-home-step-done") == 1 and f">{work_words.done(FIRST_WORK)}<" in cut_q and f">{work_words.HOLD}<" in cut_q  # 옛 [재단 끝](2026-11-25 지휘 판결)
    assemble_q = html.split(f'data-foms-home-stepq="{NEXT_WORK}"')[1].split(f'data-foms-home-stepq="{LAST_WORK}"')[0]
    assert "엣지차례" in assemble_q and f'data-step-key="{NEXT_WORK}"' in assemble_q
    # 곧 올 것(사용자 11-10 ② 빈 화면 없이): 재단 = 제작 대기, 조립 = 재단 중(보류는 빼고), 검수 = 조립 중
    assert f"곧 올 것 <b>1</b><small>{STAGE_WAITING} — 작업 시트에서 [제작 시작]</small>" in cut_q and "아직대기" in cut_q
    assemble_next = assemble_q.split("fph-q__nextlist")[1]
    assert f"곧 올 것 <b>1</b><small>{label(FIRST_WORK)} 중</small>" in assemble_q and "재단차례" in assemble_next and "보류중" not in assemble_next
    inspect_q = html.split(f'data-foms-home-stepq="{LAST_WORK}"')[1]
    assert f"{label(LAST_WORK)}에 와 있는 주문이 없어요." in inspect_q and "엣지차례" in inspect_q.split("fph-q__nextlist")[1]
    # 줄 밖 숫자: 제작 대기 1 · 검수 완료 1. 도면 주문은 아예 없음
    # 가운데 '도면 마감 지난 집'(2026-11-22 §5-4) — 도면중은 시공 8일 뒤라 마감 전
    assert "fph-stepnote" not in html  # 태블릿 '남은 공정' 맨 위 안내 줄은 뺐다(사장님 2026-11-26)
    pc = open_home(client, None, tab="steps", device=PC)  # PC 는 그대로
    assert f"{STAGE_WAITING} <b>1</b>건 · 도면 마감 지난 주문 <b>0</b>건 · {label(LAST_WORK)}까지 끝난 것 <b>1</b>건" in pc
    assert "도면중" not in html
    # 일의 양(판 장수) 글자 없음(D11)
    assert "판 " not in html


def test_탭_값이_이상하거나_옛_탭이면_날짜(client) -> None:
    boss = lead()
    for tab in ("뭐지", "week"):
        html = open_home(client, boss, tab=tab, device=None)
        assert 'data-foms-home-tab="date"' in html and "data-foms-home-date" in html, tab
    # 찾기 = 전체 주문 줄 목록
    found = open_home(client, None, tab="all", device=None)
    assert 'data-foms-home-tab="all"' in found and "data-foms-home-list" in found and "data-foms-home-q" in found


def test_날짜_띠_규칙() -> None:
    today = datetime.date(2026, 11, 11)  # 수

    def _row(rid: int, date: str | None, view: str, stage: str, *, changed: bool = False, done: int = 0) -> dict:
        steps = [{"key": k, "done": i < done, "now": False} for i, k in enumerate(PARTS)]
        return {"id": rid, "construction_date": date, "home_view": view, "home_stage": stage, "has_changes": changed,
                "home_steps": steps, "customer_name": f"집{rid}"}

    # 띠의 날 줄은 내일(11/12 목)부터 11일 — 오늘(11/11) 나가는 주문은 '지난 7일' 장(사장님 2026-11-25 "내일 부터")
    rows = [
        _row(1, "2026-11-01", "wait", STAGE_DRAWING),            # 10일 지남 → past
        _row(2, "2026-11-08", "prod", STAGE_WAITING),              # 3일 지남 → recent
        _row(3, "2026-11-12", "prod", STAGE_WAITING),
        _row(4, "2026-11-12", "prod", "엣지 중", done=1),
        _row(5, "2026-11-12", "prod", "재단 중", changed=True),
        _row(6, "2026-11-12", "wait", STAGE_DRAWING),
        _row(7, "2026-11-12", "done", "제작 완료"),
        _row(8, "2026-11-13", "wait", STAGE_DRAWING),
        _row(9, "2026-11-14", "prod", "조립 중", done=2),
        _row(10, "2026-11-22", "prod", STAGE_FINISHED, done=len(PARTS)),     # 오늘+11 = 띠의 마지막 날(옛 "검수 끝" — K4)
        _row(11, "2026-11-23", "wait", "컨펌 기다림"),           # 그 뒤
        _row(12, None, "wait", STAGE_DRAWING),
        _row(13, "2026-11-11", "prod", STAGE_WAITING),             # 오늘 = recent(오늘 날 줄이 없다)
    ]
    days = production_home_days(rows, today, past_hidden=7)
    keys = [b["key"] for b in days["strip"]]
    assert len(keys) == 13 and keys[0] == "recent" and keys[1] == "2026-11-12" and keys[11] == "2026-11-22" and keys[12] == "later"
    assert "2026-11-11" not in keys
    assert [b["key"] for b in days["footer"]] == ["past", "none"] and len(days["panes"]) == 15
    assert days["selected"] == "2026-11-12" and days["today_key"] == "2026-11-11"
    by = {b["key"]: b for b in days["panes"]}
    thu = by["2026-11-12"]
    assert not thu["is_today"] and thu["label"] == "11/12" and thu["sub"] == tomorrow_sub("목") and thu["title"] == "내일 11/12 (목)"
    assert thu["total"] == 5 and thu["make"] == 3 and len(thu["wait_rows"]) == 1 and len(thu["done_rows"]) == 1
    # 만들 것 순서: 바뀐 것 → 덜 간 것부터(제작 대기 → 끝난 공정 적은 것, UI 평가 G1 2026-11-28 — 옛 '많이 간 것부터'는 [5, 4, 3])
    assert [r["id"] for r in thu["make_rows"]] == [5, 3, 4]
    # 막대: 제작 완료 1 · 만드는 중 2 · 제작 대기 1 · 도면 기다림 1 = 20/40/20/20, 이어 붙음
    assert [(s["k"], s["x"], s["w"]) for s in thu["segs"]] == [("f", 0.0, 20.0), ("p", 20.0, 40.0), ("w", 60.0, 20.0), ("x", 80.0, 20.0)]
    # 검수 완료는 만들 것 줄에 남고(제작 완료를 눌러야 함) 막대는 완료 색
    assert by["2026-11-22"]["make"] == 1 and by["2026-11-22"]["segs"][0]["k"] == "f"
    assert by["2026-11-13"]["sub"] == "금 · D-2" and by["2026-11-14"]["sub"] == "토 · D-3" and by["2026-11-14"]["is_weekend"]
    # 지난 7일 = 11/4 ~ 오늘(11/11)까지 — 오늘 출고 주문(13)도 여기
    assert by["recent"]["total"] == 2 and by["recent"]["show_day"] and by["recent"]["sub"] == "11/4~11/11"
    assert [r["id"] for r in by["recent"]["make_rows"]] == [2, 13] and by["recent"]["title"] == "지난 7일 11/4~11/11"
    assert by["past"]["total"] == 1 and by["past"]["note"] == older_hidden(7) and by["past"]["label"] == "지난 출고일"
    assert by["later"]["total"] == 1 and by["later"]["sub"] == "11/23~" and by["none"]["total"] == 1
    assert by["none"]["label"] == NO_SHIP_DAY
    # 미리 보기는 없다(2026-11-22 §5-2 — 그날 주문만). 띠 · 장 도면 글 = 내려옴 x / 그 줄 n(제작 완료 포함) + 마감 상태
    assert all("previews" not in b for b in days["panes"])
    assert thu["arrival"] == {"x": 4, "n": 5, "state": "late", "strip": "도면 4/5", "group": "도면 4/5 마감 지남",
                              "pane": "도면 4/5 내려옴"}
    # 11/13(금) 출고 = 마감 11/11(수) = 오늘 → 빠듯. 그 뒤 줄 11/23(월) 출고 = 마감 11/19(목) — 여유(남색, 글은 x/n 만)
    assert by["2026-11-13"]["arrival"]["group"] == "도면 0/1 마감 오늘"
    assert by["2026-11-14"]["arrival"] == {"x": 1, "n": 1, "state": "ok", "strip": "도면 1/1 다 내려옴", "group": "도면 1/1 다 내려옴",
                                              "pane": "도면 1/1 내려옴"}
    assert by["later"]["arrival"]["state"] == "calm" and by["later"]["arrival"]["strip"] == "도면 0/1"
    assert by["2026-11-15"]["arrival"] is None and by["none"]["arrival"]["strip"] == "도면 0/1"  # 출고일 없음 = 여유(마감 없음)
    # 기다림 묶음 머리: 하루 장 = 그날 마감, 시공일 없음 장 = 마감 없음 글, 여러 날 장 · 기다림 없는 장 = 없음(칸마다 마감)
    assert thu["wait_head"] == {"text": "마감 11/10 (화) 지났어요", "state": "late"}
    assert by["none"]["wait_head"] == {"text": "출고일이 없어 마감이 없어요", "state": ""}
    assert by["past"]["title"] == past_ship_days(7) and by["none"]["title"] == NO_SHIP_DAY
    assert by["later"]["wait_head"] is None and by["2026-11-14"]["wait_head"] is None
    # 고른 날: 아는 열쇠만 — 오늘 열쇠는 이제 장이 아니다
    assert production_home_days(rows, today, "past")["selected"] == "past"
    assert production_home_days(rows, today, "2026-12-25")["selected"] == "2026-11-12"
    assert production_home_days(rows, today, "2026-11-11")["selected"] == "2026-11-12"
    assert production_home_days([], today)["strip"][1]["segs"] == []
    # 내일이 비었으면 일이 있는 가장 가까운 장: 내일 뒤 → 그 뒤 → 지난 7일 → 지난 출고일 → 출고일 없음. 다 비면 내일
    assert production_home_days([], today)["selected"] == "2026-11-12"
    assert production_home_days([rows[0], rows[11]], today)["selected"] == "past"
    assert production_home_days([rows[0], rows[1], rows[8]], today)["selected"] == "2026-11-14"
    assert production_home_days([rows[1], rows[10]], today)["selected"] == "later"
    assert production_home_days([rows[11]], today)["selected"] == "none"
    assert production_home_days([rows[12]], today)["selected"] == "recent"  # 오늘 출고 하나뿐 → 지난 7일 장
    assert production_home_days([rows[0]], today, "2026-11-12")["selected"] == "2026-11-12"  # 직접 고른 날은 비어도 그대로


def test_받은함과_공정_줄_규칙() -> None:
    rows = [
        {"id": 1, "customer_name": "가", "v3_product_label": "거실장", "home_stage": "조립 중", "day_label": "11/12 (목)",
         "home_alerts": [{"kind": "construction_date", "label": "시공일 변경", "detail": "11/10 → 11/12", "from_md": "11/10", "to_md": "11/12"}],
         "home_view": "prod", "home_steps": [{"key": FIRST_WORK, "done": True, "now": False}, {"key": NEXT_WORK, "done": False, "now": True}]},
        {"id": 2, "customer_name": "나", "home_alerts": [], "home_view": "prod", "home_stage": STAGE_WAITING, "home_steps": [{"key": FIRST_WORK, "done": False, "now": False}]},
        {"id": 3, "customer_name": "다", "home_alerts": [], "home_view": "prod", "home_stage": work_words.HOLD, "hold_active": True,
         "home_steps": [{"key": FIRST_WORK, "done": True, "now": False}, {"key": NEXT_WORK, "done": False, "now": False}]},
        {"id": 4, "customer_name": "라", "home_alerts": [], "home_view": "wait", "home_stage": STAGE_DRAWING, "home_steps": []},
    ]
    inbox = production_home_inbox(rows, [{"id": 9, "customer_name": "마", "deleted_md": "11/8", "product_label": "신발장"}])
    assert [i["kind"] for i in inbox] == ["change", "cancelled"]
    assert inbox[0]["alerts"][0]["to_md"] == "11/12" and inbox[1]["day_label"] == "취소 11/8"
    queues = production_home_step_queues(rows)
    by_key = {q["key"]: q for q in queues["queues"]}
    assert set(by_key) == set(WORK)  # 엣지는 보기 전용 — 남은 공정 줄이 없다(2026-12-10)
    assert by_key[NEXT_WORK]["count"] == 2 and {r["id"] for r in by_key[NEXT_WORK]["rows"]} == {1, 3}
    assert by_key[FIRST_WORK]["count"] == 0 and queues["waiting"] == 1 and queues["finished"] == 0
    # 곧 올 것: 재단 = 제작 대기 줄, 조립 = 재단 줄(없음), 검수 = 조립 줄에서 보류를 뺀 것
    assert [r["id"] for r in by_key[FIRST_WORK]["incoming"]] == [2] and by_key[FIRST_WORK]["incoming_label"] == STAGE_WAITING
    assert by_key[NEXT_WORK]["incoming"] == [] and by_key[NEXT_WORK]["incoming_label"] == f"{label(FIRST_WORK)} 중"
    assert [r["id"] for r in by_key[LAST_WORK]["incoming"]] == [1] and by_key[LAST_WORK]["incoming_label"] == f"{label(NEXT_WORK)} 중"


def test_액션_JS_게이트와_싣는_곳() -> None:
    js = (ROOT / "static/js/foms/tablet-domain-sheets.js").read_text(encoding="utf-8")
    assert '[data-foms-prod-sheet-page], [data-foms-prod-home]' in js
    for rel in ("templates/production/sheet.html", "templates/production/partials/home_body.html"):
        assert asset_url_call("js/foms/tablet-domain-sheets.js") in (ROOT / rel).read_text(encoding="utf-8"), rel
    for rel in ("templates/production/partials/home_all.html", "templates/production/partials/home_date.html",
                "templates/production/partials/home_changes.html", "templates/production/partials/home_steps.html",
                "templates/production/home.html", "templates/production/partials/home_body.html",
                "templates/production/partials/home_day_pane.html", "templates/production/partials/home_fragment.html",
                "templates/production/partials/home_scripts.html", "templates/production/partials/home_styles.html",
                "templates/production/partials/home_date_macros.html"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert 'style="' not in text and "<script>" not in text, rel


def test_글자_크기_손잡이를_따라가는_CSS() -> None:
    """px 글자는 ``calc(Npx * var(--foms-fs, 1))`` 꼴이어야 탭별 글자 크기가 먹는다(foms-ui-zoom.css 규칙)."""
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert not re.findall(r"font-size:\s*\d+px", css)
    assert css.count("var(--foms-fs, 1)") > 60
    # 띠가 화면 높이를 쓸 때는 전역 화면 크기 배율로 나눈다
    assert "calc(100dvh / var(--foms-ui-zoom, 1) - var(--fph-bar-h, 73px))" in css
    # 글자가 커지면 글자가 든 칸 폭도 같이(R8) — 큰 줄 도면 칸 · 내 공정 시공일 칸
    assert "auto calc(108px * var(--foms-fs, 1))" in css  # 섞인 주문 "2공장 12장 완료" 한 줄(2026-11-24)
    assert "calc(150px * var(--foms-fs, 1)) 190px" in css
    # 바뀐 줄은 품목 줄 두 줄까지(S5) — 바뀐 내용이 말줄임에 안 묻힌다
    # 큰 줄 품목·치수 글은 모두 두 줄까지(S5 · M3) — 바뀐 줄 전용 규칙은 없다
    assert ".fph-dr__pr { font-size: calc(14px * var(--foms-fs, 1)); color: var(--fph-text2); white-space: normal; overflow: hidden; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2;" in css
    assert ".fph-dr.is-chg .fph-dr__pr" not in css and css.count(".fph-dr__pr {") == 1


def test_옆_시트는_글자를_크게_키워도_단추와_주소가_안_잘린다() -> None:
    """실화면 S1·S2(11-10)의 옆 시트 규칙(.foms-prod-sheet__*)은 2026-11-27 옆 시트와 함께 지웠다 — 남은 시트 CSS 글자도 배율 그대로."""
    css = (ROOT / "static/css/contexts/production/sheet.css").read_text(encoding="utf-8")
    assert ".foms-prod-sheet" not in css.replace("(.foms-prod-sheet) 규칙은", "")
    assert not re.findall(r"font-size:\s*\d+px", css)
