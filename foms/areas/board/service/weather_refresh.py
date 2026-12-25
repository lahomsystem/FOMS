"""기상청에서 단기 · 중기 예보를 받아 날짜마다 하나로 줄인다.

화면을 여는 길에서는 부르지 않는다. 뒤에서 도는 일이 한 시간마다 단기와 중기를 따로 불러, 한쪽이 실패해도 다른 쪽은 남는다.
"""

from __future__ import annotations

import datetime
import logging
from typing import Any, Callable, Optional

import requests
from sqlalchemy.orm import Session

from foms.areas.board.schemas.weather import day_kind, int_or_none, worst_kind
from foms.areas.board.service.weather_classify import (
    classify_mid_text,
    classify_short,
    classify_slot_detail,
    covers_day,
)
from foms.areas.board.service.weather_merge import merge_days
from foms.core.clock import now_kst
from foms.core.settings import env_text

_LOGGER = logging.getLogger("foms.services.integrations.kma.seoul_daily_weather")

#: 기상청 API허브 인증키(22자). 로그·응답·화면에 찍지 않는다.
KEY_ENV = "KMA_APIHUB_KEY"
BASE_URL = "https://apihub.kma.go.kr/api/typ02/openApi"

#: 서울 단기예보 격자(종로구 기준).
SHORT_NX, SHORT_NY = 60, 127

#: 중기 육상예보 구역(서울·인천·경기)과 중기 기온 지점(서울).
MID_LAND_REG = "11B00000"
MID_TA_REG = "11B10101"
HTTP_TIMEOUT_SECONDS = 5

#: 단기예보 발표 시각(KST 시)과, 발표 뒤 자료가 올라오기까지 기다리는 분.
SHORT_BASE_HOURS = (2, 5, 8, 11, 14, 17, 20, 23)
SHORT_READY_MINUTES = 10
MID_BASE_HOURS = (6, 18)
MID_READY_MINUTES = 30
Transport = Callable[..., Any]


def short_base_time(now: datetime.datetime) -> tuple[str, str]:
    """지금 받을 수 있는 가장 최근 단기예보 발표 ``(base_date, base_time)`` — 발표 10분 뒤부터."""
    ready = now - datetime.timedelta(minutes=SHORT_READY_MINUTES)
    hours = [h for h in SHORT_BASE_HOURS if h <= ready.hour]
    if hours:
        return ready.strftime("%Y%m%d"), f"{hours[-1]:02d}00"
    prev = ready - datetime.timedelta(days=1)
    return prev.strftime("%Y%m%d"), f"{SHORT_BASE_HOURS[-1]:02d}00"


def mid_tm_fc(now: datetime.datetime) -> str:
    """지금 받을 수 있는 가장 최근 중기예보 발표 ``tmFc``(YYYYMMDDHHMM) — 발표 30분 뒤부터."""
    ready = now - datetime.timedelta(minutes=MID_READY_MINUTES)
    hours = [h for h in MID_BASE_HOURS if h <= ready.hour]
    if hours:
        return ready.strftime("%Y%m%d") + f"{hours[-1]:02d}00"
    prev = ready - datetime.timedelta(days=1)
    return prev.strftime("%Y%m%d") + f"{MID_BASE_HOURS[-1]:02d}00"


def _get_items(transport: Optional[Transport], path: str, params: dict[str, Any], key: str) -> Optional[list]:
    """API허브 호출 → ``items.item`` 목록. 활용신청 전(403)·빈 결과는 None(경고 로그만, 예외 없음).

    네트워크·JSON 오류는 그대로 올린다 — 루프의 ``_safe`` 가 기록하고 다음 회차에 다시 받는다.
    """
    if transport is None:
        transport = requests.get
    query = dict(params, dataType="JSON", pageNo=1, authKey=key)
    resp = transport(f"{BASE_URL}/{path}", params=query, timeout=HTTP_TIMEOUT_SECONDS)
    status = int(getattr(resp, "status_code", 0) or 0)
    data = resp.json() if status in (200, 403) else None
    if not isinstance(data, dict):
        _LOGGER.warning("[weather] %s HTTP %s", path, status)
        return None
    result = data.get("result")
    if isinstance(result, dict) and result.get("status"):
        # 활용신청 전이면 API허브가 {"result":{"status":403,"message":...}} 를 준다.
        _LOGGER.warning("[weather] %s 거절 status=%s %s", path, result.get("status"), result.get("message"))
        return None
    header = ((data.get("response") or {}).get("header") or {})
    if str(header.get("resultCode") or "") != "00":
        _LOGGER.warning("[weather] %s resultCode=%s %s", path, header.get("resultCode"), header.get("resultMsg"))
        return None
    items = (((data.get("response") or {}).get("body") or {}).get("items") or {}).get("item")
    return items if isinstance(items, list) else None


def _key(key: Optional[str]) -> str:
    return env_text(KEY_ENV) if key is None else key.strip()


