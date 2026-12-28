"""관리 패널 '새 모델 자동으로 쓰기' 칸."""

from __future__ import annotations

from foms.areas.assistant.service.settings_field import Field, KIND_BOOL

__all__ = ["AUTO_FIELD", "LATEST_MODEL_FIELDS"]
AUTO_FIELD = "auto_latest_model"

LATEST_MODEL_FIELDS: tuple[Field, ...] = (
    Field(AUTO_FIELD, "새 모델 자동으로 쓰기", KIND_BOOL, True, "모델 · 답 길이",
          help="Opus · Sonnet 새 모델이 나오면 하루 안에 시험 질문을 한 번 보내 보고, 답이 정상이면 바꿔 써요. 새 모델에서 "
               "오류가 세 번 이어지면 앞 모델로 돌아가요. 끄면 Opus 5.5 · Sonnet 5.5 를 써요. 학습 돈 상한이 비어 있으면 "
               "새 모델을 찾지 않아요"),
)
