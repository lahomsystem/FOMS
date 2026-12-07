"""두뇌 사진 칸의 '표시한 벽' 줄 — 3139 꼴(오른쪽 + 아래 표시 → ㄱ자로 보임) · 마주 보는 두 벽 · 세 벽 · 표시 없는 벽 · 도면 첫 장에만.

합성 그림 줄(SimpleNamespace)만 — DB · 네트워크 0.
"""

from __future__ import annotations

from types import SimpleNamespace

from foms.services.cs_agent import brain_photos
from foms.services.cs_agent.brain_photos import photo_block
from foms.services.cs_agent.image_read import RULES_VERSION
from foms.services.cs_agent.image_store import DONE
from foms.services.cs_agent.photo_step import _entry

ABOUT = "견적 문의와 함께 보낸 평면도이며 노란 선이 설치를 원하는 자리로 보인다."


def wall(side, low=0, high=0, marked=True):
    return {"side": side, "marked": marked, "usable": True, "read_min_mm": low, "read_max_mm": high, "ends": "both_walls"}


def row(walls, *, kinds=("floor_plan",), position=0, spaces=True):
    shas = [f"sha{i}" for i in range(len(kinds))]
    images = [{"index": i, "kind": kind, "confidence": "high", **({"about_question": ABOUT} if i == 0 else {})}
              for i, kind in enumerate(kinds)]
    result = {"rules_version": RULES_VERSION, "batch": shas, "images": images, "confidence": "high",
              "spaces": [{"room": "작은방", "target": "marked", "walls": walls}] if spaces else []}
    return SimpleNamespace(state=DONE, result=result, sha256=shas[position], skip_code=None)


def text_of(*args, **kwargs):
    return _entry(1, row(*args, **kwargs)).text


def test_3139_right_and_bottom_marked_gives_wall_line_and_l_shape():
    text = text_of([wall("right", 3000, 3270), wall("bottom", 2100, 2100)])
    assert text == f"{ABOUT} — 표시한 벽: 작은방 오른쪽 3000~3270mm · 아래 2100mm — 두 벽이 꺾여 이어져 ㄱ자로 보임"
    assert len(text) <= brain_photos.TEXT_LIMIT
    block = photo_block([_entry(1, row([wall("right", 3000, 3270), wall("bottom", 2100, 2100)]))])
    print("\n".join(block))
    assert any("표시한 벽" in line and "ㄱ자로 보임" in line for line in block)


def test_facing_walls_only_has_no_l_shape():
    text = text_of([wall("left", 2400, 2400), wall("right", 2400, 2400)])
    assert "표시한 벽: 작은방 왼쪽 2400mm · 오른쪽 2400mm" in text
    assert "ㄱ자" not in text and "ㄷ자" not in text


def test_three_walls_is_u_shape():
    text = text_of([wall("left", 2000, 2000), wall("top", 2400, 2400), wall("right", 2000, 2000)])
    assert text.endswith("ㄷ자로 보임") and "ㄱ자" not in text


def test_unmarked_walls_are_left_out_and_no_marks_means_no_line():
    text = text_of([wall("right", 3000, 3270), wall("bottom", 2100, 2100, marked=False)])
    assert "아래" not in text and "ㄱ자" not in text and "오른쪽 3000~3270mm" in text
    assert text_of([wall("right", 3000, 3270, marked=False)]) == ABOUT


def test_zero_length_leaves_only_the_side():
    assert "표시한 벽: 작은방 오른쪽 · 아래 — " in text_of([wall("right", 0, 0), wall("bottom", 0, 0)])


def test_no_spaces_is_the_same_as_before():
    assert text_of([], spaces=False) == ABOUT


def test_only_the_first_drawing_photo_gets_the_line():
    walls = [wall("right", 3000, 3000), wall("bottom", 2100, 2100)]
    kinds = ("site_photo", "floor_plan", "floor_plan")
    got = [_entry(1, row(walls, kinds=kinds, position=i)).text for i in range(3)]
    assert ["표시한 벽" in t for t in got] == [False, True, False]
