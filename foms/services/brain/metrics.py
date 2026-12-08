"""제안 결정 숫자(설계서 7.5 '잘 도는지 숫자로 본다' · 11절 '제안 결정 숫자 넷 기록') — ADMIN 만 보는 요약(읽기만).

새 칸을 만들지 않고 **이미 남는 것**에서 센다:

- 감사 줄(``security_logs`` — :mod:`.apply` · :mod:`.decide` · :mod:`.rollback` 가 숫자 · 코드로만 남김): 결정 시간(화면이 잰
  ``ms``) 분포 · 5초 안 누름 비율 · 제안 나이(``age_s``) 분포 · 고쳐 넣음 · 한꺼번에 · 다시 확인 · 판 되돌리기 · 기간 끝남.
- 제안 표(``brain_changes``): 거절 까닭 분포 · 승인 뒤 되돌림(``rollback_of_version`` 있는 반영 — 항목 되돌리기 · 판 되돌리기).

카드 다듬기(설계 글 2026-11-29 1단계 2 · 6 · 4단계 4):

- ``ms`` 가 0 인 옛 줄은 '잼 없음'이다(못 잰 값을 0 으로 보낸 화면 — '5초 안'에 넣지 않는다). 한꺼번에 승인의 줄마다 몫
  (``ms_share``)은 한 장 시간과 따로 센다.
- **측정 계정**(:data:`MEASURE_USER` — 실서버 시험 계정)이 누른 결정은 승인율 · 시간 숫자에서 뺀다(9절 질문 7). 사람마다 묶는 일은
  하지 않는다 — 그 계정 번호 하나만 한 번 찾아 그 줄을 뺀다.
- 묶음마다(감사 줄 ``bin``) 결정 수 · 고른 것 수 · 까닭 글 있는 거절 · 시간 있는 비율 · 가운데 시간 · 5초 안 비율.
- 묶음 줄 '약 n분' 어림(:func:`bin_estimates`) — 30일 시간이 :data:`EST_MIN_ROWS` 줄 넘게 쌓인 묶음만 잰 가운데 값.

사람별로 묶지 않는다(직원 감시로 읽히지 않게 — 12절). 숫자만 돌려준다.
"""

from __future__ import annotations

import datetime
import statistics
import time
from collections import Counter
from typing import Any, Optional

from sqlalchemy import func, select

from foms.persistence.brain.models import BrainChange
from foms.services.brain.constants import CHANGE_APPLIED, CHANGE_REJECTED, DIRECT_ACTION, FAST_DECISION_MS, REJECT_CODES
from models import SecurityLog, User

MAX_DAYS = 365
MAX_ROWS = 20000
#: 결정 시간 칸(밀리초 위 끝 — 마지막은 끝 없음).
DECIDE_BUCKETS: tuple[tuple[str, Optional[int]], ...] = (
    ("5초 안", FAST_DECISION_MS), ("5 ~ 30초", 30_000), ("30초 ~ 2분", 120_000), ("2 ~ 10분", 600_000), ("10분 넘음", None))
#: 제안 나이 칸(초 위 끝).
AGE_BUCKETS: tuple[tuple[str, Optional[int]], ...] = (
    ("1시간 안", 3600), ("하루 안", 86_400), ("7일 안", 604_800), ("7일 넘음", None))
#: 사람 결정 감사 줄 — 넣기 · 거절 · 다시 보기 '맞아요'(:mod:`.link_pick`).
_DECISIONS = ("BRAIN_APPLY", "BRAIN_REJECT", "BRAIN_KEEP")
#: 결정 숫자에 넣지 않는 반영 동작 — 배운 것 바로 반영(사람 결정이 아니다) · 고르기로 같이 넣은 연결(처음 카드 결정에 든다) · 사장님 바로 저장(승인 줄 서기를 거치지 않았다).
_NOT_DECISIONS = ("auto_learn", "link_pick", DIRECT_ACTION)
#: 실서버 측정 계정 이름(``docs/guides/REAL_SERVER_TEST_ACCOUNT.md``) — 그 계정 결정은 숫자에서 뺀다.
MEASURE_USER = "claude_master"
#: 어림 — 30일 · 묶음마다 잰 줄이 이보다 많아야 잰 가운데 값을 쓴다. 한 번 센 값은 :data:`EST_TTL_S` 초 동안 다시 쓴다.
EST_DAYS, EST_MIN_ROWS, EST_SCAN, EST_TTL_S = 30, 10, 3000, 600
_EST_CACHE: dict[str, tuple[float, dict[str, int]]] = {}


