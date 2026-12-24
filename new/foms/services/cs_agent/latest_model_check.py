"""새 Opus · Sonnet 찾기 — 학습 바퀴가 하루 한 번(KST) 부른다(설계서 2026-12-22-brain-auto-latest-model 3 · 4).

모델 목록(``client.models.list()`` — 돈 0)에서 지금 것보다 번호가 높고 우리 요청 꼴(적응형 생각 · 구조화 출력 · 그림 ·
effort)을 모두 받는 정식 모델을 고른다. 높은 것부터 손님 글이 없는 가짜 문의를 실제 초안과 같은 꼴로 한 번 보내 보고, 답이
정상일 때만 :func:`.latest_models.adopt` 로 바꾼다. 시험 돈은 학습 돈 줄에 센다.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Iterable, Mapping

import anthropic

from foms.services.cs_agent import brain, latest_models
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent.brain_models import BASE_MODELS, parse_model
from foms.services.cs_agent.brain_spend import BrainNotReady, BrainUnavailable, SpendCapReached, kst_now
from foms.services.cs_agent.knowledge_doc import KIND_FACT, STATUS_APPROVED, ApprovedKnowledge, KnowledgeItem
from foms.services.cs_agent.latest_model_settings import AUTO_FIELD
from foms.services.cs_agent.learning_brain import call_learning, off_reason
from foms.services.cs_agent.settings import PanelSettings

logger = logging.getLogger(__name__)

__all__ = ["CHECKED_TODAY", "NO_NEW_MODEL", "candidates", "run_latest_models"]

CHECKED_TODAY, NO_NEW_MODEL = "checked_today", "no_new_model"
_LIST_TIMEOUT_SECONDS, _TRIAL_TIMEOUT_SECONDS = 20.0, 60.0
_TRIAL_MAX_TOKENS = 4000
_EFFORTS = ("low", "medium", "high", "max")  # 관리 화면에서 고를 수 있는 생각 깊이
_BRAND = "LAHOM"
_KNOWLEDGE = ApprovedKnowledge(brand=_BRAND, version=0, items=(
    KnowledgeItem("trial-hours", KIND_FACT, STATUS_APPROVED, "전시장은 평일 오전 10시부터 오후 6시까지 엽니다."),))


def _supported(node: Any, *path: str) -> bool:
    """``capabilities`` 아래 칸이 ``supported`` 인가(칸이 없으면 아니다)."""
    for name in path:
        node = getattr(node, name, None)
    return getattr(node, "supported", None) is True


def _fits(info: Any) -> bool:
    """우리 요청 꼴을 모두 받는 정식 모델인가."""
    caps = getattr(info, "capabilities", None)
    return (getattr(info, "lifecycle", None) == "active" and _supported(caps, "thinking", "types", "adaptive")
            and _supported(caps, "structured_outputs") and _supported(caps, "image_input")
            and all(_supported(caps, "effort", level) for level in _EFFORTS))


def candidates(models: Iterable[Any], family: str, now_model: str, blocked: frozenset[str]) -> list[str]:
    """지금보다 높은 그 종류 모델(높은 것부터). 날짜 · 미리보기 이름은 이름 꼴에서 걸러진다."""
    floor = parse_model(now_model)[1]
    found = []
    for info in models:
        parsed = parse_model(getattr(info, "id", None))
        if parsed and parsed[0] == family and parsed[1] > floor and info.id not in blocked \
                and getattr(info, "line", None) in (None, family) and _fits(info):
            found.append((parsed[1], info.id))
    return [name for _version, name in sorted(found, reverse=True)]


def _list_models(client: Any) -> list[Any]:
    """모델 목록(모든 쪽). SDK 오류는 두뇌 오류로 바꾼다."""
    try:
        return list(client.with_options(timeout=_LIST_TIMEOUT_SECONDS, max_retries=1).models.list())
    except anthropic.APIError as exc:
        raise brain._failure_of(exc)[0] from None  # noqa: SLF001 — 오류 꼴은 두뇌 한 곳


def _trial_params(model: str, cfg: PanelSettings, now: datetime.datetime) -> dict[str, Any]:
    """실제 초안과 같은 요청 꼴 — 글만 가짜다."""
    request = prompt.DraftRequest(
        brand=_BRAND, chat_id="model-trial", medium=None, purpose=prompt.PURPOSE_DRAFT, daytime=False,
        messages=((prompt.ROLE_USER, "전시장은 몇 시까지 여나요?"),), customer_names=(), staff_names=(),
        knowledge=_KNOWLEDGE)
    values: Mapping[str, Any] = {**cfg.values, "draft_model": prompt.MODEL, "draft_effort": "low",
                                 "draft_max_tokens": _TRIAL_MAX_TOKENS}
    trial_cfg = PanelSettings(dict(values), cfg.version, cfg.fallback_fields)
    params = brain._params(request, prompt.render_conversation(request.messages), now, trial_cfg)  # noqa: SLF001
    return {**params, "model": model}


def _passed(response: Any) -> bool:
    """새 모델이 스스로(대체 없이) 읽을 수 있는 답을 냈나."""
    if getattr(response, "stop_reason", None) not in brain._STOP_ANSWERED or prompt.fallback_served(response):  # noqa: SLF001
        return False
    try:
        out = prompt.read_output(prompt.answer_text(response), intents=prompt.intent_choices(_KNOWLEDGE),
                                 evidence_ids=prompt.evidence_choices(_KNOWLEDGE))
    except prompt.OutputError:
        return False
    return bool(out["handoff"] or out["draft"].strip())


def _renew(session: Any, family: str, models: list[Any], *, cfg: PanelSettings, now: datetime.datetime,
           client: Any) -> str:
    """그 종류를 가장 높은 새 모델로. 결과 코드 — 새 모델 이름 · ``trial_failed`` · :data:`NO_NEW_MODEL`."""
    result = NO_NEW_MODEL
    names = candidates(models, family, latest_models.current(session, family).model, latest_models.blocked(session, family))
    for name in names:
        try:
            called = call_learning(session, _trial_params(name, cfg, now), cfg=cfg, now=now,
                                   timeout_s=_TRIAL_TIMEOUT_SECONDS, client=client)
        except BrainUnavailable as exc:  # 거절 · 시간 넘김 — 모델 탓인지 모르니 내일 다시 본다
            logger.warning("[CS 두뇌] 새 모델 시험 호출 실패 model=%s code=%s status=%s", name, exc.code, exc.status)
            result = "trial_failed"
            continue
        if _passed(called.response):
            if latest_models.adopt(session, family, name):
                return name
            return NO_NEW_MODEL
        logger.warning("[CS 두뇌] 새 모델 시험 답이 정상이 아니다 model=%s stop=%s", name,
                       getattr(called.response, "stop_reason", None))
        latest_models.note_trial_failure(session, family, name)
        result = "trial_failed"
    return result


def run_latest_models(session: Any, *, now: datetime.datetime, client: Any = None) -> dict[str, Any]:
    """하루 한 번 새 모델 찾기. 바뀐 것이 없으면 ``{"off": 까닭}``(바퀴 요약에 안 실린다), 있으면 종류별 결과. 커밋한다."""
    off, cfg = off_reason(session, AUTO_FIELD)
    if off is not None:
        return {"off": off}
    now = kst_now(now)
    brain._check_environment(need_key=client is None)  # noqa: SLF001 — 준비가 안 됐으면 오늘 몫을 쓰지 않는다
    if not latest_models.claim_day(session, now.date()):
        return {"off": CHECKED_TODAY}
    api = client if client is not None else brain._default_client()  # noqa: SLF001
    try:
        models = _list_models(api)
        out = {}
        for family in BASE_MODELS:
            try:
                out[family] = _renew(session, family, models, cfg=cfg, now=now, client=api)
            except (SpendCapReached, BrainNotReady) as exc:  # 돈 · 키 문제 — 다른 종류도 마찬가지라 멈춘다
                out[family] = exc.code
                break
    finally:
        if client is None:
            api.close()
    return out if any(code != NO_NEW_MODEL for code in out.values()) else {"off": NO_NEW_MODEL}
