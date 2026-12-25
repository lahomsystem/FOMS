"""협력사 거래명세서 4단계 — 우리 CS 초안 · 발행 · 수정본 · 취소(설계서 docs/specs/2026-11-03-partner-statement_SPEC.md §3.3 · §5.5 · §8).

금액은 확정 옵션(CONFIRMED) × 그 날짜 단가표 판에서만 나온다. CS 는 커스텀 금액과 고친 단가(+ 이유)만 넣는다. 금액이 빈 줄이
남으면 발행이 막히고, 발행본은 잠겨(고치기 409) 단가표 새 판이 나와도 값이 그대로다. 수정본을 발행하면 옛 것은 VOID, 잔액은
옛 것을 빼고 다시 센다. 대조군: 영업팀 · 협력사는 403, CS 팀 · ADMIN 은 200. 단가 · 이름은 가짜다.
"""
from __future__ import annotations

from copy import deepcopy as copy_deepcopy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, OrderItemOption, PartnerStatement, SecurityLog, User
from tests.security.partner_fixtures import _PAYLOAD, _client, _create, _user, world  # noqa: F401
from tests.security.test_partner_item_options import SHEET, _item, priced  # noqa: F401 — 단가표 판 준비물 재사용
from tests.support.partner_admin_paths import doc_prefix_for, load_profile, save_price_list
from tests.support.partner_bills_paths import korean_amount
from tests.support.partner_portal_paths import confirm_partner_options

API = "/api/partner-statements"


def _confirmed_order(app, w, items, *, date="2026-11-10"):
    resp = _create(app, w["partner_a"], {**_PAYLOAD, "items": items})
    assert resp.status_code == 200, resp.get_json()
    oid = resp.get_json()["data"]["order_id"]
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["schedule"] = {**(sd.get("schedule") or {}), "construction": {"date": date}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    confirm_partner_options(db_session, order, {}, None)
    db_session.commit()
    return oid


def _cs(app):
    return _client(app, _user(team="CS", name="씨에스"))


def _draft(client, oid):
    resp = client.post(f"{API}/orders/{oid}/draft")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _lines(data):
    return [(g["title"], [(l["name"], l["qty"], l["unit_price"], l["amount"], l["source"]) for l in g["lines"]])
            for g in data["groups"]]


def test_product_not_in_list_becomes_custom_product_line_cs_prices_then_issues(app, priced):
    # 목록에 없는 제품(설계서 2026-11-04-partner-product-tree §2.3) — 금액 빈 줄이라 발행 409, CS 가 넣으면 200(대조군).
    oid = _confirmed_order(app, priced, [_item(name="드레스룸 ㄷ자", lines=[{"key": "r4", "qty": 1}])])
    client = _cs(app)
    data = _draft(client, oid)
    assert _lines(data) == [("드레스룸 ㄷ자", [("드레스룸 ㄷ자", "1", None, None, "custom"),
                                            ("슬라이딩 거울 도어", "1", 176543, 176543, "auto")])]
    assert data["groups"][0]["lines"][0]["note"] == "목록에 없는 제품" and data["needs"] == []
    pending = client.get(f"{API}/pending").get_json()["data"]["rows"]
    assert [(r["order_id"], r["complete"], r["custom_open"]) for r in pending] == [(oid, False, 1)]
    assert client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]}).status_code == 409
    saved = client.post(f"{API}/{data['id']}/save", json={"version": data["version"],
                                                          "edits": [{"ref": "1-1", "amount": "1,200,000"}]}).get_json()["data"]
    assert saved["complete"] is True and saved["total"] == 1200000 + 176543
    assert client.post(f"{API}/{data['id']}/issue", json={"version": saved["version"]}).status_code == 200


