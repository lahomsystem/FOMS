"""생산 태블릿 다듬기(사장님 2026-12-01 답 105 · 108 ~ 110 · 113 · 115, D7) — 크게 보기 아래 줄 · 날짜 줄 · 날짜 장 머리 · 작업 시트 머리.

* 답 105(D1): 도면 크게 보기에서 [크게]를 누르면 단추 글이 '원래대로'로 두 글자 길어져 담당 글 칸이 좁아지고, 1280 태블릿 단추 둘 카드에서
  '검수 미정' 조각이 셋째 줄로 밀려 숨었다(줄은 두 줄까지만 보임). 누른 동안만 세 줄까지 보이게 한다 — 단추 글은 그대로.
* 답 108(D4): [수정 제작]한 주문이 날짜 줄에서 새 주문과 똑같이 보였다 → 품목 줄 맨 앞(바뀐 글 자리)에 빨간 작은 표 '수정 제작'(작업 시트 머리와
  같은 판정 — 단계 칸 · 이름 줄에 두면 줄 키가 커졌다).
* 답 109(D5): 상차일이 지난 지방 주문만 시공 칩에서 '내일'이 빠졌다(상차 표가 남은 날을 가져감) → 다른 주문처럼 '시공 내일 12/2 (수)'.
* 답 110(D6): '실측 전' 줄만 기다리는 날인데도 장 머리 '도면 x/n 내려옴' · 기다림 머리 '마감 … 지났어요'가 빨갛고 막대에 빨강(안 온 도면)
  조각이 섰다 → 그 줄은 마감 경고 · 막대 조각에서 뺀다. 건수('출고 N건' · 띠 숫자 · 도면 x/n)는 그대로.
* D7: 글자 130% 에서 늦음 글 "… 아직 시작 전"의 '전' 한 글자만 다음 줄로 넘어갔다 → 끝 낱말이 한 글자면 앞 낱말과 붙인다(&nbsp;).
* 답 113: 희망일로 놓인 협력사 주문(시공일 미확정)의 글이 작업 시트 머리 '시공 미정'(PC '시공 시공일 없음 · 희망일 12/3') ↔ 날짜 줄
  '시공일 없음' + '희망일 12/3' 으로 달랐다 → 두 곳(PC 줄 포함) 모두 '희망 12/3' 한 번. 확정 · 협력사 아님 · 희망일 없음은 그대로.
* 답 115: 지방 주문은 상차일 장에 놓여 그 장 '출고 N건'이 출고 화면 그날 건수보다 많았다 → '출고 9 · 상차 1'로 나눠 적는다.
  상차 없는 장은 '출고 N건' 그대로 · '시공만' 알림 줄은 '출고'에 셈 · 만들 것 · 띠 숫자 · 도면 x/n 그대로.

이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from itertools import count
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production_home_days import production_home_days
from foms.services.production.pc_view import pc_due
from models import Order, PartnerOrg, User

from tests.support import production_words_home as home_words
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET

ROOT = Path(__file__).resolve().parents[2]
_seq = count(1)
PARTS_CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8")
STYLES = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
ZOOM_JS = (ROOT / "static/js/production/foms-production-parts-zoom.js").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    """선택자 그대로 시작하는 규칙 몸(첫 번째)."""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


# ── 답 105(D1) 크게 보기 아래 줄 ─────────────────────────────────────────────────────────────


def test_d1_pressed_big_lets_holder_line_use_three_lines():
    """[크게]를 누른 동안(aria-pressed=true — 손가락 확대도 같은 상태) 담당 글은 세 줄까지 보인다."""
    body = _rule(PARTS_CSS, '.pp-vbot:has(> .pp-vbig[aria-pressed="true"]) .pp-by')
    assert "max-height: calc(69px * var(--foms-fs, 1) + 2px)" in body


def test_d1_control_unpressed_line_and_button_text_unchanged():
    """대조군: 안 누른 때 담당 글은 그대로 두 줄(45px × 배율) · 단추 글은 '크게' ↔ '원래대로' 그대로 · 핀 b."""
    rules = re.findall(r"\.pp-vbot \.pp-by \{([^}]*)\}", PARTS_CSS)
    assert any("max-height: calc(45px * var(--foms-fs, 1) + 2px)" in r for r in rules)
    assert "big.textContent = s.scale > 1 ? '원래대로' : '크게';" in ZOOM_JS
    assert "css/contexts/production/parts.css') }}" in STYLES


# ── 날짜 장 공용 ─────────────────────────────────────────────────────────────────────────────


def _login(client, *, lead: bool = False) -> None:
    user = User(username=f"polishd_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="반장가짜" if lead else "생산가짜", is_active=True)
    if lead:
        user.production_lead = True
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, build: str | None, *, stage: str = "PRODUCTION", production: dict | None = None,
           regional: bool = False, loading: str | None = None, partner_org_id: int | None = None,
           wish: str | None = None) -> int:
    sd = {"schedule": {"construction": {"date": build}} if build else {},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}}}
    if production:
        sd["production"] = production
    if wish:
        sd["partner_intake"] = {"requested_construction": {"date": wish, "time": "오후"}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=(build or "").split(",")[0].strip() or None, is_regional=regional,
                  shipping_scheduled_date=loading, partner_org_id=partner_org_id, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _row(pane: str, oid: int) -> str:
    found = re.search(rf'data-foms-home-dayrow="{oid}">(.*?)</a>', pane, re.S)
    assert found, f"줄 #{oid} 없음"
    return found.group(1)


def _pr(row: str) -> str:
    return re.search(r'<span class="fph-dr__pr">(.*?)</span>', row, re.S).group(1)


# ── 답 108(D4) 날짜 줄 '수정 제작' 표 ──────────────────────────────────────────────────────────


def test_d4_rework_order_row_has_rework_tag(client):
    _login(client, lead=True)
    rework = _order("수정가짜", _iso(2), production={"rework": {"active": True, "count": 1, "reason": "문짝 흠", "by_name": "반장가짜"}})
    row = _row(_pane(client, _iso(2)), rework)
    assert _pr(row).startswith('<em class="fph-rwk">수정 제작</em> 붙박이장')  # 품목 줄 맨 앞
    assert "수정 제작" not in row.split('<span class="fph-dr__pr">')[0]  # 단계 칸 · 이름 줄엔 안 넣는다(줄 키 그대로)


def test_d4_control_new_and_finished_rework_rows_have_no_tag(client):
    """대조군: 새 주문 · 수정 제작을 끝낸 주문(active 꺼짐 — 회차 기록은 남음)은 표가 없다(지금 그대로)."""
    _login(client, lead=True)
    new = _order("새주문가짜", _iso(2))
    done = _order("끝난수정가짜", _iso(2), production={"rework": {"active": False, "count": 1, "reason": "문짝 흠"}})
    pane = _pane(client, _iso(2))
    for oid in (new, done):
        assert "수정 제작" not in _row(pane, oid)
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    body = _rule(css, ".fph-dr__pr em.fph-rwk")
    assert "color: var(--fph-danger)" in body and "background: var(--fph-danger-50)" in body  # 카드 · 시트 표와 같은 빨강, 무채색 아님
    assert "css/contexts/production/home.css') }}" in STYLES


# ── 답 109(D5) 상차일 지난 주문 시공 칩 '내일' ──────────────────────────────────────────────────


def _due(row: str) -> str:
    return re.search(r'<span class="fph-due[^"]*" data-foms-home-due>(.*?)</span>', row, re.S).group(1)


def _plain(off: int) -> str:
    day = get_today_kst() + datetime.timedelta(days=off)
    return f"{day.month}/{day.day} ({'월화수목금토일'[day.weekday()]})"


def test_d5_past_loading_row_build_chip_says_tomorrow(client):
    _login(client, lead=True)
    oid = _order("지방지남가짜", _iso(1), regional=True, loading=_iso(-3))  # 상차일 지남 → 지난 7일 장
    due = _due(_row(_pane(client, "recent"), oid))
    assert f"<i>시공</i><b>내일 {_plain(1)}</b>" in due


def test_d5_control_future_loading_row_keeps_plain_build_chip(client):
    """대조군: 상차일이 아직인 지방 주문은 지금처럼 시공 칩은 날만(남은 날은 상차 표 'D-2')."""
    _login(client, lead=True)
    oid = _order("지방앞날가짜", _iso(5), regional=True, loading=_iso(2))
    row = _row(_pane(client, _iso(2)), oid)
    assert f"<i>시공</i><b>{_plain(5)}</b>" in _due(row)
    assert "data-foms-home-ship><i>상차</i>" in row


# ── 답 110(D6) '실측 전' 줄은 빨강에서 빼기 ─────────────────────────────────────────────────────


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def _wait_head(pane: str) -> str:
    return re.search(rf'<h3 class="fph-pane__g">{home_words.DRAWING_CONFIRM_WAIT} \d+ <small>(.*?)</small>', pane, re.S).group(1)


def test_d6_pre_measure_only_day_is_not_red(client):
    _login(client, lead=True)
    _order("만들가짜", _iso(1))
    _order("실측가짜일", _iso(1), stage="MEASURE")
    _order("실측가짜이", _iso(1), stage="MEASURE")
    pane = _pane(client, _iso(1))
    head = _head(pane)
    assert head.startswith("출고 3건 · 만들 것 1 · ")  # 건수 그대로
    assert '<span class="fph-dwst is-calm">도면 1/3 내려옴</span>' in head  # 빨강(is-late) 아님
    assert "지났어요" not in _wait_head(pane) and "is-late" not in _wait_head(pane)


def test_d6_control_late_drawing_wait_still_red(client):
    """대조군: 도면을 기다리는 만들 주문(도면 단계)이 있으면 지금처럼 빨강 · '마감 … 지났어요'."""
    _login(client, lead=True)
    _order("만들가짜", _iso(1))
    _order("실측가짜", _iso(1), stage="MEASURE")
    _order("도면가짜", _iso(1), stage="DRAWING")
    pane = _pane(client, _iso(1))
    assert '<span class="fph-dwst is-late">도면 1/3 내려옴</span>' in _head(pane)
    assert "지났어요" in _wait_head(pane) and 'class="is-late"' in _wait_head(pane)


def _bucket_row(rid: int, view: str, *, pre: bool = False) -> dict:
    day = get_today_kst() + datetime.timedelta(days=1)
    row = {"id": rid, "home_view": view, "home_stage": home_words.STAGE_WAITING if view == "prod" else "실측 전", "ship_days": [day],
           "ship_due": day, "build_day": day, "ship_kind": "시공", "structured_data": {}, "home_steps": []}
    if view == "wait":
        row.update(dw_state="late", dw_deadline=day - datetime.timedelta(days=3), home_pre=pre)
    return row


def test_d6_bar_drops_pre_measure_segment_but_keeps_counts():
    """막대: '실측 전' 줄은 조각(안 온 도면 x)에서 빠지고 출고 건수 · 도면 x/n 은 그대로. 대조군 = 도면 기다림 줄은 x 조각 그대로."""
    today = get_today_kst()
    pre_only = production_home_days([_bucket_row(1, "prod")], today, pre_rows=[_bucket_row(2, "wait", pre=True)])
    day = pre_only["strip"][1]
    assert [s["k"] for s in day["segs"]] == ["w"] and day["total"] == 2 and day["arrival"]["pane"] == "도면 1/2 내려옴"
    assert day["arrival"]["state"] == "calm" and day["wait_head"] is None
    real = production_home_days([_bucket_row(1, "prod"), _bucket_row(3, "wait")], today)["strip"][1]
    assert [s["k"] for s in real["segs"]] == ["w", "x"] and real["arrival"]["state"] == "late" and real["wait_head"]["state"] == "late"


# ── D7 늦음 글 끝 한 글자 줄 넘김 ──────────────────────────────────────────────────────────────


def _late(row: str) -> str:
    return re.search(r'<small class="is-(?:late|tight)">(.*?)</small>', row, re.S).group(1)


def test_d7_single_char_last_word_is_glued(client):
    _login(client, lead=True)
    oid = _order("대기가짜", _iso(1))  # 제작 대기 · 내일 시공 = "늦음 — 내일 시공, 아직 시작 전"
    assert _late(_row(_pane(client, _iso(1)), oid)) == "늦음 — 내일 시공, 아직 시작&nbsp;전"


def test_d7_control_longer_last_word_unchanged(client):
    """대조군: 끝 낱말이 두 글자 이상이면 그 낱말만 앞과 안 붙인다 — '전'이 끝이 아니라 "시작 전" 사이는 보통 빈칸.
    끝 낱말 '보류'는 사장님 2026-12-02 답 247 (나)로 앞 낱말과 붙이고, 끝 "시작 전 보류"는 답 251 로 세 낱말을 통째로 붙인다
    ("시작&nbsp;전&nbsp;보류" — test_production_late_hold_start_glue_1202)."""
    _login(client, lead=True)
    oid = _order("보류가짜", _iso(1), production={"hold": {"active": True, "reason": "자재", "by_name": "반장가짜"}})
    assert _late(_row(_pane(client, _iso(1)), oid)) == "늦음 — 내일 시공, 아직 시작&nbsp;전&nbsp;보류"


# ── 답 113 희망일로 놓인 협력사 주문 '희망 12/3' ────────────────────────────────────────────────


def _md(off: int) -> str:
    day = get_today_kst() + datetime.timedelta(days=off)
    return f"{day.month}/{day.day}"


def _partner() -> int:
    org = PartnerOrg(name="가짜협력가구")
    db_session.add(org)
    db_session.commit()
    return org.id


def _sheet_head(html: str) -> str:
    return html.split('<header class="foms-prod-page__bar">', 1)[1].split("</header>", 1)[0]


def test_113_wish_order_row_says_wish_once(client):
    _login(client, lead=True)
    oid = _order("협력희망가짜", None, partner_org_id=_partner(), wish=_iso(3))
    row = _row(_pane(client, _iso(3)), oid)
    assert f'<span class="fph-due is-none" data-foms-home-due><i>희망</i><b>{_md(3)}</b></span>' in row
    assert home_words.NO_INSTALL_DAY not in row and "data-foms-home-ship" not in row  # 옛 '시공일 없음' + '희망일 12/3' 두 표 없음


def test_113_wish_order_sheet_head_tablet_and_pc(client):
    _login(client, lead=True)
    oid = _order("협력희망가짜", None, partner_org_id=_partner(), wish=_iso(3))
    tablet = client.get(f"{SHEET}/{oid}").get_data(as_text=True)
    assert f'<span class="foms-prod-page__due">희망 {_md(3)}</span>' in _sheet_head(tablet) and "시공 미정" not in _sheet_head(tablet)
    client.set_cookie("foms_ptr", "fine")
    pc = client.get(f"{SHEET}/{oid}").get_data(as_text=True)
    assert re.search(rf'data-foms-pc-due>희망 {_md(3)}</span>', pc)


def test_113_control_confirmed_plain_and_no_wish_orders_unchanged(client):
    """대조군: 시공일이 확정된 협력사 주문 · 협력사 아닌 시공일 없는 주문은 지금 글 그대로."""
    _login(client, lead=True)
    org = _partner()
    confirmed = _order("협력확정가짜", _iso(3), partner_org_id=org, wish=_iso(4))
    plain = _order("시공일없는가짜", None)
    row = _row(_pane(client, _iso(3)), confirmed)
    assert "<i>시공</i>" in _due(row) and "희망" not in row
    assert f"<b>{home_words.NO_INSTALL_DAY}</b>" in _row(_pane(client, "none"), plain)
    head = _sheet_head(client.get(f"{SHEET}/{plain}").get_data(as_text=True))
    assert '<span class="foms-prod-page__due">시공 미정</span>' in head


def test_113_pc_due_cell_values():
    """PC ① 칸: 희망일 줄 = '희망 12/3' · wish · 뒤 표 없음 / 대조군 = 표 없는 시공일 없음 · 상차 표는 그대로."""
    today = get_today_kst()
    wish = pc_due({"structured_data": {}, "build_day": None, "ship_due": None, "ship_mark": {"k": "희망일", "md": "12/4"}}, today)
    assert (wish["md"], wish["mark"], wish.get("wish"), wish["state"]) == ("희망 12/4", None, True, "none")
    none = pc_due({"structured_data": {}, "build_day": None, "ship_due": None, "ship_mark": None}, today)
    assert none["md"] == home_words.NO_INSTALL_DAY and not none.get("wish")
    load = pc_due({"structured_data": {}, "build_day": None, "ship_due": None, "ship_mark": {"k": "상차", "md": "12/2"}}, today)
    assert load["md"] == home_words.NO_INSTALL_DAY and load["mark"] == {"k": "상차", "md": "12/2"}


# ── 답 115 상차일 장 '출고 9 · 상차 1' ─────────────────────────────────────────────────────────


def test_115_loading_day_head_splits_ship_and_load(client):
    _login(client, lead=True)
    _order("시공일가짜", _iso(2))
    _order("시공이가짜", _iso(2))
    _order("지방상차가짜", _iso(5), regional=True, loading=_iso(2))  # 상차일(+2) 장에 놓임, 시공은 +5
    html = client.get(HOME + f"?day={_iso(2)}").get_data(as_text=True)
    pane = html.split(f'data-foms-home-daypane="{_iso(2)}"')[1]
    assert _head(pane).startswith("출고 2 · 상차 1 · 만들 것 3 · ")
    strip = html.split(f'data-foms-home-daybtn="{_iso(2)}"', 1)[1]
    # 띠 뒤 숫자 = 상차까지 센 3 + 아래 '상차 1'('포함' 꼬리는 "글을 줄여 한 줄로"로 뺐다 — 사장님 12-01 "상차는 실제 생산 하는거니깐 카운팅을 같이" · "'상차 1' 글은 남기기")
    assert re.search(r'<span class="fph-sd__n"><b>3</b><small> / 3</small><small class="fph-sd__ld">상차&nbsp;1</small></span>', strip)


def test_115_control_plain_day_and_build_only_notice_count_as_build(client):
    """대조군: 지방 주문의 시공일 장('시공만' 알림 줄)은 '출고'에서 빼 따로 '시공 1'(사장님 2026-12-01 "'시공' 이라고 별도 카운트 해") —
    2026-12-03 별도 시공 ④ '별도 1'로 합쳐졌다(답 "별도로 합치기", 청록 조각)."""
    _login(client, lead=True)
    _order("시공일가짜", _iso(5))
    _order("지방상차가짜", _iso(5), regional=True, loading=_iso(2))
    assert _head(_pane(client, _iso(5))).startswith('출고 1 · <span class="fph-sep-n">별도 1</span> · 만들 것 1 · ')
    client.set_cookie("foms_ptr", "fine")
    pc = client.get(HOME + f"?day={_iso(2)}&view=day").get_data(as_text=True)
    assert "<small>출고 0 · 상차 1 · 만들 것 1" in pc  # PC 장 머리도 같은 글
