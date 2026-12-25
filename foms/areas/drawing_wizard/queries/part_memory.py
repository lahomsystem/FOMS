"""그림 조각 기억을 DB 에서 읽고 남긴다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from models import DrawingPartMemory

MAX_ROWS_PER_ORDER = 2000
UNSURE = "미분류"


def rows_with_feature(session: Session, order_id: int, keys: list[str]) -> dict[str, DrawingPartMemory]:
    """그 주문의 그림 가운데 특징이 남아 있는 줄을 그림 키로 찾게 돌려준다."""
    return {
        m.asset_key: m for m in session.query(DrawingPartMemory).filter(
            DrawingPartMemory.order_id == order_id, DrawingPartMemory.asset_key.in_(keys),
            DrawingPartMemory.feat.isnot(None))
    }


def save_items(session: Session, order_id: int, user_id: Optional[int], rows: list[dict]) -> dict:
    """줄마다 보내 온 칸만 덮어쓴다. 커밋은 부르는 쪽이 한다. → ``{saved, missing: [특징 없는 키]}``."""
    keys = [r["key"] for r in rows]
    existing = {
        m.asset_key: m for m in session.query(DrawingPartMemory)
        .filter(DrawingPartMemory.order_id == order_id, DrawingPartMemory.asset_key.in_(keys))
    }
    room = None
    now = now_utc_naive()
    saved, missing = 0, []
    for row in rows:
        mem = existing.get(row["key"])
        if mem is None:
            if room is None:
                room = MAX_ROWS_PER_ORDER - session.query(DrawingPartMemory).filter(
                    DrawingPartMemory.order_id == order_id).count()
            if room <= 0:
                continue
            room -= 1
            mem = DrawingPartMemory(order_id=order_id, asset_key=row["key"], label=UNSURE, src="ai",
                                    created_by=user_id, created_at=now)
            session.add(mem)
            existing[row["key"]] = mem
        if "feat" in row and (mem.feat is None or mem.feat_v != row["fv"]):
            mem.feat, mem.feat_v = row["feat"], row["fv"]
        for field in ("label", "src", "ai", "conf", "head"):
            if field in row:
                setattr(mem, field, row[field])
        mem.updated_by = user_id
        mem.updated_at = now
        saved += 1
        if mem.feat is None:
            missing.append(row["key"])
    return {"saved": saved, "missing": missing}
