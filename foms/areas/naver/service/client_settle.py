"""네이버 정산 내역을 읽는 호출."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any, Optional

from foms.areas.naver.service.client_base import DEFAULT_SETTLE_PERIOD_TYPE, SETTLE_MAX_PAGE_SIZE
from foms.areas.naver.service.settle_enums import PERIOD_TYPES, SETTLE_DECISION_TYPES, SETTLE_TYPES


class SettleCalls:
    """정산과 부가세 내역 읽기.

    한 번에 한 쪽만 받아 네이버가 준 그대로 돌려준다. 금액을 다시 셈하지 않으며, 쪽을 넘기는 일은
    부르는 쪽이 한다. 토큰을 따로 받지 않고 :meth:`_request` 를 거친다. 토큰 발급 규격을 어기면 발급이
    시간당 한 번으로 묶이고 정산 호출까지 429 로 막힌다(네이버 공개 토론 #3751 · #3709).
    """

    _request: Callable[..., dict]

    def get_settle_daily(self, start_date: date, end_date: date, *, page: int = 1,
                         page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """일별 정산 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/daily``).

        네이버는 시작일 · 종료일 · 쪽 번호 · 쪽 크기를 모두 요구한다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            네이버가 준 ``{"elements": [...], "pagination": {...}}`` 그대로.

        Raises:
            ValueError: 날짜가 아니거나 쪽 번호 · 쪽 크기가 범위를 벗어날 때.
        """
        params = self._settle_period_params(start_date, end_date, page, page_size)
        return self._request("GET", "/v1/pay-settle/settle/daily", params=params)

    def get_settle_cases(
        self, search_date: date, *, period_type: str = DEFAULT_SETTLE_PERIOD_TYPE, settle_type: Optional[str] = None,
        settle_decision_type: Optional[str] = None, order_id: Optional[str] = None, product_order_id: Optional[str] = None,
        page: int = 1, page_size: int = SETTLE_MAX_PAGE_SIZE,
    ) -> dict:
        """건별 정산 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/case``).

        기간으로는 조회할 수 없어 하루(``searchDate``)씩 부른다(네이버 공개 토론 #3709).
        ``settle_decision_type`` 은 ``period_type`` 이 결제일 기준일 때만 뜻이 있다.

        Args:
            search_date: 조회일(하루).
            period_type: 어느 날짜로 찾을지 정하는 코드. ``None`` 이면 보내지 않는다.
            settle_type: 이 정산 구분만 찾는다(선택).
            settle_decision_type: 이 결제일 구분만 찾는다(선택).
            order_id: 이 주문만 찾는다(선택).
            product_order_id: 이 상품주문만 찾는다(선택).
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            네이버가 준 ``{"elements": [...], "pagination": {...}}`` 그대로.

        Raises:
            ValueError: 날짜가 아니거나, 쪽 번호 · 쪽 크기 · 코드가 정해진 값이 아닐 때.
        """
        params = self._settle_case_params(
            search_date, period_type=period_type, settle_type=settle_type,
            settle_decision_type=settle_decision_type, order_id=order_id,
            product_order_id=product_order_id, page=page, page_size=page_size,
        )
        return self._request("GET", "/v1/pay-settle/settle/case", params=params)

    def get_settle_commission_details(
        self, search_date: date, *, period_type: str = DEFAULT_SETTLE_PERIOD_TYPE, settle_type: Optional[str] = None,
        settle_decision_type: Optional[str] = None, order_id: Optional[str] = None, product_order_id: Optional[str] = None,
        page: int = 1, page_size: int = SETTLE_MAX_PAGE_SIZE,
    ) -> dict:
        """수수료 상세 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/commission-details``).

        받는 값은 건별 정산과 같다. 상품주문 하나가 ``commissionType`` 마다 한 줄씩 나뉘어 오므로,
        줄을 구별할 때는 ``(productOrderId, commissionType)`` 을 함께 본다.

        Args:
            search_date: 조회일(하루).
            period_type: 어느 날짜로 찾을지 정하는 코드. ``None`` 이면 보내지 않는다.
            settle_type: 이 정산 구분만 찾는다(선택).
            settle_decision_type: 이 결제일 구분만 찾는다(선택).
            order_id: 이 주문만 찾는다(선택).
            product_order_id: 이 상품주문만 찾는다(선택).
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            네이버가 준 ``{"elements": [...], "pagination": {...}}`` 그대로.

        Raises:
            ValueError: 날짜가 아니거나, 쪽 번호 · 쪽 크기 · 코드가 정해진 값이 아닐 때.
        """
        params = self._settle_case_params(
            search_date, period_type=period_type, settle_type=settle_type,
            settle_decision_type=settle_decision_type, order_id=order_id,
            product_order_id=product_order_id, page=page, page_size=page_size,
        )
        return self._request("GET", "/v1/pay-settle/settle/commission-details", params=params)

    def get_vat_daily(self, start_date: date, end_date: date, *, page: int = 1,
                      page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """일별 부가세 내역 한 쪽을 조회한다(``GET /v1/pay-settle/vat/daily``).

        지난달 말일까지만 조회된다. 이번 달이 들어가면 400 이 온다. 구간은 부르는 쪽(정산 동기화)이
        맞춰 주고, 여기서는 받은 대로 보낸다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            네이버가 준 ``{"elements": [...], "pagination": {...}}`` 그대로.

        Raises:
            ValueError: 날짜가 아니거나 쪽 번호 · 쪽 크기가 범위를 벗어날 때.
        """
        params = self._settle_period_params(start_date, end_date, page, page_size)
        return self._request("GET", "/v1/pay-settle/vat/daily", params=params)

    def get_vat_cases(self, start_date: date, end_date: date, *, page: int = 1,
                      page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """건별 부가세 내역 한 쪽을 조회한다(``GET /v1/pay-settle/vat/case``).

        일별 부가세처럼 지난달 말일까지만 조회된다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            네이버가 준 ``{"elements": [...], "pagination": {...}}`` 그대로.

        Raises:
            ValueError: 날짜가 아니거나 쪽 번호 · 쪽 크기가 범위를 벗어날 때.
        """
        params = self._settle_period_params(start_date, end_date, page, page_size)
        return self._request("GET", "/v1/pay-settle/vat/case", params=params)

    def _settle_period_params(self, start_date: date, end_date: date, page: int, page_size: int) -> dict:
        """시작일과 종료일로 묻는 세 호출이 함께 쓰는 요청 칸을 만든다."""
        return {
            "startDate": self._settle_date(start_date, "start_date"),
            "endDate": self._settle_date(end_date, "end_date"),
            **self._settle_page_params(page, page_size),
        }

    def _settle_case_params(self, search_date: date, *, period_type: Optional[str],
                            settle_type: Optional[str], settle_decision_type: Optional[str],
                            order_id: Optional[str], product_order_id: Optional[str],
                            page: int, page_size: int) -> dict:
        """건별 정산과 수수료 상세가 함께 쓰는 요청 칸을 만든다.

        빈 값을 실어 보내면 400 이 나므로, ``None`` 이거나 공백뿐인 값은 칸째로 뺀다.
        """
        optional = {
            "periodType": self._settle_enum(period_type, PERIOD_TYPES, "period_type"),
            "settleType": self._settle_enum(settle_type, SETTLE_TYPES, "settle_type"),
            "settleDecisionType": self._settle_enum(
                settle_decision_type, SETTLE_DECISION_TYPES, "settle_decision_type"),
            "orderId": self._settle_text(order_id),
            "productOrderId": self._settle_text(product_order_id),
        }
        params: dict[str, Any] = {"searchDate": self._settle_date(search_date, "search_date")}
        params.update({key: value for key, value in optional.items() if value is not None})
        params.update(self._settle_page_params(page, page_size))
        return params

    @staticmethod
    def _settle_page_params(page: int, page_size: int) -> dict:
        """쪽 번호와 쪽 크기를 확인해 요청 칸으로 만든다.

        Args:
            page: 쪽 번호(1부터).
            page_size: 한 쪽에 담을 건수(1~1000).

        Returns:
            ``{"pageNumber": ..., "pageSize": ...}``.

        Raises:
            ValueError: 범위를 벗어났을 때. 네이버에 보내 400 을 받기 전에 멈춘다.
        """
        try:
            page_no = int(page)
            size = int(page_size)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"페이지 파라미터는 정수여야 합니다(page={page!r}, page_size={page_size!r})."
            ) from exc
        if page_no < 1:
            raise ValueError(f"페이지 번호는 1 이상이어야 합니다(받은 값: {page_no}).")
        if not 1 <= size <= SETTLE_MAX_PAGE_SIZE:
            raise ValueError(
                f"페이지 크기는 1~{SETTLE_MAX_PAGE_SIZE} 여야 합니다(받은 값: {size})."
            )
        return {"pageNumber": page_no, "pageSize": size}

    @staticmethod
    def _settle_enum(value: Optional[str], allowed: dict, field: str) -> Optional[str]:
        """보내도 되는 코드인지 확인한다. ``None`` 이거나 공백뿐이면 ``None`` 을 준다.

        문서에 없는 코드를 보내면 400 이 온다. 그래서 네이버 문서의 코드를 옮겨 둔 ``settle_enums``
        에 있는 것만 받는다.

        Args:
            value: 요청에 실을 코드.
            allowed: 보내도 되는 코드와 그 이름.
            field: 오류 글에 적을 인자 이름.

        Returns:
            확인한 코드 또는 ``None``.

        Raises:
            ValueError: ``allowed`` 에 없는 코드일 때.
        """
        if value is None:
            return None
        code = str(value).strip()
        if not code:
            return None
        if code not in allowed:
            raise ValueError(
                f"{field} 값이 규격 밖입니다: {code!r}. 허용값: {', '.join(sorted(allowed))}"
            )
        return code

    @staticmethod
    def _settle_date(value: date, field: str) -> str:
        """조회 날짜를 ``yyyy-MM-dd`` 문자열로 만든다. 시간대는 바꾸지 않는다.

        Args:
            value: 날짜. ``datetime`` 이면 날짜 부분만 쓴다.
            field: 오류 글에 적을 인자 이름.

        Returns:
            ``yyyy-MM-dd`` 문자열.

        Raises:
            ValueError: 날짜가 아닐 때. 문자열을 그대로 보냈다가 400 을 받지 않게 막는다.
        """
        if isinstance(value, datetime):
            value = value.date()
        if not isinstance(value, date):
            raise ValueError(
                f"{field} 는 datetime.date 여야 합니다(받은 값: {type(value).__name__})."
            )
        return value.isoformat()

    @staticmethod
    def _settle_text(value: Optional[str]) -> Optional[str]:
        """앞뒤 공백을 뗀 글을 준다. 남는 글이 없으면 ``None`` 을 주어 보내지 않게 한다."""
        if value is None:
            return None
        text = str(value).strip()
        return text or None
