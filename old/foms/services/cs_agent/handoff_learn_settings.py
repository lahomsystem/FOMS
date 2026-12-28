"""관리 패널 '넘긴 상담 배우기 → 회사 지식' 칸 묶음 — 직원이 직접 한 답을 날마다 배운다(사장님 11-11 · 11-19).

칸은 :mod:`.settings` 의 ``FIELDS`` 끝에 붙는다(같은 읽기 · 쓰기 · 수정 기록 길 — 말 끝남 판단 :mod:`.turn_end_settings` 와 같은
꼴). 처음 값은 **끔**이다. 켜면 밤마다(:mod:`.handoff_learning`) 지난 7일 넘긴 상담 가운데 직원이 직접 답한 사례를 **새 것부터
남김없이** 읽어(한 번에 '한 번에 읽는 사례 수'만 — 밤 창 안에서 여러 번) 회사 지식 제안(사실 · 정책 · 상황 · 제작 조건 · 비슷한
말 · 잇기)을 만든다. '배운 것 바로 반영'이 꺼져 있으면 '승인 대기' 카드로만 들어가고, 켜면 관문을 지난 안을 그 자리에서 반영한다
(사장님 11-19 — 지금 지식과 다른 말은 덮어쓰지 않고 승인 대기 ③ 에 엇갈림 카드로 모은다). 비상 정지 · 초안 끔 · 학습 돈 상한은
이 칸과 상관없이 막는다(:func:`.learning_brain.off_reason`). 모델은 주간 고침 안 모델 칸을 같이 쓴다.
"""

from __future__ import annotations

from foms.services.cs_agent.settings_field import KIND_BOOL, KIND_INT, Field

__all__ = ["AUTO_FIELD", "BACK_FIELD", "CACHE_FIELD", "CASES_FIELD", "CASE_LINK_FIELD", "EDIT_LEARN_FIELD", "GROUP_HANDOFF_LEARN",
           "EVAL_GROW_FIELD", "EVAL_LIVE_CONTEXT_FIELD", "HANDOFF_LEARN_FIELD", "HANDOFF_LEARN_FIELDS", "LINK_CALLS_FIELD", "LINK_DAY_FIELD", "LINK_FIELD",
           "ORPHAN_FIELD"]

GROUP_HANDOFF_LEARN = "넘긴 상담 배우기 → 회사 지식 제안"
HANDOFF_LEARN_FIELD, CASES_FIELD = "handoff_learn_enabled", "handoff_learn_cases"
EDIT_LEARN_FIELD = "edit_learn_enabled"
AUTO_FIELD = "learn_auto_enabled"
#: 밤 배우기 지식 목록 아껴 보내기(설계 글 2026-11-26 6절 — :mod:`.handoff_learning_cache`). 처음 끔 — 끄면 요청 꼴이 예전 그대로.
CACHE_FIELD = "handoff_learn_cache_enabled"
#: 밤 배우기 끝에 지식 이어 붙이기(설계 글 2026-11-26 7.1 · 7.2 — :mod:`.handoff_learning_link`). 처음 끔 — 끄면 모델을 부르지
#: 않는다. 한 밤 부르기 횟수 상한(한 번에 지식 20개까지).
LINK_FIELD, LINK_CALLS_FIELD = "handoff_learn_link_enabled", "handoff_learn_link_calls"
#: 밤 뒷길 — 새로 생기거나 이름표가 바뀐(합친) 지식을 그 이름을 말하는 옛 지식에도 잇기(설계 글 2026-11-29 연결 수명 단계 4 —
#: :mod:`.handoff_learning_back`). 처음 끔 — 끄면 표를 읽지 않고 이어 붙이기가 예전 그대로.
BACK_FIELD = "handoff_learn_link_back"
#: 낮에 사람이 승인한 지식 그날 이어 붙이기(설계 글 2026-12-12 — :mod:`.handoff_learning_day`). 처음 끔 — 끄면 모델도 표도 건드리지 않는다.
LINK_DAY_FIELD = "handoff_learn_link_day_enabled"
#: 외톨이 채우기 — 연결이 하나도 없는 옛 지식을 그 밤 남는 자리에 채워 잇기(:mod:`.handoff_learning_orphans`). 처음 끔 — 끄면
#: 표를 읽지 않고 이어 붙이기가 예전 그대로.
ORPHAN_FIELD = "handoff_learn_link_orphans"
#: 상담 사례가 기댄 회사 지식 잇기(설계 글 2026-12-12 — :mod:`foms.services.brain.case_link`). 처음 끔 — 끄면 표도 사례도 읽지 않는다.
CASE_LINK_FIELD = "case_link_enabled"
#: 직원이 고친 답에서 AI 시험 문제 후보 찾기(설계서 2026-12-15-ai-eval-grow-from-corrections — :mod:`foms.services.ai_staff.evals_grow`).
#: 처음 끔 — 끄면 표도 상담 차례도 읽지 않는다.
EVAL_GROW_FIELD = "eval_grow_enabled"
#: AI 시험의 앞 대화를 실제 초안처럼 채널톡에서 다시 읽은 최근 30개로(설계서 2026-12-16-eval-context-30-turns —
#: :mod:`foms.services.ai_staff.evals_context`). 처음 끔 — 끄면 시험은 저장된 앞 대화(6줄)로 예전 그대로 풀고 아무것도 읽지 않는다.
EVAL_LIVE_CONTEXT_FIELD = "eval_live_context_enabled"

