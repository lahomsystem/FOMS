"""도면 담당 전화 — 출고 설정 도면담당자에 전화번호 칸, 시공팀 폰 세부 창에서 도면 담당 이름을 누르면 전화(사장님 2026-12-21).

전화는 있을 때만 칸을 둔다(옛 저장값 · 번호 없는 사람은 그대로). 이름 · 번호는 지어낸 것.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from foms.services import shipment_reference as ref
from foms.web.shipment import phone_sheet

_SHEET = Path(__file__).resolve().parents[2] / "templates/shipment/partials/shipment_phone_sheet.html"
_SETTINGS = Path(__file__).resolve().parents[2] / "templates/shipment/partials/settings_body.html"


def test_저장_검증은_전화를_남기고_빈_전화는_칸을_안_둔다() -> None:
    got = ref._validate_drawing_managers([
        {"name": "가짜도면", "english_name": "FAKE", "phone": " 010-1111-2222 "},
        {"name": "가짜도면2", "english_name": "", "phone": ""},
    ])
    assert got == [{"name": "가짜도면", "english_name": "FAKE", "phone": "010-1111-2222"},
                   {"name": "가짜도면2", "english_name": ""}]


def test_전화가_50자를_넘으면_거절() -> None:
    with pytest.raises(ref.ShipmentReferenceSchemaError):
        ref._validate_drawing_managers([{"name": "가짜도면", "phone": "1" * 51}])


def test_읽기_모양에_도면_담당_전화_사전이_생긴다() -> None:
    shaped = ref.project_to_legacy_shape({"drawing_managers": [
        {"name": "가짜도면", "english_name": "FAKE", "phone": "010-1111-2222"},
        {"name": "가짜도면2", "english_name": ""},  # 대조군 — 번호 없는 사람
    ]})
    assert shaped["drawing_manager"] == ["가짜도면", "가짜도면2"]
    assert shaped["drawing_manager_phone"] == {"가짜도면": "010-1111-2222"}


def test_옛_저장값도_빈_전화_사전() -> None:
    shaped = ref.project_to_legacy_shape({"drawing_manager": ["가짜도면"], "drawing_manager_en": {}})
    assert shaped["drawing_manager_phone"] == {}


def test_폰_세부_창_전화는_숫자만(monkeypatch) -> None:
    monkeypatch.setattr(phone_sheet, "load_erp_shipment_settings",
                        lambda: {"drawing_manager_phone": {"가짜도면": "010-1111-2222", "가짜빈": "-"}})
    assert phone_sheet._drawing_tels() == {"가짜도면": "01011112222"}


def _doc_line() -> str:
    return next(ln for ln in _SHEET.read_text(encoding="utf-8").splitlines() if "<span>도면<b>" in ln)


def test_도면_담당_이름을_누르면_전화_번호_없으면_글자만(app) -> None:
    tpl = app.jinja_env.from_string(_doc_line())
    html = tpl.render(_p={"drawing_managers": ["가짜도면", "가짜도면2"], "drawing_tels": {"가짜도면": "01011112222"}})
    assert '<a href="tel:01011112222">가짜도면</a>' in html
    assert "가짜도면2" in html and "tel:" not in html.split("가짜도면</a>")[1]
    assert ">-<" not in html
    empty = tpl.render(_p={"drawing_managers": [], "drawing_tels": {}})
    assert "<b>-</b>" in empty


def test_출고_설정_도면담당자_줄에_전화번호_칸() -> None:
    src = _SETTINGS.read_text(encoding="utf-8")
    assert src.count("setting-dm-phone") == 3  # 저장된 줄 · 새 줄 · 저장할 때 읽기
    assert "phone: dmPhoneInp ? dmPhoneInp.value.trim() : ''" in src
