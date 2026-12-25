"""관리 패널의 '접목' 칸."""

from __future__ import annotations

from typing import Any

from foms.areas.assistant.service.settings_field import Field, KIND_BOOL

__all__ = ["GRAFT_ACTIONS_FIELD", "GRAFT_EVIDENCE_FIELD", "GRAFT_FIELDS", "GROUP_GRAFT", "actions_on", "evidence_on"]
GROUP_GRAFT = "접목(근거 줄 · 할 일 제안)"
GRAFT_EVIDENCE_FIELD = "graft_evidence_enabled"
GRAFT_ACTIONS_FIELD = "graft_actions_enabled"

GRAFT_FIELDS: tuple[Field, ...] = (
    Field(GRAFT_EVIDENCE_FIELD, "근거 줄 보이기", KIND_BOOL, False, GROUP_GRAFT,
          help="켜면 AI 초안이 쓴 회사 지식과 확인된 주문을 상담 차례에 남기고, 채널톡 작은 창 [수정하기]에 근거 칩을 셋까지 "
               "보여요. 칩을 누르면 FOMS 의 지식 카드 · 주문 화면이 새 창으로 열려요. 끄면 지금 그대로예요"),
    Field(GRAFT_ACTIONS_FIELD, "할 일 제안 만들기", KIND_BOOL, False, GROUP_GRAFT,
          help="켜면 본인이 확인된 주문에서 AS 접수 · 시공 메모 · 방문 옮기기 제안을 규칙으로 만들어 승인 대기로 보내요. 시공 "
               "메모는 작은 창에 [같이 넣기] · [빼기] 줄로 보이고, [같이 넣기]를 고른 채 답을 보내면 보낸 직원 이름으로 바로 "
               "넣어요. 채널톡 상담원에 이어진 FOMS 계정이 있어야 해요. 끄면 지금 그대로예요"),
)


def evidence_on(cfg: Any) -> bool:
    """'근거 줄 보이기' 칸이 켜졌나(참일 때만).

    Args:
        cfg: :func:`.settings.read_settings` 값(``get`` 이 되는 것).

    Returns:
        켜졌으면 True.
    """
    return cfg.get(GRAFT_EVIDENCE_FIELD) is True


def actions_on(cfg: Any) -> bool:
    """'할 일 제안 만들기' 칸이 켜졌나(참일 때만).

    Args:
        cfg: :func:`.settings.read_settings` 값.

    Returns:
        켜졌으면 True.
    """
    return cfg.get(GRAFT_ACTIONS_FIELD) is True
