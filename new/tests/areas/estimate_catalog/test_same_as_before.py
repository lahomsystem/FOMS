"""같은 요청들을 옛 코드와 새 코드에 보내 답 · 저장된 단가표 · 남은 기록을 글자까지 견준다."""
from __future__ import annotations

import json
from typing import Any

import pytest

from db import db_session
from models import AccessLog, SecurityLog
from tests.support.page_parts import page_parts
from wdcalculator_db import wd_calculator_session
from wdcalculator_models import WDCalculatorProductSettings

API = "/api/wdcalculator"
PRODUCTS, OPTIONS = f"{API}/products", f"{API}/additional-options/categories"
NOTES, PRESETS = f"{API}/notes/categories", f"{API}/spec-field-presets"
READS = [("GET", PRODUCTS), ("GET", OPTIONS), ("GET", NOTES), ("GET", PRESETS)]
PRICES = {"pricing_type": "30cm", "price_30cm": 90000, "price_1cm": 3000}
PAGE = ("GET", "/wdcalculator/product-settings")

STEPS: dict[str, list[tuple]] = {
    "product": [
        ("POST", PRODUCTS, {"name": "붙박이장", "category": "나", **PRICES}),
        ("POST", PRODUCTS, {"name": "ABC", "category": "", **PRICES}),
        ("POST", PRODUCTS, {"name": "신발장", "category": "가", **PRICES}),
        ("POST", PRODUCTS, {"id": 1, "name": "이름만 남긴다", **PRICES}),
        ("POST", PRODUCTS, {"id": 99, "name": "없는 번호", **PRICES}),
        PAGE,
        ("POST", PRODUCTS, {}), ("POST", PRODUCTS, []), ("POST", PRODUCTS, None),
        ("DELETE", f"{PRODUCTS}/1"), ("DELETE", f"{PRODUCTS}/99"),
    ],
    "category": [
        ("POST", OPTIONS, {}), ("POST", OPTIONS, None), ("POST", OPTIONS, {"name": ""}), ("POST", OPTIONS, {"name": 3}),
        ("POST", OPTIONS, {"name": " 서랍 ", "options": [
            {"name": "2단", "price": 1000}, {"id": 7, "name": "3단", "price": "2000"}, {"name": "4단", "price": 3}]}),
        ("POST", OPTIONS, {"name": "서랍", "options": [{"name": "5단", "price": 5}, {"id": 7, "name": "무시", "price": 1}]}),
        ("POST", OPTIONS, {"id": 1, "name": "이름 바꿈", "options": [{"name": "더한 것", "price": 1}, {"id": 1000, "name": "무시"}]}),
        ("POST", OPTIONS, {"id": 1, "name": "옵션 없이", "options": None}),
        ("POST", OPTIONS, {"name": "빈 묶음", "options": None}), ("POST", OPTIONS, {"name": "옵션 칸 없음"}),
        ("POST", OPTIONS, {"id": 77, "name": "없는 묶음"}),
        PAGE,
        ("DELETE", f"{OPTIONS}/2"), ("DELETE", f"{OPTIONS}/77"),
    ],
    "option": [
        ("POST", f"{OPTIONS}/1/options", {}), ("POST", f"{OPTIONS}/1/options", None),
        ("POST", f"{OPTIONS}/1/options", {"name": "가격 없음"}), ("POST", f"{OPTIONS}/1/options", {"name": "글자", "price": "abc"}),
        ("POST", f"{OPTIONS}/1/options", {"name": " 손잡이 ", "price": "1500.9"}),
        ("POST", f"{OPTIONS}/1/options", {"name": "0원", "price": 0}),
        ("POST", f"{OPTIONS}/1/options", {"id": 1000, "name": "고침", "price": 7}),
        ("POST", f"{OPTIONS}/1/options", {"id": 5, "name": "없는 옵션", "price": 7}),
        ("POST", f"{OPTIONS}/9/options", {"name": "없는 묶음", "price": 7}),
        ("DELETE", f"{OPTIONS}/1/options/1000"), ("DELETE", f"{OPTIONS}/1/options/5"), ("DELETE", f"{OPTIONS}/9/options/1"),
    ],
    "notes": [
        ("POST", NOTES, {}), ("POST", NOTES, None), ("POST", NOTES, {"name": " 배송 "}),
        ("POST", NOTES, {"name": "값 있음", "options": [{"name": "오전", "price": 0}]}),
        ("POST", NOTES, {"name": "빈 값", "options": None}),
        ("POST", NOTES, {"id": 1, "name": "이름만"}),
        ("POST", NOTES, {"id": 1, "name": "통째로", "options": [{"id": 3, "name": "새것"}]}),
        ("POST", NOTES, {"id": 50, "name": "없는 묶음"}),
        PAGE,
        ("DELETE", f"{NOTES}/2"), ("DELETE", f"{NOTES}/50"),
    ],
    "note": [
        ("POST", f"{NOTES}/1/options", {}), ("POST", f"{NOTES}/1/options", None),
        ("POST", f"{NOTES}/1/options", {"name": " 엘리베이터 없음 "}),
        ("POST", f"{NOTES}/1/options", {"id": 1000, "name": "고침", "price": 9}),
        ("POST", f"{NOTES}/1/options", {"id": 5, "name": "없는 비고"}),
        ("POST", f"{NOTES}/9/options", {"name": "없는 묶음"}),
        ("DELETE", f"{NOTES}/1/options/1000"), ("DELETE", f"{NOTES}/1/options/0"),
        ("DELETE", f"{NOTES}/1/options/8"), ("DELETE", f"{NOTES}/9/options/1"),
    ],
    "preset": [
        ("POST", PRESETS, {}), ("POST", PRESETS, None), ("POST", PRESETS, {"field": "없는 칸", "name": "가"}),
        ("POST", PRESETS, {"field": " color ", "name": " 월넛 "}), ("POST", PRESETS, {"field": "color", "name": " "}),
        ("POST", PRESETS, {"field": "color", "id": 1, "name": "아이보리"}),
        ("POST", PRESETS, {"field": "color", "id": 1, "name": "월넛"}),
        ("POST", PRESETS, {"field": "color", "id": 9, "name": "없음"}),
        ("POST", PRESETS, {"field": "handle", "values": ["가", "", None, " 나 ", "가", 3]}),
        ("POST", PRESETS, {"field": "misc", "values": []}), ("POST", PRESETS, {"field": "color", "name": 3}),
        PAGE,
        ("DELETE", f"{PRESETS}/color/1"), ("DELETE", f"{PRESETS}/color/9"), ("DELETE", f"{PRESETS}/nope/1"),
    ],
}
# 번호가 빠졌거나 모양이 어긋난 채 저장된 옛 단가표
ODD_ROWS = {
    "products": [{"id": 2, "name": None, "category": None, **PRICES},
                 {"id": 1, "name": "가나", "category": " 다 ", **PRICES}],
    "additional_options": [
        {"id": 3, "name": "b", "options": None}, {"id": 1, "name": "나", "options": [{"name": "번호 없음", "price": "12"}]},
        {"id": 2, "name": "가"}],
    "notes_categories": [{"id": 1, "name": "비고", "options": [{"name": "하나"}, {"name": "둘"}, {"id": 1, "name": "셋"}]}],
    "spec_field_presets": {"color": ["문자열", {"name": "번호 없음"}, {"id": 4, "name": ""}], "other": [{"id": 1, "name": "버림"}]},
}


