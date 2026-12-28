"""옛 코드를 고치면 새 코드도 함께 고쳐야 한다. 두 벌이 있는 동안 한쪽만 고친 것을 잡는다."""
from __future__ import annotations

from tools.qa import in_step


def test_new_code_is_in_step_with_the_old() -> None:
    found = in_step.look()
    assert found, "장부가 하나도 없다"
    assert not any(found.values()), in_step.report(found)
