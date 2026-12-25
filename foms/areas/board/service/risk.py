"""휴대폰 홈의 챙길 일 묶음을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import or_

from foms.areas.board.queries.tower import _tower_base_query
from foms.areas.board.service.tower_rules import (
    _cust_name,
    _measure_assigned,
    _measure_on,
    _sched_any,
    _stage_code_of,
)
from foms.services.common.business_calendar import business_days_until
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _ensure_dict, get_today_kst
from foms.services.orders.balance_due import balance_due
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from foms.services.orders.glance_rules import INSTALL_READY_CODES, business_window_dates
from models import Order


def _risk_group(key: str, icon: str, tone: str, title: str, why: str, count: int, filter_args: dict) -> dict[str, Any]:
    return {"key": key, "icon": icon, "tone": tone, "title": title, "why": why, "count": count, "filter": filter_args}


def _samples_names(orders: list, *, fallback: str) -> str:
    names = [_cust_name(o, _ensure_dict(getattr(o, "structured_data", None))) for o in orders]
    return " / ".join(names) if names else fallback


def _samples_construction(orders: list, today: datetime.date) -> str:
    parts = []
    for order in orders:
        sd = _ensure_dict(getattr(order, "structured_data", None))
        cons = getattr(order, "erp_construction_date", None)
        bd = business_days_until(cons, today=today) if cons else None
        dtxt = f"D-{bd}" if bd is not None else ""
        stage_label = STAGE_LABELS.get(_stage_code_of(order, sd), "")
        parts.append(" · ".join(p for p in (f"{_cust_name(order, sd)} {dtxt}".strip(), stage_label) if p))
    return " / ".join(parts)


def _samples_balance(orders: list) -> str:
    parts = []
    for order in orders:
        sd = _ensure_dict(getattr(order, "structured_data", None))
        parts.append(f"{_cust_name(order, sd)} 잔금 {balance_due(sd):,}원")
    return " / ".join(parts)


# 위험 후보 스캔 캡. JSONB(담당/잔금)은 SQL count가 어려워 후보를 메모리에서 거른다.
# 12일 윈도우에서 200건 초과는 실무상 비현실적이므로 정확 카운트를 보장하는 상한.
_RISK_CAND_LIMIT = 200


def _ids_construction_unready(base: Any, cons_dates: list[str]) -> list[int]:
    """시공 임박(D-3)인데 설치단계 미도달인 order id (순수 SQL, 복수 시공일 포함)."""
    rows = base.filter(
        _sched_any('construction', cons_dates),
        or_(Order.erp_stage_code.is_(None), Order.erp_stage_code.notin_(INSTALL_READY_CODES)),
    ).with_entities(Order.id).all()
    return [int(r[0]) for r in rows]


def _ids_drawing_stalled(base: Any) -> list[int]:
    """도면/컨펌 48h+ 정체 order id (순수 SQL)."""
    cutoff = now_utc_naive() - datetime.timedelta(hours=48)
    rows = base.filter(
        Order.erp_stage_code.in_(["DRAWING", "CONFIRM"]),
        Order.erp_stage_updated_at.isnot(None),
        Order.erp_stage_updated_at <= cutoff,
    ).with_entities(Order.id).all()
    return [int(r[0]) for r in rows]


def _ids_measure_unassigned(base: Any, meas_dates: list[str]) -> list[int]:
    """실측 임박(D-4)인데 담당 미배정 order id (JSONB는 후보 200캡 메모리 필터, 복수 실측일 포함)."""
    cand = base.filter(_measure_on(meas_dates)).limit(_RISK_CAND_LIMIT).all()
    return [o.id for o in cand if not _measure_assigned(o, _ensure_dict(getattr(o, "structured_data", None)))]


def _ids_balance_due(base: Any, cons_dates: list[str]) -> list[int]:
    """잔금 미수 + 시공 임박 order id (JSONB는 후보 200캡 메모리 필터, 복수 시공일 포함). [잔금 확인]한 주문은 뺀다."""
    cand = base.filter(_sched_any('construction', cons_dates)).limit(_RISK_CAND_LIMIT).all()
    return [o.id for o in cand if balance_due(_ensure_dict(getattr(o, "structured_data", None))) > 0]


def _risk_construction_unready(base: Any, today: datetime.date, cons_dates: list[str]) -> dict[str, Any] | None:
    """시공 임박(D-3)인데 설치단계 미도달. 착지→risk=construction_unready(정확 동일 집합)."""
    ids = _ids_construction_unready(base, cons_dates)
    if not ids:
        return None
    samples = base.filter(Order.id.in_(ids)).order_by(Order.erp_construction_date.asc()).limit(2).all()
    why = _samples_construction(samples, today)
    return _risk_group("construction_unready", "🔨", "red", "시공 임박인데 미준비", why, len(ids), {"risk": "construction_unready"})


def _risk_drawing_stalled(base: Any) -> dict[str, Any] | None:
    """도면/컨펌 48h+ 정체. 착지→risk=drawing_stalled."""
    ids = _ids_drawing_stalled(base)
    if not ids:
        return None
    samples = base.filter(Order.id.in_(ids)).order_by(Order.erp_stage_updated_at.asc()).limit(2).all()
    why = _samples_names(samples, fallback="컨펌 지연")
    return _risk_group("drawing_stalled", "⏳", "amber", "도면 컨펌 48h+ 정체", why, len(ids), {"risk": "drawing_stalled"})


def _risk_measure_unassigned(base: Any, meas_dates: list[str]) -> dict[str, Any] | None:
    """실측 임박(D-4)인데 담당 미배정. 착지→risk=measure_unassigned(미배정만)."""
    ids = _ids_measure_unassigned(base, meas_dates)
    if not ids:
        return None
    samples = base.filter(Order.id.in_(ids[:2])).all()
    return _risk_group("measure_unassigned", "📐", "amber", "실측 예정 · 담당 미배정",
                       _samples_names(samples, fallback="담당 미배정"), len(ids), {"risk": "measure_unassigned"})


def _risk_balance_due(base: Any, cons_dates: list[str]) -> dict[str, Any] | None:
    """잔금 미수인데 시공 임박. 착지→risk=balance_due(잔금건만)."""
    ids = _ids_balance_due(base, cons_dates)
    if not ids:
        return None
    samples = base.filter(Order.id.in_(ids[:2])).all()
    return _risk_group("balance_due", "💰", "red", "잔금 미수 · 시공 임박",
                       _samples_balance(samples), len(ids), {"risk": "balance_due"})


def _risk_radar(base: Any, today: datetime.date) -> list[dict[str, Any]]:
    """돈/신뢰를 잃는 시퀀스 위반 예외만. 건수 0 그룹 제외. 각 탭→큐는 카운트 집합의 상위집합/정확."""
    cons_dates = business_window_dates(today, max_business_days=3, window_days=10)
    meas_dates = business_window_dates(today, max_business_days=4, window_days=12)
    candidates = [
        _risk_construction_unready(base, today, cons_dates),
        _risk_drawing_stalled(base),
        _risk_measure_unassigned(base, meas_dates),
        _risk_balance_due(base, cons_dates),
    ]
    return [g for g in candidates if g]


# ── 위험 착지(드릴다운) SSOT/프레임 ──
RISK_KEYS = ("construction_unready", "drawing_stalled", "measure_unassigned", "balance_due")

# 착지 상단 risk_frame 표시 메타(SSOT). 카드 제목/아이콘과 일치.
RISK_META: dict[str, dict[str, str]] = {
    "construction_unready": {"icon": "🔨", "tone": "red", "title": "시공 임박인데 미준비",
                             "defect": "시공 단계 미도달 — 출고 확인 필요", "cta": "생산/출고 독촉"},
    "balance_due": {"icon": "💰", "tone": "red", "title": "잔금 미수 · 시공 임박",
                    "defect": "시공 전 잔금 미수", "cta": "고객 연락 · 입금 확인"},
    "measure_unassigned": {"icon": "📐", "tone": "amber", "title": "실측 예정 · 담당 미배정",
                           "defect": "실측 담당자 미배정", "cta": "담당 배정"},
    "drawing_stalled": {"icon": "⏳", "tone": "amber", "title": "도면 컨펌 48h+ 정체",
                        "defect": "도면/컨펌 48시간+ 정체", "cta": "컨펌 독촉"},
}


def build_risk_order_ids(db: Any, current_user: Any, key: str, *, today: datetime.date | None = None) -> list[int]:
    """위험 key의 정확 order-id 집합 (착지 큐 SSOT). 카드 카운트와 동일 술어를 재사용한다.

    라우트가 이 집합으로 `_q`(칩/리스트/total)를 스코프하면 카드=칩=리스트 3숫자가 일치한다.
    """
    if key not in RISK_KEYS:
        return []
    today = today or get_today_kst()
    base = _tower_base_query(db, current_user)
    cons_dates = business_window_dates(today, max_business_days=3, window_days=10)
    meas_dates = business_window_dates(today, max_business_days=4, window_days=12)
    if key == "construction_unready":
        return _ids_construction_unready(base, cons_dates)
    if key == "drawing_stalled":
        return _ids_drawing_stalled(base)
    if key == "measure_unassigned":
        return _ids_measure_unassigned(base, meas_dates)
    if key == "balance_due":
        return _ids_balance_due(base, cons_dates)
    return []


# 행별 단일 지배 CTA 메타(P1). kind는 라우트가 href로 해석:
#   tel→고객 전화, edit→담당자 배정 필드 포커스, channel→채널톡 데스크 앱(담당자 연락).
RISK_ROW_CTA: dict[str, dict[str, str]] = {
    "construction_unready": {"label": "출고 확인", "icon": "fas fa-comments", "kind": "channel", "tone": "danger"},
    "balance_due": {"label": "전화", "icon": "fas fa-phone", "kind": "tel", "tone": "danger"},
    "measure_unassigned": {"label": "담당 배정", "icon": "fas fa-user-plus", "kind": "edit", "tone": "warning"},
    "drawing_stalled": {"label": "전화", "icon": "fas fa-phone", "kind": "tel", "tone": "warning"},
}


def risk_row_cta_meta(key: str) -> dict[str, str] | None:
    """위험 key의 행별 단일 CTA 메타(label/icon/kind/tone). 라우트가 href를 채운다."""
    return RISK_ROW_CTA.get(key)


def build_risk_frame(key: str, count: int, *, back_href: str = "/erp/dashboard") -> dict[str, Any] | None:
    """착지 상단 risk_frame 페이로드(카테고리·결함·CTA·뒤로=레이더)."""
    meta = RISK_META.get(key)
    if not meta:
        return None
    return {
        "key": key,
        "icon": meta["icon"],
        "tone": meta["tone"],
        "title": meta["title"],
        "defect": meta["defect"],
        "cta": meta["cta"],
        "count": int(count or 0),
        "back_href": back_href,
    }
