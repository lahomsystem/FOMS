"""소스 · 화면 글에서 한 덩어리를 잘라 내는 시험 도우미 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations


def extract_js_function(src: str, name: str) -> str:
    """``function <name>(`` 선언을 중괄호 짝으로 잘라 낸다(테스트 전용 소형 추출기)."""
    start = src.index(f"function {name}(")
    depth, i = 0, src.index("{", start)
    while True:
        ch = src[i]
        depth += ch == "{"
        depth -= ch == "}"
        i += 1
        if depth == 0:
            return src[start:i]


def origin_block(body: str) -> str:
    """원 주문 줄만 잘라 낸다(다른 블록 문구와 안 섞이게)."""
    needle = 'data-wb-origin='
    at = body.find(needle)
    assert at >= 0, "원 주문 줄이 렌더되지 않았다"
    start = body.rfind("<div", 0, at)
    end = body.find('<div class="wb-cmp-title"', at)
    return body[start:end if end > 0 else len(body)]
