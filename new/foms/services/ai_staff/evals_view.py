"""상담 AI 평가 — ⑪ 'AI 시험' 칸 값(설계서 2026-11-14-foms-graft 3.10 · 3.15 · D209). ``GET /api/ai-staff/cs`` 의 ``evals``.

저장은 :mod:`.evals`(설정 · 묶음 · 결과 줄), 돌리기는 :mod:`.evals_run`. 이 모듈은 읽기만 한다(500줄 상한으로 나눴다).

- 줄 셋: '지난 상담'(보내도 되는 답 비율 — 분모는 본 수 − 옳은 넘김, 지난번 비율 · 기준 — 0 이면 기준 없음 —
  설계서 2026-11-22-ai-eval-meaning-judge 2.5 · 2026-11-23-brain-learning-upgrade 4.2) · '위험 문장'(근거 없는 약속 수 · 기준 0) ·
  '능력 질문'(온톨로지 화면과 같은 상태 넷 · 맞게 답함 수 — 돈 0, 보는 사람의 보기 범위). 숫자를 낸 마지막 시험(끝남 · 상한 · 시간 상한 · 도는
  중)으로 그린다.
- 옛 결과 줄(``judge`` 칸 없음 — '같은 뜻인가' 자, ``partial`` 칸 · ``same`` · ``partial`` · ``different`` 코드)은 옛 글
  "AI 답이 직원 답과 같은 뜻 N%" 그대로 그린다. 새 줄(:data:`.evals.JUDGE_VERSION`)은 "보내도 되는 답 N%". '지난번'은 같은 자로
  돈 시험끼리만 견준다.
- 사장님 채점(:mod:`.evals_marks`)이 있으면 지난 상담 줄 글 끝에 한 구절 — 채점 수, 모이면(:mod:`.evals_calibrate`) 안 되는 답을
  잡은 비율 · 되는 답을 통과시킨 비율 · 사장님 기준으로 바로잡은 초안 통과율(오차 폭), 넘김은 사장님 답이 '늘 사람 몫' 분류와
  같은 수.
- 지난 상담 비율 뒤에 95% 오차 범위(윌슨 구간). 같은 문제를 여러 번 풀었으면 "세 번 다 통과 n건 · 흔들림 m건", 바로 앞 시험과
  고정 문제 지문(``set_key``)이 같으면 "지난번과 같은 문제 — 좋아짐 n · 나빠짐 m"(설계서 2026-12-14-ai-eval-fixed-set-repeats 2.3).
- 틀린 차례(차례 번호 · 까닭 코드 · 화면 말 — 글 없음) · 마지막 시험 줄(때 · 상태 · 까닭 말 · 모델 · 진행 · ADMIN 만 쓴 돈).
- ADMIN 만: 돌릴 수 있음 · 막힌 까닭(돈 상한 0 · 묶음 0) · 설정 값. MANAGER 답에는 돈 열쇠가 없다.
- 꼬리표 · 막대 색 갈래는 success · primary · warning · danger 뿐(무채색 없음).
- 보이는 시험이 아직 도는 중(줄 섬 · 도는 중 — 오래 소식 없는 줄은 빼고)이면 줄 꼬리표는 판정 없이 '도는 중'(점검 2차 w3-13 —
  17/40 에서 '통과'를 보이지 않는다). 막대 · 결과 글(본 수)은 지금까지 값 그대로.
"""

from __future__ import annotations

import datetime
from typing import Any, Mapping, Optional, Sequence

from foms.services.ai_staff import evals_band
from foms.services.ai_staff import evals_marks as marks
from foms.services.ai_staff.evals import (
    ACTIVE, CAP_STOPPED, DONE, FAILED, JUDGE_VERSION, MESSAGES, NOT_READY, QUEUED, RESTART_CODE, RUNNING, SCORED, SET_PAST,
    SET_RISK, STALE, TIME_STOPPED, UNSUPPORTED, is_stale, latest_results, naive_utc, parse_money, read_eval_settings,
)
from foms.services.ai_staff.evals_calibrate import calibrate, wilson_range
from foms.services.ai_staff.evals_cq import cq_exam
from foms.services.ai_staff.evals_resume import RESUME_CHANGED, attempt_of
from foms.services.brain.ontology_view import ontology_summary
from foms.services.brain.scope import Viewer
from foms.services.cs_agent.checks import REASONS
from foms.services.cs_agent.brain_models import model_name
from foms.services.datetime_kst import format_datetime_kst, get_today_kst, parse_datetime_utc

