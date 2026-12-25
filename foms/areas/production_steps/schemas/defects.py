"""defects.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

#: 거절 글(설계서 §4-3 — 해요체 한 문장)
DISABLED_MESSAGE = "지금은 불량 처리를 쓸 수 없어요."
RESOLVE_FORBIDDEN_MESSAGE = "불량 처리는 반장과 관리자만 할 수 있어요."
NOT_FOUND_MESSAGE = "불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요."
BAD_REQUEST_MESSAGE = "처리 값이 올바르지 않아요."
SAVE_FAILED_MESSAGE = "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."
