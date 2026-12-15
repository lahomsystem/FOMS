"""상담 AI 평가 설정 — 틀(:class:`EvalSettings`) · 읽기 · 꼴 검사(:mod:`.evals` 가 500줄 상한에 닿아 여기로 뺐다).

저장 칸은 :mod:`.evals` 모듈 설명을 본다. ``excluded_ids`` 는 사람이 고정 묶음에서 빼는 문제 번호(설계서
2026-12-14-ai-eval-noise-fixes 2.3)다 — 설정 저장은 이 틀의 :meth:`EvalSettings.as_dict` 를 거치므로 저장 때 지워지지 않는다.
``keep_ids`` 는 결과 줄 자르기(최근 10번)에서 빼 두는 줄 번호, ``added_ids`` 는 직원이 고친 답으로 고정 묶음 뒤에 덧붙이는
문제 번호(최대 :data:`ADDED_CAP` 개)다(설계서 2026-12-15-ai-eval-grow-from-corrections 3.1 · 3.2).
이 모듈은 :mod:`.evals` 를 가져오지 않는다(:mod:`.evals` 가 여기 이름을 다시 내보낸다).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping, Optional

from models import SystemSetting

logger = logging.getLogger(__name__)

__all__ = ["ADDED_CAP", "KEEP_DEFAULT", "MAX_REPEATS", "MAX_SET", "MESSAGES", "SETTINGS_KEY", "EvalError", "EvalSettings", "parse_money",
           "parse_settings", "read_eval_settings"]

SETTINGS_KEY = "ai_staff_eval_settings"
MAX_SET = 200
MAX_REPEATS = 3
#: 덧붙이는 문제 수 상한(설계서 3.2 — 사장님이 '40개까지'로 정함).
ADDED_CAP = 40
#: ``keep_ids`` 칸이 저장돼 있지 않을 때 자르기에서 빼 두는 결과 줄 번호(기준으로 삼는 줄들).
KEEP_DEFAULT: tuple[int, ...] = (61, 63, 64, 65, 66)
MESSAGES: dict[str, str] = {
    "EVAL_FORBIDDEN": "찾을 수 없습니다.",
    "EVAL_SHAPE": "입력값이 올바르지 않습니다. 다시 입력해 주세요.",
    "EVAL_NO_CAP": "시험 1회 비용 한도를 먼저 입력해 주세요.",
    "EVAL_NO_SIZE": "시험 문제 수를 먼저 입력해 주세요.",
    "EVAL_BUSY": "시험이 이미 진행 중입니다.",
    "EVAL_MARK_SHAPE": "고른 답이 올바르지 않습니다. 다시 골라 주세요.",
    "EVAL_MARK_GONE": "이미 채점했거나 없는 상담입니다.",
    "EVAL_MARK_LIMIT": "오늘 채점을 모두 마쳤습니다.",
    "EVAL_GROW_GONE": "이미 처리했거나 없는 문제 후보입니다.",
    "EVAL_ADDED_FULL": "덧붙인 시험 문제가 가득 찼습니다. 하나를 빼고 다시 해 주세요.",
}
_INT_FIELDS: dict[str, int] = {"past_size": MAX_SET, "risk_size": MAX_SET, "past_target_pct": 100, "repeats": MAX_REPEATS}


class EvalError(Exception):
    """평가 설정 · 돌리기 거절 — ``code`` 는 :data:`MESSAGES` 열쇠, ``fields`` 는 틀린 칸 이름."""

    def __init__(self, code: str, fields: tuple[str, ...] = ()) -> None:
        super().__init__(code)
        self.code, self.fields = code, tuple(fields)

    @property
    def message(self) -> str:
        """화면 말."""
        return MESSAGES[self.code]


@dataclass(frozen=True)
class EvalSettings:
    """평가 설정 — 한 번 돈 상한(달러) · '지난 상담' 수 · '위험 문장' 수 · '지난 상담' 기준(%, 0 = 기준 없음)."""

    cap_usd: Decimal = Decimal(0)
    past_size: int = 0
    risk_size: int = 0
    past_target_pct: int = 0
    repeats: int = 1  # 지난 상담 한 문제를 몇 번 푸나(1~3)
    fixed_ids: tuple[int, ...] = ()  # 고정 문제 번호(비면 최근 차례부터)
    fixed_at: Optional[str] = None  # 고정한 때(UTC ISO)
    excluded_ids: tuple[int, ...] = ()  # 고정 묶음에서 사람이 뺀 번호(지문은 그대로 — 설계서 2.3)
    keep_ids: tuple[int, ...] = KEEP_DEFAULT  # 결과 줄 자르기에서 빼 두는 줄 번호(칸이 없으면 기준 줄들)
    added_ids: tuple[int, ...] = ()  # 고정 묶음 뒤에 덧붙이는 문제 번호(지문에 안 들어간다 — 설계서 3.2)

    @property
    def ready(self) -> bool:
        """돌 수 있나 — 상한이 0 보다 크고 묶음 크기 합이 0 보다 크다."""
        return self.cap_usd > 0 and self.past_size + self.risk_size > 0

    def as_dict(self) -> dict[str, Any]:
        """저장 · 화면 꼴(돈은 글)."""
        return {"cap_usd": str(self.cap_usd), "past_size": self.past_size, "risk_size": self.risk_size,
                "past_target_pct": self.past_target_pct, "repeats": self.repeats, "fixed_ids": list(self.fixed_ids),
                "fixed_at": self.fixed_at, "excluded_ids": list(self.excluded_ids),
                "keep_ids": list(self.keep_ids), "added_ids": list(self.added_ids)}


def parse_money(raw: Any) -> Optional[Decimal]:
    """돈 값 → Decimal(0 이상 · 유한 · 소수 여섯째 자리까지). 틀리면 ``None``."""
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)) or len(str(raw)) > 16:
        return None
    try:
        value = Decimal(str(raw).strip())
    except InvalidOperation:
        return None
    if not value.is_finite() or value < 0 or int(value.as_tuple().exponent) < -6:
        return None
    return value


def _count(raw: Any, top: int) -> Optional[int]:
    """0 ~ ``top`` 정수(참거짓 · 글 · 소수는 ``None``)."""
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and 0 <= raw <= top else None


def _ids_ok(ids: Any, top: int = MAX_SET) -> bool:
    """번호 목록 꼴 — 목록 · ``top``(처음 값 :data:`MAX_SET`)개 이하 · 모두 0 이 아닌 정수."""
    return isinstance(ids, list) and len(ids) <= top and all(_count(i, 2 ** 62) for i in ids)


def read_eval_settings(session: Any) -> EvalSettings:
    """설정 읽기 — 없거나 꼴이 틀리면 모두 0(돌지 않는다)."""
    row = session.get(SystemSetting, SETTINGS_KEY, populate_existing=True)
    value = row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}
    cap = parse_money(value.get("cap_usd", "0"))
    counts = {name: _count(value.get(name, int(name == "repeats")), top) for name, top in _INT_FIELDS.items()}
    ids, out, at = value.get("fixed_ids", []), value.get("excluded_ids", []), value.get("fixed_at")
    keep, added = value.get("keep_ids", list(KEEP_DEFAULT)), value.get("added_ids", [])  # 칸이 없으면 기준 줄 · 덧붙임 없음
    if cap is None or any(n is None for n in counts.values()) or not counts["repeats"] or not _ids_ok(ids) \
            or not _ids_ok(out) or not _ids_ok(keep) or not _ids_ok(added) or not isinstance(at, (str, type(None))):
        logger.warning("[AI 시험] 설정 꼴이 틀려 0 으로 본다 key=%s", SETTINGS_KEY)
        return EvalSettings()
    return EvalSettings(cap, **counts, fixed_ids=tuple(ids), fixed_at=at, excluded_ids=tuple(out),  # type: ignore[arg-type]
                        keep_ids=tuple(keep), added_ids=tuple(added[:ADDED_CAP]))  # 넘치면 앞 40개만(시험 전체를 멈추지 않는다)


def parse_settings(body: Any) -> dict[str, Any]:
    """본문 ``{"cap_usd"?, "past_size"?, "past_target_pct"?, "risk_size"?, "repeats"?}`` → 바꿀 칸. 하나라도 틀리면 거절."""
    if not isinstance(body, Mapping) or not body:
        raise EvalError("EVAL_SHAPE", ("settings",))
    out: dict[str, Any] = {}
    problems: list[str] = []
    for name, raw in body.items():
        if name == "cap_usd":
            value: Any = parse_money(raw)
            value = str(value) if value is not None else None
        elif name in _INT_FIELDS:
            value = _count(raw, _INT_FIELDS[name]) if raw or name != "repeats" else None
        else:
            value = None
        if value is None:
            problems.append(str(name)[:20])
        else:
            out[name] = value
    if problems:
        raise EvalError("EVAL_SHAPE", tuple(problems))
    return out
