"""누가 회사 지식을 열고, 결정하고, 물어볼 수 있는지가 옛 코드와 새 코드에서 똑같은지 모든 사람 · 경우로 견준다."""

from __future__ import annotations

import importlib
import itertools
from collections import Counter
from types import SimpleNamespace
from typing import Any, Optional

import pytest

from foms.areas.knowledge.service.ask import chat_access as new_ask
from foms.areas.knowledge.service.ask.chat_settings import ChatSettings
from foms.areas.knowledge.service.items import access as new_access
from foms.areas.knowledge.service.items import constants, scope

#: `import` 로 부르면 새 코드로 시험할 때 새 모듈로 바뀐다. 이름으로 부르면 늘 옛 모듈이다.
old_access, old_ask = (importlib.import_module(f"foms.services.brain.{name}") for name in ("access", "chat_access"))

ROLES = ("ADMIN", "MANAGER", "STAFF", "VIEWER", "PARTNER", "없는 역할", "")
TEAMS = ("CS", "DRAWING", "PRODUCTION", "SALES", None)
USERS = [None, *(SimpleNamespace(id=number, role=role, team=team, is_active=active, partner_org_id=partner)
                 for number, role, team, active, partner in itertools.product((7, None), ROLES, TEAMS, (True, False), (None, 3)))]
VIEWERS = [scope.Viewer(number, role, team or "", internal)
           for number, role, team, internal in itertools.product((7, None), ROLES, TEAMS, (True, False))]
OPS = ("create", "update", "retire", "delete", "link", "unlink")
LAYERS = (constants.LAYER_COMMON, *constants.LAYER_APPROVER_TEAMS, "없는 층", None)
TYPES = ((), ("door",), ("price_rule",), ("door", "policy"), ("question",), ("conflict", "door"), (None,))


def _who(viewer: Optional[Any]) -> Optional[tuple[Any, ...]]:
    return None if viewer is None else (viewer.user_id, viewer.role, viewer.team, viewer.internal)


def test_the_same_people_open_the_screen() -> None:
    opened: Counter[bool] = Counter()
    for user in USERS:
        was, now = _who(old_access.screen_viewer(user)), _who(new_access.screen_viewer(user))
        assert was == now
        assert old_access.can_open_screen(user) is new_access.can_open_screen(user) is (now is not None)
        opened[now is not None] += 1
    assert opened[True] and opened[False]


@pytest.mark.parametrize("name", ["name_approver", "wide_bins", "approver_layers"])
def test_the_same_people_decide_the_same_bins_and_layers(name: str) -> None:
    answers = set()
    for viewer in VIEWERS:
        was, now = getattr(old_access, name)(viewer), getattr(new_access, name)(viewer)
        assert was == now, viewer
        answers.add(now)
    assert len(answers) >= 2


def test_a_proposal_is_refused_with_the_same_words() -> None:
    said: Counter[Optional[str]] = Counter()
    for viewer, op, layer, types in itertools.product(VIEWERS, OPS, LAYERS, TYPES):
        for label_only, merge in itertools.product((False, True), repeat=2):
            case = {"op": op, "layer": layer, "types": types,
                    **({"label_only": True} if label_only else {}), **({"merge": True} if merge else {})}
            now = new_access.approval_problem(viewer, **case)
            assert old_access.approval_problem(viewer, **case) == now, (viewer, case)
            said[now] += 1
    assert len(said) == 6  # 된다는 답 하나와 안 된다는 글 다섯


@pytest.mark.parametrize("enabled, stage", [*itertools.product((True, False), ("admin", "leads", "all", "없는 단계"))])
def test_the_same_people_ask(enabled: bool, stage: str) -> None:
    cfg = ChatSettings({"enabled": enabled, "stage": stage})
    for user in USERS:
        for name in ("ask_viewer", "page_viewer"):
            assert _who(getattr(old_ask, name)(user, cfg)) == _who(getattr(new_ask, name)(user, cfg)), (name, user)
        known = new_ask.page_open_without_settings(user)
        assert old_ask.page_open_without_settings(user) is known
        assert known is None or known is (new_ask.page_viewer(user, cfg) is not None), user
