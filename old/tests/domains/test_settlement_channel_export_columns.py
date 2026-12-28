"""네이버 정산 CSV 내려받기 — 종류마다 줄 하나를 통째로 견주는 시험.

칸마다 서로 다른 값을 넣어 칸이 뒤바뀌거나, 금액 칸이 글자 칸으로 바뀌거나,
코드와 코드 이름이 뒤바뀌면 줄이 달라지게 했다. 정답은 모두 글자 그대로 적는다.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from db import db_session
from models import (
    NaverSettleCase,
    NaverSettleCommission,
    NaverSettleDaily,
    NaverVatCase,
    NaverVatDaily,
)
from tests.domains.test_auth_finance import _login, _make_user
from tests.support.settlement_paths import build_export_rows

EXPORT_URL = "/api/settlement/channel/export.csv"
SCHEDULE = "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE"


def _d(day: int, month: int = 11) -> date:
    return date(2026, month, day)


def _amounts(names: tuple, values: tuple) -> dict:
    return {name: Decimal(value) for name, value in zip(names, values, strict=True)}


_DAILY_MONEY = (
    "settle_amount", "pay_settle_amount", "commission_settle_amount",
    "benefit_settle_amount", "deduction_restore_settle_amount", "pay_holdback_amount",
    "minus_charge_amount", "difference_settle_amount", "return_care_settle_amount",
    "normal_settle_amount", "quick_settle_amount", "preferential_commission_amount",
    "settlement_limit_amount",
)
_VAT_MONEY = (
    "total_sales_amount", "taxation_sales_amount", "tax_exemption_sales_amount",
    "credit_card_amount", "cash_income_deduction_amount",
    "cash_outgoing_evidence_amount", "cash_exclusion_issuance_amount", "other_amount",
)
_VAT_VALUES = ("1001.50", "-1002.00", "1003.10", "1004.00",
               "-1005.90", "1006.20", "1007.00", "1008.40")
_VAT_TEXT = "1001.5,-1002,1003.1,1004,-1005.9,1006.2,1007,1008.4"


def _daily_row() -> NaverSettleDaily:
    values = ("1101.50", "1102.00", "-389000.00", "1104.20", "1105.00", "1106.70",
              "1107.00", "1108.90", "1109.00", "1110.10", "1111.00", "1112.30",
              "1113.00")
    return NaverSettleDaily(
        settle_basis_start_date=_d(1), settle_basis_end_date=_d(2),
        settle_expect_date=_d(3), settle_complete_date=_d(4),
        settle_method_type="CHARGE_AMT", bank_type="IBK", depositor_name="시험예금주",
        account_no="000-0000-001234", merchant_id="가맹-가", merchant_name="시험가맹점",
        raw_snapshot={}, **_amounts(_DAILY_MONEY, values))


def _case_row() -> NaverSettleCase:
    return NaverSettleCase(
        search_date=_d(5), period_type=SCHEDULE, settle_basis_date=_d(6),
        settle_expect_date=_d(7), settle_complete_date=_d(8), pay_date=_d(9),
        order_id="주문-1", product_order_id="상품주문-1",
        product_order_type="DELIVERY", settle_type="QUICK_SETTLE_ORIGINAL",
        product_id="상품-1", product_name="시험장 1", purchaser_name="시험손님가",
        pay_settle_amount=Decimal("2101.50"),
        total_pay_commission_amount=Decimal("-2102.00"),
        free_installment_commission_amount=Decimal("2103.40"),
        selling_interlock_commission_amount=Decimal("-2104.00"),
        benefit_settle_amount=Decimal("2105.60"),
        settle_expect_amount=Decimal("2106.00"),
        merchant_id="가맹-나", merchant_name="시험상점", contract_no="계약-7",
        foms_order_id=4321, link_id=8765, match_status="MATCHED", raw_snapshot={})


def _commission_row() -> NaverSettleCommission:
    return NaverSettleCommission(
        search_date=_d(10), period_type="SETTLE_CASEBYCASE_PAY_DATE",
        order_no="번호-2", product_order_id="상품주문-2",
        product_order_type="EXTRAFEE", product_id="상품-2", product_name="시험장 2",
        merchant_id="가맹-다", merchant_name="시험가구", purchaser_name="시험손님나",
        settle_type="NORMAL_SETTLE_AFTER_CANCEL", settle_basis_date=_d(11),
        settle_expect_date=_d(12), settle_complete_date=_d(13),
        tax_return_date=_d(14), commission_basis_amount=Decimal("3101.50"),
        commission_type="CHNL_COMMISSION", pay_means_type="PAYMEANS_TYPE_CCARD",
        commission_amount=Decimal("-3102.00"),
        maximum_selling_interlock_commission_amount=Decimal("3103.80"),
        raw_snapshot={})


def _vat_daily_row() -> NaverVatDaily:
    return NaverVatDaily(
        settle_basis_date=_d(15), merchant_id="가맹-라", merchant_name="시험목공",
        is_final=True, raw_snapshot={}, **_amounts(_VAT_MONEY, _VAT_VALUES))


def _vat_case_row() -> NaverVatCase:
    return NaverVatCase(
        settle_basis_date=_d(16), order_id="주문-3", product_order_id="상품주문-3",
        product_order_type="PROD_ORDER",
        detail_type="VOUCH_DETAIL_PRODUCT_COUPON_SETL", status="VOUCH_CANCEL",
        product_name="시험장 3", merchant_id="가맹-마", merchant_name="시험공방",
        raw_snapshot={}, **_amounts(_VAT_MONEY, _VAT_VALUES))


_WHOLE_ROWS = (
    ("settle_daily", _daily_row,
     "2026-11-01,2026-11-02,2026-11-03,2026-11-04,"
     "1101.5,1102,-389000,1104.2,1105,1106.7,1107,1108.9,1109,1110.1,1111,1112.3,1113,"
     "CHARGE_AMT,충전금,IBK,기업은행,시험예금주,****1234,가맹-가,시험가맹점"),
    ("settle_case", _case_row,
     "2026-11-05,SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE,정산 예정일,"
     "2026-11-06,2026-11-07,2026-11-08,2026-11-09,주문-1,상품주문-1,"
     "DELIVERY,배송비,QUICK_SETTLE_ORIGINAL,빠른정산,상품-1,시험장 1,시험손님가,"
     "2101.5,-2102,2103.4,-2104,2105.6,2106,"
     "가맹-나,시험상점,계약-7,4321,8765,MATCHED"),
    ("commission", _commission_row,
     "2026-11-10,SETTLE_CASEBYCASE_PAY_DATE,결제일,번호-2,상품주문-2,"
     "EXTRAFEE,기타 비용,상품-2,시험장 2,가맹-다,시험가구,시험손님나,"
     "NORMAL_SETTLE_AFTER_CANCEL,정산 후 취소,"
     "2026-11-11,2026-11-12,2026-11-13,2026-11-14,3101.5,"
     "CHNL_COMMISSION,채널 수수료,PAYMEANS_TYPE_CCARD,신용카드,-3102,3103.8"),
    ("vat_daily", _vat_daily_row,
     f"2026-11-15,{_VAT_TEXT},가맹-라,시험목공,Y"),
    ("vat_case", _vat_case_row,
     "2026-11-16,주문-3,상품주문-3,PROD_ORDER,상품 주문,"
     "VOUCH_DETAIL_PRODUCT_COUPON_SETL,혜택 정산(상품 할인),VOUCH_CANCEL,주문 취소,"
     f"시험장 3,{_VAT_TEXT},가맹-마,시험공방"),
    ("settle_case_sheet", _case_row,
     "시험손님가,2026-11-09,2026-11-08,2101.5,-2102,-2104,2106"),
)


def _data_lines(client, kind: str) -> list:
    """관리자로 내려받아 머리글을 뺀 줄들을 돌려준다."""
    _login(client, _make_user(role="ADMIN"))
    resp = client.get(f"{EXPORT_URL}?kind={kind}&from=2026-11-01&to=2026-11-30")
    assert resp.status_code == 200, resp.get_data(as_text=True)
    text = resp.get_data(as_text=True)
    assert text.startswith("\ufeff") and text.endswith("\r\n")
    return text[:-2].split("\r\n")[1:]


def _save(*rows) -> None:
    db_session.add_all(rows)
    db_session.commit()


@pytest.mark.parametrize(("kind", "make", "expected"), _WHOLE_ROWS,
                         ids=[row[0] for row in _WHOLE_ROWS])
def test_every_column_keeps_its_place_and_format(client, kind, make, expected):
    _save(make())
    assert _data_lines(client, kind) == [expected]


_EMPTY_ROWS = (
    ("settle_daily", lambda: NaverSettleDaily(settle_expect_date=_d(3), raw_snapshot={}),
     ",,2026-11-03" + "," * 22),
    ("settle_case",
     lambda: NaverSettleCase(search_date=_d(7), period_type="", raw_snapshot={}),
     "2026-11-07" + "," * 27 + "NA"),
    ("commission",
     lambda: NaverSettleCommission(search_date=_d(7), period_type="", raw_snapshot={}),
     "2026-11-07" + "," * 24),
    ("vat_daily", lambda: NaverVatDaily(settle_basis_date=_d(3), raw_snapshot={}),
     "2026-11-03" + "," * 11 + "N"),
    ("vat_case", lambda: NaverVatCase(settle_basis_date=_d(3), raw_snapshot={}),
     "2026-11-03" + "," * 19),
    ("settle_case_sheet",
     lambda: NaverSettleCase(search_date=_d(7), period_type="", raw_snapshot={}),
     "," * 6),
)


@pytest.mark.parametrize(("kind", "make", "expected"), _EMPTY_ROWS,
                         ids=[row[0] for row in _EMPTY_ROWS])
def test_missing_values_stay_empty_cells(client, kind, make, expected):
    _save(make())
    assert _data_lines(client, kind) == [expected]


def test_text_cells_are_written_exactly_as_stored(client):
    """앞뒤 빈칸, 줄바꿈, 따옴표, 등호로 시작하는 글을 손대지 않는다."""
    _save(NaverSettleCase(
        search_date=_d(7), period_type=SCHEDULE, order_id="  앞뒤 빈칸  ",
        product_order_id="첫 줄\n둘째 줄", product_id="=1+1",
        product_name='시험 "큰" 장', raw_snapshot={}))
    line = _data_lines(client, "settle_case")[0]
    assert ',  앞뒤 빈칸  ,"첫 줄\n둘째 줄",' in line
    assert ',=1+1,"시험 ""큰"" 장",' in line


def test_zero_and_tiny_negative_amounts_keep_their_value(client):
    _save(NaverSettleCase(
        search_date=_d(7), period_type=SCHEDULE, pay_settle_amount=Decimal("0.00"),
        total_pay_commission_amount=Decimal("-0.01"),
        selling_interlock_commission_amount=Decimal("0"),
        settle_expect_amount=Decimal("0.10"), raw_snapshot={}))
    assert _data_lines(client, "settle_case_sheet") == [",,,0,-0.01,0,0.1"]


def test_unknown_code_is_shown_as_the_code_itself(client):
    _save(NaverSettleCase(
        search_date=_d(7), period_type=SCHEDULE, settle_type="시험코드",
        raw_snapshot={}))
    assert ",시험코드,시험코드," in _data_lines(client, "settle_case")[0]


def test_short_account_number_still_shows_only_last_four(client):
    _save(NaverSettleDaily(
        settle_expect_date=_d(3), account_no="000-12", raw_snapshot={}))
    assert _data_lines(client, "settle_daily")[0].split(",")[22] == "****0012"


def test_unknown_yes_or_no_is_an_empty_cell():
    """표에는 비워 둘 수 없는 칸이라, 저장 전의 줄을 함수로 바로 읽어 본다."""
    row = _vat_daily_row()
    _save(row)
    with db_session.no_autoflush:
        row.is_final = None
        cells = list(build_export_rows(
            db_session, kind="vat_daily", date_from=_d(1), date_to=_d(30)))
    assert cells[0][-1] == ""
    db_session.rollback()
