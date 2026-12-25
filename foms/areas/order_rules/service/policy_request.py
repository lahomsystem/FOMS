"""어느 주소가 어느 권한 정책을 따르는지 읽고, 화면에서 단추를 숨길지 정한다."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from foms.areas.order_rules.service.policy import POLICY_REGISTRY, evaluate_policy

_MANIFEST_PATH = Path(__file__).resolve().parents[4] / "docs/harness/foms_order_mutation_policy_manifest.json"

#: 권한을 따지지 않는 주소의 표시.
EXEMPT = "__EXEMPT__"


def load_policy_manifest() -> dict[str, Any]:
    """주소마다 어느 정책을 따르는지 적은 표(JSON)를 읽는다. 표가 없거나 깨졌으면 예외를 그대로 낸다."""
    with open(_MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)


class _RoutePolicies:
    """한 번 읽어 두는 주소 → 정책 이름. 앱 전체가 이 하나를 함께 본다."""

    def __init__(self) -> None:
        self._ids: Optional[dict[str, str]] = None

    @property
    def ids(self) -> dict[str, str]:
        """주소 → 정책 이름. 아직 읽지 않았으면 지금 읽는다(빈 표로 답하면 막아야 할 사람이 지나간다)."""
        if self._ids is None:
            return self.load()
        return self._ids

    def load(self) -> dict[str, str]:
        """표를 읽어 채운다. 표가 없거나 깨졌으면 예외를 그대로 내서, 앱이 뜰 때 부르면 뜨지 않게 한다."""
        routes = load_policy_manifest().get("routes", {})
        self._ids = {
            endpoint: EXEMPT if meta.get("mode") == "exempt" else meta["policy_id"]
            for endpoint, meta in routes.items()
            if isinstance(meta, dict)
        }
        return self._ids


ROUTE_POLICIES = _RoutePolicies()


def policy_id_for_endpoint(endpoint: Optional[str]) -> Optional[str]:
    """주소가 따르는 정책 이름. 권한을 따지지 않는 주소는 ``"__EXEMPT__"``, 표에 없으면 ``None``."""
    return ROUTE_POLICIES.ids.get(endpoint) if endpoint else None


def user_can(policy_id: str, user: Any, *, active_assignee_ids: Optional[list[int]] = None) -> bool:
    """UI 은닉용: 사용자가 policy_id command 를 (assignment 무관) 수행 가능한지.

    같은 policy_id 로 backend guard 와 UI 를 일치시킨다. assignment 는
    order 별이라 기본 미조회(control 노출 판정용); 실제 enforcement 는 backend 가 한다.

    Args:
        policy_id: :data:`POLICY_REGISTRY` 키.
        user: 현재 사용자.
        active_assignee_ids: 넘기면 assignment 까지 반영.

    Returns:
        허용 예상이면 True. 미등록 policy_id 는 False(fail-safe).
    """
    policy = POLICY_REGISTRY.get(policy_id)
    if policy is None:
        return False
    return evaluate_policy(policy, user, active_assignee_ids=active_assignee_ids).allowed
