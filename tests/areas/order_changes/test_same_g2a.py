"""있었던 일을 우리말로 옮기는 새 함수가 옛 함수와 글자 그대로 같은 답을 내는지 견준다."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from foms.areas.order_changes.service import event_description as new_text
from foms.areas.order_changes.service import event_words as new_words
from foms.services import order_event_display as old

_ROOT = Path(__file__).resolve().parents[3]
_UPPER = re.compile(r"[\"']([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)[\"']")
_EMITTED = re.compile(r"event_type\s*=\s*[\"'](\w+)[\"']")


def _event_types() -> list[Any]:
    """옛 코드에 적힌 이벤트 종류를 모두 모으고, 빈 값과 모르는 종류를 더한다."""
    found = set(_UPPER.findall(Path(old.__file__).read_text(encoding="utf-8")))
    for path in (_ROOT / "foms").rglob("*.py"):
        if "areas" not in path.parts:
            found.update(_EMITTED.findall(path.read_text(encoding="utf-8")))
    found.update({"order_updated", "manager_changed", "모르는종류", "UNKNOWN_EVENT", "", "  STAGE_CHANGED  "})
    return [None, *sorted(found)]


EVENT_TYPES = _event_types()

VALUES: list[Any] = [
    None, "", "  ", "none", "None", "NULL", True, False, 0, 1, 3.5,
    "true", " YES ", "1", "false", "No", "0", "아마도",
    "MEASURE", "실측", "PRODUCTION", "CS", "SALES", "DRAWING",
    "TRANSFERRED", "confirmed", "Sent", "approved", "REJECTED", " 2026-01-02 ",
    "홍길동, 김철수", {"approved": True, "approved_by_name": "이영희"}, {"approved": True},
    {"approved": False}, [1, 2],
]

PAYLOADS: list[dict[str, Any] | None] = [
    None,
    {},
    {"reason": "  손님 요청  "},
    {"reason": "   "},
    {"reason": "확인", "drawing_unconfirmed": True, "drawing_status": "TRANSFERRED"},
    {"drawing_unconfirmed": True, "drawing_status": "CONFIRMED"},
    {"drawing_unconfirmed": True, "drawing_status": ""},
    {"drawing_status": "PENDING"},
    {"gates": ["HOLD_ACTIVE", "HOLD_ACTIVE", "NEW_GATE", " "], "reason": "급함"},
    {"gate": "AS_ACTIVE"},
    {"assignee_names": ["홍길동", "김철수"]},
    {"assignee_names": [], "after": "홍길동, none, , 이영희"},
    {"after": "none"},
    {"after": ["홍길동"]},
    {"action": "모르는 처리"},
    {"target": "drawings.status"},
    {"target": "모르는 대상"},
    {"to": "SALES", "from": "CS"},
    {"to": ""},
    {"from": None, "to": True},
    {"before": "MEASURE", "after": "PRODUCTION"},
    {"after": "PENDING"},
    {"message": "알림 글"},
    {"summary": "", "status": 0},
    {"value": "값"},
    {"kind": "measure", "ok": True, "items": [1], "day": "2026-01-02", "team": "CS"},
]
PAYLOADS += [{"action": key} for key in old.CONSTRUCTION_UNDONE_TEXTS]

NAMES = [("", "", ""), ("진행 단계", "실측", "생산"), ("진행 단계", "실측", ""), ("진행 단계", "", "생산"), ("", "앞", "뒤")]


def _outcome(func: Any, *args: Any, **kwargs: Any) -> tuple[str, Any]:
    """답이나 예외(종류와 글)를 견줄 수 있는 꼴로 돌려준다."""
    try:
        return "ok", func(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 — 옛것과 새것의 예외까지 같은지 본다
        return type(error).__name__, str(error)


def _same(name: str, new_module: Any, *args: Any, **kwargs: Any) -> None:
    expected = _outcome(getattr(old, name), *args, **kwargs)
    assert _outcome(getattr(new_module, name), *args, **kwargs) == expected, (name, args, kwargs)


def test_event_types_are_collected() -> None:
    assert len(EVENT_TYPES) > 90


def test_event_type_names_are_same() -> None:
    for event_type in EVENT_TYPES:
        _same("translate_event_type_to_korean", new_words, event_type)


def test_payload_fields_are_same() -> None:
    for event_type in EVENT_TYPES:
        for field in ("to", "from", "before", "after", "other"):
            for value in VALUES:
                _same("translate_payload_field", new_words, event_type, field, value)


@pytest.mark.parametrize("target,before,after", NAMES)
def test_change_descriptions_are_same(target: str, before: str, after: str) -> None:
    for event_type in EVENT_TYPES:
        for payload in PAYLOADS:
            _same("generate_change_description", new_text, event_type, target, before, after, payload)


def test_timeline_lines_are_same() -> None:
    created = datetime(2026, 1, 2, 3, 4)
    for event_type in EVENT_TYPES:
        for payload in PAYLOADS:
            if payload is None:
                continue
            _same("format_timeline_description", new_text, event_type, payload)
            _same("format_timeline_meta", new_text, event_type, payload, actor_name="홍길동", created_at=created)
