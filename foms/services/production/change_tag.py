"""도면 칸 손님 이름 아래 빨간 표 — 무엇이 바뀌었는지(사장님 2026-11-26 "무엇이 바뀌었는지 붙이기").

'바뀐 것' 줄(``production_change_alerts`` 의 ``home_alerts`` — ``kind`` 가 든 dict 목록)을 받아 짧은 글 하나로 줄인다.
순수 계산 · 쿼리 0. 표 자리는 시공일 줄(``home_parts.html`` ``.pp-duerow``) — 이름 줄에 두면 긴 표가 손님 이름을 밀어낸다.
영업 수정 요청 줄만 온 주문은 "도면 수정 중"(UI 평가 G12, 2026-11-29 — 도면은 아직 안 바뀌었는데 "도면 바뀜"이면 새 도면이 온 줄 안다.
카드 막힌 칸 '도면 수정 중'과 같은 말). '바뀐 것' 탭 줄 글('도면 수정요청')은 그대로다.
"""
from __future__ import annotations

from typing import Any

#: 바뀐 것 줄의 ``kind`` → 표에 붙이는 낱말.
CHANGE_TAG_NOUNS: dict[str, str] = {"construction_date": "시공일", "drawing": "도면", "factory": "공장"}
#: 영업 수정 요청 줄(전달 이력 ``REQUEST_REVISION``)의 '바뀐 것' 글 — ``production_change_alerts`` 가 이 값으로 줄을 짓는다.
REVISION_REQUEST_LABEL = "도면 수정요청"
#: 영업 수정 요청 줄만 온 주문의 표(G12).
REVISION_TAG = "도면 수정 중"


def change_tag(alerts: Any) -> str:
    """ "시공일 바뀜" · "도면 바뀜", 둘 이상이면 "시공일 외 1건 바뀜"(맨 앞 = 가장 새 줄). 영업 수정 요청 줄만이면 "도면 수정 중".

    이름을 모르는 줄만 있으면 지금 글 "바뀜", 줄이 없으면 "".
    """
    items = [a for a in (alerts or []) if isinstance(a, dict)]
    if not items:
        return ""
    if all(a.get("kind") == "drawing" and a.get("label") == REVISION_REQUEST_LABEL for a in items):
        return REVISION_TAG
    noun = next((CHANGE_TAG_NOUNS[a.get("kind")] for a in items if a.get("kind") in CHANGE_TAG_NOUNS), "")
    if not noun:
        return "바뀜"
    return f"{noun} 외 {len(items) - 1}건 바뀜" if len(items) > 1 else f"{noun} 바뀜"


__all__ = ["CHANGE_TAG_NOUNS", "REVISION_REQUEST_LABEL", "REVISION_TAG", "change_tag"]
