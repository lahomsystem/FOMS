"""설치 시험 공용 준비물 — 꾸민 설정 · 명단 · 계산 도우미(설치 시공비 calc · days 시험이 같이 쓴다)."""
from __future__ import annotations

from dataclasses import dataclass

import pytest

from foms.services.installer_pay.days import TAX_NONE, TAX_VAT_10, TAX_WITHHOLD_3_3, compute_days, person_totals
from foms.services.installer_pay.lines import ItemIn, OrderIn, Roster, build_lines


M = "2026-12"
D = "2026-12-03"

CONFIG = {
    "category_rules": [
        {"contains": "철거", "category": "시공비 아님"},
        {"contains": "운임", "category": "시공비 아님"},
        {"contains": "배송비", "category": "시공비 아님"},
        {"contains": "붙박이", "category": "붙박이장"},
        {"contains": "하프", "category": "하프장"},
    ],
    "price_versions": [{
        "effective_date": "2026-01-01",
        "rates": {"붙박이장": 10_000, "하프장": 12_000},
        "extras": [
            {"key": "ladder", "label": "사다리차", "unit_price": 5_000},
            {"key": "etc", "label": "기타", "free_amount": True},
        ],
        "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 7_000}],
    }],
    "workers": [
        {"name": "김일", "aliases": ["김하나"], "tax_type": TAX_WITHHOLD_3_3},
        {"name": "이이", "aliases": [], "tax_type": TAX_VAT_10},
        {"name": "박삼", "aliases": [], "tax_type": TAX_NONE},
    ],
}

ROSTER = Roster(
    names=("김일", "이이", "박삼", "최사"),
    separate={"외주팀": "outsource", "협력사": "partner"},
    as_technicians=("최에이",),
    aliases={"김하나": "김일"},
)


@dataclass
class Calc:
    lines: object
    days: list
    day_checks: list
    people: list


def calc(orders, *, config=CONFIG, month=M, roster=ROSTER, overrides=(), dismissals=(), as_confirms=(),
         distances=None, manual_km=None, day_overrides=(), extras=(), adjustments=None) -> Calc:
    orders = list(orders)
    lines = build_lines(month, orders, roster=roster, config=config, overrides=overrides, dismissals=dismissals,
                        as_confirms=as_confirms)
    if distances is None:
        distances = {o.order_id: 10_000 for o in orders}   # 10km — 운임 0원
    days, checks = compute_days(lines, config=config, distances_m=distances, manual_km=manual_km,
                                day_overrides=day_overrides, extras=extras)
    people = person_totals(lines, days, workers=config.get("workers", ()), adjustments=adjustments)
    return Calc(lines, days, checks, people)


def it(ref, units, workers=("김일",), *, name="붙박이장", dates=(D,), **kw) -> ItemIn:
    return ItemIn(ref=ref, name=name, dates=tuple(dates), units=units, workers=tuple(workers), **kw)


def od(order_id, *items, **kw) -> OrderIn:
    return OrderIn(order_id=order_id, items=tuple(items), **kw)


def day_of(c: Calc, worker, day=D):
    return next(x for x in c.days if x.worker == worker and x.day == day)


def person(c: Calc, worker):
    return next(p for p in c.people if p.worker == worker)


def lines_of(c: Calc, worker=None):
    return [ln for ln in c.lines.product_lines if worker is None or ln.worker == worker]


def _load_app_or_skip():
    """출고 화면 함수 · 영업 수수료 셈은 앱을 먼저 읽어야 순환 import 가 안 난다."""
    try:
        import app  # noqa: F401
    except Exception as exc:  # pragma: no cover - 환경 탓
        pytest.skip(f"앱을 읽지 못해 대조 시험을 건너뜀: {exc}")


AS_DAY = "2026-12-10"


def _as_order(**kw):
    base = dict(status="AS_RECEIVED", as_visit_date=AS_DAY, as_workers=("김일", "이이"))
    base.update(kw)
    return od(9, **base)