def _stored() -> str:
    wd_calculator_session.expire_all()
    columns = WDCalculatorProductSettings.__table__.columns.keys()
    rows = [{name: getattr(row, name) for name in columns if not name.endswith("_at")}
            for row in wd_calculator_session.query(WDCalculatorProductSettings)]
    return json.dumps(rows, ensure_ascii=False, default=str)


def _logs() -> list[tuple]:
    db_session.expire_all()
    access = [(row.user_id, row.action, json.dumps(row.detail, ensure_ascii=False)) for row in db_session.query(AccessLog)]
    security = [(row.user_id, row.action, row.target_type, row.target_id, row.message,
                 json.dumps(row.detail, ensure_ascii=False)) for row in db_session.query(SecurityLog)]
    return access + security


def _run(client: Any, steps: list[tuple], odd: bool) -> list[tuple]:
    """처음 상태로 돌린 뒤 차례로 보내고, 한 번 보낼 때마다 답과 저장된 줄을 적는다."""
    for session, model in ((wd_calculator_session, WDCalculatorProductSettings), (db_session, AccessLog),
                           (db_session, SecurityLog)):
        session.query(model).delete()
        session.commit()
    if odd:
        wd_calculator_session.add(WDCalculatorProductSettings(**json.loads(json.dumps(ODD_ROWS))))
        wd_calculator_session.commit()
    seen = []
    for method, path, *body in steps:
        sent = {"json": body[0]} if body and body[0] is not None else {}
        response = client.open(path, method=method, **sent)
        text = response.get_data(as_text=True) if response.status_code < 500 else "오류 화면에는 그때그때 다른 번호가 있다"
        if path == PAGE[1] and response.status_code == 200:
            text = page_parts(text, "wdps-")
        seen.append((method, path, body, response.status_code, text, _stored()))
    return [*seen, *_logs()]


