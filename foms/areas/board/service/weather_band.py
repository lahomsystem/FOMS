"""달력 한 주의 날씨 띠 그림을 그린다."""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Iterator
from datetime import timedelta
from typing import Any, Iterable, Optional, Sequence

from markupsafe import Markup

from foms.services.datetime_kst import now_kst

__all__ = ["timeline_defs", "week_band_svg", "week_slots", "runs", "wx_timeline_band", "KINDS", "RAIN", "SNOW"]
KINDS = ("sun", "partly", "cloud", "drizzle", "rain", "heavy", "flurry", "snow")
RAIN = ("drizzle", "rain", "heavy")
SNOW = ("flurry", "snow")

#: 종류만 아는 옛 자료·중기예보의 기본 강도
DEFAULT_LV = {"drizzle": 1, "rain": 2, "heavy": 3, "flurry": 0, "snow": 1}
SLOTS_PER_DAY = 4
NIGHT_SLOTS = (0, 3)  # 0~6시·18~24시
DAY_W = 100.0
SLOT_W = DAY_W / SLOTS_PER_DAY
FEATHER_OUT = 16
SKY_BLEND_SLOTS = 1.5
VH = 190
_CLOUD = "M0 26a13 13 0 0 1 2-25.8A17 17 0 0 1 34 5a11 11 0 0 1 1 21z"
_DROP = "M0-7C2.6-1.6 3.4.8 3.4 2.6a3.4 3.4 0 0 1-6.8 0C-3.4.8-2.6-1.6 0-7z"
_STREAK = "M0-15C1.7-6 2.5-1 2.5 1.8a2.5 2.5 0 0 1-5 0C-2.5-1-1.7-6 0-15z"

_RAYS = "".join(
    "M%.0f %.0fL%.0f %.0fL%.0f %.0fZ" % (
        22 * math.cos(math.radians(a - 4)), 22 * math.sin(math.radians(a - 4)),
        74 * math.cos(math.radians(a - 6)), 74 * math.sin(math.radians(a - 6)),
        74 * math.cos(math.radians(a + 6)), 74 * math.sin(math.radians(a + 6)))
    for a in range(0, 360, 30))
_FLAKE_ARMS = "M0-8V8M-6.9-4 6.9 4M-6.9 4 6.9-4M-2-6 0-4.4 2-6M-2 6 0 4.4 2 6M-6.2-1.6-4.4-2.4-4.8-4.4M6.2 1.6 4.4 2.4 4.8 4.4M-6.2 1.6-4.4 2.4-4.8 4.4M6.2-1.6 4.4-2.4 4.8-4.4"

# 공용 정의 조각 — 이 달에 나오는 날씨에 필요한 것만 싣는다(대시보드 전송 바이트 예산, perf-gate)
_DEF_SUN = (
    '<radialGradient id="tlDisc"><stop offset="0" stop-color="#fffdf0"/><stop offset=".5" stop-color="#ffe066"/><stop offset="1" stop-color="#ffb000"/></radialGradient>'
    '<radialGradient id="tlBloom"><stop offset="0" stop-color="#ffc21f" stop-opacity=".6"/><stop offset="1" stop-color="#ffc21f" stop-opacity="0"/></radialGradient>'
    '<radialGradient id="tlRay"><stop offset=".3" stop-color="#fff6c8" stop-opacity=".95"/><stop offset=".75" stop-color="#ffc94a" stop-opacity=".45"/><stop offset="1" stop-color="#ffc94a" stop-opacity="0"/></radialGradient>'
    f'<path id="tlRays" d="{_RAYS}" fill="url(#tlRay)" transform="scale(1.15)"/>'
    '<circle id="tlSB" r="104" fill="url(#tlBloom)"/><circle id="tlSD" r="17" fill="url(#tlDisc)"/>'
)

_DEF_CLOUD = (
    '<linearGradient id="tlCl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#dfe5ee"/></linearGradient>'
    '<linearGradient id="tlClD" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#e4e8ef"/><stop offset="1" stop-color="#8592a8"/></linearGradient>'
    f'<path id="tlCloud" d="{_CLOUD}"/>'
)