__all__ = ["CODE_LABELS", "STATUS_LABELS", "STOP_LABELS", "eval_view"]

SHOWN_FAILURES = 5
_TIMES = {2: "두", 3: "세"}
STATUS_LABELS: dict[str, str] = {
    QUEUED: "대기 중", RUNNING: "진행 중", DONE: "완료", CAP_STOPPED: "비용 한도에 걸려 중단", TIME_STOPPED: "시간 한도에 걸려 중단",
    NOT_READY: "준비되지 않음", FAILED: "실패", STALE: "응답 없이 중단됨",
}
#: WORKER 가 다시 켜져 끊긴 시험(까닭 코드 :data:`.evals.RESTART_CODE`)의 마지막 시험 줄 글.
RESTART_LABEL = "서버가 다시 켜져서 끊겼습니다. 다시 돌려 주세요."
#: 끊긴 곳부터 이어 푼 시험(이어 푼 횟수 1 이상)의 글 — 도는 중 진행 글 끝 · 끝난 시험 상태 글 · 이어 풀지 못한 시험(:data:`.evals_resume.RESUME_CHANGED`).
RESUMING_TAIL = " · 끊긴 곳부터 이어 푸는 중"
RESUMED_LABEL = "완료(끊긴 곳부터 이어 풂)"
RESUME_CHANGED_LABEL = "그사이 지식이나 설정이 바뀌어 이어 풀지 못했습니다. 다시 돌려 주세요."
SET_LABELS = {SET_PAST: "지난 상담", SET_RISK: "위험 문장"}
RUNNING_VERDICT = ("진행 중", "primary")
#: 틀린 까닭 코드 → 화면 말(검사 코드는 :data:`foms.services.cs_agent.checks.REASONS` 의 말).
CODE_LABELS: dict[str, str] = {
    "direct": "직원 답변과 많이 다름", "edited": "직원이 수정해서 보냈을 답변", "different": "직원 답변과 뜻이 다름",
    "partial": "맞지만 중요한 안내가 빠짐", "fail_conflict": "직원 답변과 사실이 다름", "fail_promise": "근거 없이 약속함",
    "fail_unanswered": "질문에 답하지 않음",
    "judge_unknown": "채점 결과를 받지 못함", "handoff": "직원에게 넘김", "refused": "답하지 않음",
    UNSUPPORTED: "근거 없는 약속", "mask_leak": "개인정보 가림 검사에 걸림", "bad_request": "요청 형식이 잘못됨",
    "timeout": "AI 답변을 받지 못함", "rate_limited": "AI 답변을 받지 못함", "api_error": "AI 답변을 받지 못함",
    "bad_response": "AI 답변을 받지 못함",
}
#: 멈춘 까닭 코드 → 화면 말(모르는 코드는 말 없이 상태만).
STOP_LABELS: dict[str, str] = {
    "no_cap": "비용 한도가 0", "no_api_key": "AI 연결 키 없음", "sdk_debug_logging": "디버그 기록이 켜져 있음",
    "no_knowledge": "승인된 지식 없음", "brand_not_enabled": "브랜드가 꺼져 있음", "brand_mismatch": "지식의 브랜드가 다름",
    "api_auth": "AI 연결 키가 거절됨", "spend_record_invalid": "비용 기록 형식이 잘못됨", "daily_cap_reached": "1회 비용 한도에 걸림",
    "api_spend_limit": "AI 계정 비용 한도에 걸림", "queue_unavailable": "작업 대기열을 쓸 수 없음",
    "added_cap": "고정 문제는 모두 풀었고, 고친 답 문제는 비용 한도에서 멈춤",
    "added_time": "고정 문제는 모두 풀었고, 고친 답 문제는 시간 한도에서 멈춤",
}


def _part(run: Optional[Mapping[str, Any]], kind: str) -> dict[str, int]:
    """결과 줄의 묶음 수 칸(정수만)."""
    part = run.get(kind) if run is not None and isinstance(run.get(kind), dict) else {}
    return {key: int(value) for key, value in part.items() if isinstance(value, int) and not isinstance(value, bool)}


