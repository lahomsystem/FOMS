"""단가표 한 줄을 계산기 DB 에서 읽고 쓴다."""

import logging

from sqlalchemy.exc import IntegrityError

from foms.areas.estimate_catalog.queries.seed import (
    _build_settings_seed,
    _seed_additional_option_categories_from_file,
    _seed_notes_categories_from_file,
    _seed_products_from_file,
    _seed_spec_field_presets_from_file,
)
from foms.areas.estimate_catalog.schemas.catalog import (
    _deepcopy_json,
    _normalize_spec_field_presets,
    clean_categories_data,
)
from wdcalculator_db import get_wdcalculator_db
from wdcalculator_models import WDCalculatorProductSettings

logger = logging.getLogger("foms.api.wdcalculator.blueprint")


def _get_product_settings(db=None):
    """저장된 WDCalculator 설정 싱글턴 조회"""
    session = db or get_wdcalculator_db()
    return session.query(WDCalculatorProductSettings).filter(WDCalculatorProductSettings.id == 1).first()


def _build_settings_record():
    """초기 시드 기반 설정 레코드 생성"""
    seed = _build_settings_seed()
    return WDCalculatorProductSettings(
        id=1,
        products=seed['products'],
        additional_options=seed['additional_options'],
        notes_categories=seed['notes_categories'],
        spec_field_presets=seed['spec_field_presets'],
    )


def _populate_missing_settings_fields(settings):
    """부분 레코드의 누락 필드를 시드로 보강"""
    seed = _build_settings_seed()
    if settings.products is None:
        settings.products = seed['products']
    if settings.additional_options is None:
        settings.additional_options = seed['additional_options']
    if settings.notes_categories is None:
        settings.notes_categories = seed['notes_categories']
    if getattr(settings, 'spec_field_presets', None) is None:
        settings.spec_field_presets = seed['spec_field_presets']


def load_additional_option_categories():
    """추가 옵션 카테고리 데이터를 DB에서 로드"""
    try:
        settings = _get_product_settings()
        if not settings or settings.additional_options is None:
            return _seed_additional_option_categories_from_file()
        return clean_categories_data(_deepcopy_json(settings.additional_options, []))
    except Exception:
        logger.exception("추가 옵션 카테고리 로드 실패")
        return []


def save_additional_option_categories(categories):
    """추가 옵션 카테고리 데이터를 DB에 저장"""
    try:
        session = get_wdcalculator_db()
        settings = _get_product_settings(session)
        if not settings:
            settings = _build_settings_record()
            session.add(settings)
        _populate_missing_settings_fields(settings)
        settings.additional_options = clean_categories_data(categories or [])
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            settings = _get_product_settings(session)
            if not settings:
                raise
            _populate_missing_settings_fields(settings)
            settings.additional_options = clean_categories_data(categories or [])
            session.commit()
        return True
    except Exception:
        session = get_wdcalculator_db()
        session.rollback()
        logger.exception("추가 옵션 카테고리 저장 실패")
        return False


def load_notes_categories():
    """비고 카테고리 데이터를 DB에서 로드"""
    try:
        settings = _get_product_settings()
        if not settings or settings.notes_categories is None:
            return _seed_notes_categories_from_file()
        return clean_categories_data(_deepcopy_json(settings.notes_categories, []))
    except Exception:
        logger.exception("비고 카테고리 로드 실패")
        return []


def save_notes_categories(categories):
    """비고 카테고리 데이터를 DB에 저장"""
    try:
        session = get_wdcalculator_db()
        settings = _get_product_settings(session)
        if not settings:
            settings = _build_settings_record()
            session.add(settings)
        _populate_missing_settings_fields(settings)
        settings.notes_categories = clean_categories_data(categories or [])
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            settings = _get_product_settings(session)
            if not settings:
                raise
            _populate_missing_settings_fields(settings)
            settings.notes_categories = clean_categories_data(categories or [])
            session.commit()
        return True
    except Exception:
        session = get_wdcalculator_db()
        session.rollback()
        logger.exception("비고 카테고리 저장 실패")
        return False


def load_products():
    """제품 데이터를 DB에서 로드"""
    try:
        settings = _get_product_settings()
        if not settings or settings.products is None:
            return _seed_products_from_file()
        return _deepcopy_json(settings.products, [])
    except Exception:
        logger.exception("제품 데이터 로드 실패")
        return []


def save_products(products):
    """제품 데이터를 DB에 저장"""
    try:
        session = get_wdcalculator_db()
        settings = _get_product_settings(session)
        if not settings:
            settings = _build_settings_record()
            session.add(settings)
        _populate_missing_settings_fields(settings)
        settings.products = _deepcopy_json(products, [])
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            settings = _get_product_settings(session)
            if not settings:
                raise
            _populate_missing_settings_fields(settings)
            settings.products = _deepcopy_json(products, [])
            session.commit()
        return True
    except Exception:
        session = get_wdcalculator_db()
        session.rollback()
        logger.exception("제품 데이터 저장 실패")
        return False


def load_spec_field_presets():
    """ERP 스펙 필드 프리셋을 DB에서 로드 (없으면 시드 반환)"""
    try:
        settings = _get_product_settings()
        if not settings or getattr(settings, 'spec_field_presets', None) is None:
            return _seed_spec_field_presets_from_file()
        return _normalize_spec_field_presets(_deepcopy_json(settings.spec_field_presets, {}))
    except Exception:
        logger.exception("규격 필드 프리셋 로드 실패")
        return _normalize_spec_field_presets({})


def save_spec_field_presets(presets):
    """ERP 스펙 필드 프리셋을 DB에 저장"""
    try:
        session = get_wdcalculator_db()
        settings = _get_product_settings(session)
        if not settings:
            settings = _build_settings_record()
            session.add(settings)
        _populate_missing_settings_fields(settings)
        settings.spec_field_presets = _normalize_spec_field_presets(presets or {})
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            settings = _get_product_settings(session)
            if not settings:
                raise
            _populate_missing_settings_fields(settings)
            settings.spec_field_presets = _normalize_spec_field_presets(presets or {})
            session.commit()
        return True
    except Exception:
        session = get_wdcalculator_db()
        session.rollback()
        logger.exception("스펙 필드 프리셋 저장 실패")
        return False
