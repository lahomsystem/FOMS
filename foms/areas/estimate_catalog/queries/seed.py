"""단가표가 비어 있을 때 처음 채울 값을 파일에서 읽는다."""

import json
import logging
import os

from foms.areas.estimate_catalog.schemas.catalog import _normalize_spec_field_presets, clean_categories_data

logger = logging.getLogger("foms.api.wdcalculator.blueprint")

# 프로젝트 루트 기준 데이터 경로 (foms/api/wdcalculator/blueprint.py → repo root)
_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)
WD_CALCULATOR_DATA_PATH = os.path.join(_PROJECT_ROOT, 'data', 'products.json')
WD_ADDITIONAL_OPTIONS_PATH = os.path.join(_PROJECT_ROOT, 'data', 'additional_options.json')
WD_NOTES_CATEGORIES_PATH = os.path.join(_PROJECT_ROOT, 'data', 'notes_categories.json')
WD_SPEC_FIELD_PRESETS_PATH = os.path.join(_PROJECT_ROOT, 'data', 'spec_field_presets.json')


def _load_json_file(path, wrapper_key):
    """시드용 JSON 파일 로드"""
    try:
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f).get(wrapper_key, [])
            except UnicodeDecodeError:
                with open(path, 'r', encoding='cp949') as f:
                    return json.load(f).get(wrapper_key, [])
        return []
    except Exception:
        logger.exception("시드용 JSON 파일 로드 실패: %s", path)
        return []


def _seed_products_from_file():
    """초기 시드용 제품 목록 로드"""
    return _load_json_file(WD_CALCULATOR_DATA_PATH, 'products')


def _seed_additional_option_categories_from_file():
    """초기 시드용 추가 옵션 카테고리 로드"""
    return clean_categories_data(_load_json_file(WD_ADDITIONAL_OPTIONS_PATH, 'categories'))


def _seed_notes_categories_from_file():
    """초기 시드용 비고 카테고리 로드"""
    return clean_categories_data(_load_json_file(WD_NOTES_CATEGORIES_PATH, 'categories'))


def _seed_spec_field_presets_from_file():
    """초기 시드용 ERP 스펙 필드 프리셋 로드"""
    return _normalize_spec_field_presets(
        _load_json_file(WD_SPEC_FIELD_PRESETS_PATH, 'spec_field_presets')
    )


def _build_settings_seed():
    """WDCalculator 설정 초기값 생성"""
    return {
        'products': _seed_products_from_file(),
        'additional_options': _seed_additional_option_categories_from_file(),
        'notes_categories': _seed_notes_categories_from_file(),
        'spec_field_presets': _seed_spec_field_presets_from_file(),
    }