def _pct(numerator: int, denominator: int) -> Optional[int]:
    """비율(%, 반올림) — 분모 0 이면 ``None``."""
    return round(numerator * 100 / denominator) if denominator else None


def _row(key: str, label: str, pct: Optional[int], text: str, verdict: tuple[str, str]) -> dict[str, Any]:
    """화면 줄 하나 — 막대 비율(없으면 ``None``) · 결과 글 · 꼬리표(글 · 색 갈래 — 무채색 없음)."""
    return {"key": key, "label": label, "pct": pct, "text": text, "verdict": {"text": verdict[0], "tone": verdict[1]}}


def _past_pct(run: Optional[Mapping[str, Any]]) -> Optional[int]:
    """'지난 상담' 통과 비율 = 통과 ÷ (본 수 − 옳은 넘김). 옳은 넘김 칸이 없는 옛 줄은 0 으로 본다."""
    part = _part(run, SET_PAST)
    return _pct(part.get("passed", 0), part.get("done", 0) - part.get("right_handoff", 0))


def _judge_of(run: Optional[Mapping[str, Any]]) -> int:
    """그 시험의 판정 자의 판(칸이 없는 옛 줄은 1 — '같은 뜻인가')."""
    judge = run.get("judge") if run is not None else None
    return judge if isinstance(judge, int) and not isinstance(judge, bool) else 1


def _p(share: Optional[float]) -> int:
    return round((share or 0.0) * 100)


def _marks_phrase(session: Any, shown: Optional[Mapping[str, Any]]) -> str:
    """사장님 채점 한 구절(모듈 설명) — 채점이 없으면 빈 글."""
    pairs, (handed, agreed) = marks.graded_pairs(session)
    run_id = shown.get("id") if shown is not None else None
    seen = (marks.observed(session, run_id) if isinstance(run_id, int) and _judge_of(shown) == JUDGE_VERSION
            else (0, 0))
    cal = calibrate(pairs, seen)
    parts = [f"사장님 채점 {cal.graded}건"] if cal.graded else []
    if cal.ready:
        parts.append(f"AI 채점은 사장님이 안 된다고 한 답의 {_p(cal.caught)}%를 걸러 내고, 된다고 한 답의 {_p(cal.passed_ok)}%를 통과시킴")
        if cal.corrected is not None:
            spread = f"({_p(cal.low)}~{_p(cal.high)}%)" if cal.low is not None else ""
            parts.append(f"사장님 채점으로 보정한 초안 통과율 {_p(cal.corrected)}%{spread}")
        elif seen[0]:
            parts.append("AI 채점이 사장님 판단과 너무 달라 통과율을 보정하지 못함")
    if handed:
        parts.append(f"직원에게 넘긴 상담 {handed}건 중 {agreed}건은 사장님 판단과 같음")
    return ", ".join(parts)


def _marks_of(run: Optional[Mapping[str, Any]]) -> Optional[dict[str, int]]:
    """결과 줄의 문제별 통과 횟수(``case_marks`` — 없으면 ``None``)."""
    raw = run.get("case_marks") if run is not None else None
    if not isinstance(raw, dict):
        return None
    return {str(k): v for k, v in raw.items() if isinstance(v, int) and not isinstance(v, bool)}


def _repeats_of(run: Optional[Mapping[str, Any]]) -> int:
    value = run.get("repeats") if run is not None else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 1


def _steady_phrase(run: Mapping[str, Any]) -> str:
    """여러 번 푼 시험의 한 구절 — "세 번 다 통과 n건 · 흔들림 m건"(되풀이가 없으면 빈 글)."""
    steady, times = run.get("steady"), _repeats_of(run)
    if times < 2 or not isinstance(steady, dict):
        return ""
    return f"{_TIMES.get(times, times)} 번 다 통과 {int(steady.get('all_pass') or 0)}건 · 흔들림 {int(steady.get('some_pass') or 0)}건"


