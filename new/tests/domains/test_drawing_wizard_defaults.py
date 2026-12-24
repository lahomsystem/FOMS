"""도면 마법사 자동 채움 defaults 매핑 단위 테스트 (설계서 §4).

DB가 필요 없는 순수 함수 테스트: fake order(SimpleNamespace) + sd(dict) + fake user.
"""

from types import SimpleNamespace

import pytest

from foms.services import erp_mobile_order_display as _display_mod
from foms.services.drawing_wizard_defaults import (
    build_wizard_defaults,
    resolve_assignee_drew_en,
)


@pytest.fixture(autouse=True)
def _stub_manager_phone_lookup(monkeypatch):
    """담당 연락처 설정 룩업을 기본 '없음'으로 스텁한다(단위 테스트 DB I/O 차단).

    ``build_wizard_defaults`` 는 ``manager.phone`` 이 없을 때 큐 리졸버를 지연
    import해 호출한다. 기본값은 빈 문자열(매핑 없음)이며, 룩업 성공 케이스는
    개별 테스트에서 monkeypatch로 이 스텁을 덮어쓴다.
    """
    monkeypatch.setattr(
        _display_mod,
        "resolve_manager_phone_for_queue",
        lambda parties, *, manager_name="", order=None, manager_phone_map=None: "",
    )


def _order(**kwargs):
    kwargs.setdefault("erp_construction_date", None)
    kwargs.setdefault("manager_name", None)
    return SimpleNamespace(**kwargs)


def _user(name="최상용"):
    return SimpleNamespace(name=name, role="ADMIN", team="DRAWING", id=1)


def test_defaults_maps_full_structured_data():
    sd = {
        "schedule": {"construction": {"date": "2026-07-09"}},
        "parties": {
            "customer": {"name": "서으뜸", "phone": "01092639140"},
            "manager": {"name": "하우드 김성일", "phone": ""},
        },
        "site": {"address_full": "대구 희망로 24길 24"},
        "items": [
            {
                "product_name": "여단이 붙박이장",
                "color": "클린화이트",
                "width": "3500",
                "depth": "620",
                "height": "2300",
                "handle": "피닉스바 아이보리",
                "internal": "657*6",
                "misc": "멀티탭 고객 준비",
                "spec_rows": [{"spec_width": "3500"}],
            }
        ],
    }

    result = build_wizard_defaults(_order(), sd, _user("최상용"))

    assert result["construction_date"] == "7월 9일"
    assert result["customer_name"] == "서으뜸"
    assert result["phone"] == "9263-9140"
    assert result["address"] == "대구 희망로 24길 24"
    assert result["product_name"] == "여단이 붙박이장"
    assert result["color"] == "클린화이트"
    assert result["site_spec"] == "3500×620×2300"
    assert result["spec_w300"] == str(round(3500 / 300, 1))  # 11.7
    assert result["handle"] == "피닉스바 아이보리"
    assert result["drawer"] == "657*6"
    assert result["misc"] == "멀티탭 고객 준비"
    assert result["sales_manager"] == "하우드 김성일"
    assert result["manager_phone"] == "-"
    assert result["logo"] == "haud"
    assert result["drew"] == "최상용"
    assert result["page_no"] == "-"
    assert result["checks"] == {
        "d_site": False,
        "d_double": False,
        "d_order": False,
        "p_prod": False,
        "p_glass": False,
        "p_light": False,
        "p_handle": False,
        "p_etc": False,
    }


def test_defaults_blanks_consultation_placeholder():
    sd = {
        "items": [
            {
                "product_name": "가구",
                "color": "상담",
                "handle": " 상담 ",
                "internal": "상담",
                "misc": "상담",
                "option_detail": "상담",
            }
        ]
    }

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["color"] == ""
    assert result["handle"] == ""
    assert result["drawer"] == ""
    assert result["misc"] == ""


