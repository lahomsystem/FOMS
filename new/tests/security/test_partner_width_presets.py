"""협력사 명세서 "빼는 폭 단추" 목록(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §6 · §11 단추 목록).

권한은 명세서 권한과 같다 — 관리자 · 회계팀 포함 CS 권한 팀은 200, 영업 · 협력사는 403. 협력사마다 따로 저장되고,
명세서 한 장 응답(`width_presets`)에는 그 협력사 단추만 실린다. 이름 · 폭은 가짜다.
"""
from __future__ import annotations

from db import db_session
from models import SecurityLog, User
from tests.security.partner_fixtures import _PAYLOAD, _client, _create, _user, world  # noqa: F401
from tests.security.test_partner_item_options import _item, priced  # noqa: F401
from tests.security.test_partner_statement_portal import _partner
from tests.security.test_partner_statements import API, _confirmed_order, _cs, _draft

URL = f"{API}/width-presets"
STYLER = {"name": "스타일러 5벌", "minus": 680, "product": "스타일러 스윙 붙박이장"}
FRIDGE = {"name": "냉장고 자리", "minus": "900", "product": ""}


def test_admin_and_accounting_save_read_and_audit(app, priced):
    org = priced["org_a"]
    admin = _client(app, db_session.get(User, priced["admin"]))
    assert admin.get(f"{URL}/{org}").get_json()["data"]["version"] == 0
    saved = admin.post(f"{URL}/{org}", json={"version": 0, "presets": [STYLER, FRIDGE]}).get_json()["data"]
    assert saved["version"] == 1 and [p["name"] for p in saved["presets"]] == ["스타일러 5벌", "냉장고 자리"]
    assert saved["presets"][1]["minus"] == 900  # 글자로 온 숫자도 정수로
    accounting = _client(app, _user(team="ACCOUNTING", name="회계"))
    again = accounting.get(f"{URL}/{org}")
    assert again.status_code == 200 and len(again.get_json()["data"]["presets"]) == 2
    done = accounting.post(f"{URL}/{org}", json={"version": 1, "presets": [STYLER]})
    assert done.status_code == 200 and done.get_json()["data"]["version"] == 2
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == "PARTNER_WIDTH_PRESETS_SAVED").all()
    assert len(logs) == 2 and logs[1].detail["changed"] == ["냉장고 자리"]


def test_forbidden_for_sales_partner_and_unknown_org(app, priced):
    org = priced["org_a"]
    body = {"version": 0, "presets": [STYLER]}
    sales = _client(app, db_session.get(User, priced["sales"]))
    assert sales.get(f"{URL}/{org}").status_code == 403
    assert sales.post(f"{URL}/{org}", json=body).status_code == 403
    assert _partner(app, priced).post(f"{URL}/{org}", json=body).status_code == 403
    cs = _cs(app)
    assert cs.post(f"{URL}/999999", json=body).status_code == 404
    assert cs.post(f"{URL}/{org}", json=body).status_code == 200  # 대조군
    assert sales.get("/erp/partner-statements/width-presets").status_code == 403
    page = cs.get(f"/erp/partner-statements/width-presets?org={org}")
    assert page.status_code == 200 and "빼는 폭 단추" in page.get_data(as_text=True)


def test_validation_and_conflict(app, priced):
    org, cs = priced["org_a"], _cs(app)

    def save(presets, version=0):
        return cs.post(f"{URL}/{org}", json={"version": version, "presets": presets})

    assert save([STYLER, {**FRIDGE, "name": "스타일러 5벌"}]).status_code == 400  # 이름 겹침
    assert save([{**STYLER, "minus": 0}]).status_code == 400
    assert save([{**STYLER, "minus": 5001}]).status_code == 400
    assert save([{**STYLER, "minus": "6.5"}]).status_code == 400
    assert save([{**STYLER, "minus": -3}]).status_code == 400
    assert save([{**STYLER, "name": " "}]).status_code == 400
    assert save([{**STYLER, "name": "가" * 21}]).status_code == 400
    assert save([{"name": f"단추{i}", "minus": 100} for i in range(31)]).status_code == 400  # 31개째
    assert save([{"name": f"단추{i}", "minus": 100} for i in range(30)]).status_code == 200  # 30개는 된다
    assert save([STYLER], version=0).status_code == 409  # 낡은 version
    assert db_session.query(SecurityLog).filter(SecurityLog.action == "PARTNER_WIDTH_PRESETS_SAVED").count() == 1


def test_other_org_not_mixed_and_statement_carries_own_presets(app, priced):
    cs = _cs(app)
    assert cs.post(f"{URL}/{priced['org_a']}", json={"version": 0, "presets": [STYLER]}).status_code == 200
    assert cs.post(f"{URL}/{priced['org_b']}", json={"version": 1, "presets": [FRIDGE]}).status_code == 200
    assert [p["name"] for p in cs.get(f"{URL}/{priced['org_a']}").get_json()["data"]["presets"]] == ["스타일러 5벌"]
    assert [p["name"] for p in cs.get(f"{URL}/{priced['org_b']}").get_json()["data"]["presets"]] == ["냉장고 자리"]
    oid = _confirmed_order(app, priced, [_item(lines=[{"key": "r4", "qty": 1}])])  # 가나가구 주문
    data = _draft(cs, oid)
    assert data["width_presets"] == [{"name": "스타일러 5벌", "minus": 680, "product": "스타일러 스윙 붙박이장"}]


def test_product_names_follow_picker_rule_not_sheet_row_name(app, priced):
    from foms.services.partners.width_presets import product_names
    # 명세서 줄 이름은 협력사가 고른 이름 — 한 줄에 이름이 둘이면 둘 다, 단가표 줄 이름("여닫이 / 몰딩, 무몰딩")은 올리지 않는다
    assert product_names(db_session, priced["org_a"]) == ["몰딩 여닫이", "무몰딩 여닫이", "슬라이딩", "침대 붙박이장"]
    assert product_names(db_session, priced["org_b"]) == []  # 단가표가 없는 협력사(대조군)
