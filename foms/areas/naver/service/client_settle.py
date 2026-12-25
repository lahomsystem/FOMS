"""네이버 정산 내역을 읽는 호출."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any, Optional

from foms.areas.naver.service.client_base import DEFAULT_SETTLE_PERIOD_TYPE, SETTLE_MAX_PAGE_SIZE
from foms.areas.naver.service.settle_enums import PERIOD_TYPES, SETTLE_DECISION_TYPES, SETTLE_TYPES


class SettleCalls:
    """정산과 부가세 내역 읽기."""

    _request: Callable[..., dict]

    # -- 정산(pay-settle) --------------------------------------------------- #
    #
    # 정산 5종은 **읽기 전용 GET** 이고 :meth:`_request` 를 그대로 쓴다. 새 토큰 경로를
    # 만들지 않는 이유: 토큰 발급 규격을 어긴 앱은 발급이 시간당 1회로 묶이고 그 벌칙이
    # 정산 API 429 로 번진다(커머스API Discussions #3751/#3709). 이미 규격을 지키는 이
    # 클라이언트에 얹는 것이 곧 대응책이다.
    #
    # 페이지 순회는 호출자(정산 동기화) 몫이다 — 한 쪽만 돌려주고 ``pagination`` 을 원본
    # 그대로 넘긴다. 응답 금액도 손대지 않는다(재계산 금지).

    def get_settle_daily(self, start_date: date, end_date: date, *, page: int = 1,
                         page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """일별 정산 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/daily``).

        네 파라미터(startDate·endDate·pageNumber·pageSize)가 모두 필수인 엔드포인트다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 페이지 번호(1부터).
            page_size: 페이지 크기(1~1000).

        Returns:
            ``{"elements": [...], "pagination": {...}}`` 파싱 결과 원본.

        Raises:
            ValueError: 날짜 타입·페이지 범위가 규격을 벗어날 때.
        """
        params: dict[str, Any] = {
            "startDate": self._settle_date(start_date, "start_date"),
            "endDate": self._settle_date(end_date, "end_date"),
        }
        params.update(self._settle_page_params(page, page_size))
        return self._request("GET", "/v1/pay-settle/settle/daily", params=params)

    def get_settle_cases(self, search_date: date, *,
                         period_type: str = DEFAULT_SETTLE_PERIOD_TYPE,
                         settle_type: Optional[str] = None,
                         settle_decision_type: Optional[str] = None,
                         order_id: Optional[str] = None,
                         product_order_id: Optional[str] = None,
                         page: int = 1,
                         page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """건별 정산 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/case``).

        **기간 조회를 지원하지 않는다** — 하루(``searchDate``)씩 호출한다(Discussion #3709).
        ``settle_decision_type`` 은 ``period_type`` 이 결제일 기준일 때만 뜻이 있다.

        Args:
            search_date: 조회일(하루).
            period_type: 기간 기준 enum. ``None`` 이면 파라미터를 보내지 않는다.
            settle_type: 정산 구분 필터(선택).
            settle_decision_type: 결제일 구분 필터(선택).
            order_id: 주문 번호 필터(선택).
            product_order_id: 상품 주문 번호 필터(선택).
            page: 페이지 번호(1부터).
            page_size: 페이지 크기(1~1000).

        Returns:
            ``{"elements": [...], "pagination": {...}}`` 파싱 결과 원본.

        Raises:
            ValueError: 날짜 타입·페이지 범위·enum 값이 규격을 벗어날 때.
        """
        params = self._settle_case_params(
            search_date, period_type=period_type, settle_type=settle_type,
            settle_decision_type=settle_decision_type, order_id=order_id,
            product_order_id=product_order_id, page=page, page_size=page_size,
        )
        return self._request("GET", "/v1/pay-settle/settle/case", params=params)

    def get_settle_commission_details(self, search_date: date, *,
                                      period_type: str = DEFAULT_SETTLE_PERIOD_TYPE,
                                      settle_type: Optional[str] = None,
                                      settle_decision_type: Optional[str] = None,
                                      order_id: Optional[str] = None,
                                      product_order_id: Optional[str] = None,
                                      page: int = 1,
                                      page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """수수료 상세 내역 한 쪽을 조회한다(``GET /v1/pay-settle/settle/commission-details``).

        파라미터는 건별 정산과 같다. 같은 상품 주문이 ``commissionType`` 별로 여러 줄로
        쪼개져 오므로 분개 키는 ``(productOrderId, commissionType)`` 조합이다.

        Args:
            search_date: 조회일(하루).
            period_type: 기간 기준 enum. ``None`` 이면 파라미터를 보내지 않는다.
            settle_type: 정산 구분 필터(선택).
            settle_decision_type: 결제일 구분 필터(선택).
            order_id: 주문 번호 필터(선택).
            product_order_id: 상품 주문 번호 필터(선택).
            page: 페이지 번호(1부터).
            page_size: 페이지 크기(1~1000).

        Returns:
            ``{"elements": [...], "pagination": {...}}`` 파싱 결과 원본.

        Raises:
            ValueError: 날짜 타입·페이지 범위·enum 값이 규격을 벗어날 때.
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

        **전월 말일까지만 조회된다** — 당월 구간을 넣으면 400 이다. 구간 판단은 호출자
        (정산 동기화)가 하고 여기서는 받은 구간을 그대로 보낸다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 페이지 번호(1부터).
            page_size: 페이지 크기(1~1000).

        Returns:
            ``{"elements": [...], "pagination": {...}}`` 파싱 결과 원본.

        Raises:
            ValueError: 날짜 타입·페이지 범위가 규격을 벗어날 때.
        """
        params: dict[str, Any] = {
            "startDate": self._settle_date(start_date, "start_date"),
            "endDate": self._settle_date(end_date, "end_date"),
        }
        params.update(self._settle_page_params(page, page_size))
        return self._request("GET", "/v1/pay-settle/vat/daily", params=params)

    def get_vat_cases(self, start_date: date, end_date: date, *, page: int = 1,
                      page_size: int = SETTLE_MAX_PAGE_SIZE) -> dict:
        """건별 부가세 내역 한 쪽을 조회한다(``GET /v1/pay-settle/vat/case``).

        일별 부가세와 같은 기간 제약(전월 말일까지)을 받는다.

        Args:
            start_date: 조회 시작일.
            end_date: 조회 종료일.
            page: 페이지 번호(1부터).
            page_size: 페이지 크기(1~1000).

        Returns:
            ``{"elements": [...], "pagination": {...}}`` 파싱 결과 원본.

        Raises:
            ValueError: 날짜 타입·페이지 범위가 규격을 벗어날 때.
        """
        params: dict[str, Any] = {
            "startDate": self._settle_date(start_date, "start_date"),
            "endDate": self._settle_date(end_date, "end_date"),
        }
        params.update(self._settle_page_params(page, page_size))
        return self._request("GET", "/v1/pay-settle/vat/case", params=params)

    def _settle_case_params(self, search_date: date, *, period_type: Optional[str],
                            settle_type: Optional[str], settle_decision_type: Optional[str],
                            order_id: Optional[str], product_order_id: Optional[str],
                            page: int, page_size: int) -> dict:
        """건별 정산·수수료 상세 공용 파라미터를 만든다 — ``None`` 은 **보내지 않는다**.

        빈 필터를 실어 보내면 400 이 나므로 값이 없는 파라미터는 키째로 뺀다.

        Args:
            search_date: 조회일.
            period_type: 기간 기준 enum(``None`` 이면 생략).
            settle_type: 정산 구분 enum(``None`` 이면 생략).
            settle_decision_type: 결제일 구분 enum(``None`` 이면 생략).
            order_id: 주문 번호(``None``·공백이면 생략).
            product_order_id: 상품 주문 번호(``None``·공백이면 생략).
            page: 페이지 번호.
            page_size: 페이지 크기.

        Returns:
            쿼리 파라미터 dict.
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
        """페이지 파라미터를 검증해 만든다(문서 규격: 번호 1 이상, 크기 1~1000).

        Args:
            page: 페이지 번호.
            page_size: 페이지 크기.

        Returns:
            ``{"pageNumber": ..., "pageSize": ...}``.

        Raises:
            ValueError: 규격 밖일 때 — 400 을 맞기 전에 여기서 멈춘다.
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
        """enum 파라미터를 허용 집합으로 검증한다 — ``None``·공백이면 ``None``(생략).

        문서에 없는 값을 보내면 400 이다. 스냅샷에서 처음 본 코드를 그대로 요청에 싣지
        않도록, 보내는 값은 공식 범례(``settle_enums``)로만 받는다.

        Args:
            value: 요청에 실을 코드.
            allowed: 허용 코드 카탈로그(코드→라벨).
            field: 오류 문구에 쓸 파라미터 이름.

        Returns:
            검증된 코드 또는 ``None``.

        Raises:
            ValueError: 허용 집합 밖의 코드일 때.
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
        """조회 날짜를 ``yyyy-MM-dd`` 문자열로 만든다(KST 날짜 그대로).

        Args:
            value: ``datetime.date``(``datetime`` 이면 날짜 부분만 쓴다).
            field: 오류 문구에 쓸 파라미터 이름.

        Returns:
            ISO 날짜 문자열.

        Raises:
            ValueError: date 가 아닐 때 — 문자열을 그대로 넘겨 조용히 400 을 맞지 않게.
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
        """선택 문자열 파라미터를 정리한다 — 공백뿐이면 ``None``(빈 필터를 안 보낸다).

        Args:
            value: 원본 값.

        Returns:
            공백 제거 문자열 또는 ``None``.
        """
        if value is None:
            return None
        text = str(value).strip()
        return text or None
