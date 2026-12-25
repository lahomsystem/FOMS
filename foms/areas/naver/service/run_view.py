"""수집 · 소급 수집 · 앱 만료 상태를 화면에 보일 값으로 만든다."""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.areas.naver.service import app_expiry, backfill, watermark


def backfill_defaults() -> dict[str, str]:
    """소급 수집 날짜 칸의 기본값(시작·종료, ``YYYY-MM-DD``).

    끝은 어제다. 오늘 것은 5분마다 도는 평소 수집이 받는다. 시작은 한 번에 훑을 수 있는 가장 긴 기간
    (:data:`~foms.areas.naver.service.backfill.MAX_RANGE`)만큼 앞이다.

    Returns:
        ``{"start", "end"}``.
    """

    end = get_today_kst() - datetime.timedelta(days=1)
    start = end - backfill.MAX_RANGE + datetime.timedelta(days=1)
    return {"start": start.isoformat(), "end": end.isoformat()}


def watermark_view(db) -> dict[str, Any]:
    """수집이 어디까지 됐는지를 화면에 보일 값으로 바꾼다."""

    state = watermark.read_state(db)
    return {
        # 이 두 값은 :func:`watermark_rev` 가 바뀌었는지 견줄 때 쓰므로 저장된 모양 그대로 둔다.
        "last_success_to": state.get("last_success_to"),
        "last_run_at": state.get("last_run_at"),
        # 저장된 값은 초 아래 자리와 시간대까지 붙어 있어 사람이 읽기 어렵다.
        # 화면에 보일 글자는 따로 만든다.
        "last_success_to_text": dispatch_time_text(state.get("last_success_to")),
        "last_run_at_text": dispatch_time_text(state.get("last_run_at")),
        "last_error": state.get("last_error"),
        "last_summary": state.get("last_summary") or {},
    }


def watermark_rev(view: dict[str, Any]) -> str:
    """수집 상태가 바뀌었는지 알아보는 짧은 값. 화면은 이 값이 바뀌면 수집이 끝난 것으로 본다.

    네이버는 WORKER 만 부르므로 "지금 수집" 은 대기열에 넣고 바로 답한다. 그래서 단추를 누른 직후의 화면은
    아직 옛 상태이고, 언제 끝났는지 따로 물어봐야 한다. 여기서는 성공인지 실패인지 가리지 않고
    WORKER 가 적은 상태로 값만 만든다. 무엇을 보여 줄지는 화면이 정한다.

    성공하든 실패하든 ``last_run_at`` 이 바뀌므로 이 값도 바뀐다. 파이썬 ``hash()`` 는 프로세스마다
    결과가 달라 웹 서버끼리 값이 맞지 않으므로 쓰지 않는다.

    Args:
        view: :func:`watermark_view` 결과.

    Returns:
        16진수 16글자.
    """
    marks = [
        str(view.get("last_run_at") or ""),
        str(view.get("last_success_to") or ""),
        str(view.get("last_error") or ""),
        json.dumps(view.get("last_summary") or {}, sort_keys=True, ensure_ascii=False),
    ]
    return hashlib.sha1("|".join(marks).encode("utf-8")).hexdigest()[:16]


def run_summary_text(summary: Any) -> str:
    """마지막 실행 집계를 화면에 보일 한 줄(``수집 N · 건너뜀 N · 보류 N``)로 만든다.

    ``templates/admin/naver_workbench.html`` 의 수집 카드와 같은 말을 쓴다. 말이 다르면 같은 숫자를
    서로 다른 것으로 읽게 된다.

    Args:
        summary: ``last_summary``(:meth:`SyncResult.as_dict` 결과) 또는 빈 값.

    Returns:
        요약 문장. 집계가 없으면 빈 문자열.
    """
    if not isinstance(summary, dict) or not summary:
        return ""
    return "수집 {collected} · 건너뜀 {skipped} · 보류 {pending}".format(
        collected=int(summary.get("collected") or 0),
        skipped=int(summary.get("skipped") or 0),
        pending=int(summary.get("pending_review") or 0),
    )


def expiry_view(db) -> dict[str, Any]:
    """앱 인증 만료 상태(남은 일수 포함)."""

    expires_on = app_expiry.read_expiry_date(db)
    if expires_on is None:
        return {"expires_on": None, "days_left": None}
    return {
        "expires_on": expires_on.strftime("%Y-%m-%d"),
        "days_left": (expires_on - get_today_kst()).days,
    }


def dispatch_time_text(value: Any) -> str:
    """저장된 시각을 사람이 읽기 쉬운 한국 시각 글자로 바꾼다.

    Args:
        value: ISO 문자열 또는 ``None``. 네이버가 준 ``sendDate`` 처럼 시간대가 붙은 것도,
            우리가 적은 시간대 없는 UTC 시각도 받는다.

    Returns:
        ``YYYY-MM-DD HH:MM`` 문자열. 값이 없으면 빈 문자열, 읽지 못하면 받은 글자 그대로.
    """
    text = str(value).strip() if value else ""
    if not text:
        return ""
    return format_datetime_kst(text, "%Y-%m-%d %H:%M") or text
