"""도면 조각 시험 도우미 — 내부 · 도어 쌍 만들기(복사본을 모았다)."""

from __future__ import annotations


def pairs(n, tx):
    out = []
    for i in range(n):
        out.append({"id": f"in{i}", "nw": 370, "nh": 598, "label": "정면·내부", "order": 2 * i, "tx": tx})
        out.append({"id": f"dr{i}", "nw": 370, "nh": 598, "label": "정면·도어", "order": 2 * i + 1, "tx": tx})
    return out