def _bucket(value: int, buckets: tuple[tuple[str, Optional[int]], ...]) -> str:
    """값이 드는 칸 이름."""
    return next(label for label, top in buckets if top is None or value < top)


def _spread(values: list[int], buckets: tuple[tuple[str, Optional[int]], ...]) -> list[dict[str, Any]]:
    """칸별 수(칸 차례 그대로 · 0 칸도)."""
    counts = Counter(_bucket(v, buckets) for v in values)
    return [{"label": label, "count": counts.get(label, 0)} for label, _top in buckets]


def measure_ids(session: Any) -> set[int]:
    """측정 계정 번호(없으면 빈 모음) — 이름 하나로 한 번 찾는다."""
    return {int(i) for i in session.execute(select(User.id).where(User.username == MEASURE_USER)).scalars()}


def _measured(detail: dict[str, Any]) -> Optional[int]:
    """잰 한 장 시간(1 이상만 — 0 인 옛 줄은 잼 없음)."""
    ms = detail.get("ms")
    return ms if isinstance(ms, int) and not isinstance(ms, bool) and ms > 0 else None


def _audit_rows(session: Any, since: datetime.datetime) -> list[tuple[str, dict[str, Any], Optional[int]]]:
    """기간 안 brain 감사 줄(동작 · 숫자 칸 · 누른 사람 번호)."""
    rows = session.execute(select(SecurityLog.action, SecurityLog.detail, SecurityLog.user_id).where(
        SecurityLog.action.like("BRAIN\\_%", escape="\\"), SecurityLog.timestamp >= since)
        .order_by(SecurityLog.id.desc()).limit(MAX_ROWS)).all()
    return [(action, detail if isinstance(detail, dict) else {}, user_id) for action, detail, user_id in rows]


def _decisions(rows: list[tuple[str, dict[str, Any], Optional[int]]],
               skip: set[int]) -> list[tuple[str, dict[str, Any]]]:
    """사람 결정 줄 — 다시 확인 · 판 되돌리기 · 바로 반영 · 고르기로 같이 넣은 연결 · 측정 계정 줄을 뺀다."""
    return [(a, d) for a, d, user in rows if a in _DECISIONS and not d.get("recheck") and not d.get("release_rollback")
            and d.get("action") not in _NOT_DECISIONS and user not in skip]


