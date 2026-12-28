"""두뇌 사진 칸에 더할 '표시한 벽' 한 줄 — 손님이 표시한 벽(그림 읽기 결과의 ``spaces[].walls[]``)을 글로 옮긴다(순수 함수).

그림 읽기 결과의 ``spaces`` 는 묶음 전체에 대한 것이라 어느 사진 것인지 가려지지 않는다. 같은 줄이 사진마다 되풀이되지 않게
묶음에서 도면 종류(평면도 · 손그림) 사진 중 첫 장(없으면 첫 장)에만 붙인다(:func:`is_wall_photo`).

- 표시한 벽(``marked``)만 싣는다. 길이는 ``read_min_mm`` ~ ``read_max_mm``(같으면 하나, 0 이거나 없으면 길이 없이 쪽만).
- 한 공간에서 이웃한 두 벽(가로 하나 + 세로 하나)이 표시됐으면 'ㄱ자로 보임', 세 벽 이상(가로 · 세로가 섞인 셋)이면 'ㄷ자로
  보임'. 마주 보는 두 벽만이면 붙이지 않는다. 확신이 낮을 수 있어 '보임' 으로 쓴다.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional

__all__ = ["WALLS_HEAD", "is_wall_photo", "marked_walls_text"]

WALLS_HEAD = "표시한 벽: "
SIDE_LABELS = {"right": "오른쪽", "left": "왼쪽", "top": "위", "bottom": "아래"}
_HORIZONTAL, _VERTICAL = frozenset({"top", "bottom"}), frozenset({"left", "right"})
_DRAWING_KINDS = ("floor_plan", "hand_sketch")


def is_wall_photo(result: Mapping[str, Any], index: int) -> bool:
    """묶음 결과에서 ``index`` 번 사진이 벽 줄을 받을 사진인가 — 도면 종류 첫 장, 도면이 없으면 첫 장."""
    indexes = []
    for item in result.get("images") or ():
        if isinstance(item, Mapping) and isinstance(item.get("index"), int) and not isinstance(item.get("index"), bool):
            indexes.append((item["index"], item.get("kind")))
    if not indexes:
        return False
    indexes.sort(key=lambda pair: pair[0])
    drawing = [i for i, kind in indexes if kind in _DRAWING_KINDS]
    return index == (drawing[0] if drawing else indexes[0][0])


def _length(wall: Mapping[str, Any]) -> str:
    """벽 길이 글 — ``3000~3270mm`` · ``2100mm`` · 길이를 모르면 빈 글."""
    low, high = (_mm(wall.get("read_min_mm")), _mm(wall.get("read_max_mm")))
    if low and high and high != low:
        return f" {min(low, high)}~{max(low, high)}mm"
    value = low or high
    return f" {value}mm" if value else ""


def _mm(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def _shape(sides: list[str]) -> str:
    """표시한 쪽들 → 'ㄱ자로 보임' · 'ㄷ자로 보임' · 빈 글."""
    horizontal, vertical = len(_HORIZONTAL.intersection(sides)), len(_VERTICAL.intersection(sides))
    if horizontal + vertical >= 3:
        return "ㄷ자로 보임"
    return "ㄱ자로 보임" if horizontal == 1 and vertical == 1 else ""


def _space_text(space: Mapping[str, Any]) -> tuple[str, str]:
    """공간 하나 → (``작은방 오른쪽 3000~3270mm · 아래 2100mm``, 꼴 글). 표시한 벽이 없으면 빈 글 둘."""
    sides: list[str] = []
    parts: list[str] = []
    for wall in space.get("walls") or ():
        side = wall.get("side") if isinstance(wall, Mapping) else None
        if not isinstance(wall, Mapping) or wall.get("marked") is not True or side not in SIDE_LABELS or side in sides:
            continue
        sides.append(side)
        parts.append(f"{SIDE_LABELS[side]}{_length(wall)}")
    if not parts:
        return "", ""
    room = str(space.get("room") or "").strip()
    return f"{room} {' · '.join(parts)}".strip(), _shape(sides)


def marked_walls_text(result: Mapping[str, Any]) -> Optional[str]:
    """그림 읽기 결과 → ``표시한 벽: 작은방 오른쪽 3000~3270mm · 아래 2100mm — 두 벽이 꺾여 이어져 ㄱ자로 보임``. 없으면 ``None``."""
    texts, shapes = [], []
    for space in result.get("spaces") or ():
        if not isinstance(space, Mapping):
            continue
        text, shape = _space_text(space)
        if text:
            texts.append(text)
            if shape:
                shapes.append(shape)
    if not texts:
        return None
    tail = ""
    if shapes:
        tail = (" — 두 벽이 꺾여 이어져 " if shapes[0] == "ㄱ자로 보임" else " — 세 벽이 이어져 ") + shapes[0]
    return f"{WALLS_HEAD}{' / '.join(texts)}{tail}"
