"""CSS 에서 ``@media`` 덩이 몸통 뽑기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations


def media_blocks(css: str, head: str) -> str:
    """head 로 여는 @media 덩이들의 몸통(중괄호 짝 맞춤) — 모두 이어 붙인 것."""
    out, at = [], 0
    while (i := css.find(head, at)) >= 0:
        depth, j = 1, i + len(head)
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        out.append(css[i + len(head):j - 1])
        at = j
    return "\n".join(out)
