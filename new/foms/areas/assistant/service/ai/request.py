"""구조화 답을 받는 두뇌 부르기의 요청 인자 틀."""

from __future__ import annotations

from typing import Any

from foms.areas.assistant.service.ai import call as brain
from foms.areas.assistant.service.settings import PanelSettings

__all__ = ["proposals_schema", "structured_params", "text_block"]


def text_block(text: str) -> dict[str, Any]:
    """글 블록 하나."""
    return {"type": "text", "text": text}


def proposals_schema(item: dict[str, Any]) -> dict[str, Any]:
    """안 목록 하나만 받는 구조화 출력 — ``item`` 은 안 하나의 꼴."""
    return {"type": "object", "additionalProperties": False, "required": ["proposals"],
            "properties": {"proposals": {"type": "array", "items": item}}}


def structured_params(*, model: str, max_tokens: int, effort: Any, schema: dict[str, Any],
                      system: list[dict[str, Any]], content: list[dict[str, Any]], cfg: PanelSettings) -> dict[str, Any]:
    """``beta.messages.create`` 인자 — 생각 adaptive · 구조화 출력 · 도구 없음, 서버 쪽 대체는 그 모델이 받을 때만."""
    params: dict[str, Any] = {
        "model": model, "max_tokens": max_tokens, "thinking": {"type": "adaptive"},
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        "system": system,
        "messages": [{"role": "user", "content": content}],
    }
    if cfg.fallback_on(model):
        params.update(betas=[brain.FALLBACK_BETA], fallbacks=brain.FALLBACKS)
    return params
