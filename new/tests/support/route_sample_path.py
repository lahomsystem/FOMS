"""라우트 규칙에 맞는 임의 URL 만들기 — 보안 게이트 시험 두 파일의 같은 복사본을 모았다."""

from __future__ import annotations


def sample_path(rule, order_id: int) -> str:
    """규칙에 맞는 임의 URL. 정수 인자는 시험이 정한 주문 id."""
    values = {}
    for arg, conv in rule._converters.items():
        kind = type(conv).__name__
        if kind == "IntegerConverter":
            values[arg] = order_id
        elif kind == "PathConverter":
            values[arg] = f"orders/{order_id}/attachments/x.jpg"
        else:
            values[arg] = "x"
    return rule.build(values, append_unknown=False)[1]
