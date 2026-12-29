"""설치 시공비 ④ 4-A — 기사님 폰 명세서 ``/erp/my-installer-pay``(설계서 §5.3 472줄 · §5.6.4 · 724줄).

- 본인(시공비 설정 기사님 줄에 붙은 계정 · 마감 사본에 굳힌 ``user_id``)의 마감한 달만 숫자가 보인다.
- 마감 전 달은 "아직 마감 전입니다" 만. 계정이 붙지 않았으면 관리자 · 회계도 "아직 계정이 기사님과 이어지지 않았습니다".
- 남의 명세서를 여는 매개변수(``?worker=`` · ``?user_id=``)는 없다 — 넣어도 무시한다.
- 사본에 굳힌 셈 설정(``basis``) · 지문 · 계정 번호 · 손님 주소와 전화는 화면에 나오지 않는다.
- 모바일 서랍 '내 시공비'는 계정이 붙은 사람에게만.

저장소가 공개라 단가 · 금액은 모두 지어낸 둥근 숫자다.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

import pytest

from db import db_session
from foms.services import datetime_kst
from tests.support import crew_pay_paths
from tests.support.crew_pay_paths import SETTINGS_KEY
from models import InstallerPayStatement, Order, SystemSetting
from tests.domains.test_auth_finance import _make_user
from tests.support.asset_urls import css_bundle, hashed_asset_ref
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes 는 픽스처로 쓴다
    MONTH as FLOW_MONTH,
    _check_all,
    _client as _flow_client,
    _close,
    _order as _flow_order,
    fakes,
    settings_payload,
)
from tests.support.production_part_claim_seed import make_user
from tests.support.client_helpers import client_logged_in_by_id as _client

PAGE = "/erp/my-installer-pay"
MONTH = "2031-03"
OPEN_MONTH = "2031-04"
TODAY = date(2031, 5, 2)
_MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)
# 사본의 basis(굳힌 셈 설정 · 출고 명단) · 지문에만 넣는 표식 — 화면에 나오면 샌 것이다.
_SECRET_ORIGIN = "비밀출발지주소"
_SECRET_RATE = 987_650
_SECRET_FP = "fp-secret-0000"
_SECRET_ROSTER = "명단만있는이름"
_CUSTOMER = "비밀손님이름"
_ADDRESS = "비밀동 99번지"
_PHONE = "010-9999-8888"


@pytest.fixture(autouse=True)
def _fresh_live_cache():
    """마감 전 달 셈은 프로세스 안에 5분 담긴다 — 시험끼리 새지 않게 앞뒤로 비운다."""
    from tests.support.crew_pay_paths import live_cache

    live_cache.drop()
    yield
    live_cache.drop()


@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr(datetime_kst, "get_today_kst", lambda: TODAY)
    return TODAY


def _settings(workers: list[dict]) -> None:
    row = db_session.query(SystemSetting).filter_by(setting_key=SETTINGS_KEY).first()
    if row is None:
        row = SystemSetting(setting_key=SETTINGS_KEY, description="설치 시공비 설정", version=1)
        db_session.add(row)
    row.setting_value = {"workers": workers, "phone_level": "all"}
    db_session.commit()
    from tests.support.crew_pay_paths import reset_linked_cache_for_tests

    reset_linked_cache_for_tests()  # 서랍은 60초 표를 본다 — 설정을 바꾼 시험은 표도 비운다


def _uid(role: str, team) -> int:
    """계정을 만들고 번호만 돌려준다(요청이 끝나면 세션이 닫혀 사용자 객체를 다시 못 쓴다)."""
    return int(_make_user(role, team).id)


def _worker(name: str, user_id, tax_type: str = "WITHHOLD_3_3") -> dict:
    return {"name": name, "aliases": [], "tax_type": tax_type, "user_id": int(user_id) if user_id else None}


def _customer_order() -> int:
    order = Order(received_date="2031-02-01", customer_name=_CUSTOMER, phone=_PHONE, address=_ADDRESS,
                  product="붙박이장", status="COMPLETED", is_erp_order=True, structured_data={})
    db_session.add(order)
    db_session.commit()
    return int(order.id)


def _person_lines(order_id: int) -> dict:
    """마감 사본 사람 사전(month_view 꼴) — 3월 5일 하루: 붙박이장 3자 × 1,000 · AS 7,000 · 5자 채움 2,000 · 운임 10,000 ·
    추가 500, 그리고 지난달 조정 +1,000 · 지난달 남은 금액 −2,000."""
    day = {
        "day": "2031-03-05", "units": 3.0, "product_amount": 3_000, "fill": 2_000, "fill_auto": 2_000,
        "fill_overridden": False, "fill_held": None, "fill_entry_id": None, "freight": 10_000, "freight_auto": 10_000,
        "freight_overridden": False, "freight_held": None, "freight_entry_id": 4242, "far_km": 60,
        "sites": [order_id], "extras_total": 500,
        "extras": [{"entry_id": 4343, "order_id": order_id, "item_ref": "uid-1", "amount": 500}],
        "lines": [{"order_id": order_id, "item_ref": "uid-1", "item_uid": "uid-1", "item_name": "붙박이장",
                   "item_units": 3.0, "share": 3.0, "units": 3.0, "category": "붙박이장", "unit_price": 1_000,
                   "auto_amount": 3_000, "amount": 3_000, "checks": [], "done": True, "with_outsource": False,
                   "regional": False, "name_split": False, "name_sources": [], "overridden": False,
                   "date_fallback": False, "auto_units": 3.0, "override_entry_id": None, "override_mode": None,
                   "units_overridden": False, "counts_for_day": True}],
        "as_lines": [{"order_id": order_id, "worker": "가가", "slot_worker": "가가", "amount": 7_000,
                      "confirmed": True, "absent": False, "checks": [], "entry_id": 4444}],
    }
    return {
        "worker": "가가", "worker_key": "가가", "construction": 12_000, "extras": 500, "freight": 10_000,
        "adjustment": -1_000, "total": 21_500, "tax_type": "WITHHOLD_3_3", "checks": [], "days": [day],
        "adjustments": [
            {"source_month": "2031-02", "kind": "item", "day": "2031-02-10", "order_id": order_id,
             "item_ref": "uid-1", "item_name": "붙박이장", "before": 2_000, "after": 3_000, "amount": 1_000},
            {"source_month": "2031-02", "kind": "carry", "day": None, "order_id": None, "item_ref": None,
             "item_name": None, "before": None, "after": None, "amount": -2_000},
        ],
        "basis": {"pay": {"origin": _SECRET_ORIGIN, "price_versions": [{"rates": {"붙박이장": _SECRET_RATE}}]},
                  "shipment": {"construction_workers": [_SECRET_ROSTER]}},
    }


def _statement(user_id, *, month: str = MONTH, status: str = "CLOSED", key: str = "가가",
               paid_at: datetime | None = None, order_id: int = 101, gross: int = 21_500, net: int = 20_800,
               tax_income: int = 640, tax_local: int = 60, lines: dict | None = None) -> None:
    db_session.add(InstallerPayStatement(
        month=month, worker_key=key, worker_name=key, user_id=user_id, status=status,
        closed_at=datetime(2031, 4, 1, 1, 0), paid_at=paid_at, checked_fingerprint=_SECRET_FP,
        gross=gross, tax_income=tax_income, tax_local=tax_local, vat=0, net=net, tax_type="WITHHOLD_3_3",
        lines=lines if lines is not None else _person_lines(order_id), settings_version=3))
    db_session.commit()


def _get(client, query: str = "", mobile: bool = False):
    headers = {"User-Agent": _MOBILE_UA} if mobile else {}
    return client.get(PAGE + query, headers=headers)


def _page_body(html: str) -> str:
    """명세서 본문만(셸 · 서브 메뉴 빼고)."""
    return html[html.index('<div class="foms-ip" '):]


def _no_numbers(body: str) -> None:
    assert "foms-ip__card" not in body and "20,800원" not in body and "21,500원" not in body


# --------------------------------------------------------------------------
# 본인 · 마감 달
# --------------------------------------------------------------------------
def test_owner_sees_closed_month_statement(app, today):
    me = _uid("STAFF", "CONSTRUCTION")   # 기사님 계정은 시공팀 — 시공팀 문지기를 지나야 한다
    _settings([_worker("가가", me)])
    order_id = _customer_order()
    _statement(me, order_id=order_id)
    resp = _get(_client(app, me), f"?month={MONTH}")
    assert resp.status_code == 200
    body = _page_body(resp.get_data(as_text=True))
    # 마감한 달 — 시안 ④ screen4: 큰 숫자 · 마감 배지 · 지급 방식 한 줄
    assert "2031년 3월" in body and "3월 받으실 돈" in body and "합계 21,500원 · 3.3% 떼고 지급 · 3/31 마감" in body
    assert '<span class="foms-ip__badge is-closed"><i class="fas fa-lock" aria-hidden="true"></i>3/31 마감</span>' in body
    # 합계: 시공비 3,000 · AS 7,000 · 5자 채움 2,000 · 운임 10,000 · 추가 500 · 지난달 조정 −1,000 = 21,500 (글은 시안 sumCard 그대로)
    card = body[body.index('aria-label="이 달 내역"'):body.index('aria-label="지난달 조정"')]
    for text in ("3월 내역", "시공비", "3,000원", "AS 방문", "7,000원", "5자까지 채움", "2,000원", "운임", "10,000원",
                 "추가", "500원", "지난달 조정", "− 1,000원", "21,500원", "소득세 3%", "− 640원", "지방소득세 0.3%",
                 "− 60원", "받으실 돈", "20,800원"):
        assert text in card, text
    # 날짜별 줄: 시안 dayHtml 꼴 · 주문 번호 · 자수 × 1자 단가 · 가장 먼 곳 km. 하루 자수는 최소 5자 포함(3자 + 5자 채움 → 5자)
    assert "날짜별 내역 <small>1일 · 5.0자</small>" in body          # 마감한 달 작은 글은 시안 ④ 418줄
    assert '<div class="foms-ip__dt"><b>05</b><span>3월 수</span></div>' in body
    assert '<div class="foms-ip__a">1곳 · 5.0자</div>' in body and "1곳 · 3.0자" not in body
    assert f"주문 {order_id} · 3.0자 × 1,000원" in body and "가장 먼 곳 60km" in body
    # 지난달 조정 · 지난달 남은 금액
    assert f"2월 조정 · 주문 {order_id}" in body and "전에 2,000원 → 지금 3,000원" in body
    assert "지난달 남은 금액" in body and "2월에 모자랐던 돈" in body and "− 2,000원" in body


def test_paid_month_shows_paid_day(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me, status="PAID", paid_at=datetime(2031, 4, 9, 16, 0))   # UTC 16시 = KST 4월 10일 1시
    body = _page_body(_get(_client(app, me), f"?month={MONTH}").get_data(as_text=True))
    assert "돈 드림 · 4/10" in body and "foms-ip__badge is-paid" in body and "3월 받으신 돈" in body


def test_default_month_is_this_month(app, today):
    """처음 열리는 달은 이번 달(폰 대시보드 설계서 §3.1) — 지난 마감 달은 목록에서 고른다."""
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me)
    body = _page_body(_get(_client(app, me)).get_data(as_text=True))
    assert "2031년 5월" in body and "이 달에는 시공비 내역이 없습니다." in body
    past = body[body.index('class="foms-ip__past"'):]
    assert f'href="{PAGE}?month={MONTH}"' in past and "3/31 마감" in past


def test_open_month_keeps_old_notice_and_never_reads_open_row(app, today):
    """마감 전 달은 그 달 셈에서 나만 고른다 — OPEN 명세 행의 숫자(99,000)는 읽지 않는다."""
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me)
    db_session.add(InstallerPayStatement(month=OPEN_MONTH, worker_key="가가", worker_name="가가", user_id=None,
                                         status="OPEN", gross=99_000, net=99_000, lines={}))
    db_session.commit()
    body = _page_body(_get(_client(app, me), f"?month={OPEN_MONTH}").get_data(as_text=True))
    assert "2031년 4월" in body and "99,000" not in body and "foms-ip__card" not in body


def test_future_month_falls_back(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    body = _page_body(_get(_client(app, me), "?month=2099-01").get_data(as_text=True))
    assert "2031년 5월" in body and "2099" not in body   # 이번 달보다 늦은 달은 이번 달로


# --------------------------------------------------------------------------
# 남의 것 · 붙지 않은 계정 · 대신 보기 없음
# --------------------------------------------------------------------------
def test_statement_frozen_to_someone_else_is_hidden(app, today):
    """마감 때 굳힌 계정이 A 인 명세서 — 뒤에 설정에서 가가를 B 에 붙여도 B 에게는 안 보이고, A 는 여전히 본다(§5.2.4)."""
    a = _uid("STAFF", "CONSTRUCTION")
    b = _uid("STAFF", "CONSTRUCTION")
    _statement(a)
    _settings([_worker("가가", b)])
    body = _page_body(_get(_client(app, b), f"?month={MONTH}").get_data(as_text=True))
    assert "이 달에는 시공비 내역이 없습니다." in body
    _no_numbers(body)
    body_a = _page_body(_get(_client(app, a), f"?month={MONTH}").get_data(as_text=True))
    assert "20,800원" in body_a


def test_relinked_account_does_not_see_copy_of_former_worker_line(app, today):
    """사무실이 계정을 엉뚱한 줄(가가)에 붙인 채 마감 → 나나 줄로 옮기면 가가 사본은 안 보인다(목록도).
    나나 사본은 사본 계정이 달라 이 계정에 안 보인다. 줄에서 아예 떼기만 하면 옛 명세서는 그대로 보인다(§5.2.4)."""
    me = _uid("STAFF", "CONSTRUCTION")
    other = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me), _worker("나나", other)])
    _statement(me, key="가가")
    _statement(other, key="나나", month="2031-02")
    _settings([_worker("가가", None), _worker("나나", me)])
    client = _client(app, me)
    html = _page_body(_get(client, f"?month={MONTH}").get_data(as_text=True))
    _no_numbers(html)
    assert "이 달에는 시공비 내역이 없습니다." in html and "연결되지 않았습니다" not in html   # 나나에 이어진 채
    assert f"?month={MONTH}" not in html          # 지난 명세서 목록에도 없다
    other_month = _page_body(_get(client, "?month=2031-02").get_data(as_text=True))
    _no_numbers(other_month)
    _settings([_worker("가가", None), _worker("나나", None)])
    body = _page_body(_get(client, f"?month={MONTH}").get_data(as_text=True))
    assert "20,800원" in body and f"?month={MONTH}" in body


def test_relinked_to_same_person_by_alias_still_sees_copy(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me, key="가가")
    renamed = _worker("가나다", me)
    renamed["aliases"] = ["가가"]
    _settings([renamed])
    body = _page_body(_get(_client(app, me), f"?month={MONTH}").get_data(as_text=True))
    assert "20,800원" in body


def test_negative_total_uses_minus_sign_and_hides_zero_tax(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me, gross=-3_000, net=0, tax_income=0, tax_local=0)
    body = _page_body(_get(_client(app, me), f"?month={MONTH}").get_data(as_text=True))
    assert "−3,000원" in body and "-3,000" not in body
    assert "소득세" not in body and "−0원" not in body and "− 0원" not in body


def test_as_only_day_has_no_zero_units_badge(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    person = _person_lines(101)
    day = person["days"][0]
    day.update(units=0.0, lines=[], fill=0, freight=0, extras=[])
    _statement(me, lines=person)
    body = _page_body(_get(_client(app, me), f"?month={MONTH}").get_data(as_text=True))
    days = body[body.index("<details class=\"foms-ip__day\""):]
    assert "AS 방문" in days and '<div class="foms-ip__a">1곳</div>' in days and "0.0자" not in days


def test_recent_list_says_before_payment_not_closed(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me)
    body = _page_body(_get(_client(app, me), f"?month={MONTH}").get_data(as_text=True))
    recent = body[body.index('class="foms-ip__past"'):]
    assert "foms-ip__badge is-closed" in recent and "3/31 마감" in recent and "돈 드림" not in recent


def test_css_font_sizes_follow_screen_zoom():
    css = Path(crew_pay_paths.MY_STYLE_SOURCE).read_text(encoding="utf-8")
    sizes = re.findall(r"font-size:\s*([^;}]+)", css)
    assert sizes and all(re.fullmatch(r"calc\([\d.]+px \* var\(--foms-fs, 1\)\)", v.strip()) for v in sizes), sizes


def test_namespace_allowlist_comment_not_split_by_installer_pay():
    src = Path("tests/contracts/runtime/foms_namespace_surface_tests.py").read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(src):
        if line.strip() == '"integrations",':
            above = []
            for prev in reversed(src[:index]):
                if not prev.strip().startswith("#"):
                    break
                above.append(prev)
            assert above and "NAVER-INGEST-01" in "".join(above) and not any("installer-pay" in a for a in above)
            assert '"installer_pay",' in src[index - len(above) - 1]


@pytest.mark.parametrize("role,team", [("STAFF", "CONSTRUCTION"), ("ADMIN", None), ("MANAGER", "ACCOUNTING"),
                                       ("STAFF", "ACCOUNTING")])
def test_unlinked_account_gets_notice(app, today, role, team):
    owner = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", owner)])
    _statement(owner)
    viewer = _uid(role, team)
    resp = _get(_client(app, viewer), f"?month={MONTH}&worker=가가&worker_key=가가&user_id={owner}")
    assert resp.status_code == 200
    body = _page_body(resp.get_data(as_text=True))
    assert "이 아이디가 아직 기사님 명세서와 연결되지 않았습니다. 사무실에 말씀해 주세요." in body
    _no_numbers(body)
    assert "가가" not in body


def test_linked_admin_sees_only_own_not_others(app, today):
    """관리자도 자기 계정이 붙은 기사님 것만 — ?worker= · ?user_id= 를 넣어도 남의 명세서로 바뀌지 않는다."""
    admin = _uid("ADMIN", None)
    other = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", other), _worker("나나", admin)])
    _statement(other, key="가가")
    body = _page_body(_get(_client(app, admin), f"?month={MONTH}&worker=가가&user_id={other}")
                      .get_data(as_text=True))
    assert "이 달에는 시공비 내역이 없습니다." in body and "연결되지 않았습니다" not in body   # 나나에 이어진 채
    _no_numbers(body)


def test_route_is_get_only(app):
    rules = [r for r in app.url_map.iter_rules() if r.rule == PAGE]
    assert len(rules) == 1 and rules[0].methods - {"HEAD", "OPTIONS"} == {"GET"}


def test_partner_account_is_forbidden(app, today):
    """협력사 계정은 시공비 설정에 붙어 있어도 못 본다 — 협력사 문지기가 먼저 협력사 화면으로 돌려보내고(302),
    거기를 지나도 이 화면이 403 을 낸다(영업 수수료 화면과 같은 선)."""
    partner = int(make_user("협력가가", team="CONSTRUCTION", role="PARTNER", partner_org_id=9).id)
    _settings([_worker("가가", partner)])
    _statement(partner)
    resp = _get(_client(app, partner), f"?month={MONTH}")
    assert resp.status_code in (302, 403) and "20,800" not in resp.get_data(as_text=True)
    assert PAGE not in (resp.headers.get("Location") or "")


# --------------------------------------------------------------------------
# 새면 안 되는 것
# --------------------------------------------------------------------------
def test_frozen_basis_and_ids_do_not_leak(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    order_id = _customer_order()
    _statement(me, order_id=order_id)
    html = _get(_client(app, me), f"?month={MONTH}").get_data(as_text=True)
    body = _page_body(html)
    for secret in (_SECRET_ORIGIN, f"{_SECRET_RATE:,}", str(_SECRET_RATE), _SECRET_FP, _SECRET_ROSTER,
                   "4242", "4343", "4444", "settings_version", "fingerprint", "basis", "uid-1"):
        assert secret not in html, secret
    assert "user_id" not in body


def test_customer_name_shows_but_no_address_or_phone(app, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    order_id = _customer_order()
    _statement(me, order_id=order_id)
    html = _get(_client(app, me), f"?month={MONTH}").get_data(as_text=True)
    assert f"{_CUSTOMER} 고객님" in html   # 이름은 어느 집인지 알아보게 보인다
    for secret in (_ADDRESS, _PHONE):
        assert secret not in html, secret
    assert f"주문 {order_id}" in html


def test_template_has_no_inline_style():
    src = Path(f"templates/{crew_pay_paths.MY_TEMPLATE}").read_text(encoding="utf-8")
    assert not re.search(r"\sstyle\s*=", src)


# --------------------------------------------------------------------------
# 진짜 마감 흐름으로 만든 사본도 그대로 그린다
# --------------------------------------------------------------------------
def test_real_closed_snapshot_renders(app, fakes):   # noqa: F811 — 픽스처
    client, admin = _flow_client(app)
    resp = client.put("/api/installer-pay/settings",
                      json={"base_version": 0, "settings": settings_payload(user_id=admin.id)})
    assert resp.status_code == 200, resp.get_json()
    _flow_order("하나", workers=("가가",))
    _flow_order("둘", workers=("나나",))
    _check_all(client)
    assert _close(client).status_code in (200, 201)
    html = client.get(f"{PAGE}?month={FLOW_MONTH}").get_data(as_text=True)
    body = _page_body(html)
    assert "붙박이장" in body and "foms-ip__badge is-closed" in body and "3.3%" not in body   # 가가는 세금 없음
    assert "하나 고객님" in body and "나나" not in body and "둘 고객님" not in body and "서울 어딘가" not in body


# --------------------------------------------------------------------------
# 모바일 틀 · 서랍 들머리
# --------------------------------------------------------------------------
def _drawer(html: str) -> str:
    drawer = html[html.index('id="erp-mobile-menu-drawer"'):]
    return drawer[:drawer.index("erp-mobile-menu-drawer__account")]


def test_mobile_shell_and_drawer_for_linked_installer(app, monkeypatch, today):
    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    _statement(me)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(me))
    html = _get(_client(app, me), f"?month={MONTH}", mobile=True).get_data(as_text=True)
    assert "erp-mobile-v2-layout" in html   # 모바일 틀 문 둘 — 몸 class 와 모바일 CSS 묶음
    assert all(hashed_asset_ref(rel) in html for rel in css_bundle("foms-mobile-surfaces"))
    drawer = _drawer(html)
    assert drawer.count(f'href="{PAGE}"') == 1 and "내 시공비" in drawer


@pytest.mark.parametrize("role,team", [("STAFF", "CONSTRUCTION"), ("ADMIN", None)])
def test_drawer_hidden_for_unlinked(app, monkeypatch, today, role, team):
    owner = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", owner)])
    user = _uid(role, team)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user))
    page = "/erp/shipment" if team == "CONSTRUCTION" else "/erp/dashboard"
    html = _client(app, user).get(page, headers={"User-Agent": _MOBILE_UA}).get_data(as_text=True)
    drawer = _drawer(html)
    assert PAGE not in drawer and "내 시공비" not in drawer


def test_drawer_link_on_other_pages_reads_setting_once_per_minute(app, monkeypatch, today):
    """서랍은 모든 화면에 그려진다 — 시공비 설정을 화면마다 읽으면 생산 · 시공 화면 쿼리 수가 하나씩 는다.

    다른 화면(출고)에서도 링크가 보이고, 두 번째 화면부터는 설정을 다시 읽지 않는다(60초 표).
    """
    from sqlalchemy import event

    from db import engine

    me = _uid("STAFF", "CONSTRUCTION")
    _settings([_worker("가가", me)])
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(me))
    client = _client(app, me)
    reads: list[str] = []

    def _watch(conn, cursor, statement, parameters, context, executemany):
        if SETTINGS_KEY in repr(parameters):
            reads.append(statement)

    event.listen(engine, "before_cursor_execute", _watch)
    try:
        first = client.get("/erp/shipment", headers={"User-Agent": _MOBILE_UA}).get_data(as_text=True)
        after_first = len(reads)
        second = client.get("/erp/shipment", headers={"User-Agent": _MOBILE_UA}).get_data(as_text=True)
    finally:
        event.remove(engine, "before_cursor_execute", _watch)
    assert f'href="{PAGE}"' in _drawer(first) and f'href="{PAGE}"' in _drawer(second)
    assert after_first == 1 and len(reads) == 1, reads
