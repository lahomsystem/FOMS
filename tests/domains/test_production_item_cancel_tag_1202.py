"""품목 하나만 취소된 주문 — 생산 화면 빨간 표 '화장대 취소'(사장님 2026-12-02 답 204 "가. 빨간 표, 확인 뒤에도 남음" · 답 192).

시안(item_cancel_mock '가')대로: 모든 탭의 주문 줄 · 도면 카드 · 작업 시트 머리에 빨간 표 '화장대 취소'. [확인했어요]를 누르면 빨간 테두리와
'바뀜'만 꺼지고 표는 주문이 생산 화면에 있는 동안 늘 남는다. '바뀐 것' 탭에 '품목 취소' 줄이 생기고, 작업 시트 '만들 것'에 취소한 품목이
치수 그대로 줄 그어 남는다(총 자수는 지금처럼 뺀 값). 찾기는 취소한 품목 이름으로도 찾는다.

품목 취소는 진짜 API(``POST /api/orders/<id>/items/<uid>/cancel``)로 하고, 화면은 진짜 라우트가 그린 HTML 을 읽는다.
되돌리면 실패: 표가 안 섬 · 확인하면 표가 사라짐 · 줄에 '품목 취소 화장대'가 표와 같이 두 번 · 카드에 '바뀜'이 또 붙음 · 확정 창에서 뺀
품목에도 표 · 주문 통째 취소 줄에 표가 겹침 · 화면 쿼리 수가 늚. 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime
import re
from itertools import count
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.item_cancel_tag import cancel_tag
from models import Order, OrderEvent, ProductionRun, User
from foms.services.orders.drawing_receipt_command import DRAWING_RECEIPT_CONFIRM
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from foms.services.production_home_read_model import build_production_home
from tests.domains.test_production_change_entered_at_1202 import (  # noqa: F401  clock · quiet · who = 준비물
    _changes, _complete, _engine, _labels, _post, _rework, _t, _uncomplete, clock, quiet, who,
)
from tests.domains.test_production_change_entered_at_1202 import _order as _ea_order
from tests.support import production_words_home as home_words
from tests.support.production_factory_seed import PC, TABLET, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET as SHEET_URL
from tests.support.production_roles import label

SHEET = SHEET_URL + "/{}"
UIDS = ("aaaaaaaa-0000-4000-8000-0000000000a1", "bbbbbbbb-0000-4000-8000-0000000000b2", "cccccccc-0000-4000-8000-0000000000c3")
ITEMS = (("붙박이장", "2400", "600", "2300"), ("드레스룸", "3000", "620", "2400"), ("화장대", "1200", "450", "750"))
TAG = '<em class="fph-rwk">화장대 취소</em>'
_seq = count(1)


@pytest.fixture(autouse=True)
def _cohort(monkeypatch):
    """'내 공정' · '작업 중' 탭 문(새 흐름 화면)이 열리는 셸 — 날짜 · 찾기 · 바뀐 것 탭은 그대로."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _user(name: str, *, team: str = "PRODUCTION", role: str = "STAFF", lead: bool | None = None,
          part: str | None = None) -> SimpleNamespace:
    user = User(username=f"icx_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, production_lead=lead, production_part=part)
    db_session.add(user)
    db_session.commit()
    return SimpleNamespace(id=user.id, username=user.username, role=user.role, name=name)


def _login(client, user: SimpleNamespace, cookies: dict | None = None) -> None:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    set_cookies(client, cookies or {})


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, *, off: int = 2, cancel_source: str | None = None) -> tuple[int, tuple[str, ...]]:
    """생산 단계 · 도면 확정 · 제작 회차 있는 주문(품목 셋 = 도면 셋, 품목마다 도면 한 장). 생산 진입은 한 시간 전(컨펌은 두 시간 전).

    ``cancel_source`` 를 주면 화장대가 그 출처로 이미 취소된 주문(확정 창에서 뺀 품목 = ``drawing_confirm``).
    """
    prefix = f"ic{next(_seq)}"
    files = [{"key": f"{prefix}/d{j}.png", "filename": f"d{j}.png", "sheet_id": f"{prefix}-s{j}", "item_uids": [uid]}
             for j, uid in enumerate(UIDS)]
    items = [{"uid": uid, "product_name": nm, "spec_width": w, "spec_depth": d, "spec_height": h, "quantity": 1, "color": "화이트 오크"}
             for uid, (nm, w, d, h) in zip(UIDS, ITEMS)]
    if cancel_source:
        items[2]["cancel"] = {"at": "2026-12-01T01:00:00", "by_user_id": None, "reason": "customer_change", "note": None,
                              "source": cancel_source}
        files = files[:2]
    build = _iso(off)
    sd = {"workflow": {"stage": "PRODUCTION"}, "drawing_status": "CONFIRMED", "items": items, "drawing_current_files": files,
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}},
          "schedule": {"construction": {"date": build}}, "site": {"address_full": "가짜시 숲속로 12"},
          "production": {"steps": [{"key": k, "label": k, "done": False} for k in PRODUCTION_PART_KEYS]}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="PRODUCTION", manager_name="영업가짜", is_erp_order=True, erp_stage_code="PRODUCTION",
                  erp_construction_date=build, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    for hours, (src, dst) in ((2, ("DRAWING", "CONFIRM")), (1, ("CONFIRM", "PRODUCTION"))):  # 도면 → 컨펌 → 생산(생산 진입 = 한 시간 전)
        db_session.add(OrderEvent(order_id=order.id, event_type="STAGE_CHANGED", payload={"from": src, "to": dst},
                                  created_at=now_utc_naive() - datetime.timedelta(hours=hours)))
    db_session.commit()
    return order.id, tuple(f["key"] for f in files)


