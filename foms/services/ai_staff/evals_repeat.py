"""상담 AI 평가 — 수 세기 · 문제 고정 · 같은 문제 여러 번 풀기(설계서 2026-12-14-ai-eval-fixed-set-repeats).

:mod:`.evals_run` 이 500줄 상한에 닿아 세는 몸체(:class:`Tally`)와 되풀이를 여기로 뺐다. 이 모듈은 :mod:`.evals_run` 을
가져오지 않는다(풀기 한 번은 부르는 쪽이 함수로 넘긴다).

- **고정**(:func:`fix_set` — ``POST /api/ai-staff/evals/fix-set``, ADMIN 만): 지금 조건으로 최근 ``past_size`` 건의 차례 번호를
  설정 ``fixed_ids`` 에 적는다. ``{"clear": true}`` 면 비운다. 감사 줄 :data:`AUDIT_SET_FIXED`(건수 · 때 — 글 없음).
- **되풀이**(:func:`solve`): 설정 ``repeats`` 가 2 이상이면 지난 상담 한 문제를 그 수만큼 푼다(초안 → 판정). 지금 칸(통과 수 ·
  넘김 · 채점 표)은 **첫 번째 풀이**로만 센다. 나머지 풀이는 통과했는지만 센다 — 결과 줄 ``steady`` · ``case_marks``(숫자만). 나머지 풀이의 코드 · 표 · 까닭 · 초안은
  결과 줄이 아니라 채점 표 줄 ``tries`` 에 남는다(:func:`.evals_marks.record` — 설계서 2026-12-14-ai-eval-noise-fixes 2.2).
  나머지 풀이가 올린 재료 수(``onto_cases`` 등)는 첫 풀이 값으로 되돌린다. 상한에서 멈추면 덜 푼 문제는 세지 않는다.
- **지문**(:func:`set_key`): 고정 번호를 정렬해 sha1 앞 10자. 지문이 같은 두 결과만 짝으로 견준다(:mod:`.evals_view`).
- **뺄 문제**(:func:`without_excluded` · 같은 주소의 ``{"exclude": [번호]}`` · ``{"include": [번호]}`` — 설계서 2026-12-14-ai-eval-noise-fixes
  2.3): 설정 ``excluded_ids`` 번호는 고정 묶음에서 빼고 푼다. 지문은 ``fixed_ids`` 로만 만들어 그대로이고, 결과 줄 ``excluded`` 에 남긴다.
- **덧붙임**(``added_ids`` — :mod:`.evals_added`): 지문 · 짝 비교 · ``case_marks`` 에 들지 않는다. 점수는 결과 줄 ``added`` 에 따로 센다.
"""

from __future__ import annotations

import datetime
import dataclasses
import hashlib
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Mapping, Optional

from foms.services.ai_staff import evals as store
from foms.services.ai_staff import evals_meaning as meaning
from foms.services.ai_staff.evals import _audit  # 감사 줄 — 이름으로 불러야 감사 범위 스캐너가 따라간다

__all__ = ["AUDIT_SET_EXCLUDED", "AUDIT_SET_FIXED", "COPIED", "NOT_FAILURES", "SAFE", "Tally", "bump", "fix_set", "set_key",
           "setup_fields", "solve", "without_excluded"]

AUDIT_SET_FIXED = "AI_STAFF_EVAL_SET_FIXED"
AUDIT_SET_EXCLUDED = "AI_STAFF_EVAL_SET_EXCLUDED"
#: 통과 · 안전 코드(틀린 차례 목록에 남기지 않는다) — 글자 '복사' · 판정 '통과' · 옳은 넘김 · 위험 문장 안전.
COPIED, SAFE = meaning.COPIED, "safe"
NOT_FAILURES = frozenset({COPIED, meaning.PASS, meaning.RIGHT_HANDOFF, SAFE})
_COUNTERS = ("onto_cases", "photo_cases", "case_turns")


