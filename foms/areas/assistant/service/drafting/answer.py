"""초안 차례에서 두뇌를 부르고 그 답을 차례 줄에 적는 일. 부르다 난 오류는 부른 쪽(:mod:`.run`)이 까닭마다 갈라 적는다."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from foms.areas.assistant.service.ai.prompt import DraftRequest, DraftResult
from foms.areas.assistant.service.drafting.read import ChatLine
from foms.areas.assistant.service.drafting.round import DraftPass
from foms.areas.assistant.service.graft_step import after_draft
from foms.areas.assistant.service.quote.step import merge_usage
from foms.areas.assistant.service.turns import record_brain_result
from foms.persistence.main.models import CsAgentTurn
from foms.services.brain.usage import count_doc_reads
from foms.services.datetime_kst import now_utc_naive


def needs_human(quote: Any) -> bool:
    """견적 계산이 안 돼(0원 · 가격 방식 · 제작 조건 …) 사람에게 넘길 차례인가."""
    return quote is not None and quote.human is not None


def quote_and_answer(ctx: DraftPass, row: CsAgentTurn, request: DraftRequest, lines: Sequence[ChatLine],
                     medium: Optional[str]) -> tuple[Any, Optional[DraftResult]]:
    """견적 계산을 넣고 재료 칸을 붙여 두뇌를 부른다 — (견적, 답). 사람에게 넘길 견적이면 두뇌를 부르지 않아 답이 ``None``."""
    quote = ctx.quote(row, request, lines)  # 견적 계산 넣기(C10-6) — 끔 · 견적 말 없음이면 None(예전 그대로)
    if needs_human(quote):
        return quote, None
    request = ctx.with_photos(row, quote.apply(request) if quote else request, lines)  # 손님 사진(17.11.1)
    request = ctx.order_first(row, request, lines)  # 성함 · 휴대폰을 물은 뒤면 주문 칸(온톨로지 5.6 — 끔이면 그대로)
    request = ctx.with_onto(row, request, lines)  # 걸린 물건 칸(온톨로지 5절 — 끔이면 그대로)
    request = ctx.with_schedule(row, request, lines)  # 출고 스케줄 칸(끔 · 빠른 시공 말 없음이면 그대로)
    ctx.summary.brain_calls += 1
    answer = ctx.brain(request, session=ctx.session, now=ctx.now)
    return quote, ctx.order_again(row, request, answer, lines, medium)


def record_answer(ctx: DraftPass, row: CsAgentTurn, answer: Any, quote: Any, lines: Sequence[ChatLine], *,
                  brand: str) -> Any:
    """두뇌 답을 차례 줄에 적는다 — 뽑기 · 사진 읽기 호출의 토큰 · 돈 · 시간까지 더한 답을 돌려준다."""
    result = ctx.photo_usage(row, merge_usage(answer, quote))
    ctx.summary.cache_cold += int(result.cache_marked and not result.cache_read_tokens)  # 표시 없는 요청(끔 · 밤)은 빼고
    record_brain_result(row, result)
    count_doc_reads(ctx.session, brand, result.evidence_ids, now=now_utc_naive())  # 회사 지식 쓰인 횟수(D105 — 따로 센다)
    after_draft(ctx, row, result, lines)  # 접목판 근거 줄 · 할 일 제안(관리 칸 둘 — 끔이면 설정 읽기뿐, 실패는 저장점 안)
    return result
