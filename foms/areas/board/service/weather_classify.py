"""기상청 단기 · 중기 예보를 날씨 종류와 강도로 바꾼다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.board.schemas.weather import (
    CLOUD_DAY_RATIO,
    DAYTIME_HOURS,
    HEAVY_DAY_MM,
    HEAVY_HOUR_MM,
    HEAVY_SNOW_DAY_CM,
    HEAVY_SNOW_HOUR_CM,
    NUMBER,
    RAIN_LEVEL_MM,
    SEVERITY,
    SHORT_MIN_HOURS,
    SLOTS_PER_DAY,
    SLOT_HOURS,
    SNOW_LEVEL_CM,
    SPARSE_STEP_HOURS,
    int_or_none,
    parse_pcp_mm,
    parse_sno_cm,
)


def classify_short(items: Iterable[dict[str, Any]], *, sky_hours: Iterable[int] = DAYTIME_HOURS) -> dict[str, Any]:
    """하루치 단기예보 항목(``category``·``fcstTime``·``fcstValue``) → ``{"kind","t_min","t_max","pop"}``.

    ``sky_hours`` 는 구름 판정에 쓰는 시각(시간 줄 칸은 그 칸 전부).
    """
    rows = list(items)
    daytime = set(sky_hours)
    temperatures = _numbers(rows, "TMP")
    chances = _numbers(rows, "POP")
    return {
        "kind": _short_kind(
            pty=[int_or_none(v) or 0 for v in _values(rows, "PTY")],
            rain=[parse_pcp_mm(v) for v in _values(rows, "PCP")],
            snow=[parse_sno_cm(v) for v in _values(rows, "SNO")],
            sky=[int_or_none(v) or 1 for v in _values([r for r in rows if _hour(r) in daytime], "SKY")],
        ),
        "t_min": _daily_temperature(_values(rows, "TMN"), min(temperatures, default=None)),
        "t_max": _daily_temperature(_values(rows, "TMX"), max(temperatures, default=None)),
        "pop": max(chances, default=None),
    }


def _values(rows: list[dict[str, Any]], category: str) -> list[Any]:
    return [r.get("fcstValue") for r in rows if str(r.get("category") or "") == category]


def _numbers(rows: list[dict[str, Any]], category: str) -> list[int]:
    return [n for n in map(int_or_none, _values(rows, category)) if n is not None]


def _hour(row: dict[str, Any]) -> Optional[int]:
    return int_or_none(str(row.get("fcstTime") or "")[:2])


def _daily_temperature(told: list[Any], from_hours: Optional[int]) -> Optional[int]:
    """기상청이 준 그날 최고·최저 기온. 발표 시각에 따라 빠지는 날이 있어, 없으면 시간별 기온에서 고른 값을 쓴다."""
    number = int_or_none(told[-1]) if told else None
    return from_hours if number is None else number


def _short_kind(*, pty: list[int], rain: list[float], snow: list[float], sky: list[int]) -> str:
    """강수 형태(PTY)·강수량(mm)·신적설(cm)·하늘 상태(SKY)로 날씨 종류를 정한다. 위에 적은 것이 먼저다.

    함박눈(신적설 하루 ≥ 3cm 또는 한 시간 ≥ 1cm) → 부슬눈·진눈깨비 → 장대비(하루 합 ≥ 20mm 또는 한 시간 ≥ 7mm) → 부슬비 →
    구름(절반 이상 구름많음·흐림) → 맑음.
    """
    if 3 in pty and (sum(snow) >= HEAVY_SNOW_DAY_CM or max(snow, default=0.0) >= HEAVY_SNOW_HOUR_CM):
        return "snow"
    if 2 in pty or 3 in pty:
        return "flurry"
    if 1 in pty or 4 in pty:
        return "heavy" if sum(rain) >= HEAVY_DAY_MM or max(rain, default=0.0) >= HEAVY_HOUR_MM else "drizzle"
    if sky and sum(1 for s in sky if s >= 3) / len(sky) >= CLOUD_DAY_RATIO:
        return "cloud"
    return "sun"


def _level(rate: float, edges: tuple[float, ...]) -> int:
    return sum(1 for e in edges if rate >= e)


def classify_slot_detail(items: Iterable[dict[str, Any]]) -> list[Optional[dict[str, Any]]]:
    """하루치 단기예보 → 6시간 칸 4개의 ``{"k","lv","pop","wind"}``(시간 줄 v2). 기온이 없는 칸은 ``None``.

    3~4일 뒤 예보는 3시간 간격이라 PCP·SNO 가 3시간 양이다 → 간격으로 나눠 시간당으로 본다.
    종류: 눈(PTY 3) — 보통 눈 이상이면 함박눈, 아니면 부슬눈 · 진눈깨비(PTY 2) = 부슬눈 ·
    비(PTY 1/4) — 강도 0~1 부슬비, 2 비, 3 장대비 · 강수 없으면 SKY 평균으로 맑음/구름조금/흐림.
    """
    rows = list(items)
    hours = sorted({h for h in (int_or_none(str(r.get("fcstTime") or "")[:2]) for r in rows if r.get("category") == "TMP") if h is not None})
    step = min((b - a for a, b in zip(hours, hours[1:])), default=1) or 1
    out: list[Optional[dict[str, Any]]] = []
    for i in range(SLOTS_PER_DAY):
        lo, hi = i * SLOT_HOURS, (i + 1) * SLOT_HOURS
        sub = [r for r in rows if (h := int_or_none(str(r.get("fcstTime") or "")[:2])) is not None and lo <= h < hi]
        if not any(r.get("category") == "TMP" for r in sub):
            out.append(None)
            continue
        val = lambda cat: [r.get("fcstValue") for r in sub if r.get("category") == cat]  # noqa: E731 — 바로 아래에서만 쓰는 짧은 함수다
        pty = [int_or_none(v) or 0 for v in val("PTY")]
        rain = max([parse_pcp_mm(v) for v in val("PCP")] or [0.0]) / step
        snow = max([parse_sno_cm(v) for v in val("SNO")] or [0.0]) / step
        sky = [int_or_none(v) or 1 for v in val("SKY")]
        pops = [p for p in (int_or_none(v) for v in val("POP")) if p is not None]
        winds = [float(m.group(1)) for v in val("WSD") if (m := NUMBER.search(str(v or "")))]
        pop = max(pops) if pops else None
        wind = round(max(winds), 1) if winds else None
        if any(p == 3 for p in pty):
            lv = _level(snow, SNOW_LEVEL_CM)
            k = "snow" if lv >= 1 else "flurry"
        elif any(p == 2 for p in pty):
            k, lv = "flurry", 0
        elif any(p in (1, 4) for p in pty):
            lv = _level(rain, RAIN_LEVEL_MM)
            k = ("drizzle", "drizzle", "rain", "heavy")[lv]
        else:
            avg = sum(sky) / len(sky) if sky else 1
            k, lv = ("cloud" if avg >= 3.5 else "partly" if avg >= 2.5 else "sun"), 0
        out.append({"k": k, "lv": lv, "pop": pop, "wind": wind})
    return out


def classify_slots(items: Iterable[dict[str, Any]]) -> list[Optional[str]]:
    """하루치 단기예보 항목 → 6시간 칸 4개의 날씨 종류. 기온(TMP)이 하나도 없는 칸(이미 지난 시간)은 ``None``."""
    groups: list[list[dict[str, Any]]] = [[] for _ in range(SLOTS_PER_DAY)]
    for it in items:
        hour = int_or_none(str(it.get("fcstTime") or "")[:2])
        if hour is not None and 0 <= hour < 24:
            groups[hour // SLOT_HOURS].append(it)
    out: list[Optional[str]] = []
    for i, rows in enumerate(groups):
        if not any(r.get("category") == "TMP" for r in rows):
            out.append(None)
            continue
        out.append(classify_short(rows, sky_hours=range(i * SLOT_HOURS, (i + 1) * SLOT_HOURS))["kind"])
    return out


def classify_mid_text(*texts: Any) -> str:
    """중기 육상예보 글(오전·오후) → 날씨 종류. 더 궂은 쪽을 쓴다.

    중기예보에는 비·눈의 양이 없어서 비는 부슬비, 눈은 부슬눈 그림으로 둔다(장대비·함박눈을 지어내지 않는다).
    """
    worst = "sun"
    for t in texts:
        s = str(t or "")
        if "눈" in s:
            kind = "flurry"
        elif "비" in s or "소나기" in s:
            kind = "drizzle"
        elif "흐림" in s:
            kind = "cloud"
        elif "구름" in s:
            kind = "partly"  # 구름많음
        else:
            kind = "sun"
        if SEVERITY[kind] > SEVERITY[worst]:
            worst = kind
    return worst


def covers_day(rows: Iterable[dict[str, Any]]) -> bool:
    """하루치 단기예보인가 — 시간별(12칸 이상) 또는 3시간 간격으로 0~21시를 고루 덮는다."""
    hours = sorted({h for h in (int_or_none(str(r.get("fcstTime") or "")[:2]) for r in rows if r.get("category") == "TMP") if h is not None})
    if len(hours) >= SHORT_MIN_HOURS:
        return True
    gaps = [b - a for a, b in zip(hours, hours[1:])]
    return bool(hours) and hours[0] <= SPARSE_STEP_HOURS and hours[-1] >= 24 - SPARSE_STEP_HOURS and max(gaps or [99]) <= SPARSE_STEP_HOURS