def test_draft_amounts_custom_blocks_issue_then_issue_locks_and_numbers(app, priced):
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}], customs=[{"text": "선반 하나 더"}])])
    client = _cs(app)
    data = _draft(client, oid)
    # 가로 3,700 ÷ 300 = 12.33 → 12.3 자 × 98,765 = 1,214,809.5 → 1,214,810 (원 단위 반올림)
    assert _lines(data) == [("슬라이딩", [("슬라이딩", "12.3", 98765, 1214810, "auto"),
                                         ("슬라이딩 거울 도어", "1", 176543, 176543, "auto"),
                                         ("선반 하나 더", "1", None, None, "custom")])]
    assert data["complete"] is False
    blocked = client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]})
    assert blocked.status_code == 409 and "금액이 빈 줄" in blocked.get_json()["error"]
    saved = client.post(f"{API}/{data['id']}/save", json={"version": data["version"],
                                                          "edits": [{"ref": "1-3", "amount": "50,000"}]}).get_json()["data"]
    assert saved["complete"] is True and saved["total"] == 1214810 + 176543 + 50000
    assert saved["supply"] + saved["vat"] == saved["total"] and saved["supply"] == round(saved["total"] / 1.1)
    stale = client.post(f"{API}/{data['id']}/save", json={"version": data["version"], "edits": []})
    assert stale.status_code == 409  # 화면이 본 version 이 낡으면 막는다
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": saved["version"]}).get_json()["data"]
    assert issued["status"] == "ISSUED" and issued["doc_no"] == "HD-20261110-01" and issued["date"] == "2026-11-10"
    assert (issued["prev_balance"], issued["after_balance"]) == (0, saved["total"])
    locked = client.post(f"{API}/{data['id']}/save", json={"version": issued["version"], "edits": []})
    assert locked.status_code == 409 and "수정본" in locked.get_json()["error"]
    assert db_session.query(SecurityLog).filter_by(action="PARTNER_STATEMENT_ISSUED", target_id=data["id"]).count() == 1
    # 같은 날 둘째 명세서는 순번 02 · 앞 잔액을 이어받는다
    oid2 = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 2}])])
    d2 = _draft(client, oid2)
    i2 = client.post(f"{API}/{d2['id']}/issue", json={"version": d2["version"]}).get_json()["data"]
    assert i2["doc_no"] == "HD-20261110-02" and i2["prev_balance"] == saved["total"]


def test_price_edit_needs_reason_and_recalc_keeps_cs_values(app, priced):
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}], customs=[{"text": "선반"}])])
    client = _cs(app)
    data = _draft(client, oid)
    no_reason = client.post(f"{API}/{data['id']}/save", json={"version": data["version"],
                                                              "edits": [{"ref": "1-2", "unit_price": 150000}]})
    assert no_reason.status_code == 400 and "이유" in no_reason.get_json()["error"]
    saved = client.post(f"{API}/{data['id']}/save", json={"version": data["version"], "edits": [
        {"ref": "1-2", "unit_price": 150000, "reason": "협의 단가"}, {"ref": "1-3", "amount": 30000}]}).get_json()["data"]
    door = saved["groups"][0]["lines"][1]
    assert (door["source"], door["unit_price"], door["orig_unit_price"], door["amount"], door["reason"]) == (
        "edited", 150000, 176543, 150000, "협의 단가")
    again = client.post(f"{API}/{data['id']}/recalc", json={"version": saved["version"]}).get_json()["data"]
    assert _lines(again) == _lines(saved)  # 다시 계산해도 CS 가 넣은 값은 같은 줄에 남는다
    back = client.post(f"{API}/{data['id']}/save", json={"version": again["version"],
                                                         "edits": [{"ref": "1-2", "unit_price": 176543}]}).get_json()["data"]
    assert back["groups"][0]["lines"][1]["source"] == "auto" and "orig_unit_price" not in back["groups"][0]["lines"][1]


def test_issued_values_survive_new_price_list_and_revision_voids_old(app, priced):
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    client = _cs(app)
    data = _draft(client, oid)
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]}).get_json()["data"]
    cheaper = {**SHEET, "categories": [dict(c, rows=[dict(r, cells=[r["cells"][0], 1]) for r in c["rows"]])
                                       for c in SHEET["categories"]]}
    from tests.support.partner_admin_paths import active_price_list
    save_price_list(db_session, priced["org_a"], cheaper, label="12월판", effective_from="2026-11-01",
                    base_id=active_price_list(db_session, priced["org_a"]).id, user_id=None)
    db_session.commit()
    again = client.get(f"{API}/{data['id']}").get_json()["data"]
    assert _lines(again) == _lines(issued) and again["total"] == issued["total"]  # 발행본은 스냅샷
    assert client.post(f"{API}/{data['id']}/revise", json={"reason": " "}).status_code == 400
    rev = client.post(f"{API}/{data['id']}/revise", json={"reason": "거울 도어 1짝 빠짐"}).get_json()["data"]
    assert rev["status"] == "DRAFT" and rev["revision_of"] == data["id"] and _lines(rev) == _lines(issued)
    assert client.post(f"{API}/{rev['id']}/recalc", json={"version": rev["version"]}).status_code == 409
    assert client.post(f"{API}/{data['id']}/revise", json={"reason": "또"}).status_code == 409  # 초안은 하나
    done = client.post(f"{API}/{rev['id']}/issue", json={"version": rev["version"]}).get_json()["data"]
    db_session.expire_all()
    old = db_session.get(PartnerStatement, data["id"])
    assert old.status == "VOID" and old.reason == "거울 도어 1짝 빠짐"
    assert done["doc_no"] == "HD-20261110-02" and done["prev_balance"] == 0  # 옛 것은 잔액에서 빠진다
    voided = client.post(f"{API}/{rev['id']}/void", json={"reason": "주문 취소"}).get_json()["data"]
    assert voided["status"] == "VOID" and voided["reason"] == "주문 취소"


