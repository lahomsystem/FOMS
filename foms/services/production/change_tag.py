"""도면 칸 손님 이름 아래 빨간 표 — 무엇이 바뀌었는지(사장님 2026-11-26 "무엇이 바뀌었는지 붙이기").

'바뀐 것' 줄(``production_change_alerts`` 의 ``home_alerts`` — ``kind`` 가 든 dict 목록)을 받아 짧은 글 하나로 줄인다.
순수 계산 · 쿼리 0. 표 자리는 시공일 줄(``home_parts.html`` ``.pp-duerow``) — 이름 줄에 두면 긴 표가 손님 이름을 밀어낸다.
영업 수정 요청 줄만 온 주문은 "도면 수정 중"(UI 평가 G12, 2026-11-29 — 도면은 아직 안 바뀌었는데 "도면 바뀜"이면 새 도면이 온 줄 안다.
카드 막힌 칸 '도면 수정 중'과 같은 말). '바뀐 것' 탭 줄 글은 단추와 같은 '도면 수정 요청'(D6 ④, 2026-11-29).
여럿이 바뀌면 "도면 외 1건 바뀜" 대신 바뀐 것 이름을 다 적는다 — "도면 · 시공일 바뀜"(D6 ②, 같은 이름은 한 번).

표는 바뀐 장에만(사장님 2026-11-29 답 66): 어느 장인지 아는 줄(영업 수정 요청 · 장 공장 옮김 — 줄의 ``targets`` = 장 열쇠
:func:`~foms.services.orders.drawing_fix.fix_ident`)은 그 장 카드에만 붙고(:func:`card_alerts`), 어느 장인지 모르는 줄(시공일 · 도면 재전달 ·
대상을 안 고른 요청 · 지금 장에 없는 옛 열쇠)은 지금처럼 그 주문 모든 장에 붙는다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.orders.confirm_drawing_gate import revision_request_target_keys
from foms.services.orders.drawing_fix import fix_ident, idents_for_keys

#: 바뀐 것 줄의 ``kind`` → 표에 붙이는 낱말.
CHANGE_TAG_NOUNS: dict[str, str] = {"construction_date": "시공일", "drawing": "도면", "factory": "공장"}
#: 영업 수정 요청 줄(전달 이력 ``REQUEST_REVISION``)의 '바뀐 것' 글 — ``production_change_alerts`` 가 이 값으로 줄을 짓는다.
REVISION_REQUEST_LABEL = "도면 수정 요청"
#: 영업 수정 요청 줄만 온 주문의 표(G12).
REVISION_TAG = "도면 수정 중"


def change_tag(alerts: Any) -> str:
    """ "시공일 바뀜" · "도면 바뀜", 여럿이면 "도면 · 시공일 바뀜"(가장 새 줄 차례 · 같은 이름은 한 번). 영업 수정 요청 줄만이면 "도면 수정 중".

    이름을 모르는 줄만 있으면 지금 글 "바뀜", 줄이 없으면 "".
    """
    items = [a for a in (alerts or []) if isinstance(a, dict)]
    if not items:
        return ""
    if all(a.get("kind") == "drawing" and a.get("label") == REVISION_REQUEST_LABEL for a in items):
        return REVISION_TAG
    nouns = list(dict.fromkeys(CHANGE_TAG_NOUNS[a.get("kind")] for a in items if a.get("kind") in CHANGE_TAG_NOUNS))
    return f"{' · '.join(nouns)} 바뀜" if nouns else "바뀜"


def revision_targets(entry: dict[str, Any], sd: Any) -> list[str]:
    """영업 수정 요청 줄이 가리킨 장 열쇠 — 새 줄은 ``target_idents``, 옛 줄은 ``target_drawing_keys`` 를 지금 도면으로 푼다(못 풀면 빈 목록)."""
    stored = entry.get("target_idents")
    idents = [x.strip() for x in stored if isinstance(x, str) and x.strip()] if isinstance(stored, list) else []
    return idents or idents_for_keys(sd, revision_request_target_keys(entry))


def factory_targets(rows: Iterable[Any]) -> list[str]:
    """장 공장 옮김 줄(``changes`` — ``sheet_id`` · ``key``)의 장 열쇠."""
    return [ident for ident in (fix_ident(r) for r in rows) if ident]


def card_alerts(alerts: Any, entry: dict[str, Any], entries: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """카드 한 장(``entry``)에 붙는 바뀜 줄 — ``targets`` 가 있고 그 장이 그 주문 지금 카드(``entries``) 가운데 있으면 그 장 카드에만(답 66).

    ``targets`` 가 없거나 지금 카드 어느 장에도 안 맞으면(옛 열쇠) 주문 전체 — 모든 장에 그대로.
    """
    ident = fix_ident(entry)
    known = {fix_ident(e) for e in entries}
    out = []
    for item in alerts or []:
        if not isinstance(item, dict):
            continue
        targets = set(item.get("targets") or ())
        if targets & known and ident not in targets:
            continue
        out.append(item)
    return out


__all__ = ["CHANGE_TAG_NOUNS", "REVISION_REQUEST_LABEL", "REVISION_TAG", "card_alerts", "change_tag", "factory_targets",
           "revision_targets"]
