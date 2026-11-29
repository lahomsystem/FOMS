"""능력 질문(Competency Questions) — 온톨로지 시험지(설계서 2026-11-12 온톨로지 2.5 · 부록 A · 사장님 D184).

지난 상담의 가린 질문을 묶어 일반화한 질문만 둔다(원문 · 예시 · 개수는 저장소 밖 학습 폴더). 질문마다 영역 · 주된 답 근거 ·
답에 필요한 물건 종류(자주 쓰인 앞 넷) · 연결 종류(앞 셋). ``erp:`` 는 회사 지식 표가 아니라 ERP 를 읽기만 하는 운영 물건
(설계서 5.5 — 승인 대기)이다. 온톨로지 탭(:mod:`.ontology_view`)이 이 목록으로 "답 재료가 있나"를 센다.

**연결 요구 고침(2026-11-13 · 사장님 D204 — 설계서 2026-11-13 빈 재료 채우기 3절 F)**: ``part_of`` 는 그림 조각 종류(도면 층) →
제품 라인만, ``uses`` 는 상담 · 도면 층 항목 → 공통 바탕만 이을 수 있다(:data:`.constants.ALLOWED_LINKS`). 그런데 '구성 · 포함'을 묻는
상담 질문이 ``part_of`` 를, 계산기로 답하는 질문이 ``uses`` 를 요구해 상담 층에서는 그 질문의 뜻으로 채울 길이 없었다. 지금 틀의
말로 고쳤다 — '기본 포함'은 옵션의 값 방식 칸(``price_kind``), '구성'은 ``applies_to``. 시험지를 몰래 쉽게 만들지 않게 고치기 전
요구를 :data:`LINKS_BEFORE_D204` 에 그대로 남긴다(바뀐 것은 이 두 연결뿐 — 시험이 강제).

**연결 요구 고침 둘째(2026-11-18 · 사장님 D250 — 같은 설계서 3절 'F 를 하며 더 찾은 것')**: ``requires`` · ``excludes`` 는 제작 조건 ·
제품 라인 · 옵션에서만 시작해 제품 라인 · 옵션 · 규격에서 끝난다. 그런데 재료가 정책 · 공정 단계 · 상황 · ERP 물건인 질문 여덟
(P03 · P05 · S01 · S02 · S08 · S09 · A01 · A02)이 ``requires`` 를, 재료가 정책 · 가격 규칙 · 사실 · 사장님 결정인 E09 가 ``excludes`` 를
요구했다 — 그 질문의 재료로는 채울 길이 없고, 제품 쪽 연결을 채우면 뜻과 무관하게 '있음'으로 세어진다. 그 질문의 재료에 실제로
걸 수 있는 요구로 고쳤다 — 준비물 · 조건 · 때는 이미 요구하던 ``at_step``(정책 · 상황 → 공정 단계)이 답하므로 ``requires`` 를 빼고,
할인 · 가격 바뀜은 ``decided_by``(정책 · 가격 규칙 → 사장님 결정)로 바꿨다. 고치기 전 요구는 :data:`LINKS_BEFORE_D250`(시험이 강제).

**연결 요구 고침 셋째(2026-11-29 · 사장님 승인 '잣대부터 고치기' — 설계 글 2026-11-29-brain-cq-ruler 3.2)**: 잣대가 '지도 어딘가에
하나'에서 '그 질문 재료끼리'로 바뀌었다(:mod:`.ontology_view`). 같은 규칙을 61개 모두에 건다 — 요구한 연결 종류마다 그 질문 재료
안에 허용 짝이 하나 이상 있어야 한다(값 정본은 시작만). 못 지나는 요구는 질문표를 뽑은 상담 기록에 그 끝 · 시작 종류가 있으면 재료에
더하고(O06 제품 라인 · 옵션 · O10 정책 · S10 철거 옵션), 없으면 뺐다. 걸 수는 있어도 뜻이 다른 요구(E03 · E07 · P01 '필요' —
제품 라인끼리뿐 · E06 '제외' — '포함인가'는 옵션 값 방식 칸)도 뺐다. 근거가 사람 판단인 넷(E14 · S14 · D02 · X04)은 연결 요구가
없다(``basis`` 칸으로 가른다). 고치기 전 요구는 :data:`LINKS_BEFORE_RULER` · :data:`NEEDS_BEFORE_RULER`(32개 · 시험이 강제).
"""

