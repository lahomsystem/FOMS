"""추가옵션이 어느 본품에 딸린 것인지 가린다."""

from __future__ import annotations

from typing import Any, Optional

#: 본품과 추가옵션을 견줄 사양 항목. '무몰딩' 안에도 '몰딩'이 들어 있어, 다른 값을 품은 긴 값을
#: 앞에 두고 먼저 찾는다.
SPEC_AXES = (
    ("몰딩", ("무몰딩", "몰딩")),
    ("문 방식", ("슬라이딩", "미닫이", "여닫이")),
    ("손잡이", ("피닉스바", "푸쉬")),
)

#: 그 본품에 딸렸다고 본 까닭(화면에 그대로 뜬다).
REASON_SEQUENCE = "수집 순서 — 바로 위 본품의 구성"
REASON_SEQUENCE_FIRST = "수집 순서 — 첫 본품의 구성"
REASON_SPEC = "사양 일치({axes})로 추정"
REASON_UNRESOLVED = "본품 사양이 갈린다 — 어느 본품의 구성인지 선택 필요"
REASON_NO_MAIN = "본품 없음"


def _text(value: Any) -> str:
    return str(value or "").strip()


def _axis_value(text: str) -> dict[str, str]:
    """글 하나에서 사양 항목별 값을 읽는다. 찾지 못한 항목은 넣지 않는다."""
    lowered = _text(text)
    found: dict[str, str] = {}
    for axis, values in SPEC_AXES:
        for value in values:
            if value in lowered:
                found[axis] = value
                break
    return found


def axis_values(product_name: str, option_text: str) -> dict[str, str]:
    """상품 한 줄의 사양 값. 고객이 고른 옵션을 먼저 따르고, 옵션에 없는 항목만 상품명에서 읽는다.

    Args:
        product_name: 상품명. 여러 상품이 함께 쓰는 이름이라 실제로 고른 것과 다를 수 있다.
        option_text: 고객이 고른 옵션의 글. 상품명과 다르면 이쪽이 맞다.

    Returns:
        ``{사양 항목: 값}``.
    """
    axes = _axis_value(product_name)
    axes.update(_axis_value(option_text))
    return axes


def _is_interleaved(is_main: list[bool]) -> bool:
    """본품 사이에 옵션이 끼어 있는가. 그렇다면 놓인 차례만으로 어느 본품의 옵션인지 알 수 있다."""
    mains = [i for i, flag in enumerate(is_main) if flag]
    if len(mains) < 2:
        return True
    return any(not is_main[i] for i in range(mains[0], mains[-1]))


def _spec_owner(addon_axes: dict[str, str],
                main_axes: list[tuple[int, dict[str, str]]]) -> tuple[Optional[int], str]:
    """사양이 맞는 본품이 하나뿐이면 그 본품을 고르고, 아니면 정하지 않는다."""
    if not addon_axes:
        return (None, REASON_UNRESOLVED)
    hits: list[tuple[int, list[str]]] = []
    for index, axes in main_axes:
        shared = [axis for axis in addon_axes if axis in axes]
        if shared and all(axes[axis] == addon_axes[axis] for axis in shared):
            hits.append((index, shared))
    if len(hits) == 1:
        index, shared = hits[0]
        return (index, REASON_SPEC.format(axes="·".join(shared)))
    return (None, REASON_UNRESOLVED)


def attribute_addons(rows: list[dict[str, Any]]) -> list[tuple[Optional[int], str]]:
    """줄마다 딸린 본품의 위치와 그렇게 본 까닭을 정한다.

    Args:
        rows: 수집한 차례대로 놓인 줄 목록. 줄마다
            ``{"is_main": bool, "product_name": str, "option_text": str}`` 이다.

    Returns:
        줄마다 ``(딸린 본품의 위치 또는 None, 사람이 읽는 까닭)``.
        본품 줄은 ``(None, "")`` 이고, 본품이 하나도 없으면 모두 ``(None, "본품 없음")`` 이다.
    """
    flags = [bool(row.get("is_main")) for row in rows]
    mains = [i for i, flag in enumerate(flags) if flag]
    out: list[tuple[Optional[int], str]] = [(None, "")] * len(rows)
    if not mains:
        return [(None, REASON_NO_MAIN) if not flag else (None, "") for flag in flags]

    if _is_interleaved(flags):
        current: Optional[int] = None
        for index, row in enumerate(rows):
            if flags[index]:
                current = index
                continue
            if current is None:
                out[index] = (mains[0], REASON_SEQUENCE_FIRST)
            else:
                out[index] = (current, REASON_SEQUENCE)
        return out

    # 본품이 앞에 몰려 있으면 차례로는 가를 수 없어 사양만 견준다.
    main_axes = [
        (index, axis_values(_text(rows[index].get("product_name")),
                            _text(rows[index].get("option_text"))))
        for index in mains
    ]
    for index, row in enumerate(rows):
        if flags[index]:
            continue
        addon_axes = axis_values(_text(row.get("product_name")),
                                 _text(row.get("option_text")))
        out[index] = _spec_owner(addon_axes, main_axes)
    return out