def _cancel(client, sales: SimpleNamespace, oid: int, uid: str = UIDS[2]) -> None:
    """영업이 확정 뒤 품목 하나를 취소한다(진짜 API) — 사유 고객 변심."""
    _login(client, sales)
    resp = client.post(f"/api/orders/{oid}/items/{uid}/cancel", json={"reason": "customer_change"})
    assert resp.status_code == 200, resp.get_json()


def _ack(client, who: SimpleNamespace, oid: int) -> None:
    _login(client, who)
    resp = client.post(f"/api/orders/{oid}/production/change-ack", json={})
    assert resp.status_code == 200, resp.get_json()


def _get(client, who: SimpleNamespace, url: str, cookies: dict | None = None) -> str:
    _login(client, who, cookies)
    resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return resp.get_data(as_text=True)


def _day_row(html: str, oid: int) -> str:
    found = re.search(rf'<a class="fph-dr ([^"]*)"\s+href="[^"]*" data-foms-home-dayrow="{oid}">(.*?)</a>', html, re.S)
    assert found, f"날짜 줄 #{oid} 없음"
    return found.group(1) + "|" + found.group(2)


def _pr(row: str) -> str:
    return re.search(r'<span class="fph-dr__pr">(.*?)</span>', row, re.S).group(1)


def _qrow(html: str, oid: int) -> str:
    found = re.search(rf'<div class="fph-qr([^"]*)" data-foms-home-qrow="{oid}".*?</a>', html, re.S)
    assert found, f"공정 줄 #{oid} 없음"
    return found.group(0)


def _job(html: str, oid: int) -> str:
    found = re.search(rf'<a class="foms-prod-home__job[^"]*"\s+href="{SHEET_URL}/{oid}".*?</a>', html, re.S)
    assert found, f"찾기 줄 #{oid} 없음"
    return found.group(0)


def _cards(html: str, oid: int) -> list[str]:
    return re.findall(rf'<article class="pp-card[^"]*"\s+data-pp-card data-order-id="{oid}".*?</article>', html, re.S)


def _due_row(card: str) -> str:
    return re.search(r'<div class="pp-duerow">(.*?)</div>', card, re.S).group(1)


@pytest.fixture
def scene(client):
    """한가람가짜 #A(화장대 취소 전) · 바다가짜 #B(취소 없음, 대조군) · 반장 · 영업 · 재단 파트 계정(붙박이장 · 드레스룸 도면을 담음)."""
    people = {"lead": _user("반장가짜", lead=True), "sales": _user("영업서가짜", team="SALES", role="MANAGER"),
              "cut": _user("김재단가짜", part="cut")}
    oid, keys = _order("한가람가짜")
    other, _okeys = _order("바다가짜")
    _login(client, people["cut"], TABLET)
    for key in keys[:2]:
        resp = client.post("/api/production/part-marks", json={"order_id": oid, "drawing_key": key, "part": "cut",
                                                               "action": "take", "seen": "none", "seen_me": "none"})
        assert resp.status_code == 200, resp.get_json()
    return {"oid": oid, "other": other, "keys": keys, "client": client, **people}