from __future__ import annotations

from typing import NamedTuple

__all__ = ["CQ", "CQS", "D204_DROPPED", "D250_DROPPED", "ERP_NEED_TYPES", "ERP_NEEDS", "HUMAN_BASIS", "LINKS_BEFORE_D204",
           "LINKS_BEFORE_D250", "LINKS_BEFORE_RULER", "NEEDS_BEFORE_RULER", "RULER_DROPPED", "RULER_NEEDS_ADDED"]

#: D204 가 질문 요구에서 뺀 연결 — 상담 질문의 뜻으로는 채울 길이 없는 둘.
D204_DROPPED: frozenset[str] = frozenset({"part_of", "uses"})
#: D204 고치기 전 연결 요구(질문 번호 → 연결 종류). 지금 요구는 아래 :data:`CQS`.
LINKS_BEFORE_D204: dict[str, tuple[str, ...]] = {
    "E01": ("applies_to", "value_from", "uses"), "E03": ("applies_to", "requires", "part_of"),
    "E05": ("part_of", "applies_to", "broader"), "E06": ("applies_to", "part_of", "excludes"),
    "E13": ("broader", "part_of"), "O02": ("part_of", "applies_to", "value_from"),
    "O05": ("applies_to", "part_of", "value_from"), "O08": ("applies_to", "part_of", "value_from"),
    "P02": ("value_from", "applies_to", "uses"), "P03": ("at_step", "requires", "part_of"),
    "P05": ("at_step", "requires", "part_of"), "A04": ("part_of",),
}

#: D250 이 질문 요구에서 뺀 연결(질문 번호 → 뺀 연결) — 그 질문의 재료로는 채울 길이 없는 것.
D250_DROPPED: dict[str, frozenset[str]] = {
    **{cq_id: frozenset({"requires"}) for cq_id in ("P03", "P05", "S01", "S02", "S08", "S09", "A01", "A02")},
    "E09": frozenset({"excludes"}),
}
#: D250 고치기 전 연결 요구(질문 번호 → 연결 종류 — D204 고침 뒤 값). 지금 요구는 아래 :data:`CQS`.
LINKS_BEFORE_D250: dict[str, tuple[str, ...]] = {
    "E09": ("applies_to", "excludes"), "P03": ("at_step", "requires"), "P05": ("at_step", "requires"),
    "S01": ("at_step", "requires"), "S02": ("at_step", "requires"), "S08": ("at_step", "requires"),
    "S09": ("requires", "at_step", "applies_to"), "A01": ("at_step", "requires", "applies_to"),
    "A02": ("applies_to", "requires", "at_step"),
}

