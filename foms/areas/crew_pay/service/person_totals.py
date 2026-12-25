"""사람마다 한 달 돈을 더하고 세금을 셈한다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.schemas.line_types import LinesResult
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.days import DayResult
from foms.areas.crew_pay.service.manual_lines import fixed_money

__all__ = [
    "PersonTotal",
    "REASON_NO_TAX_TYPE",
    "TAX_NONE",
    "TAX_TYPES",
    "TAX_VAT_10",
    "TAX_WITHHOLD_3_3",
    "person_totals",
    "tax_breakdown",
]

REASON_NO_TAX_TYPE = "지급 방식 없음"

# 세금 방식 글자는 영업 수수료 · 시공비 설정과 같다.
TAX_WITHHOLD_3_3 = "WITHHOLD_3_3"
TAX_VAT_10 = "VAT_10"
TAX_NONE = "NONE"
TAX_TYPES = (TAX_WITHHOLD_3_3, TAX_VAT_10, TAX_NONE)


def tax_breakdown(gross: int, tax_type: str) -> dict[str, int]:
    """합계에 세금을 한 번 매긴다(``sales_commission.calc.tax_breakdown`` 과 같은 셈, §5.1.8).

    - 3.3%: 소득세 = 합계 × 3% (10원 아래 버림), 지방소득세 = 소득세 × 10% (10원 아래 버림), 받을 돈 = 합계 − 둘.
    - 부가세 10%: 부가세 = 합계 × 10% (원 아래 버림), 받을 돈 = 합계 + 부가세.
    - 없음: 받을 돈 = 합계. 합계가 0 이하면 세금과 받을 돈 모두 0.
    """
    if tax_type not in TAX_TYPES:
        raise ValueError(f"unknown tax_type: {tax_type!r}")
    gross = int(gross)
    result = {"gross": gross, "tax_income": 0, "tax_local": 0, "vat": 0, "net": 0}
    if gross <= 0:
        return result
    if tax_type == TAX_WITHHOLD_3_3:
        tax_income = (gross * 3 // 100) // 10 * 10
        tax_local = (tax_income // 10) // 10 * 10
        result.update(tax_income=tax_income, tax_local=tax_local, net=gross - tax_income - tax_local)
    elif tax_type == TAX_VAT_10:
        vat = gross * 10 // 100
        result.update(vat=vat, net=gross + vat)
    else:
        result["net"] = gross
    return result


@dataclass
class PersonTotal:
    """사람 한 분의 달 합계(§5.1.2 '다')."""

    worker: str
    worker_key: str
    construction: int = 0      # 제품 줄 + AS 줄 + 채움
    extras: int = 0
    freight: int = 0
    adjustment: int = 0        # 지난달 조정
    total: int = 0
    tax_type: Optional[str] = None
    tax: Optional[dict[str, int]] = None
    pay: Optional[int] = None  # 받을 돈. 지급 방식이 없으면 None
    checks: list[str] = field(default_factory=list)


def _tax_types(workers: Iterable[Mapping[str, Any]]) -> dict[str, Optional[str]]:
    out: dict[str, Optional[str]] = {}
    for w in workers or ():
        if not isinstance(w, Mapping):
            continue
        tax = w.get("tax_type")
        for label in [w.get("name"), *(w.get("aliases") or [])]:
            # 사람 열쇠와 같은 규칙(norm_name — 가운데 띄어쓰기는 다른 이름)으로 견준다.
            if norm_name(label):
                out[norm_name(label)] = str(tax).strip().upper() if tax not in (None, "") else None
    return out


class _People:
    """사람마다 합계 하나. 처음 나온 이름으로 만들고 같은 사람은 다시 쓴다."""

    def __init__(self, names: Mapping[str, str]) -> None:
        self._names = names
        self.by_key: dict[str, PersonTotal] = {}

    def person(self, name: str) -> PersonTotal:
        key = norm_name(name)
        if key not in self.by_key:
            self.by_key[key] = PersonTotal(worker=self._names.get(key, str(name).strip()), worker_key=key)
        return self.by_key[key]


def _add_line(p: PersonTotal, line: Any, amount: Any) -> None:
    """셀 수 있는 줄은 금액을, 아니면 확인 필요 까닭을 붙인다."""
    if line.countable:
        p.construction += amount
    else:
        p.checks.extend(line.checks)


def _add_lines(people: _People, lines: LinesResult) -> None:
    for line in lines.product_lines:
        _add_line(people.person(line.worker), line, int(line.amount) if line.countable else 0)
    for line in lines.as_lines:
        if not line.worker or (line.absent and not line.checks):   # 안 간 것으로 닫은 줄은 그 사람 돈에 안 든다
            continue
        _add_line(people.person(line.worker), line, line.amount)
    for name, work, freight in fixed_money(lines):   # 재시공(정한 금액만) · 직접 넣은 줄
        p = people.person(name)
        p.construction, p.freight = p.construction + work, p.freight + freight


def _add_day(p: PersonTotal, day: DayResult) -> None:
    if day.fill is not None:
        p.construction += day.fill
    elif day.fill_held:
        p.checks.append(day.fill_held)
    if day.freight is not None:
        p.freight += day.freight
    elif day.freight_held:
        p.checks.append(day.freight_held)
    p.extras += day.extras_total


def _finish(p: PersonTotal, tax_type: Optional[str]) -> None:
    """다 더한 뒤 합계 · 세금 · 받을 돈을 낸다."""
    p.total = p.construction + p.extras + p.freight + p.adjustment
    p.tax_type = tax_type
    if p.tax_type is None:
        p.checks.append(REASON_NO_TAX_TYPE)
    else:
        p.tax = tax_breakdown(p.total, p.tax_type)
        p.pay = p.tax["net"]
    p.checks = list(dict.fromkeys(p.checks))


def person_totals(lines: LinesResult, days: Iterable[DayResult], *,
                  workers: Iterable[Mapping[str, Any]] = (),
                  adjustments: Optional[Mapping[str, int]] = None) -> list[PersonTotal]:
    """사람마다 합계와 받을 돈(§5.1.8). 확인 필요가 걸린 줄 · 날의 값은 넣지 않는다.

    Args:
        workers: 시공비 설정의 기사님 목록(``name`` · ``aliases`` · ``tax_type``).
        adjustments: 지난달 조정 ``{이름: 원}``(§5.2.4).
    """
    people = _People(lines.names)
    _add_lines(people, lines)
    for day in days:
        _add_day(people.person(day.worker), day)
    for name, amount in (adjustments or {}).items():
        people.person(name).adjustment += int(amount)
    taxes = _tax_types(workers)
    for p in people.by_key.values():
        _finish(p, taxes.get(p.worker_key))
    return sorted(people.by_key.values(), key=lambda x: x.worker)
