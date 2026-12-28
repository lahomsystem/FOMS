"""상담 바퀴 셋이 옛 자리와 새 자리에서 같은 일을 하는지 본다 — 남은 줄 · 바깥에 보낸 것 · AI 에 보낸 글 · 돌려준 값."""

from __future__ import annotations

import pytest

from tests.areas.assistant.support.scenes import SCENES, SIDES, run

#: 장면이 정말 그 길을 탔다는 증거 — AI · 알림이 나간 수(바퀴마다 같으면 한 번만 적는다).
WENT_OUT = {
    "새 질문에 초안과 메모": {"ai": 3, "push": 3},
    "말 끝났는지 묻기": {"ai": 2},
    "스위치 꺼짐": {"ai": 0, "push": 0, "requests": 0},
    "배우기만": {"ai": 0, "push": 0},
}


@pytest.mark.parametrize(("name", "wheel"), [(name, wheel) for name, scene in SCENES.items() for wheel in scene.left])
def test_old_and_new_wheel_do_the_same(app, monkeypatch, name, wheel):
    scene = SCENES[name]
    old, new = (run(monkeypatch, scene, wheel, side) for side in SIDES)
    assert all(answer[0] == "답" for answer in old.returned), old.returned
    # 견줄 것이 비어 있지 않다: 장면이 벌어졌고, 나갔어야 할 것이 나갔다
    assert old.left == scene.left[wheel]
    if scene.loop_on:
        assert old.doors.count("requests") > 0 and old.rows != old.before
    if name in WENT_OUT:
        assert {kind: old.doors.count(kind) for kind in WENT_OUT[name]} == WENT_OUT[name]
    for what in ("before", "returned", "sent", "left", "asked", "rows"):
        assert getattr(new, what) == getattr(old, what), what