def test_only_cs_team_and_admin(app, priced):
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    sales = _client(app, db_session.get(User, priced["sales"]))
    partner = _client(app, db_session.get(User, priced["partner_a"]))
    assert sales.get(f"{API}/pending").status_code == 403
    assert sales.post(f"{API}/orders/{oid}/draft").status_code == 403
    assert partner.get(f"{API}/pending").status_code == 403
    assert partner.post(f"{API}/orders/{oid}/draft").status_code == 403
    assert sales.get("/erp/partner-statements").status_code == 403
    admin = _client(app, db_session.get(User, priced["admin"]))
    assert admin.get(f"{API}/pending").status_code == 200  # 대조군
    accounting = _client(app, _user(team="ACCOUNTING"))
    assert accounting.get(f"{API}/pending").status_code == 200  # 회계팀은 CS 권한을 잇는다
    page = _cs(app).get("/erp/partner-statements")
    assert page.status_code == 200 and "data-ps-search" in page.get_data(as_text=True)  # 찾기 칸(사용자 11-04)


def test_page_carries_the_notified_order_for_the_row_mark(app):
    """알림이 연 ``?order=<번호>`` — 서버가 root 에 data-ps-focus-order 를 달아 둔다(JS 가 목록이 그려진 뒤 그 줄을 짚는다). 없거나 잘못되면 없다."""
    client = _cs(app)
    assert 'data-ps-focus-order="4321"' in client.get("/erp/partner-statements?order=4321").get_data(as_text=True)
    for url in ("/erp/partner-statements", "/erp/partner-statements?order=abc", "/erp/partner-statements?order=0",
                "/erp/partner-statements?order=-5"):
        assert "data-ps-focus-order" not in client.get(url).get_data(as_text=True), url


def test_edit_page_opens_with_its_number(app, priced):
    """명세서 화면은 연 장의 번호와 인쇄 주소를 갖고 열리고, 없는 장은 404 다."""
    cs = _cs(app)
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    sid = _draft(cs, oid)["id"]
    page = cs.get(f"/erp/partner-statements/{sid}")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert f'data-id="{sid}"' in html
    assert f'data-print="/erp/partner-statements/{sid}/print"' in html
    assert cs.get(f"/erp/partner-statements/{sid + 999}").status_code == 404


def test_pending_list_and_bulk_issue_only_complete(app, priced):
    ready = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    custom = _confirmed_order(app, priced, [_item(customs=[{"text": "특수 선반"}])], date="2026-11-30")
    client = _cs(app)
    rows = {r["order_id"]: r for r in client.get(f"{API}/pending").get_json()["data"]["rows"]}
    assert rows[ready]["complete"] is True and rows[custom]["complete"] is False and rows[custom]["custom_open"] == 1
    assert [r["order_id"] for r in client.get(f"{API}/pending").get_json()["data"]["rows"]] == [ready, custom]
    bulk = client.post(f"{API}/issue-complete").get_json()["data"]
    assert len(bulk["issued"]) == 1 and bulk["skipped"] == []
    logged = db_session.query(SecurityLog).filter_by(action="PARTNER_STATEMENT_ISSUED").all()
    assert len(logged) == 1 and "한꺼번에" in logged[0].message
    left = [r["order_id"] for r in client.get(f"{API}/pending").get_json()["data"]["rows"]]
    assert left == [custom]
    issued = client.get(f"{API}/issued").get_json()["data"]["rows"]
    assert [(r["order_id"], r["status"]) for r in issued] == [(ready, "ISSUED")]


