"""packing_access.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

#: 체크(쓰기)하는 팀 — 두 공장(사장님 2026-11-25 "생산 · 시공 · 관리자"). 생산팀은 아래 공장 몫 규칙으로 따로.
PACKING_WRITE_TEAMS: tuple[str, ...] = ("CONSTRUCTION",)

#: 목록을 보는 팀(예전 읽기 문 그대로 — 출고 · CS(회계 별칭) · 영업 · 시공).
PACKING_VIEW_TEAMS: tuple[str, ...] = ("CS", "SALES", "SHIPMENT", "CONSTRUCTION")

#: 공장 몫으로 묶이는 팀.
PRODUCTION_TEAMS: tuple[str, ...] = ("PRODUCTION",)

#: 읽기 문 거절 글(지금 글 그대로).
PACKING_DENIED_MESSAGE = "출고 패킹 수정 권한이 없습니다."
