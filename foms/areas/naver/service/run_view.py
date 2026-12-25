"""모으기 · 백필 · 앱 만료 상태를 화면에 보일 값으로 만든다."""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from flask import g

from foms.areas.naver.service.run_now_access import can_run_ingest_now
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.integrations.naver_commerce import app_expiry, backfill as bf, watermark as wm


def _backfill_defaults() -> dict[str, str]:
    """소급 수집 날짜 칸의 기본값(시작·종료, ``YYYY-MM-DD``).

    끝은 어제다 — 오늘 구간은 5분 주기 정상 스윕이 이미 맡는다. 시작은 상한
    (:data:`~foms.services.integrations.naver_commerce.backfill.MAX_RANGE`)만큼 앞이다.

    Returns:
        ``{"start", "end"}``.
    """

    end = get_today_kst() - datetime.timedelta(days=1)
    start = end - bf.MAX_RANGE + datetime.timedelta(days=1)
    return {"start": start.isoformat(), "end": end.isoformat()}


def _watermark_view(db) -> dict[str, Any]:
    """워터마크 상태를 화면 표시용으로 편다."""

    state = wm.read_state(db)
    return {
        # 원문 두 값은 **지문**(:func:`_watermark_rev`)이 쓰는 축이라 모양을 바꾸지 않는다.
        "last_success_to": state.get("last_success_to"),
        "last_run_at": state.get("last_run_at"),
        # 화면이 찍는 값은 따로 편다 — 원문은 `2026-09-21T08:15:08.679466+09:00` 처럼
        # 기계 모양이라 사람이 읽는 자리에 그대로 두면 시각을 눈으로 못 읽는다.
        "last_success_to_text": _dispatch_time_text(state.get("last_success_to")),
        "last_run_at_text": _dispatch_time_text(state.get("last_run_at")),
        "last_error": state.get("last_error"),
        "last_summary": state.get("last_summary") or {},
    }


def _watermark_rev(view: dict[str, Any]) -> str:
    """워터마크 상태의 **지문** — 화면은 이 값이 바뀌는 것만 본다.

    "지금 수집" 은 큐에 넣고 바로 답한다(네이버 HTTP 는 WORKER 단일 출구). 그래서 버튼을
    누른 직후의 화면은 아직 옛 상태다. 화면이 "언제 끝났는지" 알려면 물어볼 곳이 필요한데,
    그 자리에서 성공/실패를 **다시 판정하면 판정이 두 벌**이 된다. 여기서는 워커가 쓴
    워터마크 원문의 지문만 만들고, 무엇을 보여줄지는 화면이 정한다
    (:func:`_fulfillment_state` 의 ``rev`` 와 같은 규율).

    성공(전진)이든 실패(사유 기록)든 ``last_run_at`` 이 함께 바뀌므로 두 결말 모두 지문이
    움직인다. ``hash()`` 는 쓰지 않는다 — ``PYTHONHASHSEED`` 로 프로세스마다 값이 달라져
    web·워커 사이에서 못 쓴다.

    Args:
        view: :func:`_watermark_view` 결과.

    Returns:
        16자 16진 지문 문자열.
    """
    marks = [
        str(view.get("last_run_at") or ""),
        str(view.get("last_success_to") or ""),
        str(view.get("last_error") or ""),
        json.dumps(view.get("last_summary") or {}, sort_keys=True, ensure_ascii=False),
    ]
    return hashlib.sha1("|".join(marks).encode("utf-8")).hexdigest()[:16]


def _run_summary_text(summary: Any) -> str:
    """마지막 실행 집계를 사람 말 한 줄로 — 화면 문구(``수집 N · 건너뜀 N · 보류 N``).

    문구는 ``templates/admin/naver_workbench.html`` 의 수집 카드와 **같은 말**로 맞춘다.
    폴링 결과가 카드와 다른 단어를 쓰면 같은 숫자를 두 가지로 읽게 된다.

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


def _expiry_view(db) -> dict[str, Any]:
    """앱 인증 만료 상태(남은 일수 포함)."""

    expires_on = app_expiry.read_expiry_date(db)
    if expires_on is None:
        return {"expires_on": None, "days_left": None}
    return {
        "expires_on": expires_on.strftime("%Y-%m-%d"),
        "days_left": (expires_on - get_today_kst()).days,
    }


def _dispatch_time_text(value: Any) -> str:
    """발송 시각 하나를 사람이 읽는 KST 문자열로 편다(못 읽으면 원문 그대로).

    Args:
        value: ISO 문자열 또는 ``None``. 네이버 ``sendDate`` 는 오프셋이 붙어 오고
            우리 표식은 UTC naive isoformat 이다 — 둘 다 같은 파서가 받는다.

    Returns:
        ``YYYY-MM-DD HH:MM`` 문자열. 값이 없으면 빈 문자열, 못 읽으면 원문.
    """
    text = str(value).strip() if value else ""
    if not text:
        return ""
    return format_datetime_kst(text, "%Y-%m-%d %H:%M") or text


def _can_run_now() -> bool:
    """"지금 수집" 단추 자격 — ADMIN, 또는 CS 팀 STAFF · MANAGER(2026-11-11 사용자 결정).

    판정 정본은 :func:`~foms.services.integrations.naver_commerce.run_now_access.can_run_ingest_now`
    하나다(정책 엔진 ``NAVER_INGEST_RUN`` 의 gate 와 같은 함수). 소급 수집 · 만료일 등록 ·
    전체 다시 읽기는 계속 :func:`_is_ingest_admin` 이 묶는다.

    Returns:
        현재 사용자가 "지금 수집" 을 누를 수 있으면 True.
    """
    return can_run_ingest_now(getattr(g, "current_user", None))