def test_defaults_all_blank_when_no_items():
    sd = {"parties": {"customer": {"name": "홍길동"}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["product_name"] == ""
    assert result["color"] == ""
    assert result["site_spec"] == ""
    assert result["spec_w300"] == ""
    assert result["handle"] == ""
    assert result["drawer"] == ""
    assert result["misc"] == ""
    assert result["customer_name"] == "홍길동"


def test_defaults_logo_lahom_only_else_haud():
    """발주사명에 '라홈' 포함 → lahom, 그 외 전부(하우드/기타/미지정) → haud."""
    lahom = build_wizard_defaults(_order(), {"parties": {"manager": {"name": "라홈 이영업"}}}, _user())
    haud = build_wizard_defaults(_order(), {"parties": {"manager": {"name": "하우드 김성일"}}}, _user())
    other = build_wizard_defaults(_order(), {"parties": {"manager": {"name": "김성일 실장"}}}, _user())
    blank = build_wizard_defaults(_order(), {"parties": {}}, _user())

    assert lahom["logo"] == "lahom"
    assert haud["logo"] == "haud"
    assert other["logo"] == "haud"
    assert blank["logo"] == "haud"


def test_defaults_logo_benissimo_when_orderer_name_contains_it():
    """발주사(parties.orderer.name)에 등록 이름(기본 목록의 '베니시모')이 있으면 orderer:benissimo.

    지점 표기(베니시모 오산 · 베니시모 오산점)도 포함한다.
    담당자명에 '라홈'이 있어도 발주사가 베니시모면 베니시모 로고가 우선한다.
    발주사가 라홈이어도 담당자명 규칙(빈 담당 → haud)은 그대로다.
    """
    branch = build_wizard_defaults(
        _order(),
        {"parties": {"orderer": {"name": "베니시모 오산"}, "manager": {"name": "한용희"}}},
        _user(),
    )
    store = build_wizard_defaults(
        _order(),
        {"parties": {"orderer": {"name": "베니시모 오산점"}, "manager": {"name": "이시영"}}},
        _user(),
    )
    exact = build_wizard_defaults(
        _order(),
        {"parties": {"orderer": {"name": "베니시모"}}},
        _user(),
    )
    beats_lahom_manager = build_wizard_defaults(
        _order(),
        {"parties": {"orderer": {"name": "베니시모 오산"}, "manager": {"name": "라홈 이영업"}}},
        _user(),
    )
    lahom_orderer_keeps_manager_rule = build_wizard_defaults(
        _order(),
        {"parties": {"orderer": {"name": "라홈"}, "manager": {"name": ""}}},
        _user(),
    )

    assert branch["logo"] == "orderer:benissimo"
    assert store["logo"] == "orderer:benissimo"
    assert exact["logo"] == "orderer:benissimo"
    assert beats_lahom_manager["logo"] == "orderer:benissimo"
    assert lahom_orderer_keeps_manager_rule["logo"] == "haud"


def test_defaults_construction_date_falls_back_to_order_column():
    sd = {"schedule": {"construction": {"date": ""}}}

    result = build_wizard_defaults(_order(erp_construction_date="2026-09-10"), sd, _user())

    assert result["construction_date"] == "9월 10일"


def test_defaults_construction_date_joins_multiple_comma_items():
    sd = {"schedule": {"construction": {"date": "2026-07-09, 2026-07-10"}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["construction_date"] == "7월 9일, 7월 10일"


def test_defaults_site_spec_falls_back_to_spec_text_when_dims_missing():
    sd = {"items": [{"spec": "현장 실측 예정"}]}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["site_spec"] == "현장 실측 예정"


def test_defaults_sales_manager_falls_back_to_order_manager_name():
    result = build_wizard_defaults(_order(manager_name="박실장"), {"parties": {}}, _user())

    assert result["sales_manager"] == "박실장"


def test_defaults_product_name_joins_nonempty_only():
    sd = {"items": [{"product_name": "장A"}, {"product_name": ""}, {"product_name": "장B"}]}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["product_name"] == "장A / 장B"


def test_defaults_item_index_none_joins_all_names():
    """item_index 미지정(None, 집계 모드)이면 모든 제품명을 조인한다(기존 동작 유지)."""
    sd = {"items": [{"product_name": "장A"}, {"product_name": "장B"}]}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["product_name"] == "장A / 장B"


def test_defaults_item_index_selects_single_product():
    """item_index 지정 시 그 제품 한 건만 기준(product_name도 그 제품명만, 종속 필드도 해당 item)."""
    sd = {
        "items": [
            {"product_name": "장A", "color": "화이트", "handle": "핸들A"},
            {
                "product_name": "장B",
                "color": "블랙",
                "handle": "핸들B",
                "width": "100",
                "depth": "200",
                "height": "300",
            },
        ]
    }

    result = build_wizard_defaults(_order(), sd, _user(), item_index=1)

    assert result["product_name"] == "장B"
    assert result["color"] == "블랙"
    assert result["handle"] == "핸들B"
    assert result["site_spec"] == "100×200×300"
    assert result["page_no"] == "2"  # 제품 번호(1-base) 자동 넘버링


def test_defaults_page_no_auto_numbers_by_product_index():
    """page_no는 제품 시트(item_index 지정)면 번호(1-base), 집계면 '-'."""
    sd = {"items": [{"product_name": "A"}, {"product_name": "B"}, {"product_name": "C"}]}
    assert build_wizard_defaults(_order(), sd, _user())["page_no"] == "-"
    assert build_wizard_defaults(_order(), sd, _user(), item_index=0)["page_no"] == "1"
    assert build_wizard_defaults(_order(), sd, _user(), item_index=2)["page_no"] == "3"


def test_defaults_page_no_dash_when_single_product():
    """제품이 1개뿐인 주문은 제품 시트여도 page_no 가 '-'."""
    sd = {"items": [{"product_name": "A"}]}
    assert build_wizard_defaults(_order(), sd, _user(), item_index=0)["page_no"] == "-"


def test_defaults_item_index_out_of_range_falls_back_to_first():
    """범위를 벗어난 item_index는 items[0]으로 폴백하되, 단일 제품 모드(조인 안 함)를 유지한다."""
    sd = {"items": [{"product_name": "장A", "color": "화이트"}, {"product_name": "장B"}]}

    result = build_wizard_defaults(_order(), sd, _user(), item_index=99)

    assert result["product_name"] == "장A"
    assert result["color"] == "화이트"


def test_defaults_phone_blank_when_missing():
    sd = {"parties": {"customer": {"name": "홍길동"}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["phone"] == ""


def test_defaults_manager_phone_uses_structured_phone_stripping_010():
    """parties.manager.phone가 있으면 그 값을 '010' 제거 포맷으로 쓴다(룩업 생략)."""
    sd = {"parties": {"manager": {"name": "하우드 김성일", "phone": "01011112222"}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["manager_phone"] == "1111-2222"


def test_defaults_manager_phone_falls_back_to_queue_lookup(monkeypatch):
    """manager.phone가 없으면 큐 리졸버 룩업값을 '010' 제거 포맷으로 쓴다."""
    monkeypatch.setattr(
        _display_mod,
        "resolve_manager_phone_for_queue",
        lambda parties, *, manager_name="", order=None, manager_phone_map=None: "01033334444",
    )
    sd = {"parties": {"manager": {"name": "하우드 김성일", "phone": ""}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["manager_phone"] == "3333-4444"


def test_defaults_manager_phone_dash_when_no_phone_and_no_lookup():
    """manager.phone도 룩업도 없으면 '-'를 유지한다(스텁 기본값 = 빈 문자열)."""
    sd = {"parties": {"manager": {"name": "하우드 김성일", "phone": ""}}}

    result = build_wizard_defaults(_order(), sd, _user())

    assert result["manager_phone"] == "-"


def test_defaults_drew_blank_when_no_user():
    result = build_wizard_defaults(_order(), {}, None)

    assert result["drew"] == ""
    assert result["manager_phone"] == "-"


def _patch_drawing_manager_en(monkeypatch, en_map):
    """설정 로더를 monkeypatch해 ``drawing_manager_en`` 매핑만 주입한다 (DB I/O 차단)."""
    from foms.services import drawing_wizard_defaults as mod

    monkeypatch.setattr(
        mod, "load_erp_shipment_settings", lambda: {"drawing_manager_en": en_map}
    )


def test_defaults_drew_maps_assignee_korean_to_english(monkeypatch):
    """도면 담당자 한글명이 설정 영문명으로 매핑되면 DREW는 영문명이 된다."""
    _patch_drawing_manager_en(monkeypatch, {"김한비": "KIM HANBI"})
    sd = {"drawing_assignees": [{"id": 7, "name": "김한비"}]}

    result = build_wizard_defaults(_order(), sd, _user("최상용"))

    assert result["drew"] == "KIM HANBI"


def test_defaults_drew_falls_back_to_korean_when_no_english_mapping(monkeypatch):
    """영문 매핑이 없으면 담당자 한글명으로 폴백한다(현재 사용자명 아님)."""
    _patch_drawing_manager_en(monkeypatch, {})
    sd = {"drawing_assignees": [{"id": 7, "name": "김한비"}]}

    result = build_wizard_defaults(_order(), sd, _user("최상용"))

    assert result["drew"] == "김한비"


def test_defaults_drew_falls_back_to_current_user_when_no_assignee(monkeypatch):
    """도면 담당자 미지정이면 current_user.name으로 폴백하고 설정 로더는 호출하지 않는다."""
    from foms.services import drawing_wizard_defaults as mod

    def _boom():
        raise AssertionError("담당자 미지정 시 설정 로더를 호출하면 안 된다")

    monkeypatch.setattr(mod, "load_erp_shipment_settings", _boom)

    result = build_wizard_defaults(_order(), {}, _user("최상용"))

    assert result["drew"] == "최상용"


def test_resolve_assignee_drew_en_returns_english_when_mapping_exists(monkeypatch):
    """담당자 지정 + 영문 매핑 성공 → 영문명 반환."""
    _patch_drawing_manager_en(monkeypatch, {"김한비": "KIM HANBI"})
    sd = {"drawing_assignees": [{"id": 7, "name": "김한비"}]}

    assert resolve_assignee_drew_en(sd) == "KIM HANBI"


def test_resolve_assignee_drew_en_blank_when_no_mapping(monkeypatch):
    """담당자 지정됐어도 영문 매핑이 없으면 빈 문자열(한글명 폴백 안 함)."""
    _patch_drawing_manager_en(monkeypatch, {})
    sd = {"drawing_assignees": [{"id": 7, "name": "김한비"}]}

    assert resolve_assignee_drew_en(sd) == ""


def test_resolve_assignee_drew_en_blank_when_no_assignee(monkeypatch):
    """담당자 미지정이면 빈 문자열이며 설정 로더는 호출하지 않는다."""
    from foms.services import drawing_wizard_defaults as mod

    def _boom():
        raise AssertionError("담당자 미지정 시 설정 로더를 호출하면 안 된다")

    monkeypatch.setattr(mod, "load_erp_shipment_settings", _boom)

    assert resolve_assignee_drew_en({}) == ""


def test_wizard_wires_benissimo_logo_asset():
    """도면 마법사가 옛 베니시모 로고 파일·렌더 분기와 등록 발주사 버튼 자리를 함께 가진다."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    js = (root / "static/js/drawing/wizard.js").read_text(encoding="utf-8")
    html = (root / "templates/drawing/wizard.html").read_text(encoding="utf-8")

    assert (root / "static/images/benissimo-logo.png").is_file()
    assert "/static/images/benissimo-logo.png" in js
    # 옛 저장값 'benissimo' 는 계속 그리고, 새 값은 등록 발주사 'orderer:<id>' 로 그린다(버튼은 서버 logo_options 로 동적).
    assert "isOrdererLogo(d.logo) && isAutoLogoValue(base.logo)" in js
    assert "/api/erp/orderer-logos/" in js
    assert 'data-logo="benissimo"' not in html
    assert 'id="dws-logo-popup-orderers"' in html
