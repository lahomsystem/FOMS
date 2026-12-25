"""한 달 셈과 읽기가 함께 쓰는 종류 이름."""

from __future__ import annotations

from foms.areas.crew_pay.service.statements import CLOSED_STATUSES as _CLOSED

ADVANCE_KIND = "ADVANCE"

#: 사본을 그대로 돌려주는 명세 상태(설계서 §5.2.4).
CLOSED_STATUSES = frozenset(_CLOSED)

#: 달 화면이 보는 날짜 찾기 표 종류 — 본 시공일 · AS 방문일 · 재시공 재방문일(열린 건 · 닫힌 건).
_SCHEDULE_KINDS = ("construction", "as_visit", "remake_visit", "remake_done")
