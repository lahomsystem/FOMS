"""두뇌 돈 — 값표 · 응답 돈 셈 · 보내기 전 예약할 최악값(순수 함수). :mod:`.brain_prompt` 가 이름을 그대로 내보낸다.

- :func:`usage_cost` — ``usage`` × :data:`PRICES`. 서버 쪽 대체가 돌았으면 ``usage.iterations`` 칸마다 그 칸의 모델 값으로
  센다(위 ``usage`` 는 답한 시도뿐이다). 값표에 없는 Opus · Sonnet(저절로 바뀐 새 모델)은 그 종류 값의 2배, 그 밖의 모르는
  모델은 칸마다 가장 비싼 값이다(:func:`price_of`) — 적게 세면 하루 상한이 샌다.
- Haiku 5.5 는 프롬프트가 :data:`LONG_PROMPT_TOKENS` 를 넘으면 그 요청 전체가 :data:`LONG_PROMPT_PRICES` 값이다.
- :func:`worst_case_cost` — 보내기 전 예약할 최악값이다(원장 R7-3). 고른 모델 단가로, 서버 쪽 대체를 보낼 때만
  :data:`FALLBACK_TARGETS` 단가와 견주어 큰 쪽을 쓰고 입력 · 출력을 모두 두 번 센다(:data:`FALLBACK_ATTEMPTS`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping

from foms.services.cs_agent.brain_media import media_tokens
from foms.services.cs_agent.brain_models import (
    BASE_MODELS, MODEL, MODEL_HAIKU, MODEL_SONNET, family_of, parse_model,
)

__all__ = [
    "FALLBACK_ATTEMPTS", "FALLBACK_TARGETS", "LONG_PROMPT_PRICES", "LONG_PROMPT_TOKENS", "PRICES",
    "RESERVE_OVERHEAD_TOKENS", "Price", "Tokens", "price_of", "usage_cost", "worst_case_cost",
]


@dataclass(frozen=True)
class Price:
    """백만 토큰당 달러."""

    input: Decimal
    output: Decimal
    cache_read: Decimal
    cache_write_5m: Decimal
    cache_write_1h: Decimal


_D = Decimal
#: 공개 정가(달러 / 백만 토큰 — 입력 · 출력 · 캐시 읽기 · 5분 쓰기 · 1시간 쓰기) — 공식 가격 페이지
#: (platform.claude.com/docs/en/about-claude/pricing) 2026-10-29 열람값 그대로. Opus 5.5 · Sonnet 5.5 의 캐시 읽기는 입력의
#: 0.05배다(다른 모델은 0.1배). 아래 셋(Opus 5 · Opus 4.8 · Sonnet 5)은 서버 쪽 대체가 답할 수 있는 모델이다.
PRICES: dict[str, Price] = {
    MODEL: Price(_D("4"), _D("20"), _D("0.20"), _D("5"), _D("8")),
    MODEL_SONNET: Price(_D("2"), _D("10"), _D("0.10"), _D("2.50"), _D("4")),
    MODEL_HAIKU: Price(_D("0.10"), _D("0.50"), _D("0.01"), _D("0.125"), _D("0.20")),
    # 5.6 둘은 새 모델 자동으로 쓰기(:mod:`.latest_models`)가 고른다 — 값은 5.5 와 같다(2026-12-22 열람).
    "claude-opus-5-6": Price(_D("4"), _D("20"), _D("0.20"), _D("5"), _D("8")),
    "claude-sonnet-5-6": Price(_D("2"), _D("10"), _D("0.10"), _D("2.50"), _D("4")),
    "claude-opus-5": Price(_D("5"), _D("25"), _D("0.50"), _D("6.25"), _D("10")),
    "claude-opus-4-8": Price(_D("5"), _D("25"), _D("0.50"), _D("6.25"), _D("10")),
    "claude-sonnet-5": Price(_D("2"), _D("10"), _D("0.20"), _D("2.50"), _D("4")),
}
#: 긴 프롬프트 값 — Haiku 5.5 는 한 요청의 프롬프트(입력 + 캐시 읽기 + 캐시 쓰기)가 10만 토큰을 넘으면 그 요청의 모든 칸이
#: 비싼 값이다(캐시 적중이 섞여도 — 가격 페이지 'Long context pricing' 10-29).
LONG_PROMPT_TOKENS = 100_000
LONG_PROMPT_PRICES: dict[str, Price] = {MODEL_HAIKU: Price(_D("0.50"), _D("2.50"), _D("0.05"), _D("0.625"), _D("1"))}
#: 서버 쪽 대체(``fallbacks="default"``)가 답할 수 있는 모델 — 위 값표의 공식 대체 대상(Opus 5.5 → Opus 5 · Opus 4.8,
#: Sonnet 5.5 → Sonnet 5). 최악값 예약은 대체를 보낼 때만 이 단가와 견준다. 여기 없는 모델에 대체를 보내면 가장 비싼 값으로 센다.
FALLBACK_TARGETS: dict[str, tuple[str, ...]] = {
    MODEL: ("claude-opus-5", "claude-opus-4-8"),
    MODEL_SONNET: ("claude-sonnet-5",),
    "claude-opus-5-6": (MODEL, "claude-opus-5", "claude-opus-4-8"),
    "claude-sonnet-5-6": (MODEL_SONNET, "claude-sonnet-5"),
}
_PRICE_UNKNOWN = Price(*(max(getattr(p, name) for p in (*PRICES.values(), *LONG_PROMPT_PRICES.values()))
                         for name in Price.__dataclass_fields__))
_MILLION = Decimal(1_000_000)


def _doubled(family: str) -> Price:
    """값표에 없는 새 모델의 값 — 같은 종류에서 번호가 가장 높은 모델 값의 2배(값을 확인할 때까지 상한을 넘겨 쓰지 않게)."""
    newest = max((parsed[1], name) for name in PRICES if (parsed := parse_model(name)) and parsed[0] == family)[1]
    return Price(*(getattr(PRICES[newest], name) * 2 for name in Price.__dataclass_fields__))


_NEW_MODEL_PRICES: dict[str, Price] = {family: _doubled(family) for family in BASE_MODELS}


def price_of(model: str) -> Price:
    """모델 단가 — 값표에 없는 Opus · Sonnet 은 그 종류 값의 2배, 그 밖의 모르는 모델은 가장 비싼 값."""
    return PRICES.get(model) or _NEW_MODEL_PRICES.get(family_of(model) or "", _PRICE_UNKNOWN)


@dataclass(frozen=True)
class Tokens:
    """토큰 수(캐시 쓰기는 5분 · 1시간을 나눠 둔다)."""

    input: int = 0
    output: int = 0
    cache_read: int = 0
    write_5m: int = 0
    write_1h: int = 0

    @property
    def cache_write(self) -> int:
        """캐시 쓰기 합."""
        return self.write_5m + self.write_1h

    @property
    def prompt(self) -> int:
        """프롬프트 길이 = 입력 + 캐시 읽기 + 캐시 쓰기(긴 프롬프트 값을 고르는 기준)."""
        return self.input + self.cache_read + self.cache_write

    def __add__(self, other: "Tokens") -> "Tokens":
        """칸끼리 더한다."""
        return Tokens(*(getattr(self, n) + getattr(other, n) for n in Tokens.__dataclass_fields__))

    def cost(self, model: str) -> Decimal:
        """이 토큰(요청 하나)을 ``model`` 값으로 센 달러(표에 없으면 가장 비싼 값 · 긴 프롬프트면 그 모델의 비싼 값)."""
        p = price_of(model)
        if model in LONG_PROMPT_PRICES and self.prompt > LONG_PROMPT_TOKENS:
            p = LONG_PROMPT_PRICES[model]
        micro = (self.input * p.input + self.output * p.output + self.cache_read * p.cache_read
                 + self.write_5m * p.cache_write_5m + self.write_1h * p.cache_write_1h)
        return micro / _MILLION


def _count(obj: Any, name: str) -> int:
    """``usage`` 칸의 토큰 수(없거나 이상하면 0)."""
    value = getattr(obj, name, 0)
    return value if isinstance(value, int) and value > 0 else 0


def _tokens_of(entry: Any) -> Tokens:
    """usage(또는 iterations 칸 하나) → 토큰. 캐시 쓰기를 TTL 로 못 나누면 남는 몫은 비싼 1시간 값으로 센다."""
    written = _count(entry, "cache_creation_input_tokens")
    split = getattr(entry, "cache_creation", None)
    one_hour, five = _count(split, "ephemeral_1h_input_tokens"), _count(split, "ephemeral_5m_input_tokens")
    return Tokens(_count(entry, "input_tokens"), _count(entry, "output_tokens"),
                  _count(entry, "cache_read_input_tokens"), five, one_hour + max(0, written - one_hour - five))


def usage_cost(response: Any, *, model: str = MODEL) -> tuple[Tokens, Decimal]:
    """응답의 토큰 합 · 달러. ``usage.iterations`` 가 있으면 칸마다 그 칸의 모델 값으로(없으면 답한 모델 값으로) 센다.

    응답에 모델 칸이 없으면 보낸 모델(``model``) 값으로 센다.
    """
    usage = getattr(response, "usage", None)
    served_by = str(getattr(response, "model", None) or model)
    entries = list(getattr(usage, "iterations", None) or [])
    pairs = ([(_tokens_of(e), str(getattr(e, "model", None) or served_by)) for e in entries]
             or ([(_tokens_of(usage), served_by)] if usage is not None else []))
    total, cost = Tokens(), Decimal(0)
    for tokens, model in pairs:
        total, cost = total + tokens, cost + tokens.cost(model)
    return total, cost


#: 최악값 어림에 더하는 틀 토큰(메시지 · 블록 경계 · 구조화 출력 · 생각 설정이 붙이는 몫 — 넉넉히 잡은 어림).
RESERVE_OVERHEAD_TOKENS = 2000
#: 서버 쪽 대체를 보내면 최악값을 세는 시도 수 — 시도마다 따로 청구된다. 고른 모델이 쓰다가 거절하면 그 시도의 입력과
#: 그때까지 쓴 출력이 청구되고, 대체 모델이 같은 요청을 다시 읽어 ``max_tokens`` 까지 쓸 수 있다(거절과 대체 문서
#: 'Billing and rate limits' 10-29 — 기본 대체는 한 번 더 부른다). 입력 · 출력 모두 이만큼 센다(검수 R9 결정 10-29).
FALLBACK_ATTEMPTS = 2


def _reserve_prices(params: Mapping[str, Any]) -> list[Price]:
    """예약에 견줄 단가 — 고른 모델(긴 프롬프트 값까지), 서버 쪽 대체를 보내면 그 대체 대상도. 모르면 가장 비싼 값."""
    model = str(params.get("model"))
    names = [model]
    if params.get("fallbacks"):
        if model in FALLBACK_TARGETS:
            names += FALLBACK_TARGETS[model]
        elif family_of(model) is None:
            return [_PRICE_UNKNOWN]
        else:  # 값표에 없는 새 모델 — 대체 대상도 모르니 가장 비싼 값과 견준다
            return [price_of(model), _PRICE_UNKNOWN]
    return [*(price_of(name) for name in names), *(LONG_PROMPT_PRICES[name] for name in names if name in LONG_PROMPT_PRICES)]


def worst_case_cost(params: Mapping[str, Any]) -> Decimal:
    """보내기 한 번의 최악 돈(달러) — 보내기 전에 하루 돈 줄에 예약한다(원장 R7-3).

    = (입력 어림 × 입력 쪽 가장 비싼 단가(캐시 1시간 쓰기까지) + ``max_tokens`` 전부 × 가장 비싼 출력 단가) × 시도 수(서버
    쪽 대체를 보내면 :data:`FALLBACK_ATTEMPTS` — 시도마다 따로 청구된다, 아니면 1). 입력 어림은 요청 칸 JSON 의 글자 수 +
    :data:`RESERVE_OVERHEAD_TOKENS` 다(한글 1자 ≈ 1토큰 — 설계서 11절 가정, 영문 · 칸 이름 · 기호는 그보다 적게 든다).
    그림 · PDF(base64)는 글자 수에서 빼고 픽셀 · 쪽 식으로 따로 더한다(:mod:`.brain_media` — 설계서 17.11 (f)).
    단가는 고른 모델(Haiku 5.5 는 긴 프롬프트 값까지)이고, 서버 쪽 대체를 보낼 때만 :data:`FALLBACK_TARGETS`
    단가와 견주어 칸마다 큰 쪽이다(Haiku 5.5 는 대체를 보내지 않으니 Haiku 단가만). 표에 없는 모델은 가장 비싼 값이다.
    응답이 오면 실제 값으로 바로잡으니 넉넉한 쪽이 맞다.
    """
    prices = _reserve_prices(params)
    stripped, media = media_tokens(params)
    text = json.dumps(stripped, ensure_ascii=False, default=str)
    input_price = max(max(p.input, p.cache_write_5m, p.cache_write_1h) for p in prices)
    output_price = max(p.output for p in prices)
    attempts = FALLBACK_ATTEMPTS if params.get("fallbacks") else 1
    tokens_in = len(text) + RESERVE_OVERHEAD_TOKENS + media
    micro = (tokens_in * input_price + int(params["max_tokens"]) * output_price) * attempts
    return micro / _MILLION
