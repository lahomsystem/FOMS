"""두뇌 모델 이름 — 관리 화면이 고르는 셋 · 이름 읽기(종류 · 번호). 가장 아래 모듈이라 다른 두뇌 모듈을 가져오지 않는다.

관리 화면의 Opus · Sonnet 값(:data:`MODEL` · :data:`MODEL_SONNET`)은 '그 종류'라는 뜻이다. 실제로 부르는 모델은
:mod:`.latest_models` 가 정한다(설계서 2026-12-22-brain-auto-latest-model).
"""

from __future__ import annotations

import re
from typing import Optional

__all__ = ["BASE_MODELS", "BRAIN_MODELS", "MODEL", "MODEL_HAIKU", "MODEL_SONNET", "SERVER_FALLBACK_MODELS", "family_of",
           "model_name", "parse_model"]

MODEL = "claude-opus-5-5"  # 처음 값(D44) — 관리 화면이 바꾸지 않으면 초안 · 의도 고르기 모두 이 모델
MODEL_SONNET, MODEL_HAIKU = "claude-sonnet-5-5", "claude-haiku-5-5"
#: 관리 화면에서 고를 수 있는 두뇌 모델 — 공식 문서(모델 개요 · 가격 · effort · 구조화 출력 · 거절과 대체, 2026-10-29 열람)로
#: id · 값 · 기능(적응형 생각 · effort low~max · ``output_config.format``)을 확인한 것만.
BRAIN_MODELS: tuple[str, ...] = (MODEL, MODEL_SONNET, MODEL_HAIKU)
#: 서버 쪽 대체(``fallbacks="default"``)를 받는 모델. Haiku 5.5 는 서버 쪽 대체가 없다 — 보내면 거절이 그대로 남고 목록
#: 꼴은 400 이라 보내지 않는다(거절과 대체 문서 10-29).
SERVER_FALLBACK_MODELS: frozenset[str] = frozenset({MODEL, MODEL_SONNET})
#: 저절로 새 모델로 바뀌는 종류 → 관리 화면에 저장되는 값(이력이 없거나 자동을 끄면 이 모델 그대로).
BASE_MODELS: dict[str, str] = {"opus": MODEL, "sonnet": MODEL_SONNET}
#: 고를 수 있는 이름 꼴 — 번호만 있는 것(``claude-opus-5-6`` · ``claude-opus-6``). 날짜 · 미리보기 이름은 맞지 않는다.
_MODEL_ID = re.compile(r"claude-(opus|sonnet|haiku)-(\d{1,2})(?:-(\d{1,2}))?")
_FAMILY = re.compile(r"claude-(opus|sonnet)-")


def parse_model(model: object) -> Optional[tuple[str, tuple[int, int]]]:
    """이름 → (종류, (큰 번호, 작은 번호)). 작은 번호가 없으면 0. 꼴이 다르면 ``None``."""
    found = _MODEL_ID.fullmatch(model) if isinstance(model, str) else None
    return (found[1], (int(found[2]), int(found[3] or 0))) if found else None


def family_of(model: object) -> Optional[str]:
    """돈을 셀 종류(``opus`` · ``sonnet``) — 날짜가 붙은 이름도 센다. 그 밖은 ``None``."""
    found = _FAMILY.match(model) if isinstance(model, str) else None
    return found[1] if found else None


def model_name(model: object) -> str:
    """화면 이름 — ``claude-opus-5-6`` → 'Opus 5.6', ``claude-opus-6`` → 'Opus 6'. 꼴이 다르면 받은 글 그대로."""
    parsed = parse_model(model)
    if parsed is None:
        return str(model)
    family, (major, minor) = parsed
    return f"{family.capitalize()} {major}" + (f".{minor}" if minor else "")
