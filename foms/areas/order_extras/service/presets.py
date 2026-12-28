"""추가 항목 프리셋을 읽고 저장한다."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.core.settings import saved_setting, write_setting

__all__ = ["MAX_PRESETS", "PresetError", "Presets", "can_edit", "clean_presets", "read_presets", "save_presets"]

SETTING_KEY = "order_extra_item_presets"
MAX_PRESETS = 30
MAX_LABEL = 40
MAX_AMOUNT = 100_000_000


class PresetError(ValueError):
    """저장할 수 없는 프리셋. 글은 화면에 그대로 보인다."""


@dataclass(frozen=True)
class Presets:
    """프리셋 목록과, 다른 사람이 먼저 고쳤는지 견줄 판 번호."""

    items: list[dict[str, Any]]
    version: int


def can_edit(user: Any) -> bool:
    """프리셋을 만들고 지울 수 있는 사람인지 본다. 관리자만 된다."""
    return bool(user) and str(getattr(user, "role", "") or "").strip().upper() == "ADMIN"


def _clean_one(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise PresetError("프리셋을 읽지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    # 주문에는 '이름 : 금액' 한 줄로 저장된다. 이름에 쌍점이나 줄바꿈이 있으면 금액을 잘못 읽는다.
    label = re.sub(r"[\s:：]+", " ", str(raw.get("label") or "")).strip()
    amount = raw.get("amount") or 0
    if not label:
        raise PresetError("항목명을 적어 주세요.")
    if len(label) > MAX_LABEL:
        raise PresetError(f"항목명은 {MAX_LABEL}자까지 적을 수 있습니다.")
    if isinstance(amount, bool) or not isinstance(amount, int) or not 0 <= amount <= MAX_AMOUNT:
        raise PresetError("금액을 다시 확인해 주세요.")
    return {"label": label, "amount": amount}


def clean_presets(raw: Any) -> list[dict[str, Any]]:
    """화면이 보낸 목록을 검사해 저장할 꼴로 만든다. 똑같은 항목은 하나만 남긴다."""
    if not isinstance(raw, list):
        raise PresetError("프리셋을 읽지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    kept: list[dict[str, Any]] = []
    for one in map(_clean_one, raw):
        if one not in kept:
            kept.append(one)
    if len(kept) > MAX_PRESETS:
        raise PresetError(f"프리셋은 {MAX_PRESETS}개까지 만들 수 있습니다.")
    return kept


def read_presets(db: Session | scoped_session) -> Presets:
    """저장된 프리셋."""
    saved = saved_setting(db, SETTING_KEY)
    items = saved.value.get("items") if isinstance(saved.value, dict) else None
    return Presets(list(items) if isinstance(items, list) else [], saved.version)


def save_presets(db: Session | scoped_session, raw: Any, version: int) -> Presets:
    """목록을 통째로 바꾼다. 커밋은 부르는 쪽이 한다."""
    items = clean_presets(raw)
    write_setting(db, SETTING_KEY, {"items": items}, expected_version=version, description="주문서 추가 항목 프리셋")
    return Presets(items, version + 1)
