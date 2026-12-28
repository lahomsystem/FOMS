"""네이버 정산 탭 준비물 — 일별 · 건별 · 수수료 · 부가세 · 동기화 이력과 거기 이어지는 주문.

네이버가 주는 모양의 자료를 가짜 응답기에 담아 실제 동기화 함수로 넣는다. 그래서 짝짓기, 다시 받으며 바뀐 값,
실행 이력이 운영과 같은 길로 생긴다. 동기화 함수로는 만들 수 없는 것(확정 전 부가세, 지워진 주문을 가리키는 줄,
옛 꼴의 소급 변경)만 따로 넣는다. 주소 목록이 날짜를 글자로 적어 두므로 자료의 날짜도 박아 둔다.

화면은 동기화 상태를 하나만 보여 주므로 `FOMS_FIXTURE_CHANNEL_SYNC` 로 고른다(`SYNC_STATES`, 기본 failed).
이름 · 전화 · 주소 · 계좌는 모두 지어낸 것이다.
실행: python -m tools.qa.fixtures.settlement_channel --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, timedelta
from itertools import cycle, islice
from typing import Any, Iterable, Optional

from tools.qa.fixtures import people, serve

LOGINS = people.LOGINS
SYNC_STATE_ENV = "FOMS_FIXTURE_CHANNEL_SYNC"

BACKFILL_FROM = date(2026, 8, 25)
#: 자료가 놓이는 날. 두 비교 시각 모두에서 경과 구간 다섯 개(앞날 · 30일 안 · 60일 안 · 90일 안 · 그 뒤)에 걸친다.
CASE_DAYS = ("2026-09-01", "2026-09-25", "2026-10-25", "2026-11-05", "2026-11-20",
             "2026-12-01", "2026-12-10", "2026-12-16", "2026-12-18", "2026-12-28")
#: 내려받기는 500줄씩 끊어 읽는다. 딱 맞는 날과 한 줄 넘치는 날을 둔다.
BULK_DAYS = {"2026-10-12": 501, "2026-10-13": 500}
#: 미연결 예외의 상한(50건)을 넘기는 날.
CROWDED_DAY = "2026-11-24"
#: 일별 합과 건별 합이 다른 날.
MISMATCH_DAY = "2026-11-20"
#: 다시 받을 때 금액이 바뀌는 날.
RETRO_DAY = "2026-11-25"
ZERO_COMMISSION_DAY = "2026-09-20"
BANK_DAY = "2026-09-08"
OVER_CAP = 52


def _shift(day: str, days: int) -> str:
    """날짜 글자를 며칠 옮긴다."""
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


# --------------------------------------------------------------------------- #
# 건별 정산
# --------------------------------------------------------------------------- #

def _case(day: str, number: str, pay: Any, **changes: Any) -> dict:
    """건별 정산 한 줄. `number` 는 상품주문번호, `day` 는 정산 예정일이다."""
    row = {
        "settleBasisDate": _shift(day, -3), "settleExpectDate": day, "settleCompleteDate": day,
        "payDate": _shift(day, -20), "orderId": f"ORD{number}", "productOrderId": number,
        "productOrderType": "PROD_ORDER", "settleType": "NORMAL_SETTLE_ORIGINAL", "productId": "P100",
        "productName": "시험 붙박이장, \"화이트\"", "purchaserName": "시험네이버가", "paySettleAmount": pay,
        "totalPayCommissionAmount": -1200.5, "freeInstallmentCommissionAmount": 0,
        "sellingInterlockCommissionAmount": -300, "benefitSettleAmount": None, "settleExpectAmount": pay,
        "merchantId": "M1", "merchantName": "시험상점", "contractNo": None,
    }
    row.update(changes)
    return row


def _status_cases() -> Iterable[dict]:
    """날마다 짝지어짐 · 미연결 · 미매칭 · 짝지을 대상 아님을, 받은 것과 못 받은 것으로 하나씩 만든다."""
    for index, day in enumerate(CASE_DAYS):
        for done in (True, False):
            complete = day if done else None
            tail = f"{index:02d}{int(done)}"
            yield _case(day, f"MATCHED{tail}", 100000, settleCompleteDate=complete)
            yield _case(day, f"PENDING{tail}", 50000.5, settleCompleteDate=complete, purchaserName="시험네이버나")
            yield _case(day, f"UNLINKED{tail}", 30000, settleCompleteDate=complete, payDate=None)
            yield _case(day, f"SHIP{tail}", 3000, settleCompleteDate=complete, productOrderType="DELIVERY")


def _catalog_cases() -> Iterable[dict]:
    """상품주문 유형과 정산 유형을 빠짐없이, 카탈로그에 없는 값과 빈 값까지 담는다."""
    from foms.services.integrations.naver_commerce import settle_enums as enums

    settle_types = cycle([*enums.SETTLE_TYPES, "NEW_SETTLE_TYPE", None])
    for index, order_type in enumerate([*enums.PRODUCT_ORDER_TYPES, "NEW_ORDER_TYPE", None]):
        settle_type = next(settle_types)
        negative = settle_type in enums.NEGATIVE_SETTLE_TYPES
        yield _case("2026-11-10", f"CATALOG{index:02d}", -7000 if negative else 7000,
                    productOrderType=order_type, settleType=settle_type)


def _amount_cases() -> Iterable[dict]:
    """출고가와 견줄 주문의 줄. 번호 앞부분이 `ORDER_SPECS` 의 주문과 이어진다."""
    yield _case("2026-11-18", "SAME1", 700000)
    yield _case("2026-12-02", "SAME2", 500000)
    yield _case("2026-11-18", "DIFFERENT1", 990000.4)
    yield _case("2026-11-18", "NOITEMS1", 400000)
    yield _case("2026-11-18", "NOAMOUNT1", None, settleExpectAmount=None)
    yield _case("2026-11-18", "CANCELLED1", 900000)
    yield _case("2026-11-19", "CANCELLED1", -900000, settleType="NORMAL_SETTLE_AFTER_CANCEL")
    yield _case("2026-11-18", "DELETED1", 350000)
    yield _case("2026-11-18", "MISSING1", 210000)
    for index in range(OVER_CAP):
        yield _case("2026-11-23", f"MANY{index:02d}", 1000 + index)


def _date_cases() -> Iterable[dict]:
    """날짜가 비었거나, 예정일과 다른 날 받은 줄."""
    yield _case("2026-11-17", "NODATE1", 80000, settleExpectDate=None, settleBasisDate=None, settleCompleteDate=None)
    yield _case("2026-10-28", "NODATE2", 81000, settleExpectDate="", settleCompleteDate=None)
    yield _case("2026-11-28", "LATE1", 82000, settleCompleteDate="2026-12-02")
    yield _case("2026-11-16", "EARLY1", 83000, settleBasisDate="2026-11-01", payDate="2026-10-01")


def _bulk_cases() -> Iterable[dict]:
    """줄 수가 많은 날."""
    for day, count in {**BULK_DAYS, CROWDED_DAY: OVER_CAP + 8}.items():
        for index in range(count):
            yield _case(day, f"BULK{day[5:7]}{day[8:]}{index:03d}", 1000 + index, purchaserName="시험네이버다")


def case_elements(*, retro_pay: int) -> dict[str, list[dict]]:
    """조회한 날(예정일이 비어 있어도 그날 받은 줄) → 건별 정산 줄."""
    by_day: dict[str, list[dict]] = defaultdict(list)
    searched = {"NODATE1": "2026-11-17", "NODATE2": "2026-10-28"}
    for build in (_status_cases, _catalog_cases, _amount_cases, _date_cases, _bulk_cases):
        for row in build():
            by_day[row["settleExpectDate"] or searched[row["productOrderId"]]].append(row)
    by_day[RETRO_DAY].append(_case(RETRO_DAY, "RETRO1", retro_pay))
    return dict(by_day)


# --------------------------------------------------------------------------- #
# 일별 정산
# --------------------------------------------------------------------------- #

def _daily(day: str, pay: Any, **changes: Any) -> dict:
    """일별 정산 한 줄. 금액은 네이버가 준 값 그대로라 서로 맞아떨어질 필요가 없다."""
    row = {
        "settleBasisStartDate": _shift(day, -4), "settleBasisEndDate": _shift(day, -3), "settleExpectDate": day,
        "settleCompleteDate": day, "settleAmount": 95000.5, "paySettleAmount": pay, "commissionSettleAmount": -4500.5,
        "benefitSettleAmount": -500, "deductionRestoreSettleAmount": 0, "payHoldbackAmount": 0,
        "minusChargeAmount": 0, "differenceSettleAmount": 10, "returnCareSettleAmount": None,
        "normalSettleAmount": 60000, "quickSettleAmount": 35000.5, "preferentialCommissionAmount": 120,
        "settlementLimitAmount": 0, "settleMethodType": "ACCOUNT", "bankType": "KB", "depositorName": "시험상점",
        "accountNo": "000-00-0001234", "merchantId": "M1", "merchantName": "시험상점",
    }
    row.update(changes)
    return row


def _daily_variants() -> Iterable[dict]:
    """보류 · 한도 · 입금 방식 · 계좌의 갈래."""
    hold = {"settleCompleteDate": None, "settleAmount": 0}
    yield _daily("2026-11-20", 0, payHoldbackAmount=-150000)
    yield _daily("2026-11-21", 0, payHoldbackAmount=90000.5, settlementLimitAmount=-20000, **hold)
    yield _daily("2026-11-21", 0, settlementLimitAmount=15000, settleMethodType="CHARGE_AMT", **hold)
    yield _daily("2026-12-10", 0, payHoldbackAmount=-70000, settleMethodType=None, bankType=None, accountNo=None,
                 depositorName=None, settleCompleteDate=None)
    yield _daily("2026-12-16", 0, payHoldbackAmount=None, settlementLimitAmount=None, settleAmount=None,
                 settleCompleteDate=None)
    yield _daily("2026-12-18", 0, settleCompleteDate=None, settleMethodType="CHARGE_AMT", bankType=None, accountNo="")
    yield _daily("2026-12-28", 0, settleCompleteDate=None, settleMethodType="", settleAmount=41000)
    yield _daily("2026-11-30", 0, settleAmount=-32000, minusChargeAmount=-32000, settleMethodType="CHARGE_AMT")
    yield _daily("2026-12-01", 0, accountNo="123", bankType="NEWBANK")
    yield _daily("2026-12-01", 0, accountNo="000 0000 0056-78", bankType="WOORI", settleMethodType=None)
    yield _daily("2026-12-01", 0, accountNo="---", settleMethodType="NEW_METHOD")


def _daily_banks() -> Iterable[dict]:
    """은행을 빠짐없이. 모두 마이너스라 일별 예외도 상한(50건)을 넘는다."""
    from foms.services.integrations.naver_commerce.settle_enums import BANK_TYPES

    for index, bank in enumerate(islice(cycle(BANK_TYPES), max(OVER_CAP, len(BANK_TYPES)))):
        yield _daily(BANK_DAY, 0, settleAmount=-1000 - index, bankType=bank, accountNo=f"0000-{index:04d}")


def daily_elements(cases: dict[str, list[dict]]) -> list[dict]:
    """건별 합과 맞는 일별 줄에 갈래용 줄을 더한다. `MISMATCH_DAY` 만 합이 어긋난다."""
    rows = []
    for day, items in sorted(cases.items()):
        total = sum(item["paySettleAmount"] or 0 for item in items)
        done = all(item["settleCompleteDate"] for item in items)
        rows.append(_daily(day, total + (777 if day == MISMATCH_DAY else 0), settleCompleteDate=day if done else None))
    return [*rows, *_daily_variants(), *_daily_banks()]


# --------------------------------------------------------------------------- #
# 수수료 · 부가세
# --------------------------------------------------------------------------- #

def _commission(day: str, number: str, kind: Optional[str], amount: Any, **changes: Any) -> dict:
    """수수료 한 줄."""
    row = {
        "orderNo": f"ORD{number}", "productOrderId": number, "productOrderType": "PROD_ORDER", "productId": "P100",
        "productName": "시험 붙박이장", "merchantId": "M1", "merchantName": "시험상점", "purchaserName": "시험네이버가",
        "settleType": "NORMAL_SETTLE_ORIGINAL", "settleBasisDate": _shift(day, -3), "settleExpectDate": day,
        "settleCompleteDate": day, "taxReturnDate": None, "commissionBasisAmount": 100000, "commissionType": kind,
        "payMeansType": None, "commissionAmount": amount, "maximumSellingInterlockCommissionAmount": None,
    }
    row.update(changes)
    return row


def commission_elements() -> dict[str, list[dict]]:
    """유형과 결제 수단을 빠짐없이, 합이 0 인 날과 빈 금액까지 담는다."""
    from foms.services.integrations.naver_commerce import settle_enums as enums

    by_day: dict[str, list[dict]] = defaultdict(list)
    means = cycle([*enums.PAY_MEANS_TYPES, "NEW_MEANS", None])
    settle_types = cycle(enums.SETTLE_TYPES)
    for index, kind in enumerate([*enums.COMMISSION_TYPES, "NEW_COMMISSION", None] * 2):
        day = ("2026-11-20", "2026-12-10")[index % 2]
        by_day[day].append(_commission(
            day, f"MATCHED{index:02d}", kind, -(1000 + index * 10.5), payMeansType=next(means),
            settleType=next(settle_types), taxReturnDate="2026-12-01" if index % 3 else None,
            settleCompleteDate=None if index % 5 == 0 else day,
            maximumSellingInterlockCommissionAmount=-2000 if index % 4 == 0 else None))
    by_day["2026-11-26"] = [_commission("2026-11-26", "NULL1", "SALE_COMMISSION", None),
                            _commission("2026-11-26", "NODATE3", "SALE_COMMISSION", -500, settleExpectDate=None,
                                        settleBasisDate=None, settleCompleteDate=None)]
    by_day[ZERO_COMMISSION_DAY] = [_commission(ZERO_COMMISSION_DAY, "ZERO1", "SALE_COMMISSION", 100),
                                   _commission(ZERO_COMMISSION_DAY, "ZERO2", "PAY_COMMISSION", -100)]
    return dict(by_day)


def _vat(day: str, amount: Any, **changes: Any) -> dict:
    """부가세 일별 한 줄."""
    row = {
        "settleBasisDate": day, "totalSalesAmount": amount, "taxationSalesAmount": amount,
        "taxExemptionSalesAmount": 0, "creditCardAmount": amount, "cashInComeDeductionAmount": 1500.5,
        "cashOutGoingEvidenceAmount": 0, "cashExclusionIssuanceAmount": None, "otherAmount": -10,
        "merchantId": "M1", "merchantName": "시험상점",
    }
    row.update(changes)
    return row


def vat_daily_elements() -> list[dict]:
    """한 날에 두 줄인 날과 금액이 빈 날을 섞는다."""
    return [_vat("2026-09-05", 110000), _vat("2026-10-05", 220000), _vat("2026-10-05", -33000, merchantId="M2"),
            _vat("2026-11-10", 550000.5), _vat("2026-11-19", None), _vat("2026-11-30", 77000)]


def vat_case_elements() -> list[dict]:
    """부가세 건별 — 상세 유형과 상태를 빠짐없이 담는다."""
    from foms.services.integrations.naver_commerce import settle_enums as enums

    statuses = cycle([*enums.VAT_STATUSES, "NEW_STATUS", None])
    rows = []
    for index, detail in enumerate([*enums.VAT_DETAIL_TYPES, "NEW_DETAIL", None]):
        day = ("2026-11-10", "2026-11-19", "2026-10-05")[index % 3]
        rows.append(_vat(day, 10000 + index, orderId=f"ORDVAT{index:02d}", productOrderId=f"VAT{index:02d}",
                         productOrderType="PROD_ORDER" if index % 2 else "DELIVERY", detailType=detail,
                         status=next(statuses), productName="시험 붙박이장"))
    return rows


# --------------------------------------------------------------------------- #
# 가짜 응답기
# --------------------------------------------------------------------------- #

class FakeSettleClient:
    """네이버 정산 응답을 흉내 낸다. 요청한 날짜의 것만, 네이버처럼 쪽을 나눠 준다."""

    PAGE_SIZE = 300

    def __init__(self, *, retro_pay: int, error: Optional[str] = None, quota: Optional[str] = None) -> None:
        """`error` 를 주면 건별 조회가 실패하고, `quota` 를 주면 첫 응답에 한도 초과 표시가 붙는다."""
        self.last_quota_limit_header: Optional[str] = None
        self._error, self._quota = error, quota
        self._cases = case_elements(retro_pay=retro_pay)
        self._daily = daily_elements(self._cases)
        self._commissions = commission_elements()

    def _reply(self, elements: list[dict], page: int) -> dict:
        """한 쪽 분량만 잘라 돌려준다."""
        self.last_quota_limit_header = self._quota
        start = (page - 1) * self.PAGE_SIZE
        return {"elements": elements[start:start + self.PAGE_SIZE],
                "pagination": {"totalPages": -(-len(elements) // self.PAGE_SIZE)}}

    def _between(self, elements: list[dict], axis: str, start: date, end: date, page: int) -> dict:
        """날짜 칸이 구간 안인 것만 돌려준다."""
        inside = [row for row in elements if start.isoformat() <= row[axis] <= end.isoformat()]
        return self._reply(inside, page)

    def get_settle_daily(self, start: date, end: date, *, page: int = 1) -> dict:
        """일별 정산."""
        return self._between(self._daily, "settleExpectDate", start, end, page)

    def get_settle_cases(self, day: date, *, page: int = 1) -> dict:
        """건별 정산 하루치."""
        if self._error is not None:
            raise RuntimeError(self._error)
        return self._reply(self._cases.get(day.isoformat(), []), page)

    def get_settle_commission_details(self, day: date, *, page: int = 1) -> dict:
        """수수료 하루치."""
        return self._reply(self._commissions.get(day.isoformat(), []), page)

    def get_vat_daily(self, start: date, end: date, *, page: int = 1) -> dict:
        """부가세 일별."""
        return self._between(vat_daily_elements(), "settleBasisDate", start, end, page)

    def get_vat_cases(self, start: date, end: date, *, page: int = 1) -> dict:
        """부가세 건별."""
        return self._between(vat_case_elements(), "settleBasisDate", start, end, page)


# --------------------------------------------------------------------------- #
# 주문과 연결
# --------------------------------------------------------------------------- #

#: 상품주문번호 앞부분 → (손님 이름, 주문 칸, 주문 내용). 출고가 = 품목합 + 배송비 등 - 할인.
ORDER_SPECS: dict[str, tuple[str, dict, dict]] = {
    "MATCHED": ("시험네이버가", {}, {"totals": {"items_total": 2000000}}),
    "SAME": ("시험네이버나", {}, {"totals": {"items_total": 1200000}}),
    "DIFFERENT": ("시험네이버다", {}, {"items": [{"product_name": "붙박이장", "price": 1000000}]}),
    "NOITEMS": ("시험네이버라", {}, {}),
    "NOAMOUNT": ("시험네이버마", {}, {"totals": {"items_total": 300000}}),
    "CANCELLED": ("시험네이버바", {}, {"totals": {"items_total": 900000}}),
    "DELETED": ("시험네이버사", {"status": "DELETED"}, {"totals": {"items_total": 340000}}),
}


def _add_order(db: Any, name: str, columns: dict, details: dict) -> int:
    """완료된 ERP 주문 하나를 만들고 번호를 돌려준다."""
    from models import Order

    values = {"received_date": "2026-10-20", "customer_name": name, "phone": "010-0000-0000",
              "address": "서울 어딘가 1", "product": "붙박이장", "status": "COMPLETED", "is_erp_order": True, **columns}
    order = Order(structured_data={"workflow": {"stage": "COMPLETED"}, "parties": {"customer": {"name": name}},
                                   **details}, **values)
    db.add(order)
    db.flush()
    return order.id


def _add_orders(db: Any) -> dict[str, int]:
    """상품주문번호 앞부분 → 주문 번호."""
    orders = {prefix: _add_order(db, *spec) for prefix, spec in ORDER_SPECS.items()}
    for index in range(OVER_CAP):
        orders[f"MANY{index:02d}"] = _add_order(db, f"시험네이버{index:02d}", {}, {"totals": {"items_total": 999000}})
    return orders


def _add_links(db: Any, orders: dict[str, int]) -> None:
    """건별 줄의 상품주문번호를 주문과 잇는다. PENDING 은 연결만 있고 주문이 정해지지 않은 것이다."""
    from models import ExternalOrderLink

    numbers = {row["productOrderId"] for rows in case_elements(retro_pay=0).values() for row in rows
               if row["productOrderType"] == "PROD_ORDER"}
    for number in sorted(numbers):
        prefix = number if number in orders else number.rstrip("0123456789")
        if prefix in orders or prefix == "PENDING":
            db.add(ExternalOrderLink(channel="NAVER", external_id=number, order_id=orders.get(prefix),
                                     external_order_no=f"ORD{number}", raw_snapshot={}, sync_status="LINKED"))
    db.commit()


# --------------------------------------------------------------------------- #
# 동기화 이력과 상태
# --------------------------------------------------------------------------- #

def _sync(ctx: Any, client: FakeSettleClient, trigger: str, *, hours_ago: float,
          backfill_from: Optional[date] = None) -> Any:
    """실제 동기화를 한 번 돌리고, 그 실행을 `hours_ago` 시간 전의 일로 옮긴다."""
    from models import NaverSettleSyncRun

    from foms.services.datetime_kst import get_today_kst, now_utc_naive
    from foms.services.integrations.naver_commerce import settle_sync

    db = ctx.db_session
    result = settle_sync.run_settle_sync(db, client, today=get_today_kst(), trigger=trigger, actor_user_id=ctx.user.id,
                                         backfill_from=backfill_from, sleep=lambda _seconds: None)
    run = db.get(NaverSettleSyncRun, result["run_id"])
    run.started_at = now_utc_naive() - timedelta(hours=hours_ago)
    run.finished_at = run.started_at + timedelta(minutes=3)
    state = settle_sync.read_settle_state(db)
    state["last_run_at"] = run.started_at.isoformat()
    if run.status == "OK":
        state["last_ok_at"] = run.started_at.isoformat()
    settle_sync.write_settle_state(db, state)
    db.commit()
    return run


def _patch_state(db: Any, **changes: Any) -> None:
    """저장된 동기화 상태의 칸을 바꾼다. None 을 주면 그 칸을 지운다."""
    from foms.services.integrations.naver_commerce import settle_sync

    state = {**settle_sync.read_settle_state(db), **changes}
    settle_sync.write_settle_state(db, {key: value for key, value in state.items() if value is not None})
    db.commit()


def _running(ctx: Any, stats: Optional[dict], *, hours_ago: float) -> None:
    """아직 끝나지 않은 실행을 둔다. 진행 화면은 번호가 가장 큰 이 실행을 본다."""
    from models import NaverSettleSyncRun

    from foms.services.datetime_kst import now_utc_naive

    ctx.db_session.add(NaverSettleSyncRun(
        channel="NAVER", started_at=now_utc_naive() - timedelta(hours=hours_ago), status="RUNNING", trigger="MANUAL",
        actor_user_id=ctx.user.id, scope={"from": "2026-11-16", "to": "2026-12-30"}, stats=stats, dry_run=False))
    ctx.db_session.commit()


def _old_style_retro() -> list[Any]:
    """꼴이 깨진 소급 변경과, 예외 상한(50건)을 넘길 만큼의 소급 변경."""
    broken = ["옛 꼴의 글", {"table": "naver_settle_case", "date": "날짜 아님", "old_total": "모름", "new_total": "10.50"},
              {"table": "naver_settle_daily", "date": None, "old_total": None, "new_total": 5}]
    many = [{"table": "naver_settle_daily", "date": _shift("2026-10-01", index), "old_total": "1000.00",
             "new_total": str(1000 + index), "old_count": 1, "new_count": 1} for index in range(OVER_CAP)]
    return broken + many


def _state_failed(ctx: Any) -> None:
    """성공한 지 오래됐고 마지막 실행이 실패했다. 그보다 먼저 시작한 실행 하나가 아직 돌고 있다."""
    broken = FakeSettleClient(retro_pay=64000, error="네이버 응답이 없습니다\n다시  시도해 주세요. " + "가" * 90)
    run = _sync(ctx, broken, "MANUAL", hours_ago=1)
    run.stats = {**(run.stats or {}), "retro_changes": _old_style_retro()}
    ctx.db_session.commit()
    progress = {"phase": "settle", "done_days": 5, "total_days": 45, "percent": 11, "current_date": "2026-11-20",
                "calls": 11, "rows": {"naver_settle_case": 80}}
    _running(ctx, {"progress": progress}, hours_ago=2)


def _state_first_failed(ctx: Any) -> None:
    """한 번도 성공한 적이 없고, 실패한 까닭도 남지 않았다."""
    run = _sync(ctx, FakeSettleClient(retro_pay=64000, error=""), "SCHEDULE", hours_ago=1)
    run.error, run.stats = None, None
    _patch_state(ctx.db_session, last_ok_at=None, last_error=None)


def _state_quota(ctx: Any) -> None:
    """네이버 호출 한도에 걸려 멈췄다."""
    _sync(ctx, FakeSettleClient(retro_pay=64000, quota="DAILY"), "SCHEDULE", hours_ago=1)


def _state_ok(ctx: Any) -> None:
    """방금 성공했다."""
    _sync(ctx, FakeSettleClient(retro_pay=64000), "SCHEDULE", hours_ago=1)


def _state_none(ctx: Any) -> None:
    """동기화를 한 번도 한 적이 없는 것처럼 이력과 상태를 지운다."""
    from models import NaverSettleSyncRun, SystemSetting

    from foms.services.integrations.naver_commerce.settle_sync import SETTING_KEY

    ctx.db_session.query(NaverSettleSyncRun).delete()
    ctx.db_session.query(SystemSetting).filter_by(setting_key=SETTING_KEY).delete()
    ctx.db_session.commit()


#: 이름 → 상태를 만드는 함수.
SYNC_STATES = {
    "failed": _state_failed,
    "first_failed": _state_first_failed,
    "quota": _state_quota,
    "none": _state_none,
    "ok": _state_ok,
    "running": lambda ctx: _running(ctx, None, hours_ago=0.5),
    "broken": lambda ctx: _patch_state(ctx.db_session, last_ok_at="시각 아님", last_status=None, status="OK"),
}


def _add_leftovers(db: Any) -> None:
    """동기화로는 생기지 않는 줄 — 확정 전 부가세와, 없어진 주문을 가리키는 정산."""
    from models import NaverSettleCase, NaverVatDaily

    from foms.services.integrations.naver_commerce.settle_sync import VAT_DAILY_FIELDS, build_row

    for day in ("2026-11-15", "2026-12-05"):
        db.add(NaverVatDaily(channel="NAVER", is_final=False, **build_row(_vat(day, 44000), VAT_DAILY_FIELDS)))
    missing = db.query(NaverSettleCase).filter_by(product_order_id="MISSING1").one()
    missing.match_status, missing.foms_order_id = "MATCHED", 99999999
    db.commit()


def add_channel(ctx: Any) -> None:
    """네이버 정산 자료를 모두 넣는다. 필요한 주문도 여기서 만들며, 다른 준비물에 기대지 않는다."""
    db = ctx.db_session
    state = os.environ.get(SYNC_STATE_ENV) or "failed"
    _add_links(db, _add_orders(db))
    _sync(ctx, FakeSettleClient(retro_pay=60000), "BACKFILL", hours_ago=60, backfill_from=BACKFILL_FROM)
    _sync(ctx, FakeSettleClient(retro_pay=64000), "SCHEDULE", hours_ago=30)
    _add_leftovers(db)
    SYNC_STATES[state](ctx)
    print(f"SEEDED settlement_channel sync={state}", flush=True)


def seed(ctx: Any) -> None:
    """계정과 네이버 정산 자료만 있는 서버를 띄운다."""
    people.finish(ctx)
    add_channel(ctx)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
