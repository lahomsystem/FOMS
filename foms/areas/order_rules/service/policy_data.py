"""단계와 할 일을 정한 정책 파일을 읽는다."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from typing import Any, Dict, Optional

from foms.areas.order_rules.service.policy_constants import (
    DEFAULT_OWNER_TEAM_BY_STAGE,
    POLICY_PATH,
    QUEST_TEMPLATES_PATH,
    TEMPLATES_PATH,
)
from foms.services.error_logging import log_handled_exception

_CACHE: Dict[str, Any] = {
    "policy_mtime": None,
    "policy": None,
    "tpl_mtime": None,
    "templates": None,
    "quest_tpl_mtime": None,
    "quest_templates": None,
}


def _safe_read_json(path: str) -> Optional[Dict[str, Any]]:
    try:
        if not os.path.exists(path):
            return None
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file) or {}
    except Exception:  # noqa: BLE001 — 정책 파일이 깨져도 기본값으로 화면을 연다
        log_handled_exception("정책 파일을 읽다가 실패했다")
        return None


def _get_mtime(path: str) -> Optional[float]:
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def _default_policy() -> Dict[str, Any]:
    """정책 파일에 칸이 없을 때 그 칸을 채우는 값."""
    return {
        "version": 1,
        "rules": {
            "blueprint_sla_hours": 48,
            "measurement_imminent_business_days": 4,
            "construction_imminent_business_days": 3,
            "production_imminent_business_days": 2,
        },
        "teams": {"default_owner_team_by_stage": DEFAULT_OWNER_TEAM_BY_STAGE},
        "automation": {
            "enable_auto_tasks": True,
            "enable_stage_templates": True,
            "enabled_auto_keys": [
                "AUTO_URGENT",
                "AUTO_BLUEPRINT_48H",
                "AUTO_MEASURE_D4",
                "AUTO_CONSTRUCT_D3",
                "AUTO_PRODUCTION_D2",
            ],
        },
    }


def _default_templates() -> Dict[str, Any]:
    return {"version": 1, "stages": {}}


def _load_cached(name: str, mtime_name: str, path: str, make_default: Callable[[], Dict[str, Any]]) -> Dict[str, Any]:
    """JSON 파일을 읽어 기본값 위에 덮는다. 파일이 그대로면 앞서 읽은 것을 돌려준다.

    기본값에 있는 칸만 받고, 파일에 그 칸이 있으면 칸을 통째로 바꾼다(칸 안쪽까지 섞지 않는다).
    """
    mtime = _get_mtime(path)
    if _CACHE.get(name) is not None and _CACHE.get(mtime_name) == mtime:
        return _CACHE[name]

    merged = make_default()
    loaded = _safe_read_json(path) or {}
    merged.update({key: value for key, value in loaded.items() if key in merged and value is not None})
    _CACHE[mtime_name] = mtime
    _CACHE[name] = merged
    return merged


def get_policy() -> Dict[str, Any]:
    """정책 JSON. 파일이 없거나 깨져도 기본값으로 동작한다."""
    return _load_cached("policy", "policy_mtime", POLICY_PATH, _default_policy)


def get_task_templates() -> Dict[str, Any]:
    """단계마다 저절로 만드는 할 일의 본."""
    return _load_cached("templates", "tpl_mtime", TEMPLATES_PATH, _default_templates)


def get_quest_templates() -> Dict[str, Any]:
    """단계마다 승인받을 일의 본."""
    return _load_cached("quest_templates", "quest_tpl_mtime", QUEST_TEMPLATES_PATH, _default_templates)


def get_stage(sd: Dict[str, Any]) -> Optional[str]:
    """structured_data 에 적힌 지금 단계."""
    try:
        return ((sd or {}).get("workflow") or {}).get("stage")
    except Exception:  # noqa: BLE001 — 주문 자료의 모양이 어긋나도 단계 없음으로 본다
        log_handled_exception("주문의 진행 단계 칸을 읽다가 실패했다")
        return None


def recommend_owner_team(sd: Dict[str, Any]) -> Optional[str]:
    """저장/강제 변경 없이 stage 기반 추천 오너팀만 계산한다."""
    stage = get_stage(sd or {})
    if not stage:
        return None
    policy = get_policy()
    stage_map = ((policy.get("teams") or {}).get("default_owner_team_by_stage")) or DEFAULT_OWNER_TEAM_BY_STAGE
    if isinstance(stage_map, dict):
        return stage_map.get(stage)
    return DEFAULT_OWNER_TEAM_BY_STAGE.get(stage)
