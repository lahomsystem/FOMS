"""단계가 바뀔 때 부르는 고리는 옛 코드와 새 코드가 한 목록을 함께 쓴다.

생산 구역은 옛 모듈의 목록에만 고리를 건다. 목록이 둘로 갈리면 새 코드에서 단계를 바꿀 때 그 고리가 빠진다.
"""

from foms.areas.drawing_fix.service import marks as new_marks
from foms.services.orders import drawing_fix_marks as old_marks


def test_stage_write_hooks_are_one_list() -> None:
    """새 자리의 목록이 옛 목록과 같은 물건이다."""
    assert new_marks.STAGE_WRITE_HOOKS is old_marks.STAGE_WRITE_HOOKS
