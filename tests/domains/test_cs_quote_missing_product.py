"""계산기에 없는 가구는 관리자가 확인해 계산기에 넣는다(12-16 사장님 — 설계서 2026-12-16-quote-missing-product-admin-add).

1. 견적 규칙 ``floor``(최소 길이 직접 — 기본 책장 "1500 최소"): 최소 미만은 그 길이 값, 이상은 올림 계산, 칸이 없으면 '모름'.
2. 뽑기 ``item_name`` → ``quote_no_product`` 결과 · 차례 기록 ``item_names`` → 관리자 목록 주소(관리자만, 아니면 404).
손님 글 · 금액 숫자는 적지 않는다(값은 화면 계산 함수로 견준다).
"""

from __future__ import annotations

import datetime
import json
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.brain import schemas
from foms.services.cs_agent import missing_products as mp
from foms.services.cs_agent import quote_brain as qb, quote_calc as qc, quote_record as qrec, quote_rules as qr
from foms.services.cs_agent.quote_step import QuoteStep
from foms.services.datetime_kst import now_utc_naive
from models import CsAgentTurn, User
from tests.support.cs_quote_support import MOLD, ask, catalog, evaluate, space, won

ROOT = Path(__file__).resolve().parents[2]
API = "/api/admin/cs-agent/missing-products"
SHELF = {**MOLD, "id": 990, "name": "합성 기본 책장(오픈형)", "quote_rule": "floor", "quote_min_mm": 1500}


def _price(product, width):
    return qr.price(product, width, [], [product])


# ── 1. 최소 길이 직접 ─────────────────────────────────────────────────────
def test_floor_rule_prices_short_widths_at_the_minimum_and_longer_ones_rounded_up():
    short = _price(SHELF, 900)
    assert (short.width_used, short.note) == (1500, "최소 1,500mm 값")
    assert short.amount == won(SHELF["id"], 1500, products=[SHELF])
    assert _price(SHELF, 1499).amount == short.amount
    long = _price(SHELF, 1805)
    assert (long.width_used, long.note) == (1810, "10mm 단위 올림")
    assert long.amount == won(SHELF["id"], 1810, products=[SHELF])


def test_floor_rule_without_a_minimum_is_treated_as_unknown():
    for bad in (None, 0, -5, "1500", True, 1.5):
        product = {**SHELF, "quote_min_mm": bad}
        assert qr.rule_of(product) == qr.RULE_UNKNOWN, bad
        try:
            _price(product, 1600)
        except qr.NeedsHuman as exc:
            assert exc.args[0] == qr.HUMAN_MIN_WIDTH
        else:
            raise AssertionError(f"사람에게 가야 한다: {bad!r}")
    assert qr.rule_of(SHELF) == qr.RULE_FLOOR


def test_the_rule_lists_and_the_settings_screen_know_the_floor_rule():
    assert schemas.QUOTE_KINDS == qr.RULES and "floor" in schemas.CHOICE_LABELS["payload.quote_kind"]
    html = (ROOT / "templates/wdcalculator/product_settings.html").read_text(encoding="utf-8")
    js = (ROOT / "static/js/wdcalculator/product-settings.js").read_text(encoding="utf-8")
    assert '<option value="floor">최소 길이 직접 — 아래 길이 미만은 그 길이 값</option>' in html
    assert 'id="productQuoteMin"' in html and "formData.quote_min_mm = minMm" in js
    assert "'none', 'floor']" in js


# ── 2. 이름 싣기 · 기록 ─────────────────────────────────────────────────────
ANSWER = {"quote_request": True, "brand": "LAHOM", "unknown": [], "size_in_attachment": False,
          "spaces": [{"space": "거실", "product_ids": [], "width_mm": 1200, "width_max_mm": 0, "height_mm": 0,
                      "door": "unknown", "handle": "unknown", "furniture": "other"}]}


def _read_name(**extra):
    answer = {**ANSWER, "spaces": [{**ANSWER["spaces"][0], **extra}]}
    return qb.read_ask(json.dumps(answer), catalog()).spaces[0].item_name


def test_the_picker_carries_a_short_item_name_and_old_answers_read_empty():
    item = qb.quote_schema(catalog())["properties"]["spaces"]["items"]
    assert item["properties"]["item_name"] == {"type": "string"} and "item_name" in item["required"]
    assert "item_name:" in qb.INSTRUCTIONS
    assert _read_name() == ""
    assert _read_name(item_name="  책장  ") == "책장"
    assert _read_name(item_name="가" * 30) == "가" * qb.ITEM_NAME_MAX
    assert _read_name(item_name="책장 01012345678") == "" and _read_name(item_name="a@b.kr") == ""
    assert _read_name(item_name=7) == ""


