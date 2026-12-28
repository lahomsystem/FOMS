"""날씨 종류의 이름과 기준값, 예보 글에서 숫자를 읽고 가장 궂은 날씨를 고르는 규칙."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

KINDS = ("sun", "partly", "cloud", "drizzle", "rain", "heavy", "flurry", "snow")

#: 장대비 기준 — 하루 강수량 합(mm) 또는 한 시간 강수량(mm) 중 하나라도 넘으면 장대비.
HEAVY_DAY_MM = 20.0
HEAVY_HOUR_MM = 7.0

#: 함박눈 기준 — 하루 신적설 합(cm) 또는 한 시간 신적설(cm) 중 하나라도 넘으면 함박눈, 아니면 부슬눈.
HEAVY_SNOW_DAY_CM = 3.0
HEAVY_SNOW_HOUR_CM = 1.0

#: 낮(09~18시) 중 구름많음·흐림 시간이 이 비율 이상이면 구름.
CLOUD_DAY_RATIO = 0.5
DAYTIME_HOURS = range(9, 19)

#: 시간 줄 한 칸 = 6시간(하루 4칸: 0~5·6~11·12~17·18~23시).
SLOT_HOURS = 6
SLOTS_PER_DAY = 24 // SLOT_HOURS
SEVERITY = {"sun": 0, "partly": 1, "cloud": 2, "drizzle": 3, "rain": 4, "heavy": 5, "flurry": 6, "snow": 7}
NUMBER = re.compile(r"(-?\d+(?:\.\d+)?)")


def parse_pcp_mm(text: Any) -> float:
    """단기예보 ``PCP``(1시간 강수량) 글 → mm. "강수없음"=0, "1mm 미만"=0.5, "30.0~50.0mm"=30, "50.0mm 이상"=50."""
    s = str(text or "").strip()
    if not s or "없음" in s:
        return 0.0
    if "미만" in s:
        return 0.5
    m = NUMBER.search(s)
    return float(m.group(1)) if m else 0.0


def parse_sno_cm(text: Any) -> float:
    """단기예보 ``SNO``(1시간 신적설) 글 → cm. "적설없음"=0, "1cm 미만"=0.5, "1.0cm"=1, "5.0cm 이상"=5."""
    return parse_pcp_mm(text)  # 글 모양이 강수량과 같다(없음·미만·범위·이상)


def int_or_none(text: Any) -> Optional[int]:
    m = NUMBER.search(str(text or ""))
    return int(round(float(m.group(1)))) if m else None


#: 기상청 강수강도 구분(시간당) — 비: 이슬비 <1 · 약한 비 1~3 · 보통 비 3~15 · 강한 비 ≥15(mm/h),
#: 눈: 약한 눈 <1 · 보통 눈 1~5 · 강한 눈 ≥5(cm/h). 시간 줄 그림의 빗방울·눈송이 세기가 이 단계를 따른다.
RAIN_LEVEL_MM = (1.0, 3.0, 15.0)
SNOW_LEVEL_CM = (1.0, 5.0)


def worst_kind(kinds: Iterable[Optional[str]], default: str = "sun") -> str:
    """여러 칸 날씨 중 가장 궂은 것(하루 대표 날씨)."""
    known = [k for k in kinds if k in SEVERITY]
    return max(known, key=SEVERITY.__getitem__) if known else default


#: 낮 칸(6~12시·12~18시). 밤 칸의 약한 비·이슬비는 하루 대표 날씨에 넣지 않는다.
DAY_SLOTS = (1, 2)


def day_kind(detail: Iterable[Optional[dict[str, Any]]], slots: Iterable[Optional[str]] = (), default: str = "sun") -> str:
    """6시간 칸 → 하루 대표 날씨: 낮 칸 중 가장 궂은 것 + 밤 칸은 보통 비 이상·눈만.

    자정에 한 시간만 약하게 와도 하루가 '부슬비'로 보이던 일이 있어, 밤의 약한 비는 시간 줄 그림에만 남긴다.
    칸 자료가 비면 같은 자리 칸 종류(slots)로 본다.
    """
    det = list(detail)
    kinds = list(slots) + [None] * SLOTS_PER_DAY
    picked = []
    for i in range(SLOTS_PER_DAY):
        d = det[i] if i < len(det) and isinstance(det[i], dict) else None
        k = d["k"] if d else kinds[i]
        if k not in SEVERITY:
            continue
        lv = d.get("lv") if d else None
        night_light_rain = k == "drizzle" and (lv is None or lv <= 1)
        if i in DAY_SLOTS or not night_light_rain:
            picked.append(k)
    return worst_kind(picked, default)


#: 미래 날짜를 단기예보로 판정하려면 시간별 기온이 이만큼은 있어야 한다. 오후 발표의 4일 뒤는 자정 한두 시간뿐이라
#: 그 조각으로 '맑음 18°/18°' 같은 값이 나오고 중기예보(그날 '흐리고 비')를 막았다 → 중기에 맡긴다.
SHORT_MIN_HOURS = 12

#: 3~4일 뒤 단기예보는 3시간 간격(하루 8칸)이다 — 시간 수가 12 미만이어도 0~21시를 고루 덮으면 하루치로 본다
#: (시간 수만 보면 그날이 '조각'으로 버려져, 비 양을 모르는 중기예보로 그려진다).
SPARSE_STEP_HOURS = 3