_DEF_RAIN = (
    '<linearGradient id="tlDz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#7fbcff"/><stop offset="1" stop-color="#1b64d8"/></linearGradient>'
    '<linearGradient id="tlVeil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3d4f6e" stop-opacity=".28"/><stop offset=".55" stop-color="#3d4f6e" stop-opacity=".12"/><stop offset="1" stop-color="#e8eef8" stop-opacity=".35"/></linearGradient>'
    f'<path id="tlDrop" d="{_DROP}"/>'
)

_DEF_STRONG_RAIN = (
    '<linearGradient id="tlHv" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6aaeff"/><stop offset="1" stop-color="#0a47b8"/></linearGradient>'
    '<radialGradient id="tlLit"><stop offset="0" stop-color="#fffbe0" stop-opacity=".95"/><stop offset="1" stop-color="#fffbe0" stop-opacity="0"/></radialGradient>'
    f'<path id="tlStreak" d="{_STREAK}"/>'
    '<ellipse id="tlSplash" rx="3.6" ry="1.1" fill="none" stroke="#3f7fe0" stroke-width="1"/>'
)

_DEF_SNOW = (
    '<g id="tlFlakeB" stroke-linecap="round" fill="none">'
    f'<path d="{_FLAKE_ARMS}" stroke="#3d63a8" stroke-width="3.4"/><path d="{_FLAKE_ARMS}" stroke="#fff" stroke-width="1.7"/></g>'
    '<linearGradient id="tlSnowVeil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4b67a3" stop-opacity=".26"/><stop offset=".6" stop-color="#6f8cc6" stop-opacity=".14"/><stop offset="1" stop-color="#eef3ff" stop-opacity=".4"/></linearGradient>'
)


def timeline_defs(legend: Iterable[Any] = KINDS) -> Markup:
    """달력 한 장에 한 번 싣는 공용 그림 정의 — 이 달 범례(``cal.wx_legend``: ``[[종류, 이름], ...]``)의 날씨에 필요한 것만."""
    used = {(x[0] if isinstance(x, (list, tuple)) else x) for x in legend}
    parts = []
    if used & {"sun", "partly"}:
        parts.append(_DEF_SUN)
    if used - {"sun", "none"}:
        parts.append(_DEF_CLOUD)
    if used & set(RAIN):
        parts.append(_DEF_RAIN)
    if used & {"rain", "heavy"}:  # 보통 비 이상 = 빗줄기·튐 / 강한 비 = 번개 — 강도는 칸마다라 비 종류로 미리 싣는다
        parts.append(_DEF_STRONG_RAIN)
    if used & set(SNOW):
        parts.append(_DEF_SNOW)
    return Markup('<svg class="foms-wx-defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>'
                  + "".join(parts) + '</defs></svg>')


def _slot(raw: Any, day_kind: str) -> dict[str, Any]:
    if isinstance(raw, dict) and raw.get("k") in KINDS:
        k = raw["k"]
        lv = int(raw.get("lv") if raw.get("lv") is not None else DEFAULT_LV.get(k, 0))
        if k in RAIN:  # 종류와 강도를 맞춘다 — 부슬비 0~1 · 비 2 · 장대비 3 (그림 정의도 종류로 싣는다)
            lv = min(lv, 1) if k == "drizzle" else DEFAULT_LV[k]
        return {"k": k, "lv": lv, "pop": raw.get("pop"), "wind": raw.get("wind")}
    k = raw if raw in KINDS else day_kind
    return {"k": k, "lv": DEFAULT_LV.get(k, 0), "pop": None, "wind": None}


