"""생산 첫 화면 날짜 탭 — 생산으로 넘어온 뒤 취소된 주문을 원래 출고일 장 맨 아래 '취소' 묶음으로(사장님 2026-12-01).

"생산으로 넘어온 뒤 취소 된 주문은 생산탭에서 취소임을 확인 할 수 있는 UI가 필요 할거같애" — 시안 셋 가운데 "가. 날짜 탭 그날 장에 '취소'
묶음"(원래 출고일 장 맨 아래 흐린 줄 · 왼쪽 날짜 줄 숫자 아래 '취소 1' · 만들 것 · 출고 숫자에는 안 셈 · 취소 14일 뒤 사라짐).

- 누구: '바뀐 것' 묘비와 같은 조건(14일 · 컨펌 · 생산 · 시공 단계에서 지운 ERP 주문). 도면 단계에서 지운 주문 · 15일 전 취소는 안 보인다.
- 어디: 취소 전 놓였을 장(시공일 · 지방 상차일 · 희망일 — 지난 7일 · 그 뒤 · 출고일 없음 장도 같은 꼴). 줄은 누를 수 없다.
- 숫자: 만들 것 · 띠 뒤 숫자 · 장 머리 출고 · 막대 · 도면 x/n 에 안 든다. 띠 숫자 아래 빨간 '취소 N', 장 머리 끝 '취소 N' 표.
- 취소 없는 날은 글자 그대로. 전체 페이지 쿼리 수 그대로(묘비 읽기를 같이 쓴다), 날 조각만 +1. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from itertools import count

from werkzeug.security import generate_password_hash

from db import db_session
from foms.areas.production_floor.service.cancel_rows import cancel_row as new_cancel_row
from foms.core.area import one_job
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.cancel_rows import cancel_row
from foms.services.production.part_constants import PRODUCTION_PART_DEFS, PRODUCTION_PART_KEYS, WORK_PART_KEYS
from models import Order, OrderEvent, User
from tests.support import production_words_complete as complete_words, production_words_home as home_words
from tests.support.production_open_home import HOME
from tests.support.production_roles import label
from tests.support.query_count import count_queries as _count

PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
_seq = count(1)


def _login(client) -> User:
    user = User(username=f"cxpane_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="생산가짜", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _md(day: datetime.date) -> str:
    return f"{day.month}/{day.day}"


def _order(name: str, build: str | None, *, stage: str = "PRODUCTION", done: tuple[str, ...] = (),
           gone_hours: float | None = None) -> int:
    """생산 주문 하나 — ``gone_hours`` 를 주면 그만큼 전에 지운(휴지통) 주문."""
    steps = [{"key": k, "label": lb, "done": k in done} for k, lb in PRODUCTION_PART_DEFS]
    sd = {"schedule": {"construction": {"date": build}} if build else {},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage}, "production": {"steps": steps},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}},
          "drawing_current_files": [{"key": f"cx1201/{name}/0.png", "filename": "0.png"}]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=build, structured_data=sd)
    if gone_hours is not None:
        order.original_status, order.status = stage, "DELETED"
        order.deleted_at = (now_utc_naive() - datetime.timedelta(hours=gone_hours)).strftime("%Y-%m-%d %H:%M:%S")
    db_session.add(order)
    db_session.commit()
    return order.id


def _strip_n(html: str, key: str) -> str:
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>\s*</a>', cell, re.S).group(1)


def _strip_row(html: str, key: str) -> str:
    return re.search(rf'<a class="fph-sd[^"]*"\s+href="[^"]*" data-foms-erp-no-shell="1" data-foms-home-daybtn="{key}".*?</a>',
                     html, re.S).group(0)


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def _cancel(pane: str, oid: int) -> str:
    return re.search(rf'<span class="fph-wi has-ship is-cancel" data-foms-home-cancel="{oid}">(.*?)</span>\n', pane, re.S).group(1)


CX = '<small class="fph-sd__ld"><span class="is-cancel">취소&nbsp;{}</span></small>'


def test_취소_주문은_그날_장_맨_아래_묶음에_서고_숫자에_안_센다(client) -> None:
    _login(client)
    _order("보통하나가짜", _iso(3))
    _order("보통둘가짜", _iso(3), done=("cut",))
    gone = _order("취소된가짜", _iso(3), done=("cut", "assemble"), gone_hours=5)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(3)) == "<b>2</b><small> / 2</small>" + CX.format(1)  # 만들 것 · 뒤 숫자 = 살아 있는 둘
    pane = _pane(client, _iso(3))
    assert _head(pane).startswith('출고 2건 · 만들 것 2 · <span class="fph-cx">취소 1</span> · ')
    assert '도면 2/2' in _head(pane)  # 도면 x/n 에도 안 센다
    tail = pane.rsplit('<h3 class="fph-pane__g', 1)[1]  # 맨 아래 묶음
    assert tail.startswith(' is-cancel">취소 1 <small>만들지 않아요</small></h3>')
    line = _cancel(pane, gone)
    assert f'<em class="fph-cx">{home_words.ORDER_CANCELLED}</em><b class="fph-wi__nm">취소된가짜</b>' in line and f"<small>#{gone} · 붙박이장</small>" in line
    deleted = (now_utc_naive() - datetime.timedelta(hours=5)).replace(tzinfo=datetime.timezone.utc)
    kst = deleted.astimezone(datetime.timezone(datetime.timedelta(hours=9))).date()
    assert f'<span class="fph-wi__why"><span>{_md(kst)} 취소</span> · <span>{label("assemble")}까지 함</span></span>' in line  # 지운 때는 한국 시각 날
    assert "href" not in line and "fph-dr__st" not in line  # 누를 수 없고 공정 칸 없음
    assert f'data-foms-home-dayrow="{gone}"' not in pane and f"/sheet/{gone}" not in pane


def test_상차_시공_취소가_같은_날이면_점_없이_한_줄(client) -> None:
    """사장님 2026-12-01 "글을 줄여 한 줄로" — '상차 1 시공 1 취소 1'(조각 사이 빈칸 하나, '포함' 꼬리 없음, 조각 안은 안 꺾이는 빈칸).
    2026-12-03 별도 시공 ④ — '시공 1'은 청록 '별도 1'로 합쳐졌다(답 "별도로 합치기")."""
    _login(client)
    _order("보통가짜", _iso(4))
    load = _order("지방상차가짜", _iso(8))
    build = _order("지방시공가짜", _iso(4))
    for oid, loading in ((load, _iso(4)), (build, _iso(2))):
        order = db_session.get(Order, oid)
        order.is_regional, order.shipping_scheduled_date = True, loading
    db_session.commit()
    _order("같은날취소가짜", _iso(4), gone_hours=2)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(4)) == ('<b>2</b><small> / 2</small><small class="fph-sd__ld">상차&nbsp;1 <span class="is-sep">별도&nbsp;1</span> '
                                       '<span class="is-cancel">취소&nbsp;1</span></small>')
    assert "포함" not in _strip_row(html, _iso(4))
    # 장 머리 글은 그대로(점으로 잇는 '출고 · 상차 · 별도 · 만들 것 · 취소')
    assert _head(_pane(client, _iso(4))).startswith('출고 1 · 상차 1 · <span class="fph-sep-n">별도 1</span> · 만들 것 2 · <span class="fph-cx">취소 1</span>')


def test_15일_전_취소와_도면_단계에서_지운_주문은_안_보인다(client) -> None:
    """음성 대조군 — '바뀐 것' 묘비와 같은 조건(14일 · 생산 파이프라인 단계)."""
    _login(client)
    _order("보통가짜", _iso(2))
    old = _order("오래된취소가짜", _iso(2), gone_hours=24 * 15 + 1)
    drawing = _order("도면단계취소가짜", _iso(2), stage="DRAWING", gone_hours=3)
    html = client.get(HOME).get_data(as_text=True)
    assert "is-cancel" not in _strip_row(html, _iso(2)) and _strip_n(html, _iso(2)) == "<b>1</b><small> / 1</small>"
    pane = _pane(client, _iso(2))
    assert "is-cancel" not in pane and "취소" not in _head(pane)
    assert f'data-foms-home-cancel="{old}"' not in pane and f'data-foms-home-cancel="{drawing}"' not in pane
    changes = client.get(HOME + "?tab=changes").get_data(as_text=True)
    assert "오래된취소가짜" not in changes and "도면단계취소가짜" not in changes  # '바뀐 것'도 같은 조건


def _gone_on(oid: int, days_ago: int, hour: int) -> None:
    """지운 때를 한국 시각 '오늘 − days_ago 일 hour 시'로(UTC 고정폭 글 — ``soft_delete`` 가 쓰는 꼴)."""
    kst = datetime.timezone(datetime.timedelta(hours=9))
    at = datetime.datetime.combine(get_today_kst() - datetime.timedelta(days=days_ago), datetime.time(hour), tzinfo=kst)
    db_session.get(Order, oid).deleted_at = at.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db_session.commit()


def test_취소도_불량_탭처럼_오늘을_넣어_14일만_남는다(client) -> None:
    """사장님 답 243 "(나) 둘을 같은 14일로" — 13일 전에 지운 주문은 장 · 띠 숫자 아래 '취소 1' · '바뀐 것'에 보이고, 14일 전 밤 11시에
    지운 주문은 셋 다 안 보인다(예전엔 14일 전 날 끝까지 남아 '불량' 탭보다 하루 길었다)."""
    _login(client)
    _order("보통가짜", _iso(6))
    edge = _order("열사흘전취소가짜", _iso(6), gone_hours=1)
    gone = _order("열나흘전취소가짜", _iso(6), gone_hours=1)
    _gone_on(edge, 13, 0)
    _gone_on(gone, 14, 23)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(6)) == "<b>1</b><small> / 1</small>" + CX.format(1)
    pane = _pane(client, _iso(6))
    assert f'data-foms-home-cancel="{edge}"' in pane and f'data-foms-home-cancel="{gone}"' not in pane
    changes = client.get(HOME + "?tab=changes").get_data(as_text=True)
    assert "열사흘전취소가짜" in changes and "열나흘전취소가짜" not in changes


def test_취소_없는_날은_글자_그대로(client) -> None:
    _login(client)
    _order("보통하나가짜", _iso(2))
    _order("보통둘가짜", _iso(2))
    before_html = client.get(HOME).get_data(as_text=True)
    before_pane = _pane(client, _iso(2))
    _order("다른날취소가짜", _iso(4), gone_hours=2)
    after_html = client.get(HOME).get_data(as_text=True)
    assert _strip_row(after_html, _iso(2)) == _strip_row(before_html, _iso(2))
    assert _pane(client, _iso(2)) == before_pane and "is-cancel" not in before_pane
    assert _strip_n(after_html, _iso(4)) == CX.format(1)  # 취소만 있는 빈 날 — 숫자 없이 '취소 1'만
    assert "is-zero" in _strip_row(after_html, _iso(4))  # 출고가 없는 날 꼴은 그대로(회색 · '없음')
    pane = _pane(client, _iso(4))
    assert "이 날은 출고가 없어요." in pane and '<h3 class="fph-pane__g is-cancel">취소 1' in pane


def test_띠_밖_묶음도_같은_꼴_지난_7일_출고일_없음(client) -> None:
    _login(client)
    past = _order("지난취소가짜", _iso(-2), gone_hours=30)
    none = _order("날없는취소가짜", None, gone_hours=1)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, "recent").endswith(CX.format(1))
    assert re.search(rf'data-foms-home-daybtn="none"[^>]*>{home_words.NO_SHIP_DAY} 0건<small class="is-cancel">취소 1</small></a>', html)
    assert f'data-foms-home-cancel="{past}"' in _pane(client, "recent")
    assert f'data-foms-home-cancel="{none}"' in _pane(client, "none")


def test_바뀐_것에서_확인해도_날짜_장에는_14일_남는다(client) -> None:
    """[확인했어요]는 사람마다 '바뀐 것' 받은함만 비운다 — 날짜 장은 그날 일을 보는 곳이라 누구에게나 같다."""
    user = _login(client)
    gone = _order("확인한취소가짜", _iso(5), gone_hours=4)
    marker = db_session.get(Order, gone).deleted_at
    db_session.add(OrderEvent(order_id=gone, event_type="PRODUCTION_CHANGE_ACK", payload={"deleted_at": marker},
                              created_by_user_id=user.id))
    db_session.commit()
    assert "확인한취소가짜" not in client.get(HOME + "?tab=changes").get_data(as_text=True)
    assert f'data-foms-home-cancel="{gone}"' in _pane(client, _iso(5))


def test_PC_장도_같은_묶음(client) -> None:
    _login(client)
    _order("PC보통가짜", _iso(2))
    gone = _order("PC취소가짜", _iso(2), stage="CONSTRUCTION", done=WORK_PART_KEYS, gone_hours=3)
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    html = client.get(HOME + f"?day={_iso(2)}").get_data(as_text=True)
    assert re.search(r'<section class="foms-prod-home[^"]* is-pc[ "]', html)
    pane = html.split(f'data-foms-home-daypane="{_iso(2)}"')[1]
    assert '<span class="fph-cx">취소 1</span>' in _head(pane)
    row = pane.split(f'<div class="fpc-r fpc-r--mini is-cancel" data-foms-home-cancel="{gone}">', 1)[1].split("</div>", 1)[0]
    assert f'<b class="fph-cx">{home_words.ORDER_CANCELLED}</b><small><span>' in row and f" 취소</span> · <span>{complete_words.COMPLETE}</span></small>" in row
    assert '<b>PC취소가짜</b>' in row and "href" not in row and 'class="fpc-due' in row
    assert _strip_n(html, _iso(2)) == "<b>1</b><small> / 1</small>" + CX.format(1)


def test_취소_때_어디까지_만들었나() -> None:
    from foms.services.production.cancel_rows import made_to

    def sd(*done):
        return {"production": {"steps": [{"key": k, "done": k in done} for k in PRODUCTION_PART_KEYS]}}
    assert made_to("PRODUCTION", sd("cut", "assemble")) == "조립까지 함"
    assert made_to("PRODUCTION", sd("cut", "edge")) == "재단까지 함"  # 엣지는 보기만(2026-12-10) — 옛 엣지 체크는 세지 않는다
    assert made_to("생산", sd("cut", "edge", "assemble", "inspect")) == "검수까지 함"
    assert made_to("PRODUCTION", sd("edge")) == ""  # 앞에서부터 끝난 데까지만(재단이 안 끝났으면 안 적는다)
    assert made_to("PRODUCTION", sd()) == ""
    assert made_to("CONSTRUCTION", sd()) == "제작 완료"
    assert made_to("CONFIRM", sd("cut")) == ""  # 컨펌 단계는 만들기 전




def test_쿼리_수_취소가_늘어도_그대로(client) -> None:
    """전체 페이지 · 날 조각 모두 취소 주문 수와 무관(N+1 없음). 묘비 읽기 한 번을 '바뀐 것' 숫자와 같이 쓴다."""
    _login(client)
    _order("쿼리보통가짜", _iso(1))
    _order("쿼리취소가짜0", _iso(1), gone_hours=1)
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    _r, page_before = _count(lambda: client.get(HOME))
    _r, day_before = _count(lambda: client.get(HOME + f"?day={_iso(1)}&view=day"))
    for i in range(1, 4):
        _order(f"쿼리취소가짜{i}", _iso(1 + i), done=("cut",), gone_hours=i)
    page, page_after = _count(lambda: client.get(HOME))
    day, day_after = _count(lambda: client.get(HOME + f"?day={_iso(1)}&view=day"))
    assert page.get_data(as_text=True).count('<span class="is-cancel">취소&nbsp;1</span>') == 4
    assert (page_after, day_after) == (page_before, day_before), (page_before, page_after, day_before, day_after)


def test_new_code_makes_the_same_cancel_row(app):
    """새 구역 코드도 취소 줄의 칸이 모두 같다. 지방 상차 · 날짜 없음 · 이름 없음까지 본다."""
    today, marks = get_today_kst(), set()
    ids = [_order("홍길동", _iso(3), done=("cut",), gone_hours=5), _order("박민수", None, stage="CONFIRM", gone_hours=30),
           _order("김철수", _iso(-2), stage="CONSTRUCTION", gone_hours=1), _order("", f"{_iso(1)},{_iso(6)}")]
    for order in (db_session.get(Order, oid) for oid in ids):
        for loading in (None, _iso(-1), _iso(0), _iso(2)):
            order.is_regional, order.shipping_scheduled_date = loading is not None, loading
            for pc, lang in ((False, "ko"), (True, "ko"), (True, "en")):
                old = cancel_row(order, today, pc=pc, lang=lang)
                with one_job():
                    assert new_cancel_row(order, today, pc=pc, lang=lang) == old
                marks.add((old["ship_mark"] or {}).get("k"))
    db_session.rollback()
    assert "상차" in marks and len(marks) > 1