HANDOFF_LEARN_FIELDS: tuple[Field, ...] = (
    Field(HANDOFF_LEARN_FIELD, "넘긴 상담 배우기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="밤마다 AI 가 몰라서 직원에게 넘긴 상담 가운데 직원이 직접 답한 것을 그 상담 전체 대화 · 손님 사진 설명과 같이 "
               "읽고 회사 지식(사실 · 정책 · 상황 · 제작 조건 · 손님이 쓰는 다른 이름)을 만들어요. 새 상담부터 남김없이 읽어요"
               "(불만 · 주문 조회 · 할인 · 환불 · 사람만 말하는 금액은 안 배워요)"),
    Field(CASES_FIELD, "한 번에 읽는 사례 수", KIND_INT, 20, GROUP_HANDOFF_LEARN, low=2, high=40, unit="개",
          help="한 번 부를 때 읽는 사례 수예요. 밤 창 안에서 남은 사례가 없을 때까지 여러 번 불러요. 한 번 읽은 사례는 다시 안 "
               "읽어요. 줄이면 사례마다 전체 대화를 더 길게 읽어요"),
    Field(EDIT_LEARN_FIELD, "초안이 나간 상담도 배우기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 같은 밤에 AI 초안을 직원이 고쳐 보냈거나, 초안을 안 쓰고 직접 답한 상담도 읽어요(전체 대화 · AI 초안 · "
               "직원 답 · 적어 둔 고친 까닭). '넘긴 상담 배우기'가 켜져 있어야 돌아요"),
    Field(AUTO_FIELD, "배운 것 바로 반영", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 배운 것을 승인 없이 그 밤에 회사 지식에 넣어요. 넣은 것은 회사 지식 'AI 가 배운 것'에서 보고 고치거나 "
               "지울 수 있어요. 지금 지식과 다른 말은 덮어쓰지 않고 '승인 대기'에 따로 모아요. 한 손님에게만 말한 금액 · "
               "날짜와 개인정보는 안 넣어요"),
    Field(CACHE_FIELD, "밤 배우기 지식 목록 아껴 보내기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 회사 지식 목록을 그 밤 첫 번에 맡겨 두고, 한 시간 안에 다시 부르면 맡겨 둔 목록을 훨씬 싼 값으로 다시 써요. "
               "그 밤에 새로 들어가거나 바뀐 지식은 따로 붙여 보내요. 맡기는 첫 번(모델마다 한 번)은 보통의 2배 값이에요"),
    Field(LINK_FIELD, "밤 배우기 끝에 지식 이어 붙이기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 밤 배우기가 끝난 뒤 그 밤 새로 배우거나 고친 지식을 이미 있는 회사 지식에 이어요. 글에 상대 이름이 그대로 "
               "있고 가리키는 지식이 하나뿐인 뻔한 연결은 '배운 것 바로 반영'이 켜져 있을 때 바로 넣고('AI 가 배운 것'에서 지울 "
               "수 있어요), 나머지는 '승인 대기'에 올려요. 금액 · 수량이 걸린 연결 · '같이 안 돼요' 연결 · 두 지식 합치기는 늘 "
               "여쭤요"),
    Field(LINK_CALLS_FIELD, "이어 붙이기 한 밤 횟수", KIND_INT, 3, GROUP_HANDOFF_LEARN, low=1, high=10, unit="번",
          help="한 밤에 이어 붙이기를 부르는 횟수 상한이에요. 한 번에 지식 20개까지 봐요. 학습 돈 상한 안에서만 불러요"),
    Field(BACK_FIELD, "새로 생기거나 합친 지식을 옛 지식에도 잇기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 이어 붙이기가 그 밤 새로 생기거나 이름이 바뀐(합친) 지식의 이름을 글에 말하는 옛 지식도 같이 봐요. 그 밤 "
               "새로 배운 지식이 먼저이고 남는 자리에 한 번에 10개까지예요. 넣는 규칙은 이어 붙이기와 같아요. "
               "'밤 배우기 끝에 지식 이어 붙이기'가 켜져 있어야 돌아요"),
    Field(ORPHAN_FIELD, "연결 없는 옛 지식도 이어 붙이기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 이어 붙이기가 연결이 하나도 없는 지식을 남는 자리에 채워 같이 봐요. 오래된 것부터이고 같은 지식은 14일에 "
               "한 번만 물어요. 넣는 규칙은 이어 붙이기와 같아요. '밤 배우기 끝에 지식 이어 붙이기'가 켜져 있어야 돌아요"),
    Field(LINK_DAY_FIELD, "승인한 지식 그날 이어 붙이기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 낮에 직원이 승인한 배운 지식을 그날 안에 이미 있는 회사 지식에 이어요. 밤 0시부터 7시에는 쉬고, AI 는 하루 "
               "세 번까지만 불러요. 글에 상대 이름이 그대로 있고 가리키는 지식이 하나뿐인 연결을 AI 도 맞다고 하면 '배운 것 바로 "
               "반영'이 켜져 있을 때 바로 넣고('AI 가 배운 것'에서 지울 수 있어요), 나머지는 '승인 대기'에 올려요. 학습 돈 상한 "
               "안에서만 불러요"),
    Field(CASE_LINK_FIELD, "상담 답이 기댄 회사 지식 잇기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 직원이 답한 지난 상담마다 그 답이 기댄 회사 지식을 AI 가 골라 적어 둬요. 확실하거나 꽤 맞는 것만 지식의 "
               "'받침 상담 수'에 세고, 애매하거나 맞는 지식이 없는 것은 세지 않아요. 맞는 지식이 없는 질문은 주제별로 모아 "
               "회사 지식 '승인 대기' 위쪽 한 줄에 보여요. 한 번에 몇 건씩 천천히 돌고, 하루 100건까지만 보고, 밤 0시부터 "
               "7시에는 쉬어요. 학습 돈 상한 안에서만 불러요. '의미 검색'과 '상담 사례 의미 검색 자료'가 켜져 있어야 돌아요"),
    Field(EVAL_GROW_FIELD, "직원이 고친 답으로 AI 시험 문제 늘리기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 직원이 고치거나 직접 쓴 지난 상담 가운데 AI 초안이 틀린 것을 하루 10건까지 AI 가 확인해요. 두 번 다 같은 까닭으로 "
               "틀렸으면 AI 시험 문제에 바로 넣고, 의견이 갈리면 사장님 확인을 기다려요. AI 시험을 돌리는 중에는 쉬고, 쓰는 돈은 "
               "AI 시험 한 번 돈 상한 안이에요. 시험 문제는 40개까지예요"),
    Field(EVAL_LIVE_CONTEXT_FIELD, "시험 앞 대화 다시 읽기", KIND_BOOL, False, GROUP_HANDOFF_LEARN,
          help="켜면 AI 시험 때 그 상담의 대화를 채널톡에서 다시 읽어, 실제 초안처럼 앞 대화를 최근 30개까지 보여 줘요. 그 차례의 "
               "손님 글과 그 뒤 글(직원이 실제로 보낸 답)은 넣지 않아요. 못 읽으면 저장된 앞 대화(6줄)로 풀어요. 켜고 처음 낸 "
               "점수는 이전 점수와 같은 조건이 아니라서 바로 견주지 마세요"),
)
