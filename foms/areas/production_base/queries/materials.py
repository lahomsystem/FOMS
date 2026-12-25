"""자재 이름이 겹치는지 보고, 마지막으로 고친 사람과 주문마다 쓴 자재를 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import Numeric, String, cast, func, null, select
from sqlalchemy.orm import Session

from models import ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse


def norm_name(name: Any) -> str:
    """이름이 겹치는지 견줄 글 — 띄어쓰기와 대소문자를 없앤다. DB 색인(소문자로 바꾸고 공백을 뺀 이름)과 뜻이 같아야 한다."""
    return "".join(str(name or "").split()).lower()


def _name_taken(db: Session, name: str, *, except_id: Optional[int] = None) -> Optional[ProductionMaterial]:
    """켜진 자재 가운데 이름이 같은(띄어쓰기 · 대소문자 무시) 줄. 목록이 작아 파이썬에서 견준다."""
    key = norm_name(name)
    query = db.query(ProductionMaterial).filter(ProductionMaterial.active.is_(True))
    if except_id is not None:
        query = query.filter(ProductionMaterial.id != except_id)
    return next((row for row in query.all() if norm_name(row.name) == key), None)


def _last_writers(db: Session, pairs: list[tuple[Any, str]]) -> dict[tuple[str, str], Optional[str]]:
    """이름 · 단위마다 가장 나중에 고친 줄의 적은 사람 이름. 묶음이 없으면 쿼리하지 않는다."""
    wanted = {(str(name).strip().lower(), unit) for name, unit in pairs}
    if not wanted:
        return {}
    key = func.lower(func.trim(ProductionMaterialUse.material_name))
    rows = (db.query(key, ProductionMaterialUse.unit, ProductionMaterialUse.updated_by_name)
            .filter(ProductionMaterialUse.material_id.is_(None), key.in_([k for k, _ in wanted]))
            .order_by(ProductionMaterialUse.updated_at.asc(), ProductionMaterialUse.id.asc()).all())
    out: dict[tuple[str, str], Optional[str]] = {}
    for name, unit, who in rows:  # 오래된 줄부터 덮어써서 마지막 줄의 이름이 남는다
        if (name, unit) in wanted:
            out[(name, unit)] = who
    return out


def used_and_none_rows(db: Session, order_ids: list[int]) -> list[Any]:
    """주문들의 자재 기록과 '자재 없음' 표시를 한 번에 읽는다 — ``(주문, 도면 열쇠, 이름, 종류, 단위, 수량 합)``.

    '자재 없음' 표시 줄은 이름부터 뒤가 모두 비어 있다.
    """
    use, none = ProductionMaterialUse, ProductionMaterialNone
    uses = (select(use.order_id, use.drawing_ident, use.material_name, use.category, use.unit, func.sum(use.qty))
            .where(use.order_id.in_(order_ids))
            .group_by(use.order_id, use.drawing_ident, use.material_name, use.category, use.unit))
    marks = (select(none.order_id, none.drawing_ident, cast(null(), String(40)), cast(null(), String(16)), cast(null(), String(8)),
                    cast(null(), Numeric(10, 1)))
             .where(none.order_id.in_(order_ids)))
    return list(db.execute(uses.union_all(marks)).all())
