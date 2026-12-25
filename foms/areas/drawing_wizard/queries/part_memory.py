"""그림 조각 기억에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from models import DrawingPartMemory

MAX_ROWS_PER_ORDER = 2000
UNSURE = "미분류"


def save_items(session: Session, order_id: int, user_id: Optional[int], rows: list[dict]) -> dict:
    """줄을 덮어쓴다(준 칸만). 호출부가 commit 한다. → ``{saved, missing: [특징 없는 키]}``."""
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