def _decision_numbers(decisions: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """결정 수 · 결정 시간 · 5초 안 비율 · 제안 나이."""
    timed = [ms for ms in (_measured(d) for _a, d in decisions) if ms is not None]
    fast = sum(1 for ms in timed if ms < FAST_DECISION_MS)
    return {
        "apply": sum(1 for a, _d in decisions if a == "BRAIN_APPLY"),
        "reject": sum(1 for a, _d in decisions if a == "BRAIN_REJECT"),
        "edited_apply": sum(1 for a, d in decisions if a == "BRAIN_APPLY" and d.get("edited")),
        "bulk_apply": sum(1 for a, d in decisions if a == "BRAIN_APPLY" and d.get("bulk")),
        "timed": len(timed), "fast": fast, "fast_share": round(fast / len(timed), 3) if timed else None,
        "decide_time": _spread(timed, DECIDE_BUCKETS),
        "proposal_age": _spread([int(d["age_s"]) for _a, d in decisions if isinstance(d.get("age_s"), int)],
                                AGE_BUCKETS),
    }


def _pick_of(action: str, detail: dict[str, Any]) -> str:
    """결정 하나의 고른 것 — 승인(``apply``) · 다른 곳 · 둘 다 · 맞아요 · 빼기 · 거절."""
    if action == "BRAIN_REJECT":
        return "other" if detail.get("pick") == "other" else "reject"
    if action == "BRAIN_KEEP":
        return "keep"
    return detail.get("pick") if detail.get("pick") in ("other", "both", "drop") else "apply"


def by_bin(decisions: list[tuple[str, dict[str, Any]]]) -> dict[str, dict[str, Any]]:
    """묶음마다(감사 줄 ``bin`` 이 있는 줄만) 결정 수 · 고른 것 수 · 까닭 글 있는 거절 · 시간 있는 비율 · 가운데 시간 · 5초 안 비율 ·
    한꺼번에 승인 몫이 있는 줄 수."""
    out: dict[str, dict[str, Any]] = {}
    for action, detail in decisions:
        if not isinstance(detail.get("bin"), str):
            continue
        row = out.setdefault(detail["bin"], {"decisions": 0, "apply": 0, "other": 0, "both": 0, "keep": 0, "drop": 0,
                                             "reject": 0, "reject_noted": 0, "shared": 0, "_ms": []})
        row["decisions"] += 1
        row[_pick_of(action, detail)] += 1
        row["reject_noted"] += int(action == "BRAIN_REJECT" and bool(detail.get("noted")))
        row["shared"] += int(isinstance(detail.get("ms_share"), int))
        if _measured(detail) is not None:
            row["_ms"].append(_measured(detail))
    for row in out.values():
        timed = row.pop("_ms")
        row["timed_share"] = round(len(timed) / row["decisions"], 3)
        row["median_ms"] = int(statistics.median(timed)) if timed else None
        row["fast_share"] = round(sum(1 for ms in timed if ms < FAST_DECISION_MS) / len(timed), 3) if timed else None
    return dict(sorted(out.items()))


def bin_estimates(session: Any, now: datetime.datetime) -> dict[str, int]:
    """묶음 → 한 장 어림 초(30일 잰 줄이 :data:`EST_MIN_ROWS` 넘는 묶음만 · 측정 계정 뺌). 한 번 센 값은 잠깐 다시 쓴다(제안함을
    열 때마다 감사 표를 훑지 않게)."""
    bucket = now.strftime("%Y-%m-%d %H") + str(now.minute // 10)
    cached = _EST_CACHE.get(bucket)
    if cached is not None and time.monotonic() - cached[0] < EST_TTL_S:
        return dict(cached[1])
    rows = session.execute(select(SecurityLog.detail, SecurityLog.user_id).where(
        SecurityLog.action.in_(_DECISIONS), SecurityLog.timestamp >= now - datetime.timedelta(days=EST_DAYS))
        .order_by(SecurityLog.id.desc()).limit(EST_SCAN)).all()
    skip = measure_ids(session)
    spent: dict[str, list[int]] = {}
    for detail, user in rows:
        detail = detail if isinstance(detail, dict) else {}
        if user not in skip and isinstance(detail.get("bin"), str) and _measured(detail) is not None:
            spent.setdefault(detail["bin"], []).append(_measured(detail))
    out = {key: max(1, round(statistics.median(values) / 1000)) for key, values in spent.items()
           if len(values) > EST_MIN_ROWS}
    _EST_CACHE.clear()
    _EST_CACHE[bucket] = (time.monotonic(), out)
    return dict(out)


def clear_estimates() -> None:
    """어림 기억을 비운다(시험 전용)."""
    _EST_CACHE.clear()


def decision_metrics(session: Any, *, now: datetime.datetime, days: int = 30) -> dict[str, Any]:
    """최근 ``days`` 일 결정 숫자 한 덩어리(ADMIN 화면 · API)."""
    days = max(1, min(int(days), MAX_DAYS))
    since = now - datetime.timedelta(days=days)
    rows = _audit_rows(session, since)
    decisions = _decisions(rows, measure_ids(session))
    rejects = dict(session.execute(select(BrainChange.reject_code, func.count()).where(
        BrainChange.status == CHANGE_REJECTED, BrainChange.decided_at >= since)
        .group_by(BrainChange.reject_code)).all())
    item_rollbacks = int(session.execute(select(func.count()).select_from(BrainChange).where(
        BrainChange.status == CHANGE_APPLIED, BrainChange.rollback_of_version.is_not(None),
        BrainChange.decided_at >= since)).scalar_one())
    return {
        "days": days, "decisions": _decision_numbers(decisions), "by_bin": by_bin(decisions),
        "rechecks": sum(1 for a, d, _u in rows if a == "BRAIN_APPLY" and d.get("recheck")),
        "rollbacks": {"releases": sum(1 for a, _d, _u in rows if a == "BRAIN_RELEASE_ROLLBACK"),
                      "applied_rollback_changes": item_rollbacks},
        "expired_ai": sum(int(d.get("count") or 0) for a, d, _u in rows if a == "BRAIN_EXPIRE"),
        "reject_reasons": [{"code": code, "count": int(rejects.get(code, 0))} for code in REJECT_CODES],
    }