def week_slots(cells: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """띠 안 날짜 칸들 → 6시간 칸 목록(날짜 수 × 4). 칸 자료가 없으면 그날 날씨, 날씨가 없으면 ``none``."""
    out: list[dict[str, Any]] = []
    for c in cells:
        day = str(c.get("wx") or "")
        day = day if day in KINDS else "none"
        detail = c.get("wx_detail") if isinstance(c.get("wx_detail"), list) and len(c["wx_detail"]) == SLOTS_PER_DAY else [None] * SLOTS_PER_DAY
        kinds = c.get("wx_slots") if isinstance(c.get("wx_slots"), list) and len(c["wx_slots"]) == SLOTS_PER_DAY else [None] * SLOTS_PER_DAY
        for i in range(SLOTS_PER_DAY):
            # 칸 자료가 비면(오늘 지난 시간 등) 그 칸 종류(slots) → 없으면 하루 날씨 순으로 채운다
            r = detail[i] if isinstance(detail[i], dict) else kinds[i]
            s = _slot(r, day) if day != "none" else {"k": "none", "lv": 0, "pop": None, "wind": None}
            if i in NIGHT_SLOTS and s["k"] == "drizzle" and s["lv"] <= 1:
                # 밤(0~6·18~24시)의 약한 비는 그림에서도 구름으로 — 하루 대표 날씨(day_kind)와 같은 규칙.
                # 자정에 잠깐 온 비로 빗방울을 그리면 그날이 비 오는 날로 읽힌다.
                s = {"k": "cloud", "lv": 0, "pop": None, "wind": None}
            out.append(s)
    return out


def runs(sl: Sequence[Any], pred) -> list[tuple[int, int]]:
    """조건을 만족하는 칸이 이어지는 구간들 ``[(시작, 끝 다음)]``."""
    out, start = [], None
    for i, k in enumerate(list(sl) + [None]):
        if k is not None and pred(k):
            start = i if start is None else start
        elif start is not None:
            out.append((start, i))
            start = None
    return out


def _x(i: float) -> float:
    return i * SLOT_W


def _feather(uid: str, n: int, a: int, b: int) -> str:
    """구간 양끝을 44 단위(약 10시간)에 걸쳐 서서히 사라지게 하는 마스크.

    알파 마스크(CSS .tl-m = mask-type: alpha)라 멈춤점은 투명도만 쓴다 — 색·영역 속성을 빼 전송 바이트를 줄였다(perf-gate).
    """
    x0, x1 = _x(a) - FEATHER_OUT, _x(b) + FEATHER_OUT
    edge = min(.5, 44 / (x1 - x0))
    return (f'<linearGradient id="{uid}f{n}" gradientUnits="userSpaceOnUse" x1="{x0:.0f}" x2="{x1:.0f}">'
            f'<stop stop-opacity="0"/><stop offset="{edge:.2f}"/><stop offset="{1 - edge:.2f}"/><stop offset="1" stop-opacity="0"/></linearGradient>'
            f'<mask id="{uid}m{n}" class="tl-m"><rect x="{x0:.0f}" width="{x1 - x0:.0f}" height="{VH}" fill="url(#{uid}f{n})"/></mask>')


def _sky_stops(keys: Sequence[str]) -> list[tuple[float, str]]:
    """바탕 하늘 멈춤점 — 같은 하늘 안은 한 색, 바뀌는 자리는 6시간 칸 3개(18시간)에 걸쳐 섞는다. 밤도 낮과 같은 색이다."""
    total = len(keys) * SLOT_W
    out: list[tuple[float, str]] = []
    i = 0
    while i < len(keys):
        j = i
        while j < len(keys) and keys[j] == keys[i]:
            j += 1
        lo, hi = _x(i) + SLOT_W * SKY_BLEND_SLOTS, _x(j) - SLOT_W * SKY_BLEND_SLOTS
        if lo > hi:
            lo = hi = (_x(i) + _x(j)) / 2
        if i == 0:
            lo = 0.0
        if j == len(keys):
            hi = total
        out.append((lo / total, keys[i]))
        if hi > lo:
            out.append((hi / total, keys[i]))
        i = j
    return out


def _pop_opacity(pop: Any) -> float:
    """강수확률 → 비·눈 진하기. 확률 없음(중기·옛 자료)은 1."""
    try:
        p = int(pop)
    except (TypeError, ValueError):
        return 1.0
    return round(.4 + .6 * max(0, min(100, p)) / 100, 2)


def _wind_class(wind: Any) -> int:
    try:
        v = float(wind)
    except (TypeError, ValueError):
        return 0
    return 0 if v < 4 else (1 if v < 9 else 2)


# 강도별 빗방울: (모양, 그라데이션, 간격, 크기, 기본 기울기)
_RAIN_LV = {0: ("tlDrop", "tlDz", 17, 1.05, 6), 1: ("tlDrop", "tlDz", 11, 1.45, 8),
            2: ("tlStreak", "tlHv", 7, 1.0, 14), 3: ("tlStreak", "tlHv", 5, 1.2, 18)}
_WIND_TILT = (0, 12, 24)
#: 구름 크기를 돌려 쓰는 차례.
_CLOUD_SIZES = (1.35, .9, 1.15, .75, 1.25, 1.0, .85)
#: 눈 강도마다 눈송이 사이의 거리. -1 은 부슬눈.
_SNOW_STEP = {-1: 10, 0: 9, 1: 7, 2: 5.5}


def _spans(sl: Sequence[dict[str, Any]], a: int, b: int, key) -> list[tuple[int, int]]:
    """구간 [a, b) 안에서 key 가 같은 이웃 칸끼리 묶은 [(시작, 끝 다음)]."""
    out: list[tuple[int, int]] = []
    i = a
    while i < b:
        j = i + 1
        while j < b and key(sl[j]) == key(sl[i]):
            j += 1
        out.append((i, j))
        i = j
    return out


def _sun(cx: float, cy: float, scale: float) -> str:
    # 멈춘 부분(빛번짐·원반)은 정의 재사용, 움직이는 햇살·숨쉬기만 제자리에(<use> 안쪽엔 움직임이 안 걸린다)
    return (f'<g transform="translate({cx:.0f} {cy}) scale({scale:.2f})"><use href="#tlSB"/>'
            '<g class="up-spin"><use href="#tlRays"/></g><circle class="tl-breathe" r="30"/><use href="#tlSD"/></g>')


def _sky(uid: str, sl: Sequence[dict[str, Any]], vw: float) -> tuple[str, str]:
    """바탕 하늘의 정의와 그림."""
    stops = "".join(f'<stop offset="{p:.4f}" class="tl-s-{k}"/>' for p, k in _sky_stops([s["k"] for s in sl]))
    return (f'<linearGradient id="{uid}s" x1="0" x2="1" y1="0" y2="0">{stops}</linearGradient>',
            f'<rect width="{vw:.0f}" height="{VH}" fill="url(#{uid}s)"/>')


def _suns(sl: Sequence[dict[str, Any]], days: int) -> list[str]:
    """낮(6~18시)에 해가 나는 날마다 그날 가운데에 해 하나. 구름조금이 더 많으면 작게 그려 구름 뒤로 보낸다."""
    out = []
    for day in range(days):
        noon = sl[day * SLOTS_PER_DAY + 1: day * SLOTS_PER_DAY + 3]
        clear = [x for x in noon if x["k"] in ("sun", "partly")]
        if not clear:
            continue
        partly = sum(1 for x in clear if x["k"] == "partly") * 2 > len(clear)
        cx = day * DAY_W + DAY_W / 2 + 10
        # 맑은 날이 이어지면 날마다 해가 뜬다. 건수 숫자를 덜 가리게 작게 위쪽에 둔다.
        out.append(_sun(cx, 56 if partly else 60, .62 if partly else .78))
    return out


def _cloud_use(place: str, fill: str = "") -> str:
    """구름 하나. `fill` 이 없으면 묶음의 색을 따른다."""
    paint = f' fill="{fill}"' if fill else ""
    return f'<use href="#tlCloud" transform="{place}"{paint}/>'


def _near_clouds(sl: Sequence[dict[str, Any]], a: int, b: int, still: bool) -> tuple[str, str]:
    """앞 층과 그 바로 뒤 층의 구름. 구름조금은 듬성듬성, 비가 올 때는 어둡게 그린다."""
    front, back = [], []
    x, j = _x(a) + 2, 0
    while x < _x(b) - 8:
        kind = sl[min(int(x // SLOT_W), len(sl) - 1)]["k"]
        partly, dark = kind == "partly", kind in ("rain", "heavy")
        sc = _CLOUD_SIZES[j % len(_CLOUD_SIZES)] * (.85 if partly else 1)
        y = 58 + (j * 7) % 18
        front.append(_cloud_use(f"translate({x:.0f} {y}) scale({sc:.1f})", "url(#tlClD)" if dark else ""))
        if not partly and j % 2 == 0 and not still:  # 뒤 층은 하나 걸러 그리고, 멈춘 주에는 빼서 보내는 양을 줄인다.
            back.append(_cloud_use(f"translate({x + 14:.0f} {y - 14}) scale({sc * 1.1:.1f})", "#9aa7bb" if dark else ""))
        x += (36 if partly else 26) + (j * 11) % 14
        j += 1
    return "".join(front), "".join(back)


def _far_clouds(sl: Sequence[dict[str, Any]], a: int, b: int, still: bool) -> str:
    """가장 먼 층의 작은 구름. 멈춘 주와 구름조금인 칸에는 그리지 않는다."""
    if still:
        return ""
    return "".join(
        _cloud_use(f"translate({_x(a) + 8 + 40 * i:.0f} {44 + (i % 2) * 6}) scale(.6)")
        for i in range(int((_x(b) - _x(a)) // 40) + 1)
        if sl[min(a + int(i * 40 // SLOT_W), b - 1)]["k"] != "partly")


def _clouds(uid: str, sl: Sequence[dict[str, Any]], numbers: Iterator[int], still: bool) -> list[tuple[str, str]]:
    """맑지 않은 구간마다 구름 세 층의 정의와 그림."""
    out = []
    kinds = [s["k"] for s in sl]
    for a, b in runs(kinds, lambda k: k not in ("sun", "none")):
        n = next(numbers)
        front, back = _near_clouds(sl, a, b, still)
        edge = ""
        if a > 0 and kinds[a - 1] == "sun" and kinds[a] != "partly":
            edge = (f'<use href="#tlCloud" transform="translate({_x(a) - 6:.0f} 50) scale(1.7)"'
                    ' fill="url(#tlClD)" opacity=".75"/>')
        # 같은 칠과 투명도는 묶음에 한 번만 적어 보내는 양을 줄인다.
        out.append((_feather(uid, n, a, b), (
            f'<g mask="url(#{uid}m{n})"><g class="up-far" fill="#fff" opacity=".6">{_far_clouds(sl, a, b, still)}</g>'
            f'<g class="tl-drift2" fill="#fff" opacity=".55">{back}</g>'
            f'{edge}<g class="up-near" fill="url(#tlCl)">{front}</g></g>')))
    return out


def _veil(a: int, b: int, fill: str, opacity: float) -> str:
    """비나 눈이 오는 구간에 덮는 옅은 막."""
    return (f'<rect class="up-veil" x="{_x(a) - FEATHER_OUT:.1f}" width="{_x(b) - _x(a) + 2 * FEATHER_OUT:.1f}"'
            f' height="{VH}" fill="url(#{fill})" opacity="{opacity:.2f}"/>')


def _faded(drawing: str, pop: Any) -> str:
    """강수확률만큼 옅게 한 그림."""
    op = _pop_opacity(pop)
    return f'<g opacity="{op}">{drawing}</g>' if op < 1 else drawing


def _in_three(start: float, end: float, step: float, draw: Callable[[float, int], str]) -> list[tuple[int, str]]:
    """`start` 부터 `end` 까지 `step` 마다 하나씩 그려 세 묶음으로 나눈다. 묶음마다 움직이는 때가 다르다.

    Returns:
        (묶음 번호, 그림) 목록. 빈 묶음은 뺀다.
    """
    groups: list[list[str]] = [[], [], []]
    x, j = start, 0
    while x < end:
        groups[j % 3].append(draw(x, j))
        x += step
        j += 1
    return [(p, "".join(group)) for p, group in enumerate(groups) if group]


def _rain_span(s: dict[str, Any], i0: int, i1: int) -> str:
    """강도 · 바람 · 강수확률이 같은 칸들의 빗방울."""
    shape, grad, step, sc, tilt = _RAIN_LV[max(0, min(3, s["lv"]))]
    wc = _wind_class(s["wind"])
    rot = tilt + _WIND_TILT[wc]

    def drop(x: float, j: int) -> str:
        y = 112 + ((i0 * 5 + j) * 37) % 60
        return f'<use href="#{shape}" transform="translate({x:.0f} {y}) rotate({rot}) scale({sc})"/>'

    drops = "".join(
        f'<g class="tl-r{s["lv"]} tl-w{wc} tl-p{p}" fill="url(#{grad})">{group}</g>'
        for p, group in _in_three(_x(i0) + 3 + (i0 % 2) * 4, _x(i1) + 2, step, drop))
    if s["lv"] < 2:
        return drops
    far = "".join(
        f'<use href="#{shape}" transform="translate({_x(i0) + 5 + 8.3 * q:.0f} {100 + ((i0 + q) * 23) % 70})'
        f' rotate({rot - 4}) scale(.6)"/>' for q in range(3 * (i1 - i0)))
    splashes = "".join(
        f'<use href="#tlSplash" class="tl-splash tl-p{q % 2}" x="{_x(i0) + 4 + 12.5 * q:.0f}" y="180"/>'
        for q in range(2 * (i1 - i0)))
    return f'<g class="up-rainfar" fill="url(#{grad})" opacity=".6">{far}</g>{drops}{splashes}'


def _lightning(a: int, b: int) -> str:
    """강한 비 구간 가운데의 번개."""
    bx = (_x(a) + _x(b)) / 2
    return (f'<ellipse class="tl-flash" cx="{bx:.1f}" cy="70" rx="40" ry="18" fill="url(#tlLit)"/>'
            f'<path class="tl-flash" d="M{bx:.1f} 82l-8 22h7l-4 18 14-26h-7l5-14z" fill="#ffe14d"/>')


def _rains(uid: str, sl: Sequence[dict[str, Any]], numbers: Iterator[int]) -> list[tuple[str, str]]:
    """비 구간마다 정의와 그림. 강도대로 굵고 촘촘하게, 강수확률만큼 진하게, 바람만큼 눕혀 그린다."""
    out = []
    for a, b in runs([s["k"] for s in sl], lambda k: k in RAIN):
        n = next(numbers)
        top = max(s["lv"] for s in sl[a:b])
        parts = [_veil(a, b, "tlVeil", .55 + .15 * top)]
        # 똑같이 그릴 이웃 칸은 한 묶음으로 그린다. 칸마다 묶으면 보내는 양이 커진다.
        parts += [_faded(_rain_span(sl[i0], i0, i1), sl[i0]["pop"]) for i0, i1 in _spans(
            sl, a, b, lambda s: (s["lv"], _wind_class(s["wind"]), _pop_opacity(s["pop"])))]
        if top >= 3:
            parts.append(_lightning(a, b))
        out.append((_feather(uid, n, a, b), f'<g mask="url(#{uid}m{n})">{"".join(parts)}</g>'))
    return out


def _snow_level(s: dict[str, Any]) -> int:
    """눈의 강도. 부슬눈은 -1."""
    return s["lv"] if s["k"] == "snow" else -1


def _snow_span(s: dict[str, Any], i0: int, i1: int) -> str:
    """강도와 강수확률이 같은 칸들의 눈송이. 부슬눈은 굵은 점, 그 위는 결정이다."""
    lv = _snow_level(s)

    def flake(x: float, j: int) -> str:
        y = 106 + ((i0 * 3 + j) * 29) % 68
        if lv < 0:
            return f'<circle cx="{x:.0f}" cy="{y}" r="{3.6 if j % 3 else 4.6}"/>'
        sc = (1.15 if j % 3 else 1.5) * (1.15 if lv >= 2 else 1)
        return f'<use href="#tlFlakeB" transform="translate({x:.0f} {y}) scale({sc:.2f})"/>'

    far = "".join(f'<circle cx="{_x(i0) + 3 + 6 * q:.0f}" cy="{92 + ((i0 + q) * 19) % 84}" r="1.9"/>'
                  for q in range(4 * (i1 - i0)))
    cls = "up-blow" if lv >= 2 else "up-sn"
    dots = ' fill="#fff" stroke="#3d63a8" stroke-width="1.6"' if lv < 0 else ""
    flakes = "".join(
        f'<g class="{cls} tl-p{p}"{dots}>{group}</g>'
        for p, group in _in_three(_x(i0) + 3 + (i0 % 2) * 3, _x(i1) + 2, _SNOW_STEP[max(-1, min(2, lv))], flake))
    return f'<g class="up-specks" fill="#fff" stroke="#5b7fbe" stroke-width=".9">{far}</g>{flakes}'


def _snows(uid: str, sl: Sequence[dict[str, Any]], numbers: Iterator[int]) -> list[tuple[str, str]]:
    """눈 구간마다 정의와 그림. 흰 눈이 옅은 하늘에 묻히지 않게 남색 테두리와 차가운 막을 함께 그린다."""
    out = []
    for a, b in runs([s["k"] for s in sl], lambda k: k in SNOW):
        n = next(numbers)
        top = max((s["lv"] if s["k"] == "snow" else 0) for s in sl[a:b])
        parts = [_veil(a, b, "tlSnowVeil", .75 + .12 * top)]
        parts += [_faded(_snow_span(sl[i0], i0, i1), sl[i0]["pop"]) for i0, i1 in _spans(
            sl, a, b, lambda s: (_snow_level(s), _pop_opacity(s["pop"])))]
        out.append((_feather(uid, n, a, b), f'<g mask="url(#{uid}m{n})">{"".join(parts)}</g>'))
    return out


def _past_cover(uid: str, days: int, past_days: int) -> tuple[str, str]:
    """지난 날을 흐리게 덮는 막의 정의와 그림. 일부만 지난 주에서는 오늘 0시 바로 앞에서 걷힌다."""
    vw, px = DAY_W * days, min(past_days, days) * DAY_W
    if px >= vw:
        return "", f'<rect class="tl-past" width="{vw:.0f}" height="{VH}"/>'
    return (f'<linearGradient id="{uid}p" gradientUnits="userSpaceOnUse" x1="{px - 12:.0f}" x2="{px + 4:.0f}">'
            '<stop class="tl-pv"/><stop offset="1" class="tl-pv" stop-opacity="0"/></linearGradient>',
            f'<rect class="tl-past is-part" width="{px + 4:.0f}" height="{VH}" fill="url(#{uid}p)"/>')


def _now_line(now_index: float) -> str:
    """지금 시각을 가리키는 빨간 줄."""
    nx = now_index * DAY_W
    return (f'<g class="tl-now"><line x1="{nx:.1f}" x2="{nx:.1f}" y1="42" y2="96" stroke="#ff3b30" stroke-width="1"'
            ' stroke-linecap="round" opacity=".7"/>'
            f'<circle cx="{nx:.1f}" cy="42" r="2.6" fill="#ff3b30"/>'
            f'<circle class="up-pulse" cx="{nx:.1f}" cy="42" r="2.6" fill="none" stroke="#ff3b30" stroke-width="1.2"/></g>')


def week_band_svg(cells: Sequence[dict[str, Any]], *, uid: str, now_index: Optional[float] = None,
                  still: bool = False, past_days: int = 0) -> Markup:
    """한 주의 날씨 띠 그림.

    Args:
        cells: 그 주에서 이 달에 드는 날짜 칸들.
        uid: 한 화면에 띠가 여럿이라 정의 이름이 겹치지 않게 붙이는 글자.
        now_index: 지금 시각의 자리. 둘째 날 정오면 1.5. 이 주에 오늘이 없으면 None.
        still: 움직이지 않는 그림으로 그린다.
        past_days: 앞쪽에서 이미 지난 날의 수.
    """
    sl, days = week_slots(cells), len(cells)
    vw = DAY_W * days
    numbers = itertools.count(1)
    layers = [_sky(uid, sl, vw), *(("", sun) for sun in _suns(sl, days)), *_clouds(uid, sl, numbers, still),
              *_rains(uid, sl, numbers), *_snows(uid, sl, numbers)]
    if past_days > 0:
        layers.append(_past_cover(uid, days, past_days))
    if now_index is not None and 0 <= now_index <= days:
        layers.append(("", _now_line(now_index)))
    cls = "tl-svg is-still" if still else "tl-svg"
    return Markup(f'<svg class="{cls}" viewBox="0 0 {vw:.0f} {VH}" preserveAspectRatio="none">'
                  f'<defs>{"".join(d for d, _ in layers)}</defs>{"".join(b for _, b in layers)}</svg>')


def wx_timeline_band(cells: Sequence[dict[str, Any]], uid: str) -> Markup:
    """템플릿용 — 띠 안 날짜 칸으로 주 SVG. 지금 선은 오늘 칸에(KST 지금 시각), 주 전체가 지난 날이면 멈춤."""
    now = now_kst()
    today_iso = now.date().isoformat()
    idx = next((i for i, c in enumerate(cells) if c.get("iso") == today_iso), None)
    now_index = idx + (now.hour + now.minute / 60) / 24 if idx is not None else None
    # 움직임은 오늘부터 7일 안에 날씨가 있는 주만 — 그림 하나라도 움직이면 브라우저가 띠 전체를 매 프레임 다시 그린다
    # (CPU 6배 느리게: 한 달 세 주가 움직이면 35~50fps, 두 주면 50+). 그 밖의 주는 멈춘 그림.
    horizon = (now.date() + timedelta(days=6)).isoformat()
    still = not any(c.get("wx") and today_iso <= str(c.get("iso") or "") <= horizon for c in cells)
    past_days = next((i for i, c in enumerate(cells) if not c.get("is_past")), len(cells))
    return week_band_svg(cells, uid=uid, now_index=now_index, still=still, past_days=past_days)
