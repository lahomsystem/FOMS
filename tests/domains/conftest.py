"""Domain-test fixtures shared across WDCalculator domain tests."""

import json

import pytest

import foms.api.wdcalculator.blueprint as wd_module
from wdcalculator_db import init_wdcalculator_db, wd_calculator_session
from wdcalculator_models import Estimate, EstimateHistory, EstimateOrderMatch, WDCalculatorProductSettings


@pytest.fixture(autouse=True)
def _no_cs_memo_verify_sleep(monkeypatch):
    """CS 초안 메모 다시 읽기의 기다림(``memo.VERIFY_RETRY_WAITS``)을 시험에서는 건너뛴다(부른 초만 남긴다)."""
    from tests.support.assistant_paths import memo

    waits = []
    monkeypatch.setattr(memo, "_sleep", waits.append)
    return waits


@pytest.fixture(autouse=True)
def _clear_as_tab_access_cache():
    """AS 탭 문 기억(사람 id 마다 60초)이 시험 사이에 새지 않게 — 시험마다 DB 가 새로라 id 가 겹친다."""
    from foms.services.construction import as_tab_access

    as_tab_access.clear_cache()
    yield
    as_tab_access.clear_cache()


@pytest.fixture(autouse=True)
def _fresh_production_area(request, monkeypatch):
    """생산 묶음 시험마다 새 코드의 막힘 저장을 비우고, 스위치 값은 막 읽은 것으로 둔다.

    시험마다 DB 가 새로라 주문 번호가 겹친다. 스위치는 3초마다 다시 읽혀 쿼리 수를 세는 시험에 하나가 끼어들 수 있다.
    """
    if not request.node.path.name.startswith(("test_production_", "test_packing_", "test_remake_")):
        return
    from foms.areas.production_base.service import sync_blocks
    from foms.platform import area_switch

    sync_blocks._memo.forget_company()
    monkeypatch.setattr(area_switch, "_remembered", area_switch._remembered)
    area_switch.pretend({})


def _write_json(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def wdcalculator_settings_env(app, tmp_path, monkeypatch):
    """Use temp seed files and isolated WDCalculator tables."""
    products_path = tmp_path / "products.json"
    additional_path = tmp_path / "additional_options.json"
    notes_path = tmp_path / "notes_categories.json"
    spec_presets_path = tmp_path / "spec_field_presets.json"

    _write_json(
        products_path,
        {
            "products": [
                {
                    "id": 1,
                    "name": "Seed Product",
                    "pricing_type": "30cm",
                    "additional_options": [],
                    "coupon_type": "percentage",
                    "coupon_value": 0,
                    "price_30cm": 1000,
                    "price_1cm": 10,
                }
            ]
        },
    )
    _write_json(
        additional_path,
        {
            "categories": [
                {
                    "id": 1,
                    "name": "기본 옵션",
                    "options": [
                        {
                            "id": 1000,
                            "name": "기본 추가옵션",
                            "price": 5000,
                        }
                    ],
                }
            ]
        },
    )
    _write_json(
        notes_path,
        {
            "categories": [
                {
                    "id": 1,
                    "name": "기본 비고",
                    "options": [
                        {
                            "id": 1000,
                            "name": "기본 비고 문구",
                            "price": 0,
                        }
                    ],
                }
            ]
        },
    )

    _write_json(
        spec_presets_path,
        {
            "spec_field_presets": {
                "color": [{"id": 1, "name": "화이트"}],
                "handle": [{"id": 1, "name": "히든손잡이"}],
                "internal": [{"id": 1, "name": "기본"}],
                "misc": [{"id": 1, "name": "주방"}],
            }
        },
    )

    monkeypatch.setattr(wd_module, "WD_CALCULATOR_DATA_PATH", str(products_path))
    monkeypatch.setattr(wd_module, "WD_ADDITIONAL_OPTIONS_PATH", str(additional_path))
    monkeypatch.setattr(wd_module, "WD_NOTES_CATEGORIES_PATH", str(notes_path))
    monkeypatch.setattr(wd_module, "WD_SPEC_FIELD_PRESETS_PATH", str(spec_presets_path))
    # 새 코드는 같은 이름의 파일을 데이터 폴더에서 찾는다.
    monkeypatch.setattr("foms.areas.estimate_catalog.queries.seed.data_file", lambda name: tmp_path / name)

    init_wdcalculator_db()
    wd_calculator_session.query(EstimateOrderMatch).delete()
    wd_calculator_session.query(EstimateHistory).delete()
    wd_calculator_session.query(Estimate).delete()
    wd_calculator_session.query(WDCalculatorProductSettings).delete()
    wd_calculator_session.commit()

    yield {
        "products_path": products_path,
        "additional_path": additional_path,
        "notes_path": notes_path,
        "spec_presets_path": spec_presets_path,
    }

    wd_calculator_session.rollback()
    wd_calculator_session.query(EstimateOrderMatch).delete()
    wd_calculator_session.query(EstimateHistory).delete()
    wd_calculator_session.query(Estimate).delete()
    wd_calculator_session.query(WDCalculatorProductSettings).delete()
    wd_calculator_session.commit()
    wd_calculator_session.remove()