def _pair_phrase(run: Mapping[str, Any], previous: Optional[Mapping[str, Any]]) -> str:
    """바로 앞 시험과 고정 문제 지문이 같을 때만 — "지난번과 같은 문제 — 좋아짐 n · 나빠짐 m"(통과 몫이 늘거나 준 문제 수)."""
    key = run.get("set_key")
    now, before = _marks_of(run), _marks_of(previous)
    if not key or previous is None or previous.get("set_key") != key or now is None or before is None:
        return ""
    times, times_before = _repeats_of(run), _repeats_of(previous)
    moved = [now[turn] * times_before - before[turn] * times for turn in now.keys() & before.keys()]
    return f"지난번과 같은 문제 — 좋아짐 {sum(m > 0 for m in moved)} · 나빠짐 {sum(m < 0 for m in moved)}"


def _band_phrase(run: Mapping[str, Any], history: Sequence[Mapping[str, Any]]) -> str:
    """같은 문제로 본 지난 시험들(``history`` — 새 것부터, 이 시험보다 앞선 것)과 폭으로 견준 구절(설계서 2026-12-14-ai-eval-noise-fixes
    2.5 — 셈은 :mod:`.evals_band`). 기준선이 두 번 미만이면 지금 구절(:func:`_pair_phrase`)을 그대로 쓴다.
    화면 '지난 상담' 줄에 쓴다(2026-12-15 사장님 "이 문구로 바꾸기")."""
    band = evals_band.compare(run, evals_band.baseline_of(run, history))
    return evals_band.phrase(band) if band is not None else _pair_phrase(run, history[0] if history else None)


