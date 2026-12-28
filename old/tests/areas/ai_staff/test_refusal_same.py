"""수준 고치기 · 평가 설정을 거절하는 오류가 옛것과 새것에서 같은 글과 칸을 갖는지 견준다."""

from __future__ import annotations

import pytest

from foms.areas.ai_staff.service import levels as new_levels
from foms.areas.ai_staff.service.evals import settings as new_evals
from foms.services.ai_staff import evals_settings as old_evals
from foms.services.ai_staff import levels as old_levels

PAIRS = [(old_levels, new_levels, "LevelError"), (old_evals, new_evals, "EvalError")]


@pytest.mark.parametrize("old, new, name", PAIRS)
def test_every_refusal_reads_the_same(old, new, name):
    assert old.MESSAGES == new.MESSAGES
    for code in old.MESSAGES:
        for fields in ((), ["직원.할 일", "past_size"]):
            made = [getattr(module, name)(code, fields) for module in (old, new)]
            shown = [(str(error), error.args, error.code, error.fields, error.message, type(error).__name__) for error in made]
            assert shown[0] == shown[1]


@pytest.mark.parametrize("old, new, name", PAIRS)
def test_an_unknown_code_has_no_message(old, new, name):
    for module in (old, new):
        with pytest.raises(KeyError):
            getattr(module, name)("없는 코드").message


def test_one_kind_of_refusal_is_not_caught_as_the_other():
    assert not issubclass(new_levels.LevelError, new_evals.EvalError)
    assert not issubclass(new_evals.EvalError, new_levels.LevelError)