def refresh_short(session: Session, *, now: Optional[datetime.datetime] = None,
                  transport: Optional[Transport] = None, key: Optional[str] = None) -> dict[str, Any]:
    """단기예보(오늘~모레·글피)를 받아 날짜별로 줄여 저장한다. 오늘 이전 날짜는 덮어쓰지 않는다."""
    k = _key(key)
    if not k:
        return {"skipped": "no_key"}
    now = now or now_kst()
    base_date, base_time = short_base_time(now)
    items = _get_items(transport, "VilageFcstInfoService_2.0/getVilageFcst", {
        "numOfRows": 1200, "base_date": base_date, "base_time": base_time, "nx": SHORT_NX, "ny": SHORT_NY,
    }, k)
    if not items:
        return {"skipped": "no_data"}
    by_date: dict[str, list] = {}
    for it in items:
        d = str(it.get("fcstDate") or "")
        if len(d) == 8:
            by_date.setdefault(f"{d[:4]}-{d[4:6]}-{d[6:]}", []).append(it)
    today_iso = now.date().isoformat()
    days = {}
    partial = set()
    for iso, rows in by_date.items():
        hours = len({str(r.get("fcstTime") or "") for r in rows if r.get("category") == "TMP"})
        full = covers_day(rows)
        if iso > today_iso and not full:
            partial.add(iso)  # 하루 일부만 있는 끝 날짜 — 중기예보가 채운다
            continue
        detail = classify_slot_detail(rows)
        # 하루 대표 날씨 = 6시간 칸 중 가장 궂은 것(기상청 강수강도 기준). 오늘은 지난 칸을 합친 뒤 다시 정한다(_merge).
        day = classify_short(rows)
        day["kind"] = day_kind(detail, default=day["kind"]) if any(detail) else day["kind"]
        days[iso] = dict(day, src="short", base=f"{base_date}{base_time}", hours=hours, full=full,
                         slots=[d["k"] if d else None for d in detail], slot_detail=detail)
    n = merge_days(session, days, today=now.date(), keep_short=False, drop_partial=partial)
    return {"stored": n, "base": f"{base_date}{base_time}"}


def refresh_mid(session: Session, *, now: Optional[datetime.datetime] = None,
                transport: Optional[Transport] = None, key: Optional[str] = None) -> dict[str, Any]:
    """중기예보(3~10일 뒤)를 받아 저장한다. 단기예보가 이미 있는 날짜는 단기 값을 둔다(더 정확하다)."""
    k = _key(key)
    if not k:
        return {"skipped": "no_key"}
    now = now or now_kst()
    tm_fc = mid_tm_fc(now)
    land = _get_items(transport, "MidFcstInfoService/getMidLandFcst",
                      {"numOfRows": 10, "regId": MID_LAND_REG, "tmFc": tm_fc}, k)
    if not land:
        return {"skipped": "no_data"}
    ta = _get_items(transport, "MidFcstInfoService/getMidTa",
                    {"numOfRows": 10, "regId": MID_TA_REG, "tmFc": tm_fc}, k) or [{}]
    row, ta_row = land[0], ta[0]
    base_day = datetime.date(int(tm_fc[:4]), int(tm_fc[4:6]), int(tm_fc[6:8]))
    days: dict[str, dict[str, Any]] = {}
    for n in range(3, 11):
        texts = [row.get(f"wf{n}Am"), row.get(f"wf{n}Pm"), row.get(f"wf{n}")]
        if not any(texts):
            continue
        pops = [int_or_none(row.get(f"rnSt{n}{s}")) for s in ("Am", "Pm", "")]
        pops = [p for p in pops if p is not None]
        # 시간 줄 칸: 오전 글 = 0~11시, 오후 글 = 12~23시(8일 뒤부터는 하루 글 하나)
        am = classify_mid_text(texts[0] or texts[2] or texts[1])
        pm = classify_mid_text(texts[1] or texts[2] or texts[0])
        pop_am = int_or_none(row.get(f"rnSt{n}Am") if row.get(f"rnSt{n}Am") is not None else row.get(f"rnSt{n}"))
        pop_pm = int_or_none(row.get(f"rnSt{n}Pm") if row.get(f"rnSt{n}Pm") is not None else row.get(f"rnSt{n}"))
        # 중기예보는 비·눈 양이 없다 → 강도는 비우고(그림은 종류 기본값), 오전/오후 강수확률만 싣는다
        detail = [{"k": am, "lv": None, "pop": pop_am, "wind": None}] * 2 + [{"k": pm, "lv": None, "pop": pop_pm, "wind": None}] * 2
        days[(base_day + datetime.timedelta(days=n)).isoformat()] = {
            "kind": worst_kind([am, pm], classify_mid_text(*texts)),
            "slots": [am, am, pm, pm],
            "slot_detail": [dict(d) for d in detail],
            "t_min": int_or_none(ta_row.get(f"taMin{n}")),
            "t_max": int_or_none(ta_row.get(f"taMax{n}")),
            "pop": max(pops) if pops else None,
            "src": "mid",
            "base": tm_fc,
        }
    n = merge_days(session, days, today=now.date(), keep_short=True)
    return {"stored": n, "base": tm_fc}