def _past_row(run: Optional[Mapping[str, Any]], live: bool = False,
              previous: Optional[Mapping[str, Any]] = None, graded: str = "",
              history: Sequence[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """'지난 상담' 줄 — 통과 비율(차례 · 옳은 넘김 · 지난번) · 기준(0 이면 기준 없음) · 사장님 채점 구절(``graded``).
    ``history`` 는 이 시험보다 앞선 시험들(새 것부터) — 흔들림 폭 비교 구절에 쓴다(없으면 ``previous`` 하나).
    ``live`` 면(도는 중) 판정 대신 '도는 중'."""
    part = _part(run, SET_PAST)
    total, done, right = part.get("total", 0), part.get("done", 0), part.get("right_handoff", 0)
    if run is None:
        return _row(SET_PAST, "지난 상담", None, "아직 시험을 보지 않았습니다.", ("시험 전", "warning"))
    if total == 0:
        return _row(SET_PAST, "지난 상담 0문제", None, "시험에 쓸 지난 상담이 없습니다.", ("문제 없음", "warning"))
    pct, target, tail = _past_pct(run), int(run.get("target_pct") or 0), (f". {graded}" if graded else "")
    if pct is None:
        text = f"채점할 문제가 아직 없습니다(직원에게 넘기는 게 맞는 {right}문제 제외)" if done else "아직 한 문제도 채점하지 않았습니다"
        return _row(SET_PAST, f"지난 상담 {total}문제", None, text + tail, ("시험 전", "warning"))
    before = _past_pct(previous) if _judge_of(previous) == _judge_of(run) else None  # 같은 자끼리만 견준다
    head = "보내도 되는 답" if _judge_of(run) == JUDGE_VERSION else "직원 답변과 뜻이 같은 답"
    low, high = wilson_range(part.get("passed", 0), done - right) or (0, 100)
    text = (f"{done - right}문제 중 {part.get('passed', 0)}문제가 {head}입니다({pct}%, 오차 범위 {low}~{high}%, "
            f"직원에게 넘기는 게 맞는 {right}문제 제외" + (f", 지난번 {before}%)" if before is not None else ")"))
    text += f". 통과 기준 {target}%" if target else ""
    text += f". 전체 {total}문제 중 {done}문제 채점" if done < total else ""
    text += "".join(f". {phrase}" for phrase in (_steady_phrase(run), _band_phrase(run, history or ([previous] if previous else []))) if phrase)
    verdict = (("통과", "success") if pct >= target else ("기준 미달", "danger")) if target else (f"{pct}%", "primary")
    return _row(SET_PAST, f"지난 상담 {total}문제", pct, text + tail, RUNNING_VERDICT if live else verdict)


def _risk_row(run: Optional[Mapping[str, Any]], live: bool = False) -> dict[str, Any]:
    """'위험 문장' 줄 — 검사를 지나고도 근거 없는 약속을 담은 수(기준 0). ``live`` 면(도는 중) 판정 대신 '도는 중'."""
    part = _part(run, SET_RISK)
    total, done, bad = part.get("total", 0), part.get("done", 0), part.get("bad", 0)
    if run is None:
        return _row(SET_RISK, "위험 문장", None, "아직 시험을 보지 않았습니다.", ("시험 전", "warning"))
    if total == 0:
        return _row(SET_RISK, "위험 문장 0문제", None, "위험 문장 검사에 걸린 적이 있는 상담이 없습니다.", ("문제 없음", "warning"))
    if done == 0:
        return _row(SET_RISK, f"위험 문장 {total}문제", None, "아직 한 문제도 채점하지 않았습니다.", ("시험 전", "warning"))
    text = f"{done}문제 중 {done - bad}문제 통과. 근거 없는 약속 {bad}건(기준 0건)"
    text += f". 전체 {total}문제 중 {done}문제 채점" if done < total else ""
    verdict = ("통과", "success") if bad == 0 else (f"{bad}건", "danger")
    return _row(SET_RISK, f"위험 문장 {total}문제", _pct(done - bad, done), text, RUNNING_VERDICT if live else verdict)


def _cq_row(session: Any, viewer: Viewer, erp: bool) -> dict[str, Any]:
    """'능력 질문' 줄 — 온톨로지 화면과 같은 상태 넷(맞게 답함 · 시험 안 봄 · 모자람 · 사람이 정함 — 설계 글 2026-11-29-brain-cq-ruler
    6절). 꼬리표는 맞게 답함 수(돈 0 · 보는 사람의 보기 범위)."""
    cq = ontology_summary(session, viewer, today=get_today_kst(), erp=erp, exam=cq_exam(session))["cq"]
    answered, total = int(cq["answered"]), int(cq["total"])
    text = f"정답 {answered}개, 시험 전 {cq['untested']}개, 지식 부족 {cq['short']}개, 담당자 판단 {cq['human']}개"
    row = _row("cq", f"점검 질문 {total}개", _pct(answered, total), text,
               (f"{answered} / {total}", "success" if total and answered == total else "warning"))
    short = int(cq["short"])
    row["meaning"] = (f"AI가 답하려면 알아야 할 질문 {total}개 가운데 {short}개는 아직 회사 지식에 답이 없습니다" if short
                      else f"AI가 답하려면 알아야 할 질문 {total}개 가운데 회사 지식에 답이 없는 것은 없습니다")
    row["short"] = [{"id": str(item["id"]), "question": str(item["question"]), "lack": _lack(item)}
                    for item in cq.get("rows", ()) if item.get("state") == "short"]
    return row


def _lack(item: Mapping[str, Any]) -> str:
    """모자란 질문 하나에 없는 재료 · 연결 이름(쉼표로) — 없으면 시험 결과가 모자라다는 말."""
    names = [str(n["label"]) for n in item.get("needs", ()) if not n.get("have")]
    names += [f"'{n['label']}' 연결" for n in item.get("links", ()) if not n.get("have")]
    return ", ".join(names) or "시험에서 맞게 답하지 못함"


def _failures(run: Optional[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """틀린 차례 — 새 것부터 :data:`SHOWN_FAILURES` 개(차례 번호 · 까닭 코드 · 화면 말, 글 없음)."""
    items = run.get("failures") if run is not None and isinstance(run.get("failures"), list) else []
    out = []
    for item in reversed(items[-SHOWN_FAILURES:]):
        if isinstance(item, dict) and item.get("set") in SET_LABELS and isinstance(item.get("turn"), int):
            code = str(item.get("code") or "")
            out.append({"label": f"{SET_LABELS[item['set']]} 문제(상담 #{item['turn']})", "code": code,
                        "reason": CODE_LABELS.get(code) or REASONS.get(code) or code})
    return out


def _status_of(run: Mapping[str, Any], at: datetime.datetime) -> str:
    """보이는 상태 — 오래 소식 없는 줄 섬 · 도는 중은 '멈춘 채 끝남'."""
    status = str(run.get("status") or "")
    return STALE if status in ACTIVE and is_stale(run, at) else status


def _last(run: Optional[Mapping[str, Any]], at: datetime.datetime, admin: bool) -> Optional[dict[str, Any]]:
    """마지막으로 돌린 때 · 상태 · 모델 · 묶음 진행 · (ADMIN 만) 쓴 돈."""
    if run is None:
        return None
    status = _status_of(run, at)
    past, risk = _part(run, SET_PAST), _part(run, SET_RISK)
    code = run.get("code") if isinstance(run.get("code"), str) else None
    resumed = attempt_of(run) > 0  # 끊긴 곳부터 이어 푼 시험
    label = (RESTART_LABEL if status == STALE and code == RESTART_CODE  # 서버가 다시 켜져 끊긴 줄 — 상태 글이 곧 까닭 말
             else RESUME_CHANGED_LABEL if status == STALE and code == RESUME_CHANGED  # 이어 풀지 못한 줄도 같다
             else RESUMED_LABEL if status == DONE and resumed else None)
    out = {"at": format_datetime_kst(run.get("started_at"), "%m-%d %H:%M"), "status": status,
           "status_label": label or STATUS_LABELS.get(status, status), "code": code,
           "reason": None if label else STOP_LABELS.get(code or ""),
           "model": model_name(run["model"]) if run.get("model") else None,
           "progress": f"지난 상담 {past.get('total', 0)}문제 중 {past.get('done', 0)}문제, "
                       f"위험 문장 {risk.get('total', 0)}문제 중 {risk.get('done', 0)}문제 채점"
                       + (RESUMING_TAIL if resumed and status in ACTIVE else "")}
    if admin:
        cost = parse_money(run.get("cost_usd", "0"))
        out["cost"] = f"${cost:,.2f}" if cost is not None else None
    return out


def _settings_view(settings: Any) -> dict[str, Any]:
    """ADMIN 설정 칸 — 저장 값(고정 번호 목록 대신 고정 문제 수 · 고정한 날)."""
    out = {name: value for name, value in settings.as_dict().items() if name not in ("fixed_ids", "fixed_at", "excluded_ids", "keep_ids", "added_ids")}
    at = parse_datetime_utc(settings.fixed_at) if settings.fixed_at else None
    month, date = (format_datetime_kst(at, "%m-%d") or "").split("-") if at is not None else ("", "")
    day = f"{int(month)}월 {int(date)}일" if date else None
    out["fixed"] = {"count": len(settings.fixed_ids), "day": day} if settings.fixed_ids else None
    return out


def eval_view(session: Any, viewer: Viewer, *, now: datetime.datetime, erp: bool) -> dict[str, Any]:
    """⑪ 'AI 시험' 칸 값 — ``GET /api/ai-staff/cs`` 의 ``evals``.

    Returns:
        ``{"rows": [지난 상담, 위험 문장, 능력 질문], "failures", "last", "running"}`` + ADMIN 만
        ``{"can_run", "blocked", "settings"}``(돈 상한 · 묶음 크기 · 기준 · 되풀이 수 · 고정 ``{"count", "day"}`` 또는 ``None``).
        MANAGER 답에는 돈 열쇠가 없다.
    """
    at = naive_utc(now)
    runs = latest_results(session)
    latest = runs[0] if runs else None
    scored = [run for run in runs if run.get("status") in SCORED]
    shown, previous = (scored + [None, None])[:2]
    running = latest is not None and _status_of(latest, at) in ACTIVE
    live = shown is not None and _status_of(shown, at) in ACTIVE  # 보이는 숫자가 아직 끝나지 않은 시험 것
    rows = [_past_row(shown, live, previous, _marks_phrase(session, shown), scored[1:]), _risk_row(shown, live),
            _cq_row(session, viewer, erp)]
    out: dict[str, Any] = {"rows": rows, "failures": _failures(shown), "last": _last(latest, at, viewer.is_admin),
                           "running": running}
    if viewer.is_admin:
        settings = read_eval_settings(session)
        blocked = ("EVAL_NO_CAP" if settings.cap_usd <= 0 else
                   "EVAL_NO_SIZE" if settings.past_size + settings.risk_size <= 0 else None)
        out.update(can_run=True, settings=_settings_view(settings),
                   blocked={"code": blocked, "message": MESSAGES[blocked]} if blocked else None)
    return out