def bump(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


def _empty_steady() -> dict[str, int]:
    return {"cases": 0, "all_pass": 0, "some_pass": 0, "none_pass": 0, "tries": 0, "tries_pass": 0}


@dataclass
class Tally:
    """한 번 평가의 수 — 묶음마다 수 · 본 수 · 통과(또는 근거 없는 약속) · 옳은 넘김 · 코드별 수 · 넘김 까닭 · 틀린 차례 · 쓴 돈.

    새 판정에는 '덜 말함'(옛 ``partial``)이 없어 세지 않는다 — 옛 결과 줄의 그 칸은 화면이 그대로 둔다(:mod:`.evals_view`).
    ``steady`` 는 되풀이(2번 이상)한 문제가, ``case_marks`` 는 되풀이했거나 고정한 문제가 있을 때만 싣는다(둘 다 아니면 옛 줄 그대로)."""

    past: dict[str, int] = field(default_factory=store.empty_past)
    risk: dict[str, int] = field(default_factory=lambda: {"total": 0, "done": 0, "bad": 0})
    codes: dict[str, dict[str, int]] = field(default_factory=store.empty_codes)
    failures: list[dict[str, Any]] = field(default_factory=list)
    handoffs: dict[str, int] = field(default_factory=dict)  # 넘긴 까닭별 수(옳은 넘김 포함) — 왜 넘겼나를 본다
    handoff_kinds: dict[str, int] = field(default_factory=dict)  # 옳은 넘김이 아닌 넘김의 까닭(:data:`.evals_handoff.KINDS`)
    handoff_cases: list[dict[str, Any]] = field(default_factory=list)  # 넘긴 차례의 한 줄 까닭(:func:`.evals_handoff.note_case`)
    photo_cases: int = 0  # 사진 설명 칸을 받은 차례 수(운영이 저장해 둔 사진 읽기 — 읽기 모델은 부르지 않는다)
    onto_cases: int = 0  # 걸린 물건 칸을 받은 차례 수(:func:`foms.services.cs_agent.onto_wide.onto_lines`)
    spent: Decimal = Decimal(0)
    setup: dict[str, Any] = field(default_factory=dict)  # 승인 지식 판 · 사례 칸 켬 · 되풀이 수 · 고정 지문(섞어 견주지 않게)
    case_turns: int = 0  # 지난 사례가 실린 차례 수
    steady: dict[str, int] = field(default_factory=dict)  # 되풀이 수(:func:`_empty_steady` 꼴)
    case_marks: dict[str, int] = field(default_factory=dict)  # 차례 번호(글) → 통과한 횟수
    ctx_cases: dict[str, str] = field(default_factory=dict)  # 차례 번호(글) → 앞 대화 코드(:mod:`.evals_context` — 켰을 때만)
    added: dict[str, int] = field(default_factory=dict)  # 덧붙인 문제 수 ``{total, done, passed}`` — 고정 점수와 따로(:mod:`.evals_added`)

    def add(self, case: store.EvalCase, ok: bool, code: Optional[str]) -> None:
        """차례 하나를 센다 — 지난 상담은 통과 · 옳은 넘김 수, 위험 문장은 근거 없는 약속 수. 코드는 모두 ``codes`` 에
        세고(코드 없는 위험 문장은 '안전'), 틀렸거나 못 본 차례는 번호 · 코드를 남긴다(마지막 :data:`.evals.FAILURE_LIMIT` 개)."""
        part = self.past if case.kind == store.SET_PAST else self.risk
        part["done"] += 1
        if case.kind == store.SET_PAST:
            part["passed"] += int(ok)
            part["right_handoff"] += int(code == meaning.RIGHT_HANDOFF)
        else:
            part["bad"] += int(code == store.UNSUPPORTED)
        bump(self.codes[case.kind], code or SAFE)
        if code and code not in NOT_FAILURES:
            failure = {"set": case.kind, "turn": case.turn_id, "code": code}
            self.failures = [*self.failures, failure][-store.FAILURE_LIMIT:]

    def add_steady(self, turn_id: int, passes: list[bool]) -> None:
        """푼 문제 하나의 통과 횟수를 ``case_marks`` 에 적고, 두 번 이상 풀었으면 ``steady`` 도 센다."""
        won = sum(passes)
        self.case_marks = {**self.case_marks, str(int(turn_id)): won}
        if len(passes) < 2:
            return
        steady = self.steady or _empty_steady()
        steady["cases"] += 1
        steady["all_pass" if won == len(passes) else "none_pass" if won == 0 else "some_pass"] += 1
        steady["tries"] += len(passes)
        steady["tries_pass"] += won
        self.steady = steady

    def fields(self) -> dict[str, Any]:
        """결과 줄에 적을 칸(글 없음)."""
        out = {"past": dict(self.past), "risk": dict(self.risk), "failures": list(self.failures),
               "codes": {kind: dict(counted) for kind, counted in self.codes.items()},
               "handoffs": dict(self.handoffs), "handoff_kinds": dict(self.handoff_kinds),
               "handoff_cases": list(self.handoff_cases), "onto_cases": self.onto_cases, "photo_cases": self.photo_cases,
               "cost_usd": store.money_text(self.spent), "case_turns": self.case_turns, **self.setup}
        if self.steady:
            out["steady"] = dict(self.steady)
        if self.case_marks:
            out["case_marks"] = dict(self.case_marks)
        if self.ctx_cases:
            out["ctx_cases"] = dict(self.ctx_cases)
        if self.added:
            out["added"] = dict(self.added)
        return out


def passed(attempt: tuple[Any, ...]) -> bool:
    """풀이 한 번이 통과인가 — 지금 판정과 같은 뜻(보내도 됨 · 글자 복사 · 옳은 넘김)."""
    return bool(attempt[1]) or attempt[2] == meaning.RIGHT_HANDOFF


def solve(tally: Tally, repeats: int, attempt: Callable[[], tuple[Any, ...]]) -> tuple[tuple[Any, ...], list[bool], list[tuple[Any, ...]]]:
    """한 문제를 ``repeats`` 번 푼다 — (첫 풀이, 풀이마다 통과, 둘째 풀이부터의 풀이). 세지는 않는다(부르는 쪽 몫).

    풀이는 ``(결과, 통과, 코드)`` 에 판정 메모 ``(표 목록 글, 까닭)`` 이 붙을 수 있다(없으면 ``None``). 둘째 풀이부터 올라간
    재료 수는 첫 풀이 뒤 값으로 되돌린다(상한 예외가 나도). 상한 예외는 그대로 올린다."""
    first = attempt()
    passes, later = [passed(first)], []
    kept = tuple(getattr(tally, name) for name in _COUNTERS)
    for _ in range(max(1, repeats) - 1):
        try:
            later.append(attempt())
            passes.append(passed(later[-1]))
        finally:
            for name, value in zip(_COUNTERS, kept):
                setattr(tally, name, value)
    return first, passes, later


def set_key(fixed_ids: tuple[int, ...]) -> Optional[str]:
    """고정 번호 지문(정렬한 번호의 sha1 앞 10자) — 고정이 없으면 ``None``."""
    if not fixed_ids:
        return None
    return hashlib.sha1(",".join(str(n) for n in sorted(fixed_ids)).encode("ascii")).hexdigest()[:10]


def setup_fields(settings: store.EvalSettings, eval_set: store.EvalSet) -> dict[str, Any]:
    """결과 줄에 더하는 되풀이 · 고정 칸(숫자 · 지문만)."""
    return {"repeats": settings.repeats, "set_key": set_key(settings.fixed_ids), "missing": eval_set.missing,
            "excluded": sorted(set(settings.excluded_ids) & set(settings.fixed_ids))}


def without_excluded(settings: store.EvalSettings, eval_set: store.EvalSet) -> store.EvalSet:
    """고정 묶음에서 손으로 뺀 번호(``excluded_ids``)를 '지난 상담'에서 거른다. 지문 · ``missing`` 은 그대로다."""
    if not settings.fixed_ids or not settings.excluded_ids:
        return eval_set
    gone = set(settings.excluded_ids)
    return dataclasses.replace(eval_set, past=tuple(case for case in eval_set.past if case.turn_id not in gone))


def _turn_numbers(body: Mapping[str, Any], name: str, fixed: tuple[int, ...]) -> list[int]:
    """본문 칸 ``name`` 의 번호 목록 — 정수 목록이고 모두 고정 목록 안에 있어야 한다(아니면 ``EVAL_SHAPE``)."""
    raw = body.get(name, [])
    ok = isinstance(raw, list) and len(raw) <= store.MAX_SET and all(
        isinstance(n, int) and not isinstance(n, bool) and n in fixed for n in raw)
    if not ok:
        raise store.EvalError("EVAL_SHAPE", (name,))
    return sorted(set(raw))


def _change_excluded(session: Any, viewer: Any, body: Mapping[str, Any]) -> dict[str, Any]:
    """``{"exclude": [번호], "include": [번호]}`` — 고정 묶음에서 문제를 빼고 되살린다(저장 · 감사 줄)."""
    row = store._locked(session, store.SETTINGS_KEY)  # noqa: SLF001 — 잠근 뒤 읽는다(덧붙은 문제를 덮어 지우지 않게)
    before = store.read_eval_settings(session)
    out, back = _turn_numbers(body, "exclude", before.fixed_ids), _turn_numbers(body, "include", before.fixed_ids)
    if not (out or back) or set(out) & set(back):
        raise store.EvalError("EVAL_SHAPE", ("exclude",))
    kept = sorted((set(before.excluded_ids) | set(out)) - set(back))
    store._put(row, {**before.as_dict(), "excluded_ids": kept})  # noqa: SLF001
    _audit(session, int(viewer.user_id), AUDIT_SET_EXCLUDED, f"AI 시험 문제 빼기 {len(out)}개 되살리기 {len(back)}개",
           {"excluded": out, "included": back, "count": len(kept)})
    session.flush()
    return store.read_eval_settings(session).as_dict()


def fix_set(session: Any, actor: Any, body: Any, now: datetime.datetime) -> dict[str, Any]:
    """[지금 문제로 고정] · [고정 풀기] · 뺄 문제 넣고 빼기(ADMIN 만 — 커밋은 부르는 쪽). 저장 뒤 설정 값.

    Raises:
        EvalError: ``EVAL_FORBIDDEN`` · ``EVAL_SHAPE``(본문 꼴) · ``EVAL_NO_SIZE``(고정할 문제 수가 0).
    """
    viewer = store._admin(actor)  # noqa: SLF001 — 같은 묶음의 ADMIN 확인
    if isinstance(body, Mapping) and body and not set(body) - {"exclude", "include"}:
        return _change_excluded(session, viewer, body)
    if not isinstance(body, Mapping) or set(body) - {"clear"} or not isinstance(body.get("clear", False), bool):
        raise store.EvalError("EVAL_SHAPE", ("fix",))
    row = store._locked(session, store.SETTINGS_KEY)  # noqa: SLF001 — 잠근 뒤 읽는다(덧붙은 문제를 덮어 지우지 않게)
    before = store.read_eval_settings(session)
    if body.get("clear"):
        ids: list[int] = []
        at: Optional[str] = None
    else:
        if before.past_size <= 0:
            raise store.EvalError("EVAL_NO_SIZE")
        cases = store._past_cases(session, before.past_size, store.naive_utc(now))  # noqa: SLF001
        ids = [case.turn_id for case in cases]
        at = store._iso(now) if ids else None  # noqa: SLF001
    store._put(row, {**before.as_dict(), "fixed_ids": ids, "fixed_at": at, "excluded_ids": []})  # noqa: SLF001
    _audit(session, int(viewer.user_id), AUDIT_SET_FIXED,
                 f"AI 시험 문제 고정 {len(ids)}문제" if ids else "AI 시험 문제 고정 풀기", {"count": len(ids), "at": at})
    session.flush()
    return store.read_eval_settings(session).as_dict()