# --------------------------------------------------------------------------- #
# 표 글 — 하나 · 둘 이상 · 없음
# --------------------------------------------------------------------------- #
def test_표_글_하나_둘_없음() -> None:
    assert cancel_tag(["화장대"]) == "화장대 취소"
    assert cancel_tag(["화장대", "신발장"]) == "화장대 외 1 취소"  # 시안 '같이 정할 것'(사장님께 여쭐 것)
    assert cancel_tag([]) == ""


# --------------------------------------------------------------------------- #
# ① 날짜 탭 줄 — 확인 전 · 확인 뒤
# --------------------------------------------------------------------------- #
def test_날짜_줄_표는_확인_뒤에도_남고_바뀐_글은_두_번_안_쓴다(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    pane = _get(client, lead, HOME + f"?day={_iso(2)}&view=day")
    row = _day_row(pane, oid)
    assert row.split("|")[0].split()[-1] == "is-chg" and "<small>바뀜</small>" in row  # 확인 전 — 빨간 테두리 · '바뀜'
    assert _pr(row).startswith(TAG + " 붙박이장, 드레스룸 · W2400 × D600 × H2300")  # 품목 글 맨 앞 · 화장대는 품목 글에 없다
    assert "품목 취소" not in row  # 표가 말하니 바뀐 글 '품목 취소 화장대'는 줄에 또 쓰지 않는다
    _ack(client, lead, oid)
    row = _day_row(_get(client, lead, HOME + f"?day={_iso(2)}&view=day"), oid)
    assert "is-chg" not in row.split("|")[0] and "바뀜" not in row  # 확인 뒤 — 테두리 · '바뀜'만 꺼진다
    assert _pr(row).startswith(TAG + " 붙박이장, 드레스룸")  # 표는 남는다
    assert TAG not in _day_row(_get(client, lead, HOME + f"?day={_iso(2)}&view=day"), scene["other"])  # 대조군


def test_날짜_줄_다른_바뀐_것이_있으면_그_글은_그대로(scene) -> None:
    """대조군: 품목 취소 뒤 시공일도 바뀌면 바뀐 글은 시공일 한 줄([그 외 n건] 없음) — 품목 취소 줄만 뺀다."""
    client, oid = scene["client"], scene["oid"]
    _cancel(client, scene["sales"], oid)
    db_session.add(OrderEvent(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": _iso(3), "to": _iso(2)},
                              created_by_user_id=scene["sales"].id))
    db_session.commit()
    pr = _pr(_day_row(_get(client, scene["lead"], HOME + f"?day={_iso(2)}&view=day"), oid))
    assert pr.startswith(TAG + " <em>시공일 변경 ") and "그 외" not in pr


# --------------------------------------------------------------------------- #
# ② 도면 카드 — 날짜 판 · 내 공정 · 작업 중
# --------------------------------------------------------------------------- #
def test_도면_카드_시공일_줄에_표_바뀜은_안_붙는다(scene) -> None:
    client, oid = scene["client"], scene["oid"]
    _cancel(client, scene["sales"], oid)
    screens = {"판": _get(client, scene["lead"], HOME + f"?tab=parts&part=cut&day={_iso(2)}", TABLET),
               "내 공정": _get(client, scene["cut"], HOME + "?tab=mine", TABLET),
               "작업 중": _get(client, scene["lead"], HOME + "?tab=crew", TABLET)}
    for name, html in screens.items():
        cards = _cards(html, oid)
        assert len(cards) == 2, (name, len(cards))  # 화장대 도면 카드는 이미 빠져 있다(지금도 같다)
        for card in cards:
            due = _due_row(card)
            assert due.endswith('<em class="pp-chg">화장대 취소</em>'), (name, due)
            assert "바뀜" not in due, (name, due)  # 품목 취소 줄로 '바뀜'을 또 붙이지 않는다
    _ack(client, scene["lead"], oid)
    after = _get(client, scene["lead"], HOME + f"?tab=parts&part=cut&day={_iso(2)}", TABLET)
    assert all('<em class="pp-chg">화장대 취소</em>' in _due_row(c) for c in _cards(after, oid))  # 확인 뒤에도
    assert all("화장대 취소" not in c for c in _cards(after, scene["other"]))  # 대조군


# --------------------------------------------------------------------------- #
# ③ 남은 공정 줄
# --------------------------------------------------------------------------- #
def test_남은_공정_줄_표는_확인_뒤에도(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    row = _qrow(_get(client, lead, HOME + "?tab=steps"), oid)
    assert "is-chg" in row and f"<span>{TAG} 붙박이장, 드레스룸 · 화이트 오크</span>" in row  # 바뀐 글 '· 품목 취소 …' 없음
    _ack(client, lead, oid)
    row = _qrow(_get(client, lead, HOME + "?tab=steps"), oid)
    assert "is-chg" not in row and f"<span>{TAG} 붙박이장, 드레스룸 · 화이트 오크</span>" in row


# --------------------------------------------------------------------------- #
# ④ 바뀐 것 — '품목 취소' 줄 · 확인한 것
# --------------------------------------------------------------------------- #
def test_바뀐_것_품목_취소_줄과_확인한_것(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    html = _get(client, lead, HOME + "?tab=changes")
    card = html.split(f'data-foms-home-inbox="{oid}">', 1)[1].split("확인했어요", 1)[0]
    assert ('<li class="is-item_cancel"><b>품목 취소</b> <span class="fph-al__d">화장대</span>'
            '<span class="fph-al__m">영업 영업서가짜 · 방금 · 고객 변심</span></li>') in card
    assert f"{label('cut')} 작업 중 · 붙박이장, 드레스룸</div>" in card
    _ack(client, lead, oid)
    html = _get(client, lead, HOME + "?tab=changes")
    assert f'data-foms-home-inbox="{oid}"' not in html
    done = html.split(f'data-foms-home-done="{oid}">', 1)[1].split("</div>\n  </div>", 1)[0]
    assert '<b>품목 취소</b> <span class="fph-al__d">화장대</span>' in done  # '확인한 것'에 흐리게
    other = _get(client, scene["sales"], HOME + "?tab=changes")  # 사람마다 — 영업은 아직 안 눌렀다
    assert f'data-foms-home-inbox="{oid}"' in other


def test_확정_창에서_뺀_품목은_표도_줄도_없다(client) -> None:
    """대조군: 확정 창에서 뺀 품목(출처 drawing_confirm)은 생산이 본 적이 없어 표 · 줄 긋기 · 찾기 글이 없다."""
    lead = _user("반장가짜", lead=True)
    oid, _keys = _order("확정창가짜", cancel_source="drawing_confirm")
    pane = _get(client, lead, HOME + f"?day={_iso(2)}&view=day")
    assert "fph-rwk" not in _day_row(pane, oid) and "화장대" not in _day_row(pane, oid)
    sheet = _get(client, lead, SHEET.format(oid))
    assert "badge--cancel" not in sheet and "is-x" not in sheet
    assert "화장대" not in _job(_get(client, lead, HOME + "?tab=all"), oid)


# --------------------------------------------------------------------------- #
# ⑤ 찾기 줄 — 표 · 취소 품목 이름으로 찾기
# --------------------------------------------------------------------------- #
def test_찾기_줄_표와_취소한_품목_이름으로_찾기(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    job = _job(_get(client, lead, HOME + "?tab=all"), oid)
    assert "is-changed" in job and f"{TAG} <b>붙박이장, 드레스룸</b>" in job
    assert re.search(r'data-q="[^"]*화장대[^"]*"', job)  # 찾는 글에 취소한 품목 이름
    assert "foms-prod-home__chg" not in job and "가짜시 숲속로 12" in job  # 셋째 줄은 바뀐 글 대신 주소(표가 말한다)
    _ack(client, lead, oid)
    job = _job(_get(client, lead, HOME + "?tab=all"), oid)
    assert "is-changed" not in job and f"{TAG} <b>붙박이장, 드레스룸</b>" in job
    assert "fph-rwk" not in _job(_get(client, lead, HOME + "?tab=all"), scene["other"])  # 대조군(찾는 글 대조군은 확정 창 시험)


# --------------------------------------------------------------------------- #
# ⑥ 작업 시트 — 머리 표 · '만들 것' 줄 그은 품목
# --------------------------------------------------------------------------- #
def test_작업_시트_머리_표와_줄_그은_품목(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    html = _get(client, lead, SHEET.format(oid))
    head = html.split('<header class="foms-prod-page__bar">', 1)[1].split("</header>", 1)[0]
    assert '<span class="foms-prod-page__badge foms-prod-page__badge--cancel">화장대 취소</span>' in head
    assert "· 붙박이장, 드레스룸</span></h1>" in head  # 제목 품목 글은 지금처럼 뺀 것
    assert "<li><b>품목 취소</b> (고객 변심)</li>" in html  # '바뀐 것' 칸
    items = html.split('aria-label="만들 것">', 1)[1].split("</section>", 1)[0]
    assert "총 자수 18.0" in items  # 2400 + 3000 = 5400 ÷ 300 — 취소한 화장대는 빼고 센다(지금처럼)
    assert items.index("드레스룸") < items.index('class="foms-prod-page__item is-x"')  # 맨 뒤
    assert ('<li class="foms-prod-page__item is-x"><span>화장대<span class="visually-hidden"> 취소</span></span>'
            '<span>W1200 × D450 × H750 · 1</span></li>') in items
    _ack(client, lead, oid)
    html = _get(client, lead, SHEET.format(oid))
    assert "foms-prod-page__box--alert" not in html  # '바뀐 것' 칸만 사라진다
    assert "badge--cancel\">화장대 취소</span>" in html and 'class="foms-prod-page__item is-x"' in html
    plain = _get(client, lead, SHEET.format(scene["other"]))
    assert "badge--cancel" not in plain and "is-x" not in plain  # 대조군


# --------------------------------------------------------------------------- #
# 주문 통째 취소 · PC 줄 · 둘 이상
# --------------------------------------------------------------------------- #
def test_주문_통째_취소는_지금_그대로_표를_겹치지_않는다(scene) -> None:
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    order = db_session.get(Order, oid)
    order.original_status, order.status = "PRODUCTION", "DELETED"
    order.deleted_at = (now_utc_naive() - datetime.timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    db_session.commit()
    pane = _get(client, lead, HOME + f"?day={_iso(2)}&view=day")
    line = re.search(rf'data-foms-home-cancel="{oid}">(.*?)</span>\n', pane, re.S).group(1)
    assert f'<em class="fph-cx">{home_words.ORDER_CANCELLED}</em>' in line and "화장대" not in line and "fph-rwk" not in line
    changes = _get(client, lead, HOME + "?tab=changes")
    tomb = changes.split(f'data-foms-home-inbox="{oid}">', 1)[1].split("확인했어요", 1)[0]
    assert f"<b>{home_words.ORDER_CANCELLED}</b>" in tomb and "품목 취소" not in tomb


def test_PC_날짜_줄은_표_찾기_줄은_바뀐_글(scene) -> None:
    """PC 날짜 줄은 품목 칸 맨 앞 '화장대 취소' 표 · 바뀐 글에서 품목 취소 줄을 뺀다(사장님 답 218 "PC 날짜 줄"). PC 찾기 줄은 고르지 않아
    표 없이 바뀐 글 "품목 취소 화장대"(확인 전만) 그대로. 작은 줄 · 내 공정은 test_production_item_cancel_more_1202."""
    client, oid, lead = scene["client"], scene["oid"], scene["lead"]
    _cancel(client, scene["sales"], oid)
    html = _get(client, lead, HOME + f"?day={_iso(2)}&view=day", PC)
    row = html.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert '<span class="fpc-pr"><em class="fph-rwk">화장대 취소</em> 붙박이장, 드레스룸' in row and "품목 취소" not in row
    found = _get(client, lead, HOME + "?tab=all", PC)
    job = found.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert '<span class="fpc-cl">품목 취소 화장대 · 영업 영업서가짜 · 방금</span>' in job and "fph-rwk" not in job


def test_둘_취소면_외_1(scene) -> None:
    client, oid = scene["client"], scene["oid"]
    _cancel(client, scene["sales"], oid, UIDS[1])
    _cancel(client, scene["sales"], oid, UIDS[2])
    pr = _pr(_day_row(_get(client, scene["lead"], HOME + f"?day={_iso(2)}&view=day"), oid))
    assert pr.startswith('<em class="fph-rwk">드레스룸 외 1 취소</em> 붙박이장 ·')
    head = _get(client, scene["lead"], SHEET.format(oid)).split('<header class="foms-prod-page__bar">', 1)[1].split("</header>", 1)[0]
    assert "badge--cancel\">드레스룸 외 1 취소</span>" in head


# --------------------------------------------------------------------------- #
# 쿼리 수 — 이미 읽는 사건 쿼리에 종류만 더한다
# --------------------------------------------------------------------------- #
def _count(fn) -> int:
    seen = {"n": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["n"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return seen["n"]


def test_쿼리_수_그대로(scene) -> None:
    """화면마다 품목 취소 전 · 뒤 쿼리 수가 같다. 전에도 '바뀐 것'(영업이 바꾼 시공일)이 있어 사람 이름 읽기는 양쪽 다 한 번."""
    client, oid = scene["client"], scene["oid"]
    db_session.add(OrderEvent(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": _iso(3), "to": _iso(2)},
                              created_by_user_id=scene["sales"].id))
    db_session.commit()
    screens = {
        "날짜": (scene["lead"], HOME, None), "날짜 장": (scene["lead"], HOME + f"?day={_iso(2)}&view=day", None),
        "내 공정": (scene["cut"], HOME + "?tab=mine", TABLET), home_words.TAB_REMAINING: (scene["lead"], HOME + "?tab=steps", None),
        "바뀐 것": (scene["lead"], HOME + "?tab=changes", None), "찾기": (scene["lead"], HOME + "?tab=all", None),
        "작업 시트": (scene["lead"], SHEET.format(oid), None),
    }

    def measure() -> dict[str, int]:
        out = {}
        for name, (who, url, cookies) in screens.items():
            _login(client, who, cookies)
            client.get(url)  # 처음 한 번뿐인 읽기 빼기
            out[name] = _count(lambda u=url: client.get(u))
        return out

    before = measure()
    _cancel(client, scene["sales"], oid)
    after = measure()
    assert TAG in _get(client, scene["lead"], HOME + f"?day={_iso(2)}&view=day")  # 정말 표가 선 화면을 쟀다
    assert after == before, (before, after)


# --------------------------------------------------------------------------- #
# '바뀐 것' 창 시작 규칙(사장님 답 205) — 생산으로 넘어온 뒤 것만, 완료 취소 · 수정 제작 뒤에도 남는다
# --------------------------------------------------------------------------- #
def _two_items(oid: int) -> None:
    """창 시작 시험 주문(거실장 한 품목)에 uid 를 단 품목 둘 — 거실장 · 화장대(화장대는 도면과 안 이어져 도면은 그대로)."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["items"] = [{"uid": UIDS[0], "product_name": "거실장", "spec_width": "3100"},
                   {"uid": UIDS[2], "product_name": "화장대", "spec_width": "1200"}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _cancel_at(client, clock, who, oid: int, at: datetime.datetime) -> None:
    _post(client, clock, who.sales, at, f"/api/orders/{oid}/items/{UIDS[2]}/cancel", {"reason": "customer_change"})


def test_창_시작_생산_중_품목_취소_줄은_완료_취소_수정_제작_뒤에도(client, clock, quiet, who) -> None:
    oid = _ea_order(who, "DRAWING", stage_at=_t(-60))
    _two_items(oid)
    _engine(clock, oid, who.sales, DRAWING_RECEIPT_CONFIRM, "DRAWING", "CONFIRM", _t(10))
    _engine(clock, oid, who.sales, "CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", _t(30))
    _cancel_at(client, clock, who, oid, _t(60))
    assert _labels(_changes(oid, who.floor)["alerts"]) == ["품목 취소"]
    _complete(client, clock, who, oid, _t(180))                         # 제작 완료(생산 → 시공)
    _uncomplete(client, clock, who, oid, _t(240))                       # 완료 취소(시공 → 생산)
    got = _changes(oid, who.floor)
    assert _labels(got["history"]) == _labels(got["alerts"]) == ["품목 취소"]
    _complete(client, clock, who, oid, _t(300))
    _rework(client, clock, who, oid, _t(360))                           # 수정 제작(시공 → 생산)
    got = _changes(oid, who.floor)
    assert _labels(got["history"]) == _labels(got["alerts"]) == ["품목 취소"]


def test_창_시작_컨펌_기다리던_때_취소는_줄은_없고_표는_남는다(client, clock, quiet, who) -> None:
    """대조군(D22): 고객 컨펌을 기다리던 동안 취소한 품목은 생산으로 넘어온 뒤 '바뀐 것' 줄이 없다 — 표는 주문 값이라 그대로 선다."""
    oid = _ea_order(who, "DRAWING", stage_at=_t(-60))
    _two_items(oid)
    _engine(clock, oid, who.sales, DRAWING_RECEIPT_CONFIRM, "DRAWING", "CONFIRM", _t(10))
    _cancel_at(client, clock, who, oid, _t(20))
    _engine(clock, oid, who.sales, "CUSTOMER_CONFIRM", "CONFIRM", "PRODUCTION", _t(30))
    assert "품목 취소" not in _labels(_changes(oid, who.floor)["history"])
    db_session.expire_all()
    rows, _stats = build_production_home(db_session, db_session.get(User, who.floor.id))
    [row] = [r for r in rows if r["id"] == oid]
    assert row["item_cancel_tag"] == "화장대 취소" and not row["has_changes"]

