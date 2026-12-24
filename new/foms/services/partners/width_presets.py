"""명세서 "빼는 폭 단추" 목록 — 협력사마다 이름 · 뺄 폭 · 어느 품목에(설계서 docs/specs/2026-12-08-partner-statement-width-adjust_SPEC.md §6).

SystemSetting 한 줄(:data:`SETTINGS_KEY`)에 둔다. 양식 정보(:mod:`statement_profile`)와 같은 틀(줄 잠금 · ``version`` ·
``flag_modified``). 모양::

    {"orgs": {"<협력사 id>": [{"name": "스타일러 5벌", "minus": 680, "product": "스타일러 스윙 붙박이장"}, ...]}}

단추는 입력을 거드는 것일 뿐이다 — 누르면 그때의 폭과 이름이 명세서 줄에 복사된다. 단추를 고치거나 지워도 이미 만든 초안 ·
발행본은 바뀌지 않는다.
"""
from __future__ import annotations

import copy
import re
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.partners.item_options import _names
from foms.services.partners.price_list import active_price_list, iter_items
from models import SystemSetting

SETTINGS_KEY = "partner_width_presets"
MAX_PRESETS = 30
MAX_NAME = 20
MAX_MINUS = 5000


class PresetError(ValueError):
    """화면에 그대로 보일 수 있는 거부 이유. ``status`` 는 HTTP 코드."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _row(db) -> Optional[SystemSetting]:
    return db.get(SystemSetting, SETTINGS_KEY)


def _value(row: Optional[SystemSetting]) -> dict[str, Any]:
    return row.setting_value if row is not None and isinstance(row.setting_value, dict) else {}


def _public(raw: Any) -> list[dict[str, Any]]:
    """저장된 줄 → 화면에 내보낼 모양(깨진 줄은 거른다)."""
    out = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        try:
            minus = int(item.get("minus"))
        except (TypeError, ValueError):
            continue
        name = str(item.get("name") or "").strip()
        if name and minus >= 1:
            out.append({"name": name, "minus": minus, "product": str(item.get("product") or "").strip()})
    return out


def load_presets(db, org_id: int) -> dict[str, Any]:
    """이 협력사 단추 목록 + ``version``(줄이 아직 없으면 0)."""
    row = _row(db)
    orgs = _value(row).get("orgs")
    orgs = orgs if isinstance(orgs, dict) else {}
    return {"presets": _public(orgs.get(str(org_id))), "version": int(row.version or 1) if row is not None else 0}


def product_names(db, org_id: int) -> list[str]:
    """지금 단가표의 자 단가 제품 이름(고르는 목록) — 단가표가 없으면 빈 목록.

    명세서 줄 이름은 협력사가 고른 이름이라, 협력사 화면의 고르는 목록과 같은 규칙(고르는 이름 → 협력사 표기 → 단가표 이름)으로 만든다.
    """
    active = active_price_list(db, org_id)
    sheet = active.sheet if active is not None and isinstance(active.sheet, dict) else {}
    names: list[str] = []
    for _category, row, item in iter_items(sheet):
        if item.get("role") == "product" and item.get("kind") == "ja" and item.get("pickable") is not False:
            names.extend(name for name in _names(row, item) if name and name not in names)
    return names


def _clean(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        raise PresetError("단추 목록이 잘못되었습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    if len(raw) > MAX_PRESETS:
        raise PresetError(f"단추는 협력사마다 {MAX_PRESETS}개까지 만들 수 있습니다.")
    out, seen = [], set()
    for item in raw:
        item = item if isinstance(item, dict) else {}
        name = re.sub(r"\s+", " ", str(item.get("name") or "")).strip()
        if not 1 <= len(name) <= MAX_NAME:
            raise PresetError(f"단추 이름은 1~{MAX_NAME}자로 적어 주세요.")
        if name in seen:
            raise PresetError(f"단추 이름이 겹칩니다: {name}")
        seen.add(name)
        minus = item.get("minus")
        if isinstance(minus, bool) or not isinstance(minus, (int, str)) or not re.fullmatch(r"\d{1,6}", str(minus).strip()):
            raise PresetError(f"'{name}' 단추의 빼는 폭은 숫자(mm)로 적어 주세요.")
        minus = int(str(minus).strip())
        if not 1 <= minus <= MAX_MINUS:
            raise PresetError(f"'{name}' 단추의 빼는 폭은 1~{MAX_MINUS:,} 사이로 적어 주세요.")
        product = re.sub(r"\s+", " ", str(item.get("product") or "")).strip()[:200]
        out.append({"name": name, "minus": minus, "product": product})
    return out


def save_presets(db, org_id: int, raw: Any, *, base_version: Any) -> tuple[int, list[str]]:
    """이 협력사 단추 목록 통째 저장 → ``(새 version, 바뀐 단추 이름)``. 커밋은 부르는 쪽.

    화면이 본 ``base_version`` 과 지금 version 이 다르면 409(그사이 다른 사람이 저장함).
    """
    presets = _clean(raw)
    row = db.query(SystemSetting).filter(SystemSetting.setting_key == SETTINGS_KEY).with_for_update().first()
    current = int(row.version or 1) if row is not None else 0
    try:
        base = int(base_version or 0)
    except (TypeError, ValueError):
        base = -1
    if base != current:
        raise PresetError("그사이 다른 사람이 빼는 폭 단추를 저장했습니다. 화면을 새로 고친 뒤 다시 고쳐 주세요.", 409)
    value = copy.deepcopy(_value(row))
    orgs = value.get("orgs") if isinstance(value.get("orgs"), dict) else {}
    before = {p["name"]: p for p in _public(orgs.get(str(org_id)))}
    changed = sorted({p["name"] for p in presets if before.get(p["name"]) != p}
                     | {name for name in before if name not in {p["name"] for p in presets}})
    orgs[str(org_id)] = presets
    value["orgs"] = orgs
    if row is None:
        row = SystemSetting(setting_key=SETTINGS_KEY, description="협력사 명세서 빼는 폭 단추", version=1)
        db.add(row)
    else:
        row.version = current + 1
    row.setting_value = value
    flag_modified(row, "setting_value")
    db.flush()
    return int(row.version), changed