#: 잣대 고침(설계 글 2026-11-29-brain-cq-ruler 3.2) 전 연결 요구(질문 번호 → 연결 종류 — D204 · D250 뒤 값, 32개). 지금은 :data:`CQS`.
LINKS_BEFORE_RULER: dict[str, tuple[str, ...]] = {
    "E03": ("applies_to", "requires"), "E06": ("applies_to", "excludes"), "E07": ("at_step", "requires", "value_from"),
    "E09": ("applies_to", "decided_by"), "E13": ("broader", "applies_to"), "E14": ("applies_to", "excludes", "requires"),
    "O06": ("applies_to", "requires", "excludes"), "O10": ("applies_to", "at_step", "broader"), "O13": ("at_step", "requires"),
    "P01": ("at_step", "requires", "applies_to"), "P04": ("applies_to", "at_step"), "P08": ("applies_to", "at_step"),
    "P09": ("applies_to",), "S03": ("at_step",), "S06": ("applies_to", "at_step"), "S07": ("at_step", "requires"),
    "S09": ("at_step", "applies_to"), "S10": ("applies_to", "requires", "excludes"),
    "S11": ("applies_to", "requires", "at_step"), "S12": ("at_step", "requires", "excludes"), "S13": ("applies_to",),
    "S14": ("requires",), "D01": ("applies_to", "value_from"), "D02": ("requires", "applies_to"), "D03": ("applies_to",),
    "A01": ("at_step", "applies_to"), "A02": ("applies_to", "at_step"), "A03": ("applies_to",), "A04": ("applies_to",),
    "X01": ("applies_to",), "X02": ("applies_to",), "X04": ("applies_to",),
}
#: 잣대 고침 전 재료(재료를 더한 셋). 지금은 :data:`CQS`.
NEEDS_BEFORE_RULER: dict[str, tuple[str, ...]] = {
    "O06": ("build_rule", "situation", "price_rule", "spec"), "O10": ("option", "process_step", "product_line", "spec"),
    "S10": ("price_rule", "policy", "build_rule", "situation"),
}
#: 잣대 고침이 더한 재료(질문 번호 → 종류).
RULER_NEEDS_ADDED: dict[str, tuple[str, ...]] = {"O06": ("product_line", "option"), "O10": ("policy",), "S10": ("option",)}
#: 근거가 사람 판단인 질문의 ``basis`` 값 — 연결 요구 없음 · 재료만 본다(새 목록 없이 이 칸으로 가른다).
HUMAN_BASIS = "human_judgment"
#: ERP 운영 물건(설계서 5.5) — 회사 지식 표에는 없다. 접목판 ERP 읽기(``erp_read`` 스위치 — 설계서 2026-11-14-foms-graft 3.8)가
#: 켜진 사람에게는 읽기 도구가 있는 물건 종류(:data:`ERP_NEED_TYPES`)면 '있음'으로 센다. 꺼져 있으면 지금처럼 '없음'.
ERP_NEEDS: dict[str, str] = {"erp:order": "주문(ERP)", "erp:schedule": "일정(ERP)"}
#: 능력 질문의 ERP 재료 → ERP 물건 종류(:data:`foms.services.erp_ontology.objects.OBJECT_TYPES` 의 코드 이름). 일정은 방문이다.
ERP_NEED_TYPES: dict[str, str] = {"erp:order": "erp:order", "erp:schedule": "erp:visit"}


class CQ(NamedTuple):
    """능력 질문 하나."""

    cq_id: str
    domain: str
    question: str
    basis: str
    needs: tuple[str, ...]
    links: tuple[str, ...]


