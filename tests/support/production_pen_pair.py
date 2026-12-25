"""펜 기록 주소를 옛 코드와 새 코드로 똑같이 부르고, 답 · 로그 · 남은 줄 · 횟수 세기를 견주는 도우미."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from sqlalchemy import func, select

from db import db_session
from foms.areas.production_marks.service import pen_rate
from foms.core import memo
from models import Base


def _all_rows() -> int:
    db_session.rollback()
    return sum(db_session.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables)


def _forget(place: Any) -> None:
    if hasattr(place, "_rate"):
        place._rate.forget_all()
    else:
        place._recent.clear()


def _send_all(app: Any, monkeypatch: Any, caplog: Any, place: Any, asks: list[tuple]) -> dict[str, Any]:
    _forget(place)
    caplog.clear()
    before, answers = _all_rows(), []
    with monkeypatch.context() as patch, caplog.at_level("INFO"):
        for client, endpoint, method, url, body in asks:
            patch.setitem(app.view_functions, endpoint, getattr(place, endpoint.split(".")[1]))
            response = client.open(url, method=method, json=body)
            answers.append([response.status_code, response.headers.get("Cache-Control"), response.content_type, response.get_json()])
    logs = [(record.name, record.levelname, record.getMessage()) for record in caplog.records if record.name.startswith("foms.pen")]
    _forget(place)
    return {"answers": answers, "logs": logs, "new_rows": _all_rows() - before}


def send_to_both(app: Any, monkeypatch: Any, caplog: Any, old: Any, new: Any, asks: list[tuple]) -> list[dict[str, Any]]:
    """``(클라이언트, endpoint, 방법, 주소, 몸)`` 을 차례로 보낸 결과를 [옛 코드, 새 코드] 로 준다."""
    assert all(new.NEW_VIEWS[ask[1]] is getattr(new, ask[1].split(".")[1]) for ask in asks)
    return [_send_all(app, monkeypatch, caplog, place, asks) for place in (old, new)]


def count_the_same(monkeypatch: Any, old: Any, new: Any) -> None:
    """한도 수가 같고, 1분이 지날 때와 센 계정이 너무 많아질 때도 같은 답을 내는지 본다."""
    assert new._rate._limit == old._RATE_LIMIT and pen_rate._MAX_TRACKED_USERS == old._MAX_TRACKED_USERS
    clock = SimpleNamespace(now=1000.0)
    for place in (old, pen_rate, memo):
        monkeypatch.setattr(place, "time", SimpleNamespace(monotonic=lambda: clock.now))
    for place in (old, pen_rate):
        monkeypatch.setattr(place, "_MAX_TRACKED_USERS", 3)
    monkeypatch.setattr(old, "_RATE_LIMIT", 2)
    old._recent.clear()
    rate, seen = pen_rate.PenRate(2), []
    # (계정, 앞 요청 뒤 지난 초). 네 번째 계정이 오면 앞에서 센 것이 모두 지워진다.
    for user_id, passed in ((1, 0), (1, 1), (1, 1), (1, 57.5), (1, 0.5), (1, 59), (1, 0), (2, 0), (3, 0), (1, 0), (4, 0), (1, 0), (1, 0),
                            (1, 0), (2, 0), (5, 0), (1, 0), (1, 61), (1, 0), (1, 0)):
        clock.now += passed
        seen.append(old._too_many(user_id))
        assert rate.too_many(user_id) == seen[-1], (user_id, len(seen))
    old._recent.clear()
    assert True in seen and False in seen[10:]
