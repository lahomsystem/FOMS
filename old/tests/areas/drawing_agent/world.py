"""옛 코드와 새 코드를 같은 자료 위에서 견주는 데 쓰는 자료와 도우미."""

from __future__ import annotations

import itertools
import json
from collections.abc import Callable
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import numpy as np

from db import db_session
from models import DrawingPartMemory, Notification, NotificationUserState, Order, SystemSetting, User
from tests.support.users import create_user

NOW = datetime(2026, 3, 10, 1, 0, 0)
LAST_WEEK = datetime(2026, 3, 4, 3, 0, 0)
FEAT_V = "f1"
_SEQ = itertools.count(1)


def person(team: str | None = "DRAWING", role: str = "STAFF") -> SimpleNamespace:
    """지어낸 직원. 요청이 끝나 세션이 닫혀도 쓸 수 있는 값만 담는다."""
    number = next(_SEQ)
    return create_user(f"same-agent-{number}", f"지어낸 직원 {number}", role=role, team=team, returns="snapshot")


def order(structured: Any = None, *, name: str = "지어낸 손님", product: str = "붙박이장", **changed: Any) -> int:
    """지어낸 주문. 이름이 `CLAUDE-TEST-` 로 시작하는 주문은 이 구역이 세지 않으므로, 세어야 하는 주문은 다른 이름을 쓴다."""
    row = Order(received_date="2026-03-02", customer_name=name, phone="010-0000-0000", address="지어낸 주소",
                product=product, status="DRAWING", is_erp_order=True, structured_data=structured, **changed)
    db_session.add(row)
    db_session.commit()
    return row.id


def wizard(*sheets: Any, **rest: Any) -> dict[str, Any]:
    """도면 마법사 시트가 든 주문 자료."""
    return {"drawing_wizard": {"v": 1, "sheets": list(sheets)}, **rest}


def vector(seed: int, base: np.ndarray | None = None, noise: float = 0.0) -> np.ndarray:
    """길이가 1 인 특징 768개. `base` 를 주면 그 값에 `noise` 만큼 흔든 것이다."""
    rng = np.random.default_rng(seed)
    value = rng.normal(size=768) if base is None else base + rng.normal(size=768) * noise
    return (value / np.linalg.norm(value)).astype(np.float32)


def memory(order_id: int, key: str, feat: np.ndarray | bytes | None, label: str, **changed: Any) -> int:
    """그림 기억 한 줄."""
    raw = feat.astype("<f2").tobytes() if isinstance(feat, np.ndarray) else feat
    at = changed.pop("at", LAST_WEEK)
    asset_key = changed.pop("asset_key", f"orders/{order_id}/{key}.png")
    values = {"feat_v": FEAT_V, "ai": "사진", "conf": 0.6, "head": "h1", "src": "user", "active": True,
              "created_at": at, "updated_at": at, **changed}
    row = DrawingPartMemory(order_id=order_id, asset_key=asset_key, feat=raw, label=label, **values)
    db_session.add(row)
    db_session.commit()
    return row.id


def store_book(value: Any, version: int = 3) -> None:
    """노트 설정 줄을 미리 넣는다."""
    db_session.add(SystemSetting(setting_key="drawing_agent_notes", setting_value=value, version=version))
    db_session.commit()


def saved() -> dict[str, Any]:
    """이 구역이 쓰는 표의 지금 값."""
    db_session.flush()
    db_session.expire_all()
    memories = db_session.query(DrawingPartMemory).order_by(DrawingPartMemory.id)
    alerts = db_session.query(Notification).order_by(Notification.id)
    states = db_session.query(NotificationUserState).order_by(NotificationUserState.id)
    agents = db_session.query(User).filter_by(username="ai-drawing-agent")
    return {
        "book": [(json.dumps(s.setting_value, ensure_ascii=False), s.version, s.description)
                 for s in db_session.query(SystemSetting).filter_by(setting_key="drawing_agent_notes")],
        "memories": [(m.id, m.label, m.src, m.updated_by) for m in memories],
        "alerts": [(a.notification_type, a.target_team, a.title, a.message, a.order_id, a.created_by_user_id,
                    a.created_by_name) for a in alerts],
        "states": [(s.notification_id, s.user_id) for s in states],
        "agents": [(a.id, a.name, a.role, a.team, a.is_active) for a in agents],
    }


def tried(run: Callable[[], Any]) -> tuple[str, Any]:
    """부른 결과. 오류가 나면 그 이름 · 글 · 상태를 견줄 수 있는 모양으로 준다. 키 차례까지 보려고 글자로 바꾼다."""
    try:
        return "답", json.dumps(run(), ensure_ascii=False, default=str)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, (str(error), getattr(error, "status", None))


def same(old: Callable[[], Any], new: Callable[[], Any]) -> Any:
    """같은 자료에서 옛 코드와 새 코드를 차례로 돌려 답과 저장한 것이 같은지 본다. 저장은 되돌린다. 답은 풀어서 준다."""
    seen = []
    for run in (old, new):
        answer = tried(run)
        seen.append((answer, saved()))
        db_session.rollback()
    assert seen[1] == seen[0]
    kind, value = seen[0][0]
    return json.loads(value) if kind == "답" else (kind, value)
