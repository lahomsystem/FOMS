"""그날 실측한 네이버 주문의 발송 상황을 띠로 보여 준다."""

from __future__ import annotations

from foms.services.integrations.naver_commerce.bulk_dispatch import build_preview


def naver_dispatch_preview(db, selected_date: str, today_date: str) -> dict:
    """보고 있는 날짜의 발송 상황. 볼 것이 없으면 ``show`` 가 거짓이라 띠가 뜨지 않는다.

    지난 날짜도 그대로 채운다. 오늘 것만 채우면 지난 날 빠뜨린 건을 아무도 모른다.
    보내기는 되돌릴 수 없으니 ``is_today`` 일 때만 화면이 단추를 켠다.
    """
    on_date = selected_date or today_date
    preview = build_preview(db, on_date=on_date)
    preview["is_today"] = on_date == today_date
    return preview
