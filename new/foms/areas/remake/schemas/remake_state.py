"""재시공 한 건의 상태 · 까닭과 화면에 쓰는 말."""

from __future__ import annotations

RECEIVED = "RECEIVED"
DRAWING_FIX = "DRAWING_FIX"
TO_FACTORY = "TO_FACTORY"
MAKING = "MAKING"
MADE = "MADE"

#: 열린 건 상태(평면 칸 ``orders.remake_status`` 에 들어가는 값).
OPEN_STATUSES: tuple[str, ...] = (RECEIVED, DRAWING_FIX, TO_FACTORY, MAKING, MADE)

#: 공장 화면에 보이는 상태.
FACTORY_STATUSES: tuple[str, ...] = (TO_FACTORY, MAKING)

#: 닫힌 건(재방문 [시공 완료])과 취소한 건. 건 안의 ``status`` 에만 남고 평면 칸은 비운다.
CLOSED = "CLOSED"
CANCELLED = "CANCELLED"

#: 상태마다 화면에 쓰는 말.
STATUS_WORDS: dict[str, str] = {RECEIVED: "접수", DRAWING_FIX: "도면 고치는 중", TO_FACTORY: "공장으로 넘어감",
                                MAKING: "만드는 중", MADE: "제작 완료"}

#: 기사님이 고르는 까닭(도면팀이 바꿀 수 있다)과 화면에 쓰는 말.
REASON_WORDS: dict[str, str] = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}
REASONS: tuple[str, ...] = tuple(REASON_WORDS)

#: 일정 줄 종류. 열린 건의 재방문 날은 화면(폰 · 출고 · 태블릿)이 읽고, 닫힌 건의 날은 정산만 읽는다.
VISIT_KIND = "remake_visit"
DONE_KIND = "remake_done"
