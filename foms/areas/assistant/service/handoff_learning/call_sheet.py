"""이어 붙이기의 하루 표와 숫자. 밤 붙이기와 낮 붙이기가 함께 쓴다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional, Sequence

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.attributes import flag_modified

from models import SystemSetting

#: 표에 두는 보낸 판 표지 상한 · 부르는 동안의 잠깐 잠금.
MAX_SENT, LEASE = 400, datetime.timedelta(minutes=10)

#: 로그에 적는 숫자의 꼴. 값은 :func:`count_values` 가 같은 차례로 준다.
COUNT_FORMAT = ("day=%s items=%d calls=%d ai=%d matched=%d auto=%d proposed=%d dropped=%s same=%d clash=%d "
                "halted=%s cache_read=%d cache_write=%d refused_lines=%d")


def new_counts(day: str, calls: int) -> dict[str, Any]:
    """붙이기 한 번을 시작할 때의 숫자."""
    return {"day": day, "items": 0, "calls": calls, "ai": 0, "matched": 0, "auto": 0, "proposed": 0, "dropped": {}, "same": 0,
            "clash": 0, "halted": None, "cache_read": 0, "cache_write": 0, "refused_lines": 0}


def count_values(day: str, counts: dict[str, Any]) -> tuple[Any, ...]:
    """:data:`COUNT_FORMAT` 에 넣을 값."""
    return (day, *(counts[name] for name in new_counts(day, 0) if name != "day"))


def is_leased(doc: dict[str, Any], now: datetime.datetime) -> bool:
    """다른 붙이기 부르기가 아직 도는가."""
    try:
        return doc["lease"] is not None and datetime.datetime.fromisoformat(doc["lease"]) > now
    except ValueError:
        return False


@dataclass(frozen=True)
class CallSheet:
    """그날 부른 횟수 · 잠깐 잠금 · 보낸 판 표지 · 닫음을 적는 설정 한 줄. ``keeps_sent`` 면 날이 바뀌어도 보낸 판 표지는 남긴다."""

    key: str
    description: str
    keeps_sent: bool = False

    def doc(self, row: Any, day: str) -> dict[str, Any]:
        """저장 값 → 그날 ``{"day", "calls", "lease", "sent", "done"}`` 사본(다른 날 · 틀린 칸은 새 날 값)."""
        value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
        sent = [s for s in value.get("sent") or [] if isinstance(s, str)] if isinstance(value.get("sent"), list) else []
        if value.get("day") != day:
            return {"day": day, "calls": 0, "lease": None, "sent": sent if self.keeps_sent else [], "done": False}
        calls = value.get("calls") if isinstance(value.get("calls"), int) and not isinstance(value.get("calls"), bool) else 0
        lease = value.get("lease") if isinstance(value.get("lease"), str) else None
        return {"day": day, "calls": max(0, calls), "lease": lease, "sent": sent, "done": value.get("done") is True}

    def claim(self, session: Any, day: str, now: datetime.datetime, cap: int, marks: Sequence[str]) -> Optional[int]:
        """한 번 더 불러도 되면 횟수 · 잠깐 잠금을 남기고(커밋) 그날 몇 번째인지 — 상한 · 닫음 · 다른 부르기 중 · 고른 지식을 그 사이
        다른 쪽이 보냈으면 ``None``."""
        row = self._locked(session)
        doc = self.doc(row, day)
        if doc["done"] or doc["calls"] >= cap or is_leased(doc, now) or set(marks) & set(doc["sent"]):
            session.rollback()
            return None
        _put(row, {**doc, "calls": doc["calls"] + 1, "lease": (now + LEASE).isoformat()})
        session.commit()
        return doc["calls"] + 1

    def finish(self, session: Any, day: str, marks: Sequence[str], *, done: bool) -> None:
        """잠금을 풀고 보낸 판 표지를 남긴다(커밋). ``done`` 이면 그날 붙이기를 닫는다."""
        row = self._locked(session)
        doc = self.doc(row, day)
        _put(row, {**doc, "sent": list(dict.fromkeys([*doc["sent"], *marks]))[-MAX_SENT:], "lease": None,
                   "done": doc["done"] or done})
        session.commit()

    def _locked(self, session: Any) -> Any:
        """표 줄을 잠가 읽는다(없으면 먼저 만들어 커밋 — 두 컨테이너가 같이 만들면 하나만 남는다)."""
        if session.get(SystemSetting, self.key) is None:
            session.add(SystemSetting(setting_key=self.key, setting_value={}, description=self.description))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
        return session.get(SystemSetting, self.key, populate_existing=True, with_for_update=True)


def _put(row: Any, doc: dict[str, Any]) -> None:
    row.setting_value = doc
    flag_modified(row, "setting_value")
