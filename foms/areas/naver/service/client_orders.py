"""네이버 주문을 읽는 호출."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any, Sequence

from foms.areas.naver.service.client_base import (
    DETAIL_BATCH_SIZE,
    LAST_CHANGED_LIMIT,
    LAST_CHANGED_MAX_PAGES,
    format_ts,
    iter_time_windows,
)

logger = logging.getLogger("foms.services.integrations.naver_commerce.client")


class OrderCalls:
    """바뀐 주문 찾기와 상품주문 상세 읽기."""

    _request: Callable[..., dict]

    def get_last_changed_statuses(self, start: datetime, end: datetime) -> list[dict]:
        """한 구간의 상태 변경 이벤트를 거르지 않고 모두 돌려준다.

        구간이 API 한도보다 길면 :func:`iter_time_windows` 로 잘라 차례로 읽는다. 한 번에 300건까지만
        오므로, 남은 것이 있다는 뜻인 ``data.more`` 가 오면 이어받는다. 이어받을 때는 ``more.moreFrom`` 을 다음 요청의 시작 시각으로,
        ``more.moreSequence`` 를 같은 시각 안에서의 차례로 보낸다.

        Args:
            start: 구간 시작. 시간대가 없으면 KST 로 본다.
            end: 구간 끝.

        Returns:
            네이버가 준 ``lastChangeStatuses`` 항목 목록. 각 항목에 ``productOrderId`` 가 있다.
        """
        collected: list[dict] = []
        for window_start, window_end in iter_time_windows(start, end):
            collected.extend(self._changed_window(window_start, window_end))
        return collected

    def _changed_window(self, window_start: datetime, window_end: datetime) -> list[dict]:
        """잘라 놓은 구간 하나를 ``more`` 를 따라 끝까지 읽는다.

        Args:
            window_start: 구간 시작.
            window_end: 구간 끝. 이어받는 동안 바꾸지 않는다. 바꾸면 읽을 범위가 달라진다.

        Returns:
            그 구간의 변경 이벤트 전부. 쪽수 상한에 걸리면 거기까지만 주고 경고 로그를 남긴다.
        """
        rows: list[dict] = []
        params: dict[str, Any] = {
            "lastChangedFrom": format_ts(window_start),
            "lastChangedTo": format_ts(window_end),
            "limitCount": LAST_CHANGED_LIMIT,
        }
        for page in range(1, LAST_CHANGED_MAX_PAGES + 1):
            payload = self._request(
                "GET", "/v1/pay-order/seller/product-orders/last-changed-statuses",
                params=params,
            )
            data = payload.get("data") or {}
            chunk = data.get("lastChangeStatuses") or []
            rows.extend(chunk)
            logger.info("[NAVER] 변경분 %s ~ %s (%d쪽): %d건",
                        format_ts(window_start), format_ts(window_end), page, len(chunk))
            more = data.get("more") or {}
            more_from = (more or {}).get("moreFrom")
            if not more_from:
                break
            if not chunk:
                # 더 받은 것이 없는데 이어받으라고 하면 같은 요청이 끝없이 되풀이된다.
                logger.warning("[NAVER] more 가 왔는데 항목이 0건이라 이어받기를 멈춘다(%s)", more_from)
                break
            params = dict(params)
            params["lastChangedFrom"] = str(more_from)
            more_sequence = (more or {}).get("moreSequence")
            if more_sequence is not None:
                params["moreSequence"] = str(more_sequence)
            else:
                params.pop("moreSequence", None)
        else:
            # 쪽수 상한까지 읽고도 more 가 남았다. 일부만 읽었다는 것을 로그에 남긴다.
            logger.warning("[NAVER] 변경분 이어받기 쪽수 상한(%d) 도달 — %s ~ %s 구간 일부만 읽었다",
                           LAST_CHANGED_MAX_PAGES, format_ts(window_start), format_ts(window_end))
        return rows

    def get_product_orders(self, product_order_ids: Sequence[str]) -> list[dict]:
        """상품주문 상세를 한꺼번에 읽는다. 많으면 ``DETAIL_BATCH_SIZE`` 건씩 나눠 부른다.

        Args:
            product_order_ids: ``productOrderId`` 목록. 빈 목록이면 호출하지 않는다.

        Returns:
            네이버가 준 그대로의 상세 목록.
        """
        ids = [str(x) for x in product_order_ids if x]
        if not ids:
            return []
        details: list[dict] = []
        for offset in range(0, len(ids), DETAIL_BATCH_SIZE):
            batch = ids[offset:offset + DETAIL_BATCH_SIZE]
            payload = self._request(
                "POST", "/v1/pay-order/seller/product-orders/query",
                json_body={"productOrderIds": batch},
                headers={"Content-Type": "application/json"},
            )
            details.extend(payload.get("data") or [])
        return details