def test_no_product_outcome_and_turn_record_carry_the_names_only():
    outcome = evaluate(ask(space(None, furniture="other", item_name="책장"),
                           space(None, space="거실", furniture="other", item_name="책장"),
                           space(None, space="현관", furniture="other", item_name="")))
    assert (outcome.code, outcome.item_names) == (qc.HUMAN_NO_PRODUCT, ("책장",))
    step = QuoteStep(outcome.status, human=outcome.code, code=outcome.code, item_names=outcome.item_names)
    record = step.record()
    assert record["item_names"] == ["책장"] and qrec.item_names_from(record) == ("책장",)
    assert "item_names" not in QuoteStep(qrec.STATUS_OK).record()  # 이름이 없으면 칸도 없다(예전 기록 꼴)
    assert qrec.item_names_from(None) == () and qrec.item_names_from({"item_names": "책장"}) == ()


def test_summarize_counts_names_and_marks_ones_already_in_the_calculator():
    day = datetime.datetime(2026, 12, 15, 16, 0)  # UTC → KST 12-16
    rows = [({"code": qc.HUMAN_NO_PRODUCT, "item_names": ["책장"]}, day),
            ({"code": qc.HUMAN_NO_PRODUCT, "item_names": ["책 장", "침대"]}, day - datetime.timedelta(days=2)),
            ({"code": "quote_min_width", "item_names": ["소파"]}, day),
            ({"code": qc.HUMAN_NO_PRODUCT}, day)]
    got = mp.summarize(rows, ["기본 책장(오픈형)", "붙박이장"])
    assert got == [{"name": "책장", "count": 2, "last_date": "2026-12-16", "in_calculator": True},
                   {"name": "침대", "count": 1, "last_date": "2026-12-14", "in_calculator": False}]


# ── 목록 주소 ──────────────────────────────────────────────────────────────
def _login(client, role):
    user = User(username=f"missing-{role.lower()}", password=generate_password_hash("pw"), role=role, team="CS",
                name="합성 직원", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, role


def _turn(n, record, *, days_ago=0):
    db_session.add(CsAgentTurn(brand="LAHOM", chat_id=f"missing-chat-{n}", last_user_message_id=f"m{n}", state="posted",
                               masked_question="주황고래손님표지 책장 얼마예요",
                               quote_lines=record, created_at=now_utc_naive() - datetime.timedelta(days=days_ago)))
    db_session.commit()


def test_the_list_is_admin_only_and_carries_no_customer_text(client, wdcalculator_settings_env):
    names = qrec.record_value(qrec.STATUS_HUMAN, code=qc.HUMAN_NO_PRODUCT, item_names=["합성책장"])
    _turn(1, names)
    _turn(2, names, days_ago=40)  # 30일 밖
    _turn(3, qrec.record_value(qrec.STATUS_OK, lines=["줄"], allowed=["줄"]))
    assert client.get(API).status_code == 401
    _login(client, "STAFF")
    denied = client.get(API)
    assert denied.status_code == 404 and denied.get_json()["error"] == "찾을 수 없습니다."
    _login(client, "ADMIN")
    got = client.get(API)
    assert got.status_code == 200
    body = got.get_json()
    assert body["success"] and body["data"]["days"] == mp.DAYS
    assert [(i["name"], i["count"], i["in_calculator"]) for i in body["data"]["items"]] == [("합성책장", 1, False)]
    assert "주황고래손님표지" not in got.get_data(as_text=True)


def test_the_settings_screen_shows_the_list_card_only_to_admins():
    html = (ROOT / "templates/wdcalculator/product_settings.html").read_text(encoding="utf-8")
    head = html.index('id="missingProductsCard"')
    assert "{% if current_user and current_user.role == 'ADMIN' %}" in html[head - 300:head]
    assert "AI 상담에서 계산기에 없어 담당자에게 넘긴 가구 (최근 30일)" in html
    js = (ROOT / "static/js/wdcalculator/product-missing.js").read_text(encoding="utf-8")
    assert "계산기에 넣기" in js and "계산기에 있음" in js and "textContent" in js and "innerHTML" not in js
