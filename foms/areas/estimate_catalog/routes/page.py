"""제품 설정 화면의 주소."""
from __future__ import annotations

from typing import Any

from flask import render_template

from foms.areas.estimate_catalog.queries.settings import load_products, load_spec_field_presets
from foms.areas.estimate_catalog.service.display_order import name_key
from foms.areas.estimate_catalog.service.for_screens import notes_in_order, options_in_order
from foms.core.auth import login_required
from foms.core.company import current_company


@login_required
def wdcalculator_product_settings() -> str:
    """제품 설정 화면."""
    return render_template(
        "estimate_catalog/page.html",
        products=sorted(load_products() or [], key=_product_order),
        categories=options_in_order(),
        notes_categories=notes_in_order(),
        company=current_company(),
        spec_field_presets=load_spec_field_presets(),
    )


def _product_order(product: dict[str, Any] | None) -> tuple[Any, ...]:
    """분류, 그다음 이름 차례. 분류가 없는 제품은 맨 뒤에 둔다."""
    values = product or {}
    category = str(values.get("category") or "").strip()
    return category == "", name_key(category), name_key(values.get("name"))


NEW_VIEWS = {"wdcalculator.wdcalculator_product_settings": wdcalculator_product_settings}