def test_cancelled_item_left_out(app, priced):
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}]), _item("침대 붙박이장", state="none")])
    order = db_session.get(Order, oid)
    sd = dict(order.structured_data)
    sd["items"] = [dict(sd["items"][0]), {**sd["items"][1], "cancel": {"at": "2026-11-03"}}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    data = _draft(_cs(app), oid)
    assert [g["title"] for g in data["groups"]] == ["슬라이딩"]


def test_profile_admin_only_prefix_and_print(app, priced):
    admin = _client(app, db_session.get(User, priced["admin"]))
    url = f"/api/admin/partners/{priced['org_a']}/statement-profile"
    got = admin.get(url).get_json()["data"]
    assert got["version"] == 0 and got["supplier"]["doc_prefix"] == "HD"
    body = {"version": 0, "supplier": {"name": "가짜공급", "doc_prefix": "ab", "accounts": "가짜은행 000-0\n둘째 111-1"},
            "receiver": {"ceo": "가나대표"}}
    saved = admin.post(url, json=body).get_json()["data"]
    assert saved["version"] == 1 and saved["supplier"]["doc_prefix"] == "AB" and saved["receiver"]["name"] == "가나가구"
    assert admin.post(url, json=body).status_code == 409  # 낡은 version
    assert _cs(app).post(url, json={**body, "version": 1}).status_code == 403
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])
    client = _cs(app)
    data = _draft(client, oid)
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]}).get_json()["data"]
    assert issued["doc_no"].startswith("AB-20261110-")
    page = client.get(f"/erp/partner-statements/{data['id']}/print").get_data(as_text=True)
    assert "가짜공급" in page and "가나대표" in page and "가짜은행 000-0" in page
    assert korean_amount(issued["total"]) in page and "공급받는자용" in page and "공급자용" in page
    assert "달마다 말일 기준" in page  # 세금계산서 안내를 비워 두면 기본 글(사용자 결정 11-05)


def test_profile_receiver_prefix_per_partner(app, priced):
    """협력사마다 문서번호 머리(사용자 결정 11-05) — 정한 협력사만 바뀌고, 비우면 공급자 것(대조군)."""
    admin = _client(app, db_session.get(User, priced["admin"]))
    url = f"/api/admin/partners/{priced['org_a']}/statement-profile"
    bad = {"version": 0, "supplier": {"doc_prefix": "HD"}, "receiver": {"doc_prefix": "r1"}}
    assert admin.post(url, json=bad).status_code == 400
    saved = admin.post(url, json={**bad, "receiver": {"doc_prefix": "rd"}}).get_json()["data"]
    assert saved["receiver"]["doc_prefix"] == "RD"
    client = _cs(app)
    data = _draft(client, _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])]))
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]}).get_json()["data"]
    assert issued["doc_no"] == "RD-20261110-01"
    profile = load_profile(db_session)
    assert doc_prefix_for(profile, priced["org_a"]) == "RD"
    assert doc_prefix_for(profile, 999999) == "HD"


def test_korean_amount():
    assert korean_amount(0) == "영"
    assert korean_amount(1214810) == "일백이십일만사천팔백일십"
    assert korean_amount(100000000) == "일억"
    assert korean_amount(10000) == "일만"
    assert korean_amount(1001) == "일천일"


