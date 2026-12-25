"""새 구역을 부르는 모양의 견본. 저장소 전체를 훑는 것은 ``test_layer_dependency_ratchet.py`` 다."""

from __future__ import annotations

import ast

import pytest

from tests.contracts.runtime.area_gate_scan import ungated_calls

OLD = "foms/services/sales/deduction.py"
RULES = "foms.areas.commission.service.rules"
IMPORT = "from foms.areas.commission.service import rules\n"


def _found(code: str, path: str = OLD) -> list[str]:
    return list(ungated_calls(path, ast.parse(code)))


@pytest.mark.parametrize("code", [
    IMPORT + 'def save(db):\n    if uses_new("commission"):\n        return rules.save(db)\n    return old(db)',
    IMPORT + 'def save(db):\n    if uses_new("commission"):\n        with one_job():\n            return rules.save(db)',
    IMPORT + 'def run(db):\n    if area_switch.uses_new_offline("commission", db):\n        return rules.run(db)',
    IMPORT + 'def save(db):\n    return rules.save(db) if uses_new("commission") else old(db)',
    "from ...areas.commission.service import rules as new\n"
    'def save(db):\n    if uses_new("commission"):\n        return new.save(db)',
    "from foms.services import areas_of_seoul\nareas_of_seoul.read()",
])
def test_calls_behind_the_right_switch_pass(code: str) -> None:
    assert _found(code) == []


@pytest.mark.parametrize("code", [
    IMPORT + "def save(db):\n    return rules.save(db)",
    IMPORT + 'def save(db):\n    if uses_new("settlement"):\n        return rules.save(db)',
    IMPORT + 'def save(db):\n    if uses_new("commission"):\n        return old(db)\n    else:\n        return rules.save(db)',
    IMPORT + 'def save(db):\n    if not uses_new("commission"):\n        return rules.save(db)',
    IMPORT,
    f'rules = import_module("{RULES}")',
])
def test_every_other_way_in_is_caught(code: str) -> None:
    assert _found(code) == [f"{OLD}::{RULES}"]


@pytest.mark.parametrize("code", ["from foms import areas\nareas.commission.save()", "import foms.areas\n",
                                  "import foms.areas.commission.service.rules\nfoms.areas.commission.service.rules.save()"])
def test_taking_the_whole_folder_is_caught(code: str) -> None:
    assert _found(code)


def test_the_installer_and_the_new_code_are_not_old_code() -> None:
    assert _found("from foms import areas\nareas.__path__", "foms/platform/new_areas.py") == []
    assert _found(IMPORT + "rules.save()", "foms/areas/settlement/service/pay.py") == []
