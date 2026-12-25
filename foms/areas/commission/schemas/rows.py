"""수수료 줄을 읽을 때 쓰는 이름(네이버 채널 · 본인이 고칠 수 있는 칸)."""

from __future__ import annotations

#: "본인 수정" 표시(§2.1-6) — 프리랜서 본인이 바꾸면 수수료가 달라지는 칸.
SELF_EDIT_PATHS = (
    "parties.orderer.name",
    "schedule.measurement.date",
    "schedule.construction.date",
    "totals.shipping_price",
    # T18 R3: 대표 담당 · 담당 명단은 수수료 주인을 정한다(바꾸기 막음은 겹 4 — 그래도 기록은 남긴다).
    "parties.manager.name",
    "parties.manager.names",
)
_NAVER_CHANNEL = "NAVER"
