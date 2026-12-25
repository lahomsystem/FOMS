"""production_home_changes.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from models import User


def _load_people(db: Any, items: list[dict[str, Any]]) -> dict[int, tuple[str, str]]:
    """항목들의 ``by_id`` → (이름, 팀 코드). 한 번의 ``IN`` 쿼리, 읽을 id 가 없으면 쿼리 0."""
    ids = sorted({a["by_id"] for a in items if isinstance(a.get("by_id"), int)})
    if not ids:
        return {}
    rows = db.query(User.id, User.name, User.team).filter(User.id.in_(ids)).all()  # perf-ok: 바꾼 사람 id IN 묶음(줄 수 ≤ 사람 수)
    return {uid: (str(name or "").strip(), str(team or "").strip()) for uid, name, team in rows}