def test_pay_statement_select_default_row_drawn_by_server():
    """입금 칸 명세서 고르기의 기본 줄은 서버가 그린다 — JS 가 같은 글로 다시 채워 첫 그림과 폭이 같다.

    2026-11-16 폰 실측: 빈 select 로 그린 뒤 JS 가 긴 기본 글을 넣으면 칸이 넓어져 다음 줄로 꺾이며
    메모 칸 · 입금 기록 단추를 75px 밀었다(CLS 0.093).
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    body = (root / "templates/cs/partials/partner_statements_body.html").read_text(encoding="utf-8")
    js = (root / "static/js/cs/partner-payments.js").read_text(encoding="utf-8")
    text = "고르지 않음 (오래된 명세서부터 채움)"
    assert f'data-pay-statements><option value="">{text}</option></select>' in body
    assert f"el('option', null, '{text}')" in js


# ── 가로에서 폭 빼기(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §3.3 · §3.4 · §3.5) ──
def _wide(widths, name="슬라이딩", **options):
    rows = [{"spec_width": str(w), "spec_depth": "640", "spec_height": "2405"} for w in widths]
    return {**_item(name, **(options or {"state": "none"})), "spec_rows": rows}


def _width(client, data, edits):
    return client.post(f"{API}/{data['id']}/save", json={"version": data["version"], "edits": edits})


def _recalc(client, data):
    return client.post(f"{API}/{data['id']}/recalc", json={"version": data["version"]})


def _set_width(oid, row, width):
    order = db_session.get(Order, oid)
    sd = copy_deepcopy(order.structured_data)
    sd["items"][0]["spec_rows"][row]["spec_width"] = str(width)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def test_width_minus_recounts_line_and_totals_others_untouched(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420, 1800]), _wide([2400], name="침대 붙박이장")])
    client = _cs(app)
    data = _draft(client, oid)
    first = data["groups"][0]["lines"][0]
    assert (first["qty"], first["amount"], first["width"], first["row"]) == ("11.4", 1125921, 3420, 0)  # 11.4 × 98,765
    saved = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 5벌"}]).get_json()["data"]
    line, same_group, other_group = saved["groups"][0]["lines"][0], saved["groups"][0]["lines"][1], saved["groups"][1]["lines"][0]
    assert (line["qty"], line["amount"], line["width_minus"], line["width_reason"], line["spec"]) == (
        "9.1", 898762, 680, "스타일러 5벌", "3420*640*2405")  # 9.1 × 98,765 = 898,761.5 → 898,762
    assert line["basis"] == "가로 3,420 − 680(스타일러 5벌) = 2,740 ÷ 300 = 9.13 → 9.1" and line["source"] == "auto"
    assert same_group == data["groups"][0]["lines"][1] and other_group == data["groups"][1]["lines"][0]  # 대조군
    assert saved["groups"][0]["subtotal"] == 898762 + same_group["amount"]
    assert saved["total"] == data["total"] - first["amount"] + 898762
    assert saved["supply"] + saved["vat"] == saved["total"] and saved["version"] == data["version"] + 1
    log = db_session.query(SecurityLog).filter_by(action="PARTNER_STATEMENT_DRAFT_SAVED", target_id=data["id"]).one()
    assert log.detail["width_edits"] == [{"ref": "1-1", "minus": 680, "reason": "스타일러 5벌"}]
    back = _width(client, saved, [{"ref": "1-1", "width_minus": 0}]).get_json()["data"]  # 빼지 않음 = 처음 값
    assert back["groups"] == data["groups"] and back["total"] == data["total"]


def test_width_minus_with_price_edit_and_validation_errors(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420], lines=[{"key": "r4", "qty": 1}], customs=[{"text": "선반"}])])
    client = _cs(app)
    data = _draft(client, oid)
    both = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러", "unit_price": 90000,
                                  "reason": "협의 단가"}]).get_json()["data"]
    line = both["groups"][0]["lines"][0]
    assert (line["source"], line["qty"], line["amount"], line["orig_unit_price"]) == ("edited", "9.1", 819000, 98765)
    for edit, needle in [({"ref": "1-1", "width_minus": -1}, "0 이상 정수"), ({"ref": "1-1", "width_minus": 6.5}, "0 이상 정수"),
                         ({"ref": "1-1", "width_minus": "abc"}, "0 이상 정수"), ({"ref": "1-1", "width_minus": 3420}, "3,420 보다 작아야"),
                         ({"ref": "1-2", "width_minus": 10}, "고칠 수 없는 줄"), ({"ref": "1-3", "width_minus": 10}, "고칠 수 없는 줄")]:
        resp = _width(client, both, [edit])
        assert resp.status_code == 400 and needle in resp.get_json()["error"], edit
    assert _width(client, data, [{"ref": "1-1", "width_minus": 100}]).status_code == 409  # 버전 다름
    assert client.get(f"{API}/{data['id']}").get_json()["data"]["groups"] == both["groups"]  # 거부된 요청은 아무것도 바꾸지 않는다
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": both["version"]})
    assert issued.status_code == 409  # 커스텀 금액이 비어 있다
    done = _width(client, both, [{"ref": "1-3", "amount": 1000}]).get_json()["data"]
    assert client.post(f"{API}/{data['id']}/issue", json={"version": done["version"]}).status_code == 200
    locked = _width(client, done, [{"ref": "1-1", "width_minus": 100}])
    assert locked.status_code == 409  # 발행본


def test_old_line_without_width_field_reads_basis_and_unreadable_is_blocked(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420])])
    client = _cs(app)
    data = _draft(client, oid)
    stmt = db_session.get(PartnerStatement, data["id"])
    groups = copy_deepcopy(stmt.groups)
    for key in ("width", "row"):
        groups[0]["lines"][0].pop(key)
    stmt.groups = groups
    flag_modified(stmt, "groups")
    db_session.commit()
    ok = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 5벌"}])
    assert ok.status_code == 200 and ok.get_json()["data"]["groups"][0]["lines"][0]["qty"] == "9.1"
    stmt = db_session.get(PartnerStatement, data["id"])
    groups = copy_deepcopy(stmt.groups)
    groups[0]["lines"][0].pop("width")
    groups[0]["lines"][0]["basis"] = "손으로 쓴 글"
    stmt.groups = groups
    flag_modified(stmt, "groups")
    db_session.commit()
    blocked = _width(client, ok.get_json()["data"], [{"ref": "1-1", "width_minus": 100}])
    assert blocked.status_code == 400 and "[다시 계산]" in blocked.get_json()["error"]


def test_recalc_keeps_width_and_price_follows_new_width_and_reports_lost(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420, 1800])])
    client = _cs(app)
    data = _draft(client, oid)
    saved = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 5벌"},
                                  {"ref": "1-2", "unit_price": 80000, "reason": "협의"}]).get_json()["data"]
    again = _recalc(client, saved).get_json()["data"]
    assert again["lost_edits"] == [] and again["groups"] == saved["groups"]  # 다시 계산해도 남는다(고친 단가도)
    # 도면 가로만 바뀜 → 뺀 폭 · 이유는 그대로, 새 가로로 다시 센다(느슨한 짝)
    _set_width(oid, 0, 3500)
    moved = _recalc(client, again).get_json()["data"]
    line = moved["groups"][0]["lines"][0]
    assert (line["spec"], line["width_minus"], line["qty"]) == ("3500*640*2405", 680, "9.4")
    assert moved["lost_edits"] == ["슬라이딩 3420*640*2405: 가로 −680(스타일러 5벌) 그대로 3500*640*2405 줄에 옮겨 붙였습니다"]  # 옮겨 붙인 것도 알린다
    assert line["basis"] == "가로 3,500 − 680(스타일러 5벌) = 2,820 ÷ 300 = 9.40 → 9.4"
    assert moved["groups"][0]["lines"][1]["unit_price"] == 80000  # 다른 줄의 고친 단가도 그대로
    # 새 가로가 뺀 폭 이하 → 풀리고 글로 알린다. 고친 단가는 규격이 같으니 그대로 붙는다
    _set_width(oid, 0, 600)
    freed = _recalc(client, moved).get_json()["data"]
    assert freed["lost_edits"] == ["슬라이딩 3500*640*2405: 가로 −680(스타일러 5벌)"]  # 알림은 옛 줄의 이름 · 규격으로
    assert "width_minus" not in freed["groups"][0]["lines"][0] and freed["groups"][0]["lines"][0]["qty"] == "2.0"
    assert freed["groups"][0]["lines"][1]["source"] == "edited"
    log = db_session.query(SecurityLog).filter_by(action="PARTNER_STATEMENT_DRAFT_SAVED", target_id=data["id"]).all()
    assert [entry.detail.get("lost_edits") for entry in log if entry.detail.get("lost_edits")] == [moved["lost_edits"], freed["lost_edits"]]  # 옮겨 붙인 알림도 감사 기록에 남는다


def test_recalc_product_renamed_or_item_cancelled_releases_values_and_lists_them(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420]), _wide([2400], name="침대 붙박이장")])
    client = _cs(app)
    data = _draft(client, oid)
    saved = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러"},
                                  {"ref": "2-1", "unit_price": 70000, "reason": "협의"}]).get_json()["data"]
    order = db_session.get(Order, oid)
    sd = copy_deepcopy(order.structured_data)
    sd["items"][1] = {**sd["items"][1], "cancel": {"at": "2026-11-03"}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    out = _recalc(client, saved).get_json()["data"]
    assert [g["title"] for g in out["groups"]] == ["슬라이딩"] and out["groups"][0]["lines"][0]["width_minus"] == 680
    assert out["lost_edits"] == ["침대 붙박이장 2400*640*2405: 고친 단가 70,000원"]  # 품목이 취소되면 풀리고 알린다
    # 제품이 바뀐 줄에는 뺀 폭이 붙지 않는다(엉뚱한 줄에 붙지 않는 대조군)
    other = _confirmed_order(app, priced, [_wide([3420])])
    d2 = _draft(client, other)
    s2 = _width(client, d2, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러"}]).get_json()["data"]
    order = db_session.get(Order, other)
    sd = copy_deepcopy(order.structured_data)
    sd["items"][0]["product_name"] = "침대 붙박이장"
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    row = db_session.query(OrderItemOption).filter_by(order_id=other, stage="CONFIRMED").one()
    row.base_key = "r3"
    db_session.commit()
    swapped = _recalc(client, s2).get_json()["data"]
    assert "width_minus" not in swapped["groups"][0]["lines"][0]
    assert swapped["lost_edits"] == ["슬라이딩 3420*640*2405: 가로 −680(스타일러)"]


def test_revision_copies_width_edits_and_old_issued_is_voided(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420])])
    client = _cs(app)
    data = _draft(client, oid)
    issued = client.post(f"{API}/{data['id']}/issue", json={"version": data["version"]}).get_json()["data"]
    rev = client.post(f"{API}/{data['id']}/revise", json={"reason": "스타일러 자리 빠짐"}).get_json()["data"]
    fixed = _width(client, rev, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 5벌"}]).get_json()["data"]
    assert fixed["groups"][0]["lines"][0]["qty"] == "9.1" and fixed["total"] < issued["total"]
    assert client.get(f"{API}/{data['id']}").get_json()["data"]["total"] == issued["total"]  # 발행본은 그대로
    done = client.post(f"{API}/{rev['id']}/issue", json={"version": fixed["version"]}).get_json()["data"]
    assert done["status"] == "ISSUED" and done["groups"][0]["lines"][0]["width_minus"] == 680
    db_session.expire_all()
    assert db_session.get(PartnerStatement, data["id"]).status == "VOID"
    again = client.post(f"{API}/{rev['id']}/revise", json={"reason": "다시"}).get_json()["data"]
    assert again["groups"][0]["lines"][0]["width_reason"] == "스타일러 5벌"  # 복사본에 뺀 폭이 따라온다
    zero = _width(client, again, [{"ref": "1-1", "width_minus": 0}]).get_json()["data"]  # 수정본에서 [빼지 않음]
    assert zero["total"] == issued["total"] and "width_minus" not in zero["groups"][0]["lines"][0]


def test_width_minus_survives_option_correction(app, priced):
    from tests.security.test_partner_option_correct import _fix
    oid = _confirmed_order(app, priced, [_wide([3420], lines=[{"key": "r4", "qty": 1}])])
    client = _cs(app)
    data = _draft(client, oid)
    saved = _width(client, data, [{"ref": "1-1", "width_minus": 680, "width_reason": "스타일러 5벌"}]).get_json()["data"]
    uid = client.get(f"{API}/{data['id']}/options").get_json()["data"]["items"][0]["uid"]
    out = _fix(client, saved, uid, reason="문 2짝", lines=[{"key": "r4", "qty": 2}]).get_json()["data"]
    assert out["groups"][0]["lines"][0]["width_minus"] == 680 and out["groups"][0]["lines"][0]["qty"] == "9.1"
    assert out["groups"][0]["lines"][1]["qty"] == "2" and out["lost_edits"] == []


def test_width_save_permissions(app, priced):
    oid = _confirmed_order(app, priced, [_wide([3420])])
    data = _draft(_cs(app), oid)
    body = {"version": data["version"], "edits": [{"ref": "1-1", "width_minus": 680}]}
    sales = _client(app, db_session.get(User, priced["sales"]))
    partner = _client(app, db_session.get(User, priced["partner_a"]))
    assert sales.post(f"{API}/{data['id']}/save", json=body).status_code == 403
    assert partner.post(f"{API}/{data['id']}/save", json=body).status_code == 403
    accounting = _client(app, _user(team="ACCOUNTING"))
    assert accounting.post(f"{API}/{data['id']}/save", json=body).status_code == 200  # 회계팀도 고친다(사장님 9절)
