"""관리 패널 '넘김 메모' 칸."""

from __future__ import annotations

from typing import Any

from foms.areas.assistant.service.settings_field import Field, KIND_BOOL

__all__ = [
    "GROUP_HANDOFF_MEMO", "HANDOFF_BUTTONS_FIELD", "HANDOFF_MEMO_FIELD", "HANDOFF_MEMO_FIELDS", "handoff_buttons_on",
    "handoff_memo_on",
]
GROUP_HANDOFF_MEMO = "넘김 메모(AI 가 초안을 안 쓴 상담)"
HANDOFF_MEMO_FIELD = "handoff_memo_enabled"
HANDOFF_BUTTONS_FIELD = "handoff_buttons_enabled"

HANDOFF_MEMO_FIELDS: tuple[Field, ...] = (
    Field(HANDOFF_MEMO_FIELD, "넘김 메모", KIND_BOOL, False, GROUP_HANDOFF_MEMO,
          help="켜면 AI 가 초안을 안 쓰고 넘긴 상담(회사 지식에 없음 · 불만 · 검사에 걸림 등)에 '직원이 직접 답해 주세요' "
               "메모를 한 번 남겨요. 왜 안 썼는지 쉬운 말로 적고, 손님에게는 안 보여요. 초안 스위치가 메모일 때만 올라가요"),
    Field(HANDOFF_BUTTONS_FIELD, "[배우기] · [흘리기] 단추", KIND_BOOL, False, GROUP_HANDOFF_MEMO,
          help="켜면 넘김 메모에 [배우기] · [흘리기] 단추가 붙어요. [배우기]는 채널톡 안 작은 창에서 직원이 답을 써 손님께 보내고, "
               "그 답을 그날 밤 배워요(주문 조회 · 불만 상담도). [흘리기]는 그 상담을 배우지 않아요. '[보내기] 버튼'이 켜져 있고 "
               "여는 곳이 '채널톡 안 작은 창'일 때만 붙어요"),
)


def handoff_memo_on(cfg: Any) -> bool:
    """설정의 넘김 메모 스위치(참일 때만 켬)."""
    return cfg.get(HANDOFF_MEMO_FIELD) is True


def handoff_buttons_on(cfg: Any) -> bool:
    """설정의 [배우기] · [흘리기] 단추 스위치(참일 때만 켬)."""
    return cfg.get(HANDOFF_BUTTONS_FIELD) is True
