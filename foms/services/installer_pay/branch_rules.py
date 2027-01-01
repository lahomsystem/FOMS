"""설치 시공비 — 지사(협력사) 기사님의 실측비 기준과 월 운영비용(수당-002).

설정의 기사님 줄에 선택 칸 ``branch`` 를 둔다. 비어 있으면 내보내지 않으므로 지사가 아닌 분의 설정은 그대로다::

    {"measure":     [{"from": "2031-03", "origin": {"address", "lat", "lng"}, "free_km", "base", "step_km", "step_pay"}],
     "monthly_fee": [{"from": "2031-03", "amount", "reason"}]}

두 목록 모두 ``from <= 그 달`` 가운데 가장 늦은 것을 쓴다. 실측비는 거점에서 잰 거리로 셈한다. **1km 가 안 되는 거리는 버리고,
정한 거리를 다 채워야 한 번 더한다.** 운임(:mod:`freight`)과 반올림이 달라서 셈을 따로 둔다.
금액은 화면에서 넣는다. 코드에는 처음 값을 두지 않는다. 순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

import re
from typing import Any, Callable, Iterable, Mapping, Optional

__all__ = ["BRANCH_LIST_MAX", "ORIGIN_EMPTY", "ORIGIN_OK", "ORIGIN_UNLOCATED", "branch_of_month", "branch_workers",
           "clean_branch", "clean_rule", "measure_fee", "measure_origins", "origin_state", "with_monthly_fee"]

RULE_KEYS = ("free_km", "base", "step_km", "step_pay")
_RULE_LABELS = {"free_km": "기본 거리", "base": "기본 금액", "step_km": "더하는 간격", "step_pay": "더하는 금액"}
KM_LIMIT = 1000
MONEY_LIMIT = 100_000_000
BRANCH_LIST_MAX = 60
REASON_LIMIT = 500
ORIGIN_OK, ORIGIN_EMPTY, ORIGIN_UNLOCATED = "ok", "empty", "unlocated"
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


# --------------------------------------------------------------------------- #
# 셈
# --------------------------------------------------------------------------- #
def measure_fee(meters: Any, rule: Mapping[str, Any]) -> dict[str, int]:
    """거리(미터)와 기준 → ``{km, base, added, amount}``. ``km`` 는 1km 가 안 되는 거리를 버린 값."""
    km = max(0, int(meters)) // 1000
    base = int(rule["base"])
    over = km - int(rule["free_km"])
    added = over // int(rule["step_km"]) * int(rule["step_pay"]) if over > 0 else 0
    return {"km": km, "base": base, "added": added, "amount": base + added}


# --------------------------------------------------------------------------- #
# 읽기
# --------------------------------------------------------------------------- #
def _latest(rows: Any, month: str) -> Optional[Mapping[str, Any]]:
    fits = [r for r in rows or [] if isinstance(r, Mapping) and str(r.get("from") or "") <= month]
    return max(fits, key=lambda r: str(r.get("from") or ""), default=None)


def branch_of_month(worker: Any, month: str) -> Optional[dict[str, Any]]:
    """기사님 설정 줄 → 그 달에 쓰는 ``{"measure": 기준 또는 None, "monthly_fee": 운영비용 또는 None}``. 지사가 아니면 None."""
    branch = worker.get("branch") if isinstance(worker, Mapping) else None
    if not isinstance(branch, Mapping):
        return None
    measure, fee = _latest(branch.get("measure"), month), _latest(branch.get("monthly_fee"), month)
    return {"measure": measure, "monthly_fee": fee} if measure or fee else None


def branch_workers(settings: Mapping[str, Any], month: str) -> list[tuple[Mapping[str, Any], dict[str, Any]]]:
    """그 달에 지사 기준을 쓰는 ``(기사님 설정 줄, 그 달 기준)`` 들."""
    found = ((w, branch_of_month(w, month)) for w in (settings or {}).get("workers") or [])
    return [(w, b) for w, b in found if b]


def origin_state(measure: Optional[Mapping[str, Any]]) -> str:
    """거점 주소가 쓸 만한가 — 비었음 · 위치를 못 찾음 · 됨."""
    origin = (measure or {}).get("origin") or {}
    if not str(origin.get("address") or "").strip():
        return ORIGIN_EMPTY
    return ORIGIN_OK if origin.get("lat") is not None and origin.get("lng") is not None else ORIGIN_UNLOCATED


def measure_origins(settings: Any) -> list[dict[str, Any]]:
    """설정에 든 거점 주소 사전들(그 사전 그대로 — 저장할 때 좌표를 채우고, 밤에 거리를 잴 때 읽는다)."""
    out: list[dict[str, Any]] = []
    workers = settings.get("workers") if isinstance(settings, Mapping) else None
    for w in workers if isinstance(workers, list) else []:
        branch = w.get("branch") if isinstance(w, Mapping) else None
        rows = branch.get("measure") if isinstance(branch, Mapping) else None
        out += [r["origin"] for r in rows if isinstance(r, Mapping) and isinstance(r.get("origin"), dict)] \
            if isinstance(rows, list) else []
    return out


# --------------------------------------------------------------------------- #
# 저장 전 검사. 틀리면 ValueError(화면에 그대로 보일 글)
# --------------------------------------------------------------------------- #
def _whole(value: Any, label: str, low: int, high: int) -> int:
    text = str("" if value is None or isinstance(value, bool) else value).strip().replace(",", "")
    if not re.fullmatch(r"\d+(\.0+)?", text):
        raise ValueError(f"{label} 칸에 숫자를 적어 주세요.")
    number = int(text.split(".")[0])
    if not low <= number <= high:
        raise ValueError(f"{label} 칸에는 {low:,}부터 {high:,}까지 적을 수 있습니다.")
    return number


def _month(value: Any, label: str) -> str:
    text = str(value or "").strip()
    if not _MONTH_RE.match(text):
        raise ValueError(f"{label}의 시작하는 달을 골라 주세요.")
    return text


def clean_rule(raw: Any) -> dict[str, int]:
    """실측비 기준 네 칸. 넷 다 있어야 한다."""
    raw = raw if isinstance(raw, Mapping) else {}
    limits = {"free_km": (0, KM_LIMIT), "base": (0, MONEY_LIMIT), "step_km": (1, KM_LIMIT), "step_pay": (0, MONEY_LIMIT)}
    return {key: _whole(raw.get(key), f"실측비 {_RULE_LABELS[key]}", *limits[key]) for key in RULE_KEYS}


def _by_month(rows: list[dict[str, Any]], label: str) -> list[dict[str, Any]]:
    if len({r["from"] for r in rows}) != len(rows):
        raise ValueError(f"{label}에 같은 달부터 시작하는 줄이 두 개 있습니다.")
    if len(rows) > BRANCH_LIST_MAX:
        raise ValueError(f"{label}은 {BRANCH_LIST_MAX}줄까지 적을 수 있습니다.")
    return sorted(rows, key=lambda r: r["from"])


def clean_branch(raw: Any, name: str, clean_origin: Callable[[Any], dict[str, Any]],
                 error: type[ValueError]) -> Optional[dict[str, Any]]:
    """기사님 줄의 ``branch`` 칸 → 정리한 값. 비었으면 None. 틀리면 ``error`` 를 던진다."""
    try:
        return _clean_branch(raw, name, clean_origin)
    except ValueError as exc:
        raise error(str(exc)) from None


def _clean_branch(raw: Any, name: str, clean_origin: Callable[[Any], dict[str, Any]]) -> Optional[dict[str, Any]]:
    if raw in (None, "", {}):
        return None
    if not isinstance(raw, Mapping):
        raise ValueError(f"'{name}' 의 지사 설정을 읽지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    measure_raw, fee_raw = raw.get("measure") or [], raw.get("monthly_fee") or []
    if not isinstance(measure_raw, list) or not isinstance(fee_raw, list) \
            or not all(isinstance(r, Mapping) for r in [*measure_raw, *fee_raw]):
        raise ValueError(f"'{name}' 의 지사 설정을 읽지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.")
    measure = [{"from": _month(r.get("from"), "실측비 기준"), "origin": clean_origin(r.get("origin")), **clean_rule(r)}
               for r in measure_raw]
    fees = [_fee_row(_month(r.get("from"), "월 운영비용"), r.get("amount"), r.get("reason")) for r in fee_raw]
    if not measure and not fees:
        return None
    return {"measure": _by_month(measure, "실측비 기준"), "monthly_fee": _by_month(fees, "월 운영비용")}


def _fee_row(month: str, amount: Any, reason: Any) -> dict[str, Any]:
    row: dict[str, Any] = {"from": month, "amount": _whole(amount, "월 운영비용", 0, MONEY_LIMIT)}
    if text := str(reason or "").strip()[:REASON_LIMIT]:
        row["reason"] = text
    return row


def with_monthly_fee(rows: Iterable[Mapping[str, Any]], month: str, amount: Any, reason: Any) -> list[dict[str, Any]]:
    """월 운영비용 목록에 '``month`` 부터 계속' 줄을 넣은 새 목록(같은 달 줄이 있으면 갈아 끼운다)."""
    kept = [dict(r) for r in rows or [] if str(r.get("from")) != month]
    return _by_month([*kept, _fee_row(month, amount, reason)], "월 운영비용")
