"""AI 직원 지시문 보기."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Optional

from foms.areas.assistant.service.ai.brand import ai_brands
from foms.areas.ai_staff.service.registry import AGENTS, level_table
from foms.areas.ai_staff.service.sweeps import RULES
from foms.areas.assistant.service.ai.prompt import instructions
from foms.areas.assistant.service.handoff.rule_text import MODE_ON
from foms.areas.assistant.service.image.settings import MODE_DRAFT, image_mode
from foms.areas.assistant.service.onto.settings import general_rule_mode, onto_flags, order_lookup_on
from foms.areas.assistant.service.order_block import ORDER_RULES
from foms.areas.assistant.service.settings import read_settings
from foms.services.brain.chat_prompt import ERP_HEAD, ERP_RULES, SYSTEM
from foms.services.erp_actions.registry import ACTIONS, LEVEL_LABELS

__all__ = ["OUTSIDE_NOTE", "RULES_NOTE", "instructions_view"]
OUTSIDE_NOTE = "도면 AI 팀원의 지시문은 FOMS 밖에서 일주일에 한 번 실행되는 작업에 있어 여기서 볼 수 없습니다."
RULES_NOTE = "이 AI 직원은 AI 모델을 쓰지 않아 지시문이 없습니다. 아래 규칙에 따라서만 주문을 확인하고 제안을 만듭니다. 한 번에 30건까지 만들고, 규칙마다 고르게 나눕니다."
PROMPT_NOTE = "AI에게 보내는 지시문 그대로입니다. 여기서는 읽기만 할 수 있고, 수정하려면 개발 담당자에게 요청해 주세요."


def _cs_sections(session: Any) -> list[dict[str, str]]:

    cfg = read_settings(session, log=False)
    knowledge = SimpleNamespace(onto=SimpleNamespace(flags=onto_flags(cfg)),  # '같은 뜻이면 답하기' 판정만 읽는다
                                general_rule=general_rule_mode(cfg) == MODE_ON)  # 실제 초안과 같게 — 'AI 시험에만'은 켜지 않는다
    photos = image_mode(cfg) == MODE_DRAFT
    out = [{"title": f"초안 지시문({label})", "text": instructions(brand, cfg.get("draft_length"), photos, knowledge)}
           for brand, label in ai_brands().items()]
    if order_lookup_on(cfg):
        out.append({"title": "주문을 찾았을 때 추가되는 규칙", "text": "\n".join(ORDER_RULES)})
    return out


def _ask_sections() -> list[dict[str, str]]:

    rules = "\n".join(rule.replace("{key}", "주문 키") for rule in ERP_RULES)
    return [{"title": "물어보기 지시문", "text": SYSTEM},
            {"title": "주문을 읽었을 때 추가되는 규칙", "text": f"{ERP_HEAD}\n{rules}"}]


def _rule_sections(session: Any, key: str) -> list[dict[str, str]]:

    levels = level_table(session)[key]
    lines = []
    for rule in RULES.values():
        if rule.agent != key:
            continue
        spec = ACTIONS.get(rule.action)
        level = levels.get(rule.action)
        now = "하지 않음" if level is None else LEVEL_LABELS[level]
        lines.append(f"{rule.label}: '{spec.label if spec else rule.action}' 제안(현재 수준 {now})")
    return [{"title": "주문 확인 규칙", "text": "\n".join(lines)}]


def instructions_view(session: Any, key: Any) -> Optional[dict[str, Any]]:
    """직원 하나의 지시문(읽기만). 모르는 열쇠면 ``None``(API 404).

    Returns:
        ``{"key", "label", "kind", "note", "sections": [{"title", "text"}]}`` — ``kind`` 는 ``prompt``(모델 지시문) ·
        ``rules``(규칙 직원) · ``outside``(저장소 밖).
    """
    agent = AGENTS.get(key) if isinstance(key, str) else None
    if agent is None:
        return None
    if agent.key == "cs":
        kind, note, sections = "prompt", PROMPT_NOTE, _cs_sections(session)
    elif agent.key == "ask":
        kind, note, sections = "prompt", PROMPT_NOTE, _ask_sections()
    elif agent.trial:
        kind, note, sections = "rules", RULES_NOTE, _rule_sections(session, agent.key)
    else:
        kind, note, sections = "outside", OUTSIDE_NOTE, []
    return {"key": agent.key, "label": agent.label, "kind": kind, "note": note, "sections": sections}
