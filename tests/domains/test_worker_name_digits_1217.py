"""시공자 이름 끝에 붙은 숫자 막기(사장님 2026-12-17 "숫자 붙은 이름 막아").

운영 #5960 의 시공자가 '고동일145 · 장동준23' 으로 적혀 두 분 '내 일정'에서 빠졌다. 저장하는 길 세 곳
(주문 화면 · 한 칸 저장 = normalize_construction_workers, 출고 화면 · 품목 시공자 = writer, 출고 설정 시공자 목록)
모두 끝 숫자를 떼고 저장한다.
"""

from __future__ import annotations

from foms.services.orders.structured_data_readers import normalize_construction_workers, strip_worker_name_digits
from foms.services.shipment.writer import build_shipment_settings_patch, normalize_item_workers_payload
from foms.services.shipment_reference import _validate_construction_workers


def test_strip_trailing_digits() -> None:
    assert strip_worker_name_digits("고동일145") == "고동일"
    assert strip_worker_name_digits("장동준 23") == "장동준"
    assert strip_worker_name_digits("EFFEX2") == "EFFEX"
    # 대조군 — 숫자 없는 이름 · 괄호 이름 · 가운데 숫자는 그대로
    assert strip_worker_name_digits("고동일") == "고동일"
    assert strip_worker_name_digits("외주시공(별도)") == "외주시공(별도)"
    assert strip_worker_name_digits("1팀김") == "1팀김"


def test_order_form_and_single_field_save_strip_digits() -> None:
    assert normalize_construction_workers("장동준23, 고동일145") == ["장동준", "고동일"]
    assert normalize_construction_workers(["고동일145", "고동일"]) == ["고동일"]  # 떼고 나면 같은 사람 — 한 번만
    assert normalize_construction_workers(["김대수", "양산지사"]) == ["김대수", "양산지사"]  # 대조군


def test_shipment_screen_and_item_workers_strip_digits() -> None:
    assert build_shipment_settings_patch({"construction_workers": ["장동준23", "고동일145"]})["construction_workers"] == ["장동준", "고동일"]
    assert normalize_item_workers_payload({"a1": ["고동일145"]}) == {"a1": ["고동일"]}
    assert build_shipment_settings_patch({"construction_workers": ["김대수"]})["construction_workers"] == ["김대수"]  # 대조군


def test_settings_worker_list_strips_digits() -> None:
    out = _validate_construction_workers([{"name": "고동일145"}, "장동준23", {"name": "김대수"}])
    assert [w["name"] for w in out] == ["고동일", "장동준", "김대수"]
