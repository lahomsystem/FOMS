"""한 달 셈과 읽기가 함께 쓰는 종류 이름."""

from __future__ import annotations

ADVANCE_KIND = "ADVANCE"

STATUS_OPEN, STATUS_CLOSED, STATUS_PAID = "OPEN", "CLOSED", "PAID"

#: 그 달이 닫혔다는 명세 상태. 닫힌 달은 굳힌 사본을 그대로 돌려준다.
CLOSED_STATUSES = (STATUS_CLOSED, STATUS_PAID)

#: 달 화면이 보는 날짜 찾기 표 종류 — 본 시공일 · AS 방문일(지금 · 지난 방문) · 재시공 재방문일(열린 건 · 닫힌 건).
_SCHEDULE_KINDS = ("construction", "as_visit", "as_done", "remake_visit", "remake_done")
