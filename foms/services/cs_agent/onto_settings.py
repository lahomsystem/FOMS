"""관리 패널 '바꿔 묻기 대응(온톨로지)' 칸 묶음 — 손님이 같은 뜻을 다른 말로 물어도 AI 가 답하게(사장님 11-11 '온톨로지화해야 다양한
변형에 대응').

운영 7일(11-11 무렵) '모름' 넘김 94건 가운데 69건을 직원이 바로 답했고, 보내기 전 검사의 '승인 안 된 숫자' 막힘이 67건이었다.
까닭 셋(:mod:`.ontology` 모듈 설명)마다 칸이 하나씩이고 처음 값은 모두 **끔**이다(끄면 예전 그대로).

- 숫자 같은 값: 숫자 검사가 같은 값을 알아본다(2주 = 2주일 = 14일 · 350mm = 35cm) · 손님이 말한 치수 · 개수는 되풀이해도 된다
  (금액 · 기간 · 날짜는 손님 글에서 가져오지 않는다 — D164).
- 다른 말 · 용어 · 규격 싣기: 회사 지식 표의 다른 이름과 지식 문서에 없는 용어 · 규격 · 절차 · 제품 라인 · 옵션 항목을 AI 에게 보여
  준다(그 글의 숫자도 승인 값).
- 같은 뜻이면 답하기: 지시문 8번을 '낱말이 달라도 뜻이 같으면 그 항목으로 답하고, 정말 없을 때만 넘긴다'로 바꾼다.
- 주문 확인해 답하기(설계서 2026-11-12 온톨로지 5.6 · D189 · D190): 손님 주문 자료가 있어야 답하는 문의일 때만 본인이 확인된
  ERP 주문 하나의 단계 · 날짜를 초안 재료에 싣는다(:mod:`.order_step`). 이 칸은 세 칸 묶음(:class:`OntoFlags`) 밖이다.
- 물건 찾아 따라가기(설계서 온톨로지 5절 · 5.0 · D196): 손님 글의 제품 · 옵션을 이름표로 찾아 걸린 규칙 id 를 차례 칸에
  싣는다(:mod:`.onto_find` · :mod:`.onto_block`). 다시 돌려 보기 뒤에 켜기를 묻는다.
- 공정 단계 · 제약 · 상황도 따라가기(빈 재료 채우기 3판 E · D205): 위 칸이 켜진 차례에 공정 단계 · 상황도 이름표로 찾고, 제품 ·
  옵션의 꼭 같이 · 같이 못 함을 싣고, 손님이 고른 조합이 같이 못 함이면 '제작 조건 확인'으로 넘긴다(:mod:`.onto_follow`).
- 뜻으로도 물건 찾기(D197 ②): 위 칸이 이름표로 아무것도 못 찾으면 가린 손님 글을 Voyage AI 벡터로 가까운 제품 · 옵션에
  잇는다(:mod:`.onto_meaning`). 가린 상담 글이 바깥으로 나가므로 처리방침 국외 이전 고침 · Voyage 학습 안 쓰기 뒤에 켠다.
- 뜻으로도 비슷한 상담 찾기(D197 ③): 지난 상담 고르기에 뜻이 가까운 사례를 섞는다(:mod:`.case_meaning`). 같은 조건.
:mod:`.settings` 가 이 모듈을 부르므로 여기서는 칸 꼴(:mod:`.settings_field`)만 가져온다.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from foms.services.cs_agent.handoff_rule_text import MODE_EVAL, MODE_OFF, MODE_ON, MODES
from foms.services.cs_agent.settings_field import KIND_BOOL, KIND_CHOICE, Field

__all__ = [
    "GROUP_ONTO", "ONTO_CASES_FIELD", "ONTO_FIELDS", "ONTO_FOLLOW_FIELD", "ONTO_GRAPH_FIELD", "ONTO_LABELS_FIELD",
    "ONTO_LINKS_FIELD", "ONTO_MEANING_FIELD", "ONTO_NUMBERS_FIELD", "ONTO_OFF", "ONTO_ORDER_FIELD", "ONTO_PROMPT_FIELD", "ONTO_WIDE_FIELD",
    "DATE_RULE_FIELD", "EVAL_CASES_FIELD", "SCHEDULE_FIELD", "OntoFlags", "date_rule_from", "onto_flags", "onto_wide_on", "schedule_on",
    "eval_cases_on", "onto_follow_on", "onto_graph_on", "onto_meaning_on", "order_lookup_on",
    "GENERAL_RULE_FIELD", "general_rule_mode", "with_general_rule",
]

GROUP_ONTO = "바꿔 묻기 대응(온톨로지)"
ONTO_NUMBERS_FIELD = "onto_numbers_enabled"
ONTO_LABELS_FIELD = "onto_labels_enabled"
ONTO_PROMPT_FIELD = "onto_prompt_enabled"
ONTO_ORDER_FIELD = "onto_order_enabled"
ONTO_GRAPH_FIELD = "onto_graph_enabled"
ONTO_FOLLOW_FIELD = "onto_follow_enabled"
ONTO_WIDE_FIELD = "onto_wide_enabled"
DATE_RULE_FIELD = "date_rule_enabled"
SCHEDULE_FIELD = "schedule_read_enabled"
ONTO_MEANING_FIELD = "onto_meaning_enabled"
ONTO_CASES_FIELD = "case_meaning_enabled"
ONTO_LINKS_FIELD = "onto_links_line_enabled"
EVAL_CASES_FIELD = "eval_cases_enabled"
GENERAL_RULE_FIELD = "general_rule_answer_mode"
_GENERAL_RULE_CHOICES = ((MODE_OFF, "끔"), (MODE_EVAL, "AI 시험에만"), (MODE_ON, "실제 초안에도"))

ONTO_FIELDS: tuple[Field, ...] = (
    Field(ONTO_NUMBERS_FIELD, "숫자 같은 값 알아보기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 보내기 전 숫자 검사가 같은 값을 알아봐요(2주 = 2주일 = 14일, 350mm = 35cm). 손님이 말한 치수 · 개수는 "
               "초안이 되풀이해도 돼요. 금액 · 기간 · 날짜는 지금처럼 회사 지식에 있는 것만 써요"),
    Field(ONTO_LABELS_FIELD, "다른 말 · 용어 · 규격 싣기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 회사 지식 항목의 '다른 이름'과 용어 · 규격 · 절차 · 제품 라인 · 옵션 항목(보기 범위 모두 · 반영된 것)을 AI 가 "
               "같이 봐요. 손님이 다른 말로 물어도 같은 항목을 찾기 쉬워져요"),
    Field(ONTO_PROMPT_FIELD, "같은 뜻이면 답하기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 AI 지시문이 '낱말 · 단위 · 맞춤법이 달라도 뜻이 같으면 그 항목으로 답하고, 회사 지식에 정말 없을 때만 "
               "직원에게 넘긴다'로 바뀌어요. 끄면 예전처럼 '확실하지 않으면 넘긴다'예요"),
    Field(ONTO_ORDER_FIELD, "주문 확인해 답하기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 손님이 일정 · 접수 · 도면 · AS 처럼 그 손님 주문을 봐야 답할 것을 물을 때만, 본인이 확인된 주문 하나의 단계 · "
               "날짜를 ERP 에서 읽어 초안에 써요. 확인이 안 되면 성함과 휴대폰 번호를 한 번 묻고(톡톡은 묻지 않고 넘겨요), "
               "일정 바꾸기는 AI 가 하지 않고 담당자에게 넘겨요. 금액 · 주소 · 전화는 AI 에게 주지 않아요"),
    Field(ONTO_GRAPH_FIELD, "물건 찾아 따라가기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 손님 글에 나온 제품 · 옵션을 회사 지식 표에서 이름(다른 이름 포함)으로 찾아, 그 물건에 걸린 정책 · 가격 규칙 · "
               "규격을 AI 가 같이 봐요. 금액은 싣지 않아요. 다시 돌려 보기로 나아진 걸 확인한 뒤 켜요"),
    Field(ONTO_FOLLOW_FIELD, "공정 단계 · 제약 · 상황도 따라가기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 '물건 찾아 따라가기'가 손님 글에 나온 공정 단계(실측 · 시공 같은)와 손님 사정(엘리베이터 없음 같은)도 회사 지식 "
               "표에서 이름으로 찾아, 거기 걸린 지식과 제품 · 옵션의 '꼭 같이 · 같이 못 함'을 AI 가 같이 봐요. 손님이 고른 조합이 "
               "'같이 못 함'에 걸리면 AI 가 안 된다고 답하지 않고 '제작 조건을 확인해야 해요'로 직원에게 넘겨요. 금액은 싣지 "
               "않아요. '물건 찾아 따라가기'가 켜져 있어야 해요"),
    Field(ONTO_WIDE_FIELD, "배운 지식 · 사장님 결정 · 더 자세한 규칙도 따라가기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 '물건 찾아 따라가기'가 그 물건에 이어 둔 배운 지식(사실 · 제작 조건 · 상황)과 그 물건이 든 옵션 묶음에 걸린 "
               "지식까지 찾고, 걸린 지식마다 그 지식이 따르는 사장님 결정과 더 자세히 푼 지식을 AI 가 같이 봐요. 번호와 이름만 "
               "싣고 금액은 싣지 않아요. '물건 찾아 따라가기'가 켜져 있어야 해요"),
    Field(DATE_RULE_FIELD, "규칙에 맞는 시공 날짜는 답하기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 손님이 물은 시공 날짜가 회사 규칙에 맞을 때(일요일 · 공휴일이 아니고 오늘부터 영업일로 6일 이상 뒤) AI 가 "
               "그 날짜에 가능하다고 답할 수 있어요. 그보다 이른 날이나 달을 안 적은 날짜는 지금처럼 직원에게 넘겨요. 끄면 AI 는 "
               "확인된 주문의 날짜가 아니면 날짜를 확답하지 않아요"),
    Field(SCHEDULE_FIELD, "출고 스케줄 보고 긴급 시공 안내하기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 손님이 빠른 시공을 물을 때 AI 가 출고 화면의 날짜별 남은 자수를 읽어, 수도권이고 남은 자수가 40자 이상인 날은 "
               " '가능해 보입니다 · 정확한 일정은 실측 당일 담당 플래너가 확인 후 안내'로 답해요. 남은 자수 같은 숫자는 "
               "손님에게 말하지 않고 직원 참고에만 적어요. 켜기 전에 출고 설정의 시공팀 자수 · 휴무일이 맞는지 확인해 주세요"),
    Field(ONTO_MEANING_FIELD, "뜻으로도 물건 찾기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 '물건 찾아 따라가기'가 이름으로 아무것도 못 찾았을 때, 개인정보를 가린 손님 글을 Voyage AI 로 보내 뜻이 "
               "가까운 제품 · 옵션을 찾아요. 켜기 전에 개인정보 처리방침의 '국외 이전'에 Voyage AI(가린 상담 글)를 올리고 Voyage "
               "에서 '학습에 쓰지 않기'를 켜야 해요. 회사 지식 물어보기 설정의 '의미 찾기'와 그 하루 돈 상한도 켜져 있어야 해요"),
    Field(ONTO_CASES_FIELD, "뜻으로도 비슷한 상담 찾기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 AI 가 참고할 지난 상담을 고를 때 글자가 비슷한 것에 더해, 개인정보를 가린 손님 글을 Voyage AI 로 보내 뜻이 "
               "가까운 지난 상담도 같이 골라요. 회사 지식 물어보기 설정의 '의미 찾기' · 하루 돈 상한 · '상담 사례 벡터'가 켜져 "
               "있고 지난 상담 벡터를 채운 뒤에 효과가 있어요"),
    Field(ONTO_LINKS_FIELD, "이어진 지식 보이기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 AI 가 읽는 회사 지식 항목마다 이어진 지식 번호를 한 줄 붙여요(더 자세한 지식 · 쓰는 용어 · 꼭 같이 · 같이 못 함). "
               "'다른 말 · 용어 · 규격 싣기'가 켜져 있을 때만 들어요"),
    Field(EVAL_CASES_FIELD, "AI 시험에 비슷한 지난 상담 넣기", KIND_BOOL, False, GROUP_ONTO,
          help="켜면 AI 시험이 문제를 풀 때 실제 초안처럼 '비슷한 지난 상담' 칸을 같이 줘요. 그 문제보다 앞선 상담만, 같은 상담의 "
               "것은 빼고 골라서 답이 미리 새지 않아요. 끄면 예전 시험 그대로예요. 켜고 끄며 번갈아 돌려 보면 지난 상담 칸이 "
               "점수를 올리는지 알 수 있어요"),
    Field(GENERAL_RULE_FIELD, "지식 규칙으로 먼저 답하기", KIND_CHOICE, MODE_OFF, GROUP_ONTO, _GENERAL_RULE_CHOICES,
          help="켜면 회사 지식에 손님이 물은 경우에 맞는 일반 규칙이 있을 때, AI 가 '확실하지 않다'며 직원에게 넘기지 않고 그 규칙으로 "
               "답한 뒤 어느 기준으로 답했는지 한 문장 붙여요. 금액 · 날짜 · 할인 · 하자는 지금처럼 넘겨요. 'AI 시험에만'이면 실제 "
               "상담 초안은 그대로예요"),
)


@dataclass(frozen=True)
class OntoFlags:
    """세 칸의 지금 값."""

    numbers: bool = False
    labels: bool = False
    prompt: bool = False
    links: bool = False  # 이어진 지식 줄('싣기'가 켜져 있을 때만 뜻이 있다 — any 에 넣지 않는다)

    @property
    def any(self) -> bool:
        return self.numbers or self.labels or self.prompt


ONTO_OFF = OntoFlags()


def onto_flags(cfg: Any) -> OntoFlags:
    """설정 → 세 칸(참일 때만 켬)."""
    return OntoFlags(numbers=cfg.get(ONTO_NUMBERS_FIELD) is True, labels=cfg.get(ONTO_LABELS_FIELD) is True,
                     prompt=cfg.get(ONTO_PROMPT_FIELD) is True, links=cfg.get(ONTO_LINKS_FIELD) is True)


def order_lookup_on(cfg: Any) -> bool:
    """'주문 확인해 답하기' 칸이 켜졌나(참일 때만)."""
    return cfg.get(ONTO_ORDER_FIELD) is True


def onto_graph_on(cfg: Any) -> bool:
    """'물건 찾아 따라가기' 칸이 켜졌나(참일 때만)."""
    return cfg.get(ONTO_GRAPH_FIELD) is True


def onto_follow_on(cfg: Any) -> bool:
    """'공정 단계 · 제약 · 상황도 따라가기' 칸이 켜졌나(참일 때만 — '물건 찾아 따라가기'가 꺼져 있으면 부르는 쪽이 보지 않는다)."""
    return cfg.get(ONTO_FOLLOW_FIELD) is True


def onto_wide_on(cfg: Any) -> bool:
    """'배운 지식 · 사장님 결정 · 더 자세한 규칙도 따라가기' 칸이 켜졌나(참일 때만 — '물건 찾아 따라가기'가 꺼져 있으면 부르는
    쪽이 보지 않는다)."""
    return cfg.get(ONTO_WIDE_FIELD) is True


def date_rule_from(cfg: Any, today: Any) -> Any:
    """'규칙에 맞는 시공 날짜는 답하기' 칸이 켜졌으면 오늘, 아니면 ``None``(:func:`.checks.check_draft` 의 ``rule_dates_from``)."""
    return today if cfg.get(DATE_RULE_FIELD) is True else None


def schedule_on(cfg: Any) -> bool:
    """'출고 스케줄 보고 긴급 시공 안내하기' 칸이 켜졌나(참일 때만)."""
    return cfg.get(SCHEDULE_FIELD) is True


def eval_cases_on(cfg: Any) -> bool:
    """'AI 시험에 비슷한 지난 상담 넣기' 칸이 켜졌나(참일 때만)."""
    return cfg.get(EVAL_CASES_FIELD) is True


def general_rule_mode(cfg: Any) -> str:
    """'지식 규칙으로 먼저 답하기' 칸의 값(``off`` · ``eval`` · ``on``) — 엉뚱한 값은 끔으로 읽는다."""
    value = cfg.get(GENERAL_RULE_FIELD)
    return value if value in MODES else MODE_OFF


def with_general_rule(knowledge: Any, cfg: Any, *, evaluating: bool = False) -> Any:
    """승인 지식에 '지식 규칙으로 먼저 답하기' 켬을 싣는다 — 실제 초안은 ``on`` 일 때만, AI 시험(``evaluating``)은 ``eval`` 이나 ``on`` 일 때."""
    mode = general_rule_mode(cfg)
    on = mode == MODE_ON or (evaluating and mode == MODE_EVAL)
    return replace(knowledge, general_rule=True) if on else knowledge


def onto_meaning_on(cfg: Any) -> bool:
    """'뜻으로도 물건 찾기' 칸이 켜졌나(참일 때만)."""
    return cfg.get(ONTO_MEANING_FIELD) is True
