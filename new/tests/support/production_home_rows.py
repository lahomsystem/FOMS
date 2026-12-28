"""생산 첫 화면 날짜 탭에 넣을 행을 여러 갈래로 섞어 만든다. 같은 씨앗이면 늘 같은 행이다."""

from __future__ import annotations

import datetime
import random
from typing import Any

STAGES = ("제작 대기", "제작 중", "제작 완료")


def _day(rng: random.Random, today: datetime.date) -> datetime.date:
    return today + datetime.timedelta(days=rng.choice((-40, -9, -7, -3, -1, 0, 1, 1, 2, 3, 5, 9, 13, 14, 15, 30)))


def _dates(rng: random.Random, today: datetime.date) -> dict[str, Any]:
    days = sorted({_day(rng, today) for _ in range(rng.choice((0, 1, 1, 1, 2, 3)))})
    due = next((d for d in days if d >= today), days[-1] if days else None)
    kind = rng.choice(("build", "load", "wish"))
    mark = {"k": kind, "sub": rng.choice((None, "시공")), "build_md": "12/1"} if rng.random() < 0.6 else None
    return {
        "ship_days": days, "ship_due": due, "build_day": due, "ship_kind": kind, "ship_mark": mark,
        "construction_date": due.isoformat() if due else None,
        "build_only_days": [_day(rng, today)] if days and rng.random() < 0.3 else [],
    }


def order_rows(rng: random.Random, today: datetime.date, count: int, *, start: int = 1, view: str | None = None) -> list[dict[str, Any]]:
    """생산 주문 행. ``view`` 를 주면 모두 그 칸(기다림 등)에 선다."""
    rows = []
    for number in range(start, start + count):
        stage = rng.choice(STAGES)
        rows.append({
            "id": number, "customer_name": f"손님{number}", "v3_product_label": rng.choice(("거실장", "", None)),
            "structured_data": {}, "home_view": view or rng.choice(("prod", "prod", "prod", "wait", "done")),
            "home_stage": stage, "home_steps": [{"key": k, "done": rng.random() < 0.4} for k in ("cut", "assemble", "inspect")],
            "has_changes": rng.random() < 0.3, "stage_none": rng.random() < 0.2, "sep": rng.random() < 0.2,
            "fac_done": rng.random() < 0.1, "fac_elsewhere": rng.random() < 0.15, "home_drawing_count": rng.randint(0, 3),
            **_dates(rng, today),
        })
    return rows


def pre_rows(rng: random.Random, today: datetime.date, count: int) -> list[dict[str, Any]]:
    """'실측 전' 줄. 셋에 하나쯤은 외주 시공 주문이라 알림 줄로 선다."""
    rows = order_rows(rng, today, count, start=200, view="wait")
    return [{**row, "home_pre": True, "sep_out": rng.random() < 0.35} for row in rows]


def revisit_rows(rng: random.Random, today: datetime.date, count: int) -> list[dict[str, Any]]:
    """재시공 · AS 줄. 번호를 생산 주문과 겹치게도 두어 같은 날 두 번 서지 않는지 본다."""
    rows = []
    for _ in range(count):
        view = rng.choice(("remake", "asvisit"))
        rows.append({"id": rng.randint(1, 60), "customer_name": "다시", "home_view": view, "build_day": _day(rng, today),
                     "as_visit": view == "asvisit" and rng.random() < 0.7, "sep_count": rng.random() < 0.3})
    nodate = [{"id": number, "customer_name": "날짜 없음", "home_view": "asvisit", "as_nodate": True, "build_day": None}
              for number in (3, 90)]
    return rows + nodate


def cancel_rows(rng: random.Random, today: datetime.date, count: int) -> list[dict[str, Any]]:
    """취소 줄. 절반은 PC 시공일 칸을 갖지 않는다."""
    rows = order_rows(rng, today, count, start=300, view="cancel")
    return [{**row, "cancel_bits": ["12/1 취소"], "cancel_at": ""} for row in rows]
