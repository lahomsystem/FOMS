"""옛 상담 AI 함수와 새 함수에 같은 자료를 넣고 견주는 도구."""

from __future__ import annotations

import dataclasses
import importlib
from types import SimpleNamespace
from typing import Any

#: 짧은 이름 → (옛 모듈, 새 모듈)
MODULES = {
    "settings": ("settings", "service.settings"),
    "rule_settings": ("rule_settings", "service.rule_settings"),
    "knowledge_doc": ("knowledge_doc", "service.knowledge_doc"),
    "masking": ("masking", "service.masking.mask"),
    "order_block": ("order_block", "service.order_block"),
    "store": ("store_products", "service.store_products"),
    "prompt": ("brain_prompt", "service.ai.prompt"),
    "ask": ("quote_brain", "service.quote.ai"),
    "calc": ("quote_calc", "service.quote.calc"),
    "check": ("quote_check", "service.quote.check"),
    "limits": ("quote_rules", "service.quote.rules"),
    "step": ("quote_step", "service.quote.step"),
}


def _side(name: str, package: str, column: int) -> SimpleNamespace:
    found = {short: importlib.import_module(f"{package}.{names[column]}") for short, names in MODULES.items()}
    return SimpleNamespace(name=name, **found)


OLD = _side("옛것", "foms.services.cs_agent", 0)
NEW = _side("새것", "foms.areas.assistant", 1)


def plain(value: Any) -> Any:
    """옛 클래스와 새 클래스의 값을 견줄 수 있게 이름과 칸으로 푼다."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        fields = {field.name: plain(getattr(value, field.name)) for field in dataclasses.fields(value)}
        return type(value).__name__, fields
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value).__name__, [plain(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return type(value).__name__, sorted(map(repr, value))
    return value


def outcome(run: Any, *args: Any, **kwargs: Any) -> Any:
    """돌려준 값이나, 낸 오류의 이름과 글."""
    try:
        return "답", plain(run(*args, **kwargs))
    except Exception as exc:  # noqa: BLE001 — 옛 함수와 새 함수가 낸 오류까지 견준다
        return "오류", type(exc).__name__, str(exc)
