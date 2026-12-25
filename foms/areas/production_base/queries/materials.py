"""자재 이름이 겹치는지 보고, 마지막으로 고친 사람을 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from models import ProductionMaterial, ProductionMaterialUse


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
