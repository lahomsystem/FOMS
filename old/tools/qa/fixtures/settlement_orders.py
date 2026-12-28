"""정산 준비물의 주문 자료. 이름 · 전화 · 주소는 모두 지어낸 것이다.

`Case` 한 줄이 주문 하나다. 첫 글이 그 주문이 붙잡는 갈래이고, 나머지 칸은 보통 주문과 다른 곳만 적는다.
날짜는 비교 시각 2026-12-16 과 2026-12-01(한국 시각)에 맞춰 두었다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: 이 말을 준 칸은 `structured_data` 에 아예 넣지 않는다.
ABSENT = "<칸 없음>"
MID_MONTH = "2026-12-10"


@dataclass(frozen=True)
class Case:
    """주문 하나. `sd` 는 `structured_data` 의 맨 위 칸을, `columns` 는 `orders` 칸을 덮어쓴다.

    `by_sql` 은 저장할 때 도는 코드가 거절하는 깨진 값이라, 빈 주문을 만든 뒤 SQL 로 덮는다는 표시다.
    """

    catches: str
    day: Any = MID_MONTH
    price: Any = 1_000_000
    manager: Any = "시험영업"
    name: str = ""
    sd: dict[str, Any] = field(default_factory=dict)
    columns: dict[str, Any] = field(default_factory=dict)
    channels: tuple[str, ...] = ()
    partner: bool = False
    by_sql: bool = False


def item(product_name: Any, price: Any) -> dict[str, Any]:
    """품목 한 줄을 만든다."""
    return {"product_name": product_name, "price": price}


def at(status: str, stage: str) -> dict[str, Any]:
    """주문 상태와 단계 칸을 만든다."""
    return {"status": status, "erp_stage_code": stage}


def deduction(number: str, amount: Any, department: Any = "PRODUCTION", **more: Any) -> dict[str, Any]:
    """저장 API 로는 만들 수 없는 공제 줄을 만든다."""
    return {"id": number, "department": department, "amount": amount, "reason": "시험 공제", **more}


STAGES = (
    Case("생산 중이라 아직 매출이 아닌 주문", day="2026-12-20", columns=at("PRODUCTION", "PRODUCTION")),
    Case("시공 중인 주문", day="2026-12-18", columns=at("CONSTRUCTION", "CONSTRUCTION")),
    Case("접수만 된 주문. 출고가가 없다", day=None, sd={"items": ABSENT}, columns=at("RECEIVED", "RECEIVED")),
    Case("실측 단계", day=None, columns=at("MEASURE", "MEASURE")),
    Case("도면 단계", day=None, columns=at("DRAWING", "DRAWING")),
    Case("고객 확인 단계", day=None, columns=at("CONFIRM", "CONFIRM")),
    Case("CS 단계. 상태가 완료가 아니라 현금영수증 대상이 아니다", columns=at("CS", "CS"),
         sd={"payment": {"cash_receipt": "010-0000-0000"}}),
    Case("이름표가 없는 단계", day=None, columns=at("HOLD", "ON_HOLD")),
    Case("단계가 빈 주문", day=None, columns=at("RECEIVED", "")),
    Case("AS 접수", columns=at("AS_RECEIVED", "AS_RECEIVED")),
    Case("AS 끝", day="2026-11-20", columns=at("AS_COMPLETED", "AS_COMPLETED")),
    Case("상태는 AS 접수인데 단계는 완료", day="2026-12-04", columns=at("AS_RECEIVED", "COMPLETED")),
    Case("취소된 주문", columns=at("CANCELLED", "CANCELLED")),
    Case("상태로 지운 주문", columns={"status": "DELETED"}),
    Case("지운 시각만 있는 주문", columns={"deleted_at": "2026-12-11 09:00:00"}),
    Case("숨은 초안. 상태가 초안", columns=at("DRAFT", "RECEIVED")),
    Case("숨은 초안. 상태는 완료이고 초안 표시만 있다", sd={"meta": {"draft": True}}),
    Case("ERP 가 아닌 옛 주문", columns={"is_erp_order": False}),
)

DAYS = (
    Case("이번 달 첫날(화요일)", day="2026-12-01"),
    Case("지난달 말일(월요일)", day="2026-11-30"),
    Case("지난달 첫날(일요일)", day="2026-11-01"),
    Case("지지난달 말일", day="2026-10-31"),
    Case("주가 끝나는 일요일", day="2026-12-13"),
    Case("주가 시작하는 월요일", day="2026-12-14"),
    Case("오늘 끝난 주문", day="2026-12-16"),
    Case("한 해의 마지막 날(앞날)", day="2026-12-31"),
    Case("다음 해 첫날(앞날)", day="2027-01-01"),
    Case("지난해 마지막 날", day="2025-12-31"),
    Case("올해 첫날", day="2026-01-01"),
    Case("추이 열두 달보다 오래된 주문", day="2025-06-15"),
    Case("끝난 지 7일", day="2026-12-09"),
    Case("끝난 지 8일", day="2026-12-08"),
    Case("끝난 지 30일", day="2026-11-16"),
    Case("끝난 지 31일", day="2026-11-15"),
    Case("끝난 지 60일", day="2026-10-17"),
    Case("끝난 지 61일", day="2026-10-16"),
    Case("끝난 지 90일", day="2026-09-17"),
    Case("끝난 지 91일", day="2026-09-16"),
    Case("완료일이 비었다", day=""),
    Case("완료일 칸에 값이 없다", day=None),
    Case("일정 칸이 아예 없다", sd={"schedule": ABSENT}),
    Case("완료일이 글자가 아니다", day=20261210, by_sql=True),
    Case("완료일이 짧은 글자다", day="미정"),
    Case("완료일의 연도 자리가 어긋났다", day="26-12-10 오전"),
    Case("완료일이 달까지만 있다", day="2026-12"),
    Case("완료일의 날짜 앞 줄표가 없다", day="2026-12/10"),
    Case("완료일이 달력에 없는 날이다", day="2026-02-30"),
    Case("완료일의 달이 13 이다", day="2026-13-01"),
    Case("완료일에 숫자가 아닌 글자가 섞였다", day="2026-1가-10"),
    Case("완료일의 날짜 자리가 글자다", day="2026-12-가나"),
    Case("완료일이 여러 날이면 첫날을 본다", day="2026-12-02, 2026-12-03"),
    Case("완료일 뒤에 시각이 붙었다", day="2026-12-03T10:00:00"),
)

PRICES = (
    Case("품목 금액이 글자다", price="1,200,000원"),
    Case("품목 금액에 숫자가 없다", price="별도 문의"),
    Case("품목 금액이 빈 글자다", price=""),
    Case("품목 금액이 음수다", price=-100_000),
    Case("품목 금액이 소수다", price=990_000.5),
    Case("품목 금액이 참 · 거짓 값이다", price=True),
    Case("품목 금액 칸이 비었다", price=None),
    Case("출고가 0원", price=0),
    Case("품목 칸이 없어 출고가를 모른다", sd={"items": ABSENT}),
    Case("품목 칸이 목록이 아니다", sd={"items": "붙박이장"}),
    Case("품목 목록이 비었다", sd={"items": []}),
    Case("품목 하나가 표 꼴이 아니다", sd={"items": ["붙박이장", item("여닫이 붙박이장", 700_000)]}),
    Case("합계 금액이 품목 합보다 앞선다", sd={"totals": {"items_total": 1_500_000}}),
    Case("합계 금액이 쉼표 든 글자다", sd={"totals": {"items_total": "1,234,000"}}),
    Case("합계 금액이 빈 글자다", sd={"totals": {"items_total": ""}}),
    Case("합계 금액이 비었다", sd={"totals": {"items_total": None}}),
    Case("합계 금액이 숫자로 읽히지 않는다", sd={"totals": {"items_total": "협의"}}),
    Case("합계 금액이 음수다", sd={"totals": {"items_total": -5_000}}),
    Case("합계 금액이 참 · 거짓 값이다", sd={"totals": {"items_total": True}}),
    Case("합계 칸이 표 꼴이 아니다", sd={"totals": "없음"}),
    Case("합계만 있고 품목이 없다", sd={"items": ABSENT, "totals": {"items_total": 880_000}}),
    Case("할인", sd={"payment": {"discount": 100_000}}),
    Case("할인이 합계 칸에 있다", sd={"totals": {"discount_amount": "50,000"}}),
    Case("할인이 출고가보다 크다", sd={"payment": {"discount": 9_000_000}}),
    Case("더한 금액이 합계 칸에 있다", sd={"totals": {"free_input_amount": 70_000}}),
    Case("더한 금액이 글자다", sd={"payment": {"free_input": "운반비 30,000"}}),
    Case("더한 금액이 옛 결제 칸에 있다", sd={"payments": {"free_input": {"value": "40,000"}}}),
    Case("더한 금액이 옛 결제 칸에 원문으로 있다", sd={"payments": {"free_input": {"raw": "45000"}}}),
    Case("더한 금액이 옛 결제 칸에 글자로 있다", sd={"payments": {"free_input": "20000"}}),
)

PAYMENTS = (
    Case("잔금이 남았다", day="2026-12-07", sd={"payment": {"deposit": 300_000}}),
    Case("예약금 확인까지 마쳤다", sd={"payment": {"deposit": 300_000, "deposit_confirmed": True}}),
    Case("예약금이 출고가와 같아 잔금이 0원", sd={"payment": {"deposit": 1_000_000}}),
    Case("예약금이 출고가보다 많다", sd={"payment": {"deposit": 1_300_000}}),
    Case("출고가가 0원인데 예약금이 있다", price=0, sd={"payment": {"deposit": 50_000}}),
    Case("예약금이 글자다", sd={"payment": {"deposit": "300,000원"}}),
    Case("예약금이 음수다", sd={"payment": {"deposit": -10_000}}),
    Case("예약금이 참 · 거짓 값이다", sd={"payment": {"deposit": True}}),
    Case("예약금이 금액 칸을 가진 표다", sd={"payment": {"deposit": {"amount": 200_000}}}),
    Case("예약금이 원문 칸만 가진 표다", sd={"payment": {"deposit": {"raw": "250,000"}}}),
    Case("예약금 표가 비었다", sd={"payment": {"deposit": {}}}),
    Case("예약금이 옛 결제 칸에 있다", sd={"payment": ABSENT, "payments": {"deposit": 150_000}}),
    Case("결제 칸이 표 꼴이 아니다", sd={"payment": "현금"}),
    Case("잔금을 현금으로 확인했다", sd={"payment": {"balance_confirmed": True, "balance_method": "현금"}}),
    Case("잔금을 카드로 확인했다", day="2026-11-25",
         sd={"payment": {"balance_confirmed": True, "balance_method": "카드"}}),
    Case("잔금을 계좌로 확인했다", day="2026-10-05",
         sd={"payment": {"balance_confirmed": True, "balance_method": "계좌이체"}}),
    Case("잔금 확인 값이 글자다", sd={"payment": {"balance_confirmed": "Y"}}),
    Case("잔금 확인 값이 빈 글자다", sd={"payment": {"balance_confirmed": ""}}),
    Case("현금영수증 요청만 있다", sd={"payment": {"cash_receipt": "010-0000-0000"}}),
    Case("현금영수증 요청이 빈칸뿐이다", sd={"payment": {"cash_receipt": "  "}}),
    Case("현금영수증을 발행한 주문", name="receipt_issued", sd={"payment": {"cash_receipt": "010-0000-0000"}}),
    Case("요청 없이 현금영수증을 발행한 주문", name="receipt_unasked", day="2026-11-12"),
    Case("현금영수증 발행 칸이 표 꼴이 아니다", sd={"settlement": {"cash_receipt": "발행"}}),
    Case("돈을 다 받은 달을 만드는 주문", day="2026-03-10", sd={"payment": {"balance_confirmed": True}}),
)

DEDUCTIONS = (
    Case("유효한 공제 한 건", name="one"),
    Case("부서가 다른 유효한 공제 다섯 건", name="many", day="2026-12-05"),
    Case("영업 사원에게 물린 공제", name="sales", day="2026-11-18"),
    Case("프리랜서에게 물린 공제", name="freelancer", manager="시험프리"),
    Case("취소한 공제만 있다", name="voided"),
    Case("취소한 공제와 유효한 공제가 함께 있다", name="mixed"),
    Case("번호가 같은 공제 두 건 가운데 하나만 취소했다", name="twins",
         sd={"settlement": {"deductions": [deduction("DED-SAME", -11_000), deduction("DED-SAME", -13_000)]}}),
    Case("공제 부서가 목록에 없는 말이거나 소문자이거나 비었다", sd={"settlement": {"deductions": [
        deduction("DED-A", -10_000, "WAREHOUSE"), deduction("DED-B", -20_000, "drawing"),
        deduction("DED-C", -30_000, None)]}}),
    Case("공제 금액이 숫자가 아니다", sd={"settlement": {"deductions": [
        deduction("DED-A", "-10000"), deduction("DED-B", None), deduction("DED-C", -5_000.5)]}}),
    Case("공제 줄이 표 꼴이 아니다", sd={"settlement": {"deductions": ["옛 메모", deduction("DED-A", -7_000)]}}),
    Case("공제 칸이 목록이 아니다", sd={"settlement": {"deductions": {"id": "DED-A"}}}),
    Case("정산 칸이 표 꼴이 아니다", sd={"settlement": "정산함"}),
)

AS_ORDERS = (
    Case("AS 방문이 잡혀 있다. 본 시공자와 AS 기사가 다르다", name="as_open", day="2026-12-02",
         sd={"shipment": {"construction_workers": ["시험시공"]}}),
    Case("AS 를 두 번 받았다", name="as_twice", day="2026-11-10",
         sd={"shipment": {"construction_workers": ["시험시공"]}}),
    Case("돈 받는 AS 로 정했다", columns=at("AS_COMPLETED", "AS_COMPLETED"),
         sd={"shipment": {"as_billing": {"type": "paid", "confirmed": True, "amount": 150_000}}}),
    Case("돈 받는 AS 인데 금액이 0원", columns=at("AS_COMPLETED", "AS_COMPLETED"),
         sd={"shipment": {"as_billing": {"type": "paid", "confirmed": True, "amount": 0}}}),
    Case("돈 받는 AS 인데 금액이 글자다", columns=at("AS_COMPLETED", "AS_COMPLETED"),
         sd={"shipment": {"as_billing": {"type": "paid", "confirmed": True, "amount": "150,000"}}}),
    Case("돈 받는 AS 인데 확인 전이다", columns=at("AS_RECEIVED", "AS_RECEIVED"),
         sd={"shipment": {"as_billing": {"type": "PAID", "confirmed": False, "amount": 80_000}}}),
    Case("AS 비용을 아직 정하지 않았다", columns=at("AS_RECEIVED", "AS_RECEIVED"),
         sd={"shipment": {"as_billing": {"type": "undecided"}}}),
    Case("무상 AS", columns=at("AS_COMPLETED", "AS_COMPLETED"),
         sd={"shipment": {"as_billing": {"type": "free"}}}),
    Case("AS 비용 칸이 표 꼴이 아니다", columns=at("AS_RECEIVED", "AS_RECEIVED"),
         sd={"shipment": {"as_billing": "무상"}}),
    Case("AS 기록은 없고 유상 확정만 남았다",
         sd={"shipment": {"as_billing": {"type": "paid", "confirmed": True, "amount": 60_000}}}),
    Case("시공 칸이 표 꼴이 아니다", sd={"shipment": "없음"}),
)

LAHOM = {"parties": {"manager": {"name": "시험영업"}, "customer": {"name": "시험손님"}, "orderer": {"name": "라홈 시험점"}}}

PEOPLE = (
    Case("담당 이름의 영문 표기가 갈린다. 가장 많은 표기", day="2026-08-03", manager="Tester"),
    Case("담당 이름의 영문 표기가 갈린다. 같은 표기 한 번 더", day="2026-08-04", manager="Tester"),
    Case("담당 이름 앞뒤에 빈칸이 있고 소문자다", day="2026-08-05", manager=" tester "),
    Case("표기 횟수가 같은 담당. 대문자", day="2026-08-06", manager="PAIR"),
    Case("표기 횟수가 같은 담당. 소문자", day="2026-08-07", manager="pair"),
    Case("매출이 같은 담당 가. 한 건", day="2026-08-10", manager="시험담당가"),
    Case("매출이 같은 담당 나. 두 건 가운데 첫째", day="2026-08-10", price=500_000, manager="시험담당나"),
    Case("매출이 같은 담당 나. 두 건 가운데 둘째", day="2026-08-11", price=500_000, manager="시험담당나"),
    Case("매출과 건수가 같은 담당 다", day="2026-08-11", manager="시험담당다"),
    Case("담당 칸도 주문 칸도 비었다", day="2026-12-06", manager=None),
    Case("담당 이름이 줄표다", manager="-"),
    Case("담당이 주문 칸에만 있다", manager=None, columns={"manager_name": "시험영업"}),
    Case("담당 칸이 이름 글자다", sd={"parties": {"manager": "시험영업"}}, columns={"manager_name": "시험영업"}),
    Case("거래처 칸이 표 꼴이 아니다", sd={"parties": "시험손님"}),
    Case("손님 · 발주사 칸이 표 꼴이 아니다", sd={"parties": {"customer": "시험손님", "orderer": "라홈"}}),
    Case("손님 이름이 어디에도 없다", manager=None, sd={"parties": {}}, columns={"customer_name": ""}),
    Case("발주사 이름에 라홈이 있다", sd=LAHOM),
    Case("발주사 이름에 라홈이 없다", sd={"parties": {"orderer": {"name": "시험가구"}}}),
    Case("프리랜서가 맡은 주문", manager="시험프리"),
    Case("협력사 주문", partner=True),
    Case("협력사 주문. AS 를 받았다", day="2026-11-22", partner=True, columns=at("AS_RECEIVED", "AS_RECEIVED")),
    Case("협력사 주문. 아직 생산 중", day="2026-12-22", partner=True, columns=at("PRODUCTION", "PRODUCTION")),
    Case("네이버 주문인데 정산 자료가 없다", channels=("NAVER",)),
    Case("네이버 주문. 결제 번호가 둘이다", day="2026-12-08", channels=("NAVER", "NAVER")),
    Case("네이버 주문. 정산 예정일만 잡혔다", name="naver_waiting", channels=("NAVER",)),
    Case("네이버 주문. 정산 예정일도 아직 없다", name="naver_undated", channels=("NAVER",)),
    Case("네이버 주문이고 발주사도 라홈이다", sd=LAHOM, channels=("NAVER",)),
    Case("다른 판매처 주문", channels=("COUPANG",)),
    Case("판매처가 둘이면 먼저 이은 쪽을 본다", channels=("COUPANG", "NAVER")),
    Case("판매처 이름이 빈칸이다", channels=("",)),
)

#: 제품군 규칙마다 한 건씩. 이름이 순위 여덟 개와 기타 서른 개를 모두 넘긴다.
PRODUCT_NAMES = (
    "", "발주방 등록 전", "외 3건", "붙박이장 철거", "추가 부속", "냉장고장(리폼)", "냉장고장", "주방 상하부장",
    "신발장", "현관장", "홈카페장", "TV월플렉스", "시스템행거", "공틀 교체", "도어 교체", "도어2장",
    "투도어 붙박이장", "화장대 수납장", "수납장 슬라이딩", "슬라이딩 붙박이장", "미닫이", "무몰딩 붙박이장",
    "몰딩 붙박이장", "여닫이 붙박이장 240cm", "스와니1200", "맞춤장", "장3", "알 수 없는 것",
    "알 수 없는 것 둘", "알 수 없는 것 셋", "LED 거울", "led 거울", "시험 선반", "시험 책상", "시험 의자", "시험 받침",
    "시험 상판", "시험 다리", "시험 손잡이", "시험 경첩", "시험 유리", "시험 바퀴", "시험 고리", "시험 덮개", "시험 봉",
    "시험 판", "시험 틀", "시험 끈", "시험 못", "시험 쇠", "시험 발", "시험 칸", "시험 줄", "시험 통", "시험 추", "시험 축",
    "시험 핀", "시험 캡", "시험 링", "시험 솔", "시험 자", "시험 천", "시험 폼",
)
SERIES_NAMES = (
    "로라", "보테가", "루나", "하반", "몬타", "이리스", "모네", "리라", "린다", "하우드", "모카", "제나", "매거진",
    "스와니", "바닐라", "아라", "프리모", "컨버터블", "루미", "윈도우", "라운드", "LED",
)

PRODUCTS = (
    *(Case(f"제품 이름 '{name}'", price=100_000 + 1_000 * number, sd={"items": [item(name, 100_000 + 1_000 * number)]})
      for number, name in enumerate(PRODUCT_NAMES)),
    *(Case(f"시리즈 이름 '{name}'", sd={"items": [item(f"{name} 여닫이 붙박이장", 900_000)]}) for name in SERIES_NAMES),
    Case("품목 셋에 나누고 남은 1원", sd={
        "items": [item("신발장", 1), item("맞춤장", 1), item("주방 상하부장", 1)], "totals": {"items_total": 1_000_000}}),
    Case("품목 금액이 모두 0이라 첫 품목이 전액을 갖는다", sd={
        "items": [item("신발장", 0), item("맞춤장", None)], "totals": {"items_total": 640_000}}),
    Case("품목 이름이 글자가 아니다", sd={"items": [item(None, 210_000), item(1200, 90_000)]}),
    Case("매출이 0원인 달", day="2026-04-10", price=0),
)

CASES = (*STAGES, *DAYS, *PRICES, *PAYMENTS, *DEDUCTIONS, *AS_ORDERS, *PEOPLE, *PRODUCTS)


def structured_data(case: Case, customer: str) -> dict[str, Any]:
    """보통 주문의 `structured_data` 에 `case` 가 바꾼 칸을 덮는다."""
    parties: dict[str, Any] = {"customer": {"name": customer}}
    if case.manager is not None:
        parties["manager"] = {"name": case.manager}
    base = {
        "workflow": {"stage": case.columns.get("erp_stage_code", "COMPLETED")},
        "parties": parties,
        "items": [item("여닫이 붙박이장", case.price)],
        "schedule": {"construction": {"date": case.day}},
        "payment": {},
    }
    return {key: value for key, value in {**base, **case.sd}.items() if value != ABSENT}


def add_orders(db: Any, partner_org_id: int) -> dict[str, int]:
    """`CASES` 를 모두 저장하고, 이름을 붙인 주문의 번호를 돌려준다."""
    import models

    named: dict[str, int] = {}
    for number, case in enumerate(CASES, start=1):
        customer = f"시험손님{number:03d}"
        columns = {"received_date": "2026-11-20", "customer_name": customer, "phone": "010-0000-0000",
                   "address": "서울 어딘가 1", "product": "붙박이장", "status": "COMPLETED",
                   "manager_name": case.manager, "is_erp_order": True, "erp_stage_code": "COMPLETED",
                   "partner_org_id": partner_org_id if case.partner else None, **case.columns}
        data = structured_data(case, customer)
        order = models.Order(structured_data={} if case.by_sql else data, **columns)
        db.add(order)
        db.flush()
        if case.by_sql:
            db.execute(models.Order.__table__.update().where(models.Order.id == order.id).values(structured_data=data))
        db.add_all(models.ExternalOrderLink(channel=channel, external_id=f"QA-{number:03d}-{turn}",
                                            external_order_no=f"QA-{number:03d}", order_id=order.id, raw_snapshot={})
                   for turn, channel in enumerate(case.channels))
        db.flush()
        if case.name:
            named[case.name] = order.id
    db.commit()
    return named