CQS: tuple[CQ, ...] = (
    CQ("E01", "견적·제품", "<제품>을 <치수>와 <구성>으로 하면 견적이 얼마인가요?",
       "calculator", ("product_line", "spec", "option", "price_rule"), ("applies_to", "value_from")),
    CQ("E02", "견적·제품", "<사진, 도면, 참고 이미지>처럼 제작할 수 있나요? 견적은 얼마인가요?",
       "photo", ("product_line", "option", "build_rule", "price_rule"), ("applies_to", "requires", "value_from")),
    CQ("E03", "견적·제품", "여러 공간, 여러 제품, 여러 현장을 한 번에 견적 받고 주문할 수 있나요?",
       "calculator", ("price_rule", "policy", "process_step", "product_line"), ("applies_to",)),
    CQ("E04", "견적·제품", "<구성, 옵션, 자재>를 바꾸거나 빼면 금액이 어떻게 달라지나요?",
       "calculator", ("option", "price_rule", "product_line", "erp:order"), ("applies_to", "value_from", "excludes")),
    CQ("E05", "견적·제품", "받은 견적서의 <항목>은 무슨 뜻이고 맞게 나온 건가요? 견적서는 언제 받을 수 있나요?",
       "order_data", ("term", "erp:order", "product_line", "price_rule"), ("applies_to", "broader")),
    CQ("E06", "견적·제품", "견적 금액에 시공비, 부가세, 배송비, 부속품이 포함되어 있나요?",
       "rule", ("price_rule", "policy", "term", "option"), ("applies_to",)),
    CQ("E07", "견적·제품", "견적을 받으려면 무엇을 보내야 하나요? 실측 없이 대략적인 견적도 받을 수 있나요?",
       "rule", ("process_step", "policy", "term", "product_line"), ("at_step", "value_from")),
    CQ("E08", "견적·제품", "가격은 어떤 단위(자, 통, 30cm, 1cm)로 계산하나요? <치수>면 몇 통, 몇 도어인가요?",
       "rule", ("price_rule", "term", "build_rule", "product_line"), ("applies_to", "value_from")),
    CQ("E09", "견적·제품", "할인, 이벤트, 공동구매, 리뷰 적립이 있나요? 가격이 바뀌었나요?",
       "rule", ("policy", "price_rule", "fact", "owner_decision"), ("decided_by",)),
    CQ("E10", "견적·제품", "시공 사례, 샘플, 쇼룸을 볼 수 있나요?",
       "rule", ("fact", "product_line", "process_step", "option"), ("applies_to", "at_step")),
    CQ("E11", "견적·제품", "<다른 품목>이나 <다른 공사>도 해 주시나요?",
       "rule", ("fact", "policy", "product_line"), ("excludes", "broader", "applies_to")),
    CQ("E12", "견적·제품", "기존 가구를 리폼하거나, 도어를 교체하거나, 개조할 수 있나요?",
       "rule", ("build_rule", "policy", "product_line", "situation"), ("excludes", "requires", "applies_to")),
    CQ("E13", "견적·제품", "<제품 A>와 <제품 B>는 무엇이 다른가요?",
       "rule", ("product_line", "option", "term"), ("broader",)),
    CQ("E14", "견적·제품", "우리 집 공간에는 어떤 구성과 배치가 좋을지 추천해 주실 수 있나요?",
       "human_judgment", ("option", "build_rule", "owner_decision", "situation"), ()),
    CQ("O01", "옵션·규격", "<옵션>을 추가하면 비용이 얼마나 더 드나요? 옵션 목록은 어디서 볼 수 있나요?",
       "calculator", ("option", "price_rule", "product_line", "build_rule"), ("applies_to", "value_from", "requires")),
    CQ("O02", "옵션·규격", "기본 견적과 기본 구성에는 무엇이 포함되나요?",
       "rule", ("option", "product_line", "price_rule", "spec"), ("applies_to", "value_from")),
    CQ("O03", "옵션·규격", "<제품>을 원하는 크기, 내부 구성, 특수 구성으로 맞춤 제작할 수 있나요?",
       "rule", ("build_rule", "option", "spec", "product_line"), ("applies_to", "requires", "excludes")),
    CQ("O04", "옵션·규격", "<문 방식>과 <옵션이나 형태>를 같이 할 수 있나요?",
       "rule", ("build_rule", "option", "product_line", "price_rule"), ("excludes", "requires", "applies_to")),
    CQ("O05", "옵션·규격", "ㄱ자나 ㄷ자 코너는 어떻게 구성되고, 코너 공간은 어떻게 쓰나요?",
       "rule", ("build_rule", "spec", "product_line", "option"), ("applies_to", "value_from")),
    CQ("O06", "옵션·규격", "<천장 단내림, 스프링클러, 보, 커튼박스>가 있어도 설치할 수 있나요?",
       "photo", ("build_rule", "situation", "price_rule", "spec", "product_line", "option"), ("applies_to", "requires", "excludes")),
    CQ("O07", "옵션·규격", "천장 높이가 <치수>인데 무몰딩으로 할 수 있나요? 몰딩이나 마감판 폭은 얼마나 되나요?",
       "rule", ("build_rule", "spec", "term", "option"), ("applies_to", "requires", "excludes")),
    CQ("O08", "옵션·규격", "<제품>의 사양(두께, 깊이, 높이, 자재 등급, 경첩)은 어떻게 되나요?",
       "rule", ("spec", "product_line", "term", "fact"), ("applies_to", "value_from")),
    CQ("O09", "옵션·규격", "표준보다 작거나 큰 <치수>도 제작할 수 있나요? 추가 비용이 있나요?",
       "rule", ("spec", "build_rule", "price_rule", "product_line"), ("applies_to", "value_from", "excludes")),
    CQ("O10", "옵션·규격", "색상과 자재, 손잡이는 어떤 것 중에서 고를 수 있나요?",
       "rule", ("option", "process_step", "product_line", "spec", "policy"), ("applies_to", "at_step", "broader")),
    CQ("O11", "옵션·규격", "제가 주문한 가구의 색상(자재 회사와 색상 번호)이 무엇이었나요?",
       "order_data", ("option", "fact", "erp:order"), ("value_from",)),
    CQ("O12", "옵션·규격", "콘센트, 조명, 스위치를 새로 달거나 옮길 수 있나요?",
       "rule", ("build_rule", "option", "price_rule", "situation"), ("requires", "applies_to")),
    CQ("O13", "옵션·규격", "치수는 어디서부터 어떻게 재서 알려 드려야 하나요?",
       "rule", ("process_step", "spec"), ()),
    CQ("P01", "주문·결제", "주문과 실측 예약은 어디서, 어떤 순서로 하나요?",
       "rule", ("process_step", "policy", "term", "product_line"), ("at_step", "applies_to")),
    CQ("P02", "주문·결제", "스토어에서 주문할 때 <치수>면 어떤 단위 상품을 몇 개 주문해야 하나요?",
       "calculator", ("price_rule", "process_step", "option", "build_rule"), ("value_from", "applies_to")),
    CQ("P03", "주문·결제", "예약금을 입금하고 정보도 보냈는데 접수가 됐나요?",
       "order_data", ("erp:order", "erp:schedule", "process_step", "policy"), ("at_step",)),
    CQ("P04", "주문·결제", "결제 수단(계좌 이체, 카드)과 현금영수증은 어떻게 되나요?",
       "rule", ("policy", "price_rule", "process_step", "term"), ("at_step",)),
    CQ("P05", "주문·결제", "예약금과 잔금은 언제 내나요? 예약금은 잔금에서 빠지나요?",
       "rule", ("policy", "process_step", "term"), ("at_step",)),
    CQ("P06", "주문·결제", "예약한 뒤에 실측할 때 구성이나 옵션을 바꾸거나 정해도 되나요?",
       "rule", ("policy", "process_step", "option"), ("at_step", "applies_to")),
    CQ("P07", "주문·결제", "실측 후 금액이 바뀌면 차액은 어떻게 처리하나요?",
       "rule", ("policy", "process_step", "price_rule", "erp:order"), ("at_step", "value_from")),
    CQ("P08", "주문·결제", "취소하면 환불되나요? 실측비를 내야 하나요?",
       "rule", ("policy", "price_rule", "process_step", "erp:order"), ("at_step",)),
    CQ("P09", "주문·결제", "제 주문 정보와 결제 상태를 확인하거나 바꿀 수 있나요?",
       "order_data", ("erp:order",), ()),
    CQ("S01", "일정·실측·시공", "<날짜>에 실측이나 시공이 되나요? 가장 빠른 날은 언제인가요? 이 날로 잡아 주세요.",
       "order_data", ("erp:schedule", "process_step", "policy", "erp:order"), ("at_step",)),
    CQ("S02", "일정·실측·시공", "잡혀 있는 실측이나 시공 일정을 확인하거나 바꿀 수 있나요?",
       "order_data", ("erp:schedule", "policy", "erp:order", "process_step"), ("at_step",)),
    CQ("S03", "일정·실측·시공", "제 일정과 담당자는 어떻게 되나요? 제 요청이 담당자에게 전달되나요?",
       "order_data", ("erp:schedule", "erp:order", "fact"), ()),
    CQ("S04", "일정·실측·시공", "실측 후 도면과 견적은 언제 받나요? 시안을 미리 볼 수 있나요?",
       "order_data", ("process_step", "policy", "erp:order", "erp:schedule"), ("at_step",)),
    CQ("S05", "일정·실측·시공", "실측부터 설치까지 얼마나 걸리나요? 시공 당일에는 얼마나 걸리나요?",
       "rule", ("process_step", "product_line", "policy", "erp:schedule"), ("at_step", "applies_to")),
    CQ("S06", "일정·실측·시공", "주말이나 공휴일, 저녁에도 되나요? 기사님은 몇 시에 오시나요?",
       "rule", ("policy", "erp:schedule", "product_line", "fact"), ("applies_to",)),
    CQ("S07", "일정·실측·시공", "도배, 마루, 입주청소 같은 다른 공사와는 어떤 순서로 하나요?",
       "rule", ("process_step", "situation", "build_rule", "policy"), ("at_step",)),
    CQ("S08", "일정·실측·시공", "시공 당일에 무엇을 준비해야 하나요?",
       "rule", ("policy", "process_step", "situation"), ("at_step",)),
    CQ("S09", "일정·실측·시공", "실측 방문이 꼭 필요한가요? 비용이 드나요? 직접 재서 알려 드려도 되나요?",
       "rule", ("policy", "process_step", "price_rule", "situation"), ("at_step",)),
    CQ("S10", "일정·실측·시공", "기존 가구 철거와 폐기도 해 주시나요? 비용은 얼마인가요?",
       "rule", ("price_rule", "policy", "build_rule", "situation", "option"), ("applies_to",)),
    CQ("S11", "일정·실측·시공", "이사할 때 가구를 옮겨서 다시 설치해 주실 수 있나요?",
       "rule", ("policy", "build_rule", "process_step", "price_rule"), ("at_step",)),
    CQ("S12", "일정·실측·시공", "도면을 수정할 수 있나요? 몇 번까지 되나요?",
       "rule", ("process_step", "erp:order", "policy", "build_rule"), ("at_step",)),
    CQ("S13", "일정·실측·시공", "실측 오차가 생기면 누가 부담하나요?",
       "rule", ("policy", "build_rule"), ()),
    CQ("S14", "일정·실측·시공", "우리 집 구조에서 설치가 되는지 봐 주실 수 있나요?",
       "human_judgment", ("situation", "build_rule", "owner_decision"), ()),
    CQ("D01", "배송", "<지역>에도 실측과 시공을 와 주시나요? 출장비나 지역 추가 비용이 있나요?",
       "rule", ("policy", "price_rule", "fact", "situation"), ("value_from",)),
    CQ("D02", "배송", "엘리베이터, 계단, 사다리차 같은 운반 조건은 어떻게 되나요?",
       "human_judgment", ("situation", "policy", "build_rule", "price_rule"), ()),
    CQ("D03", "배송", "설치 없이 택배로 받을 수 있나요?",
       "rule", ("policy", "price_rule"), ()),
    CQ("A01", "AS·하자", "AS를 신청했는데 언제 오시나요? 약속한 처리는 됐나요?",
       "order_data", ("erp:order", "erp:schedule", "process_step", "policy"), ("at_step",)),
    CQ("A02", "AS·하자", "설치 후에 <부위>가 이상한데 고쳐 주시나요?",
       "photo", ("policy", "erp:order", "situation", "process_step"), ("at_step",)),
    CQ("A03", "AS·하자", "AS 보증 기간과 범위, 출장비는 어떻게 되나요?",
       "rule", ("policy", "spec"), ()),
    CQ("A04", "AS·하자", "부자재를 따로 살 수 있나요?",
       "order_data", ("product_line", "option", "erp:order"), ()),
    CQ("X01", "정책·기타", "전화나 카톡 같은 상담 창구가 있나요? 영업시간은 어떻게 되나요?",
       "rule", ("policy", "fact"), ()),
    CQ("X02", "정책·기타", "제조사에서 직접 운영하나요? 매장은 어디에 있나요?",
       "rule", ("fact", "policy"), ()),
    CQ("X03", "정책·기타", "인테리어 업체가 의뢰하면 어떻게 진행하나요?",
       "rule", ("process_step", "policy", "situation"), ("at_step",)),
    CQ("X04", "정책·기타", "담당자 응대에 불만이 있는데 어떻게 처리되나요?",
       "human_judgment", ("policy", "erp:order", "owner_decision"), ()),
)


#: 잣대 고침이 뺀 연결(질문 번호 → 연결 종류) — 고치기 전 요구 − 지금 요구(:data:`LINKS_BEFORE_RULER` 에서 센다).
RULER_DROPPED: dict[str, frozenset[str]] = {
    cq.cq_id: frozenset(LINKS_BEFORE_RULER[cq.cq_id]) - frozenset(cq.links) for cq in CQS if cq.cq_id in LINKS_BEFORE_RULER
}
