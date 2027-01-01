"""단가표를 계산기 DB 에서 읽고 쓴다. 단가표는 한 줄이고, 제품 · 옵션 · 비고 · 규격 값이 그 줄의 칸 하나씩이다."""
from __future__ import annotations

import copy
import logging
from dataclasses import dataclass
from typing import Any, Callable

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from foms.areas.estimate_catalog.queries.seed import seed_notes, seed_options, seed_products, seed_spec_field_presets
from foms.areas.estimate_catalog.schemas.catalog import clean_categories_data, normalize_spec_field_presets
from foms.core.cache import cache_name
from foms.core.db import get_estimate_db
from wdcalculator_models import WDCalculatorProductSettings

logger = logging.getLogger("foms.api.wdcalculator.blueprint")
_ROW_ID = 1


@dataclass(frozen=True)
class _Column:
    """단가표의 칸 하나. `clean` 은 읽을 때와 저장할 때 모두 거친다."""

    name: str
    clean: Callable[[Any], Any]
    seed: Callable[[], Any]
    load_failed: str
    save_failed: str


def _copied(products: Any) -> Any:
    return [] if products is None else copy.deepcopy(products)


_PRODUCTS = _Column("products", _copied, seed_products, "제품 데이터 로드 실패", "제품 데이터 저장 실패")
_OPTIONS = _Column("additional_options", clean_categories_data, seed_options,
                   "추가 옵션 카테고리 로드 실패", "추가 옵션 카테고리 저장 실패")
_NOTES = _Column("notes_categories", clean_categories_data, seed_notes, "비고 카테고리 로드 실패", "비고 카테고리 저장 실패")
_PRESETS = _Column("spec_field_presets", normalize_spec_field_presets, seed_spec_field_presets,
                   "규격 필드 프리셋 로드 실패", "스펙 필드 프리셋 저장 실패")


def load_products() -> list[dict[str, Any]]:
    """제품 목록."""
    return _load(_PRODUCTS)


def save_products(products: list[dict[str, Any]] | None) -> bool:
    """제품 목록을 통째로 저장한다. 저장하지 못하면 거짓이다."""
    return _save(_PRODUCTS, products)


def load_additional_option_categories() -> list[dict[str, Any]]:
    """추가 옵션 묶음."""
    return _load(_OPTIONS)


def save_additional_option_categories(categories: list[dict[str, Any]] | None) -> bool:
    """추가 옵션 묶음을 통째로 저장한다. 저장하지 못하면 거짓이다."""
    return _save(_OPTIONS, categories)


def load_notes_categories() -> list[dict[str, Any]]:
    """비고 묶음."""
    return _load(_NOTES)


def save_notes_categories(categories: list[dict[str, Any]] | None) -> bool:
    """비고 묶음을 통째로 저장한다. 저장하지 못하면 거짓이다."""
    return _save(_NOTES, categories)


def load_spec_field_presets() -> dict[str, list[dict[str, Any]]]:
    """규격 칸마다 미리 넣어 둔 값."""
    return _load(_PRESETS)


def save_spec_field_presets(presets: dict[str, Any] | None) -> bool:
    """규격 값을 통째로 저장한다. 저장하지 못하면 거짓이다."""
    return _save(_PRESETS, presets)


def lock_catalog() -> None:
    """설정 줄을 잠그고 새로 읽는다. 목록을 읽어 한 건만 고쳐 통째로 다시 쓰는 요청이 읽기 전에 부른다.

    커밋하거나 요청이 끝나면 풀린다. 줄이 아직 없으면 이름으로 잠그고, 기다리는 사이에 생겼는지 다시 본다.
    """
    session = get_estimate_db()
    row = session.query(WDCalculatorProductSettings).filter(
        WDCalculatorProductSettings.id == _ROW_ID).populate_existing().with_for_update()
    if row.first() is None and session.get_bind().dialect.name == "postgresql":
        # 옛 코드와 같은 이름이라 옛 · 새 코드가 섞여 돌아도 서로 기다린다.
        session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": cache_name("wdc", "product_settings")})
        row.first()


def _load(column: _Column) -> Any:
    """DB 를 못 읽어도 화면은 떠야 하므로 빈 값을 준다."""
    try:
        row = _row()
        value = getattr(row, column.name) if row else None
        return column.seed() if value is None else column.clean(value)
    except Exception:
        logger.exception(column.load_failed)
        return column.clean(None)


def _save(column: _Column, value: Any) -> bool:
    session = get_estimate_db()
    try:
        _write(column, value)
        try:
            session.commit()
        except IntegrityError:
            # 둘이 함께 첫 줄을 만들었다. 먼저 만든 줄에 다시 적는다.
            session.rollback()
            if not _row():
                raise
            _write(column, value)
            session.commit()
        return True
    except Exception:
        session.rollback()
        logger.exception(column.save_failed)
        return False


def _write(column: _Column, value: Any) -> None:
    """한 칸을 적는다. 아직 비어 있는 다른 칸은 처음 값으로 채운다."""
    row = _row()
    if not row:
        row = WDCalculatorProductSettings(id=_ROW_ID)
        get_estimate_db().add(row)
    for other in (_PRODUCTS, _OPTIONS, _NOTES, _PRESETS):
        if getattr(row, other.name) is None:
            setattr(row, other.name, other.seed())
    setattr(row, column.name, column.clean(value))


def _row() -> WDCalculatorProductSettings | None:
    return get_estimate_db().query(WDCalculatorProductSettings).filter(WDCalculatorProductSettings.id == _ROW_ID).first()