@pytest.mark.parametrize("odd", [False, True], ids=["seed", "odd"])
@pytest.mark.parametrize("name", list(STEPS))
def test_same_answers_rows_and_records(wdcalculator_settings_env, login, modes, name: str, odd: bool) -> None:
    steps = [*READS, *STEPS[name], *READS]
    old = _run(login, steps, odd)
    assert all(row[3] == 200 for row in old if row[:2] == PAGE), "제품 설정 화면이 열려야 견준 것이 된다"
    modes["estimate_catalog"] = "all"
    new = _run(login, steps, odd)
    for before, after in zip(old, new, strict=True):
        assert after == before


def test_the_switch_really_changes_the_code(wdcalculator_settings_env, login, modes, monkeypatch) -> None:
    """견주기가 옛 코드끼리 견준 것이 아닌지 본다."""
    monkeypatch.setattr("foms.areas.estimate_catalog.routes.products.load_products", lambda: [{"id": 5}])
    assert login.get(PRODUCTS).get_json()["products"] != [{"id": 5}]
    modes["estimate_catalog"] = "all"
    assert login.get(PRODUCTS).get_json()["products"] == [{"id": 5}]


def test_failed_save_is_told_and_not_recorded(wdcalculator_settings_env, login, modes, monkeypatch) -> None:
    """저장이 안 되면 옛 글 그대로 알리고, 고쳤다는 기록은 남기지 않는다."""
    modes["estimate_catalog"] = "all"
    monkeypatch.setattr("foms.areas.estimate_catalog.routes.products.save_products", lambda _products: False)
    db_session.query(SecurityLog).delete()
    db_session.commit()
    assert login.post(PRODUCTS, json={"name": "가"}).get_json() == {"success": False, "message": "제품 저장에 실패했습니다."}
    assert not [row for row in _logs() if "CATALOG_ITEM_SAVED" in row]


def test_each_part_of_the_page_uses_the_new_template(wdcalculator_settings_env, login, modes) -> None:
    modes["estimate_catalog"] = "all"
    page = login.get(PAGE[1]).get_data(as_text=True)
    assert "dist/estimate-catalog" in page and "js/wdcalculator/" not in page
    for name in ("initial-products", "initial-categories", "initial-notes-categories", "initial-spec-presets"):
        assert json.loads(page.split(f'id="{name}">')[1].split("</script>")[0]) is not None
