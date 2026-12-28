"""요청 밖(워커)에서 단가표를 읽는다."""

from __future__ import annotations

import copy
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from foms.core.settings import data_file
from foms.services.wdcalculator.pricing import BRAND_LAHOM, product_brand
from wdcalculator_db import wd_calculator_engine
from wdcalculator_models import WDCalculatorProductSettings

logger = logging.getLogger("foms.services.wdcalculator.catalog")
__all__ = ["Catalog", "read_catalog"]
SEED_PRODUCTS_PATH = data_file("products.json")
SEED_OPTIONS_PATH = data_file("additional_options.json")


@dataclass(frozen=True)
class Catalog:
    """계산기 설정 묶음(읽기 전용 사본). ``from_seed`` 면 계산기 설정 줄이 없어 처음 채우기 파일을 읽었다."""

    products: tuple[dict[str, Any], ...]
    option_categories: tuple[dict[str, Any], ...]
    from_seed: bool = False

    def products_of(self, brand: str = BRAND_LAHOM) -> tuple[dict[str, Any], ...]:
        """그 브랜드 제품(목록 순서) — 브랜드 칸, 없으면 이름으로 가른다(:func:`.pricing.product_brand`)."""
        return tuple(p for p in self.products if isinstance(p, dict) and product_brand(p) == brand)


def _seed(path: Path, key: str) -> list[Any]:
    """처음 채우기 파일의 목록(못 읽으면 빈 목록)."""
    try:
        with path.open(encoding="utf-8") as handle:
            value = json.load(handle).get(key, [])
    except (OSError, ValueError, AttributeError):
        logger.warning("[계산기 설정] 처음 채우기 파일을 못 읽었다 path=%s", path.name)
        return []
    return value if isinstance(value, list) else []


def read_catalog(session: Any = None) -> Catalog:
    """계산기 설정을 읽는다(쓰지 않는다). ``session`` 을 안 주면 짧은 세션을 열어 읽고 닫는다.

    Raises:
        SQLAlchemyError: 계산기 DB 를 못 읽음 — 부르는 쪽은 견적 계산을 넣지 않는다(예전 그대로).
    """
    own = session is None
    session = Session(bind=wd_calculator_engine) if own else session
    try:
        row = session.get(WDCalculatorProductSettings, 1)
        products = copy.deepcopy(row.products) if row is not None and row.products is not None else None
        options = (copy.deepcopy(row.additional_options)
                   if row is not None and row.additional_options is not None else None)
    finally:
        if own:
            session.close()
    from_seed = products is None
    if products is None:
        products = _seed(SEED_PRODUCTS_PATH, "products")
    if options is None:
        options = _seed(SEED_OPTIONS_PATH, "categories")
    return Catalog(tuple(p for p in products if isinstance(p, dict)),
                   tuple(c for c in options if isinstance(c, dict)), from_seed)
