"""스위치를 바꾸는 순간을 보는 도구가, 쓰던 탭의 장면을 무엇과 견주는지 본다."""

from __future__ import annotations

import pytest

from tools.qa.same_actions import Record
from tools.qa.switch_moment import whole_scenes

OLD = ("시작줄", "### 처음", "옛 화면", "### 누름", "옛 답", "!! 못 누름")
NEW = ("시작줄", "### 처음", "새 화면", "### 누름", "새 답")


def _is_same(*seen: str) -> bool:
    got = Record(list(seen), True)
    return whole_scenes(got, Record(list(OLD), True), Record(list(NEW), True)).lines == got.lines


@pytest.mark.parametrize("seen", [OLD, NEW, (*OLD[:3], *NEW[3:]), (*NEW[:3], *OLD[3:])])
def test_each_scene_may_be_wholly_old_or_wholly_new(seen: tuple[str, ...]) -> None:
    assert _is_same(*seen)


@pytest.mark.parametrize("seen", [
    (*OLD[:4], "옛 답에 새 단추가 섞임"),
    OLD[:3],
    (*OLD, "### 하나 더", "없던 장면"),
    ("### 처음", *OLD[2:]),
])
def test_a_mixed_or_missing_scene_is_different(seen: tuple[str, ...]) -> None:
    assert not _is_same(*seen)
