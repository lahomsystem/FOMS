"""투영 나무 시험 도우미 — 음성 대조군용 복사본 만들기."""

import copy


def spec_without(spec: dict, path: tuple) -> dict:
    """``path`` 하나를 뺀 투영 나무 사본 — 음성 대조군용."""
    clone = copy.deepcopy(spec)
    node = clone
    for key in path[:-1]:
        node = node[key]
    del node[path[-1]]
    return clone
