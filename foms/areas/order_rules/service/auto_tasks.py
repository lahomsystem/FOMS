"""단계에 맞춰 저절로 생기는 할 일과 마감일을 정한다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from foms.areas.order_rules.service.construction_dates import all_construction_dates, pick_nearest_date, split_date_text
from foms.areas.order_rules.service.policy_data import get_policy, get_stage, get_task_templates, recommend_owner_team
from foms.services.common.business_calendar import add_business_days, business_days_until
from foms.services.datetime_kst import get_today_kst, parse_datetime_utc
from foms.services.error_logging import log_handled_exception

_KST = datetime.timezone(datetime.timedelta(hours=9))


def _kst_date(value: Any) -> Optional[datetime.date]:
    """datetime/ISO 문자열을 KST 날짜로. naive 는 UTC(DB 규약)로 해석한다."""
    dt = parse_datetime_utc(value)
    return dt.astimezone(_KST).date() if dt is not None else None


def _today_kst(now: Optional[datetime.datetime]) -> datetime.date:
    """'오늘' 기준일. now 미지정이면 KST 오늘, 지정이면 KST 날짜로 환산(naive=UTC)."""
    if now is None:
        return get_today_kst()
    return _kst_date(now) or get_today_kst()


@dataclass(frozen=True)
class AutoTaskSpec:
    """저절로 만들 할 일 하나."""

    auto_key: str
    title: str
    owner_team: Optional[str]
    due_date: Optional[str]
    meta: Dict[str, Any]


def _schedule_dates(sd: Dict[str, Any], today: datetime.date) -> tuple:
    """(실측일, 시공일) — 날짜가 여럿이면 오늘 이후 가장 가까운 날, 모두 지났으면 마지막 날.

    쉼표 여러 날 글을 통째로 ``fromisoformat`` 에 넣으면 None 이 돼 임박 할 일이 빠진다.
    시공일은 제품 칸 날짜까지 본다. 날짜마다 할 일을 만들지 않는다(열린 할 일은 주문 · 키당 하나).
    """
    meas_text = (((sd.get("schedule") or {}).get("measurement") or {}).get("date"))
    return (
        pick_nearest_date(split_date_text(meas_text), today),
        pick_nearest_date(all_construction_dates(sd), today),
    )


def _due_text(picked: Optional[datetime.date], raw: Any) -> Optional[str]:
    """고른 날짜의 ISO 글. 날짜로 못 읽은 글은 적힌 그대로 둔다."""
    return picked.isoformat() if picked else (str(raw or "") or None)


def _spec(auto_key: str, title: str, owner_team: Optional[str], due_date: Optional[str], **meta: Any) -> AutoTaskSpec:
    return AutoTaskSpec(auto_key, title, owner_team, due_date, {"auto_key": auto_key, **meta})


def _dict_at(box: Dict[str, Any], key: str) -> Dict[str, Any]:
    value = box.get(key)
    return value if isinstance(value, dict) else {}


def _enabled_keys(automation: Dict[str, Any]) -> set:
    if automation.get("enable_auto_tasks") is False:
        return set()
    return set(automation.get("enabled_auto_keys") or [])


def _urgent_task(sd: Dict[str, Any], owner_team: Optional[str], meas: Optional[datetime.date], cons: Optional[datetime.date]) -> List[AutoTaskSpec]:
    """긴급 표시가 켜진 주문의 할 일. 마감은 시공일, 없으면 실측일이다."""
    flags = sd.get("flags") or {}
    if not flags.get("urgent"):
        return []
    schedule = sd.get("schedule") or {}
    due = _due_text(cons, (schedule.get("construction") or {}).get("date")) or _due_text(meas, (schedule.get("measurement") or {}).get("date"))
    return [_spec("AUTO_URGENT", "긴급 발주 팔로업", owner_team or "CS", due, reason=flags.get("urgent_reason"))]


def _blueprint_task(sd: Dict[str, Any], owner_team: Optional[str], hours: int) -> List[AutoTaskSpec]:
    """도면 · 고객컨펌 단계에 들어온 뒤 정한 시간 안에 끝낼 할 일."""
    stage_updated_at = (sd.get("workflow") or {}).get("stage_updated_at")
    if get_stage(sd) not in ("DRAWING", "CONFIRM") or not stage_updated_at:
        return []
    try:
        due_at = datetime.datetime.fromisoformat(str(stage_updated_at)) + datetime.timedelta(hours=hours)
    except (ValueError, OverflowError):
        log_handled_exception("policy task append")
        return []
    return [_spec("AUTO_BLUEPRINT_48H", "도면 48시간 SLA", owner_team or "DRAWING", due_at.date().isoformat(), due_at=due_at.isoformat())]


def _near_task(auto_key: str, title: str, owner_team: str, day: datetime.date, date_name: str, threshold: int) -> List[AutoTaskSpec]:
    """그날까지 남은 영업일이 정한 수 안이면 할 일을 만든다."""
    days = business_days_until(day.isoformat())
    if days is None or not 0 <= days <= threshold:
        return []
    return [_spec(auto_key, title, owner_team, day.isoformat(), **{date_name: day.isoformat(), "d": days})]


def _near_tasks(rules: Dict[str, Any], owner_team: Optional[str], meas: Optional[datetime.date], cons: Optional[datetime.date]) -> List[AutoTaskSpec]:
    """실측 · 시공 · 생산이 코앞인 할 일."""
    out: List[AutoTaskSpec] = []
    if meas:
        limit = int(rules.get("measurement_imminent_business_days", 4) or 4)
        out += _near_task("AUTO_MEASURE_D4", "실측 D-4 임박 체크", owner_team or "MEASURE", meas, "measurement_date", limit)
    if cons:
        limit = int(rules.get("construction_imminent_business_days", 3) or 3)
        out += _near_task("AUTO_CONSTRUCT_D3", "시공 D-3 임박 체크", "CONSTRUCTION", cons, "construction_date", limit)
        limit = int(rules.get("production_imminent_business_days", 2) or 2)
        out += _near_task("AUTO_PRODUCTION_D2", "생산 D-2 임박 체크", "PRODUCTION", cons, "construction_date", limit)
    return out


def build_auto_tasks(sd: Dict[str, Any], now: Optional[datetime.datetime] = None) -> List[AutoTaskSpec]:
    """주문 자료를 보고 저절로 만들 할 일 목록을 짠다. ``now`` 가 없으면 한국 시각 오늘을 쓴다."""
    sd = sd or {}
    policy = get_policy()
    rules, automation = _dict_at(policy, "rules"), _dict_at(policy, "automation")
    owner_team = (sd.get("assignments") or {}).get("owner_team") or None
    meas, cons = _schedule_dates(sd, _today_kst(now))

    enabled = _enabled_keys(automation)
    tasks = _urgent_task(sd, owner_team, meas, cons)
    tasks += _blueprint_task(sd, owner_team, int(rules.get("blueprint_sla_hours", 48) or 48))
    tasks += _near_tasks(rules, owner_team, meas, cons)
    out = [task for task in tasks if task.auto_key in enabled]
    if automation.get("enable_stage_templates") is not False:
        out.extend(build_stage_template_tasks(sd, now=now))
    return out


def _shifted(base: Optional[datetime.date], offset: Any) -> Optional[str]:
    """기준일에서 영업일 며칠을 옮긴 날. 옮길 날수가 없거나 못 읽으면 기준일 그대로다."""
    if not base:
        return None
    if offset is None:
        return base.isoformat()
    try:
        return add_business_days(base, int(offset)).isoformat()
    except (TypeError, ValueError, OverflowError):
        return base.isoformat()


def _blueprint_deadline(due: Dict[str, Any], sd: Dict[str, Any]) -> Optional[str]:
    """단계에 들어온 때에서 정한 시간이 지난 한국 날짜."""
    raw_timestamp = (sd.get("workflow") or {}).get("stage_updated_at")
    # stage_updated_at 은 시간대 없는 UTC 와 +09:00 이 섞여 있어 UTC 로 맞춘 뒤 한국 날짜로 바꾼다.
    timestamp = parse_datetime_utc(str(raw_timestamp)) if raw_timestamp else None
    if timestamp is None:
        return None
    deadline = _kst_date(timestamp + datetime.timedelta(hours=int(due.get("offset_hours", 48) or 48)))
    return deadline.isoformat() if deadline else None


def _resolve_due_date(due: Dict[str, Any], sd: Dict[str, Any], now_dt: Optional[datetime.datetime]) -> Optional[str]:
    """할 일 본에 적힌 마감 규칙을 날짜로 바꾼다."""
    if not isinstance(due, dict):
        return None
    due_type, offset = due.get("type"), due.get("offset_business_days")
    if due_type == "measurement_date":
        return _shifted(_schedule_dates(sd, _today_kst(now_dt))[0], offset)
    if due_type == "construction_date":
        return _shifted(_schedule_dates(sd, _today_kst(now_dt))[1], offset)
    if due_type == "blueprint_sla":
        return _blueprint_deadline(due, sd)
    if due_type == "today":
        return _shifted(_today_kst(now_dt), offset)
    return None


def build_stage_template_tasks(sd: Dict[str, Any], now: Optional[datetime.datetime] = None) -> List[AutoTaskSpec]:
    """현재 stage용 템플릿 Task spec 목록을 계산한다."""
    now_dt = now  # None 이면 _today_kst 가 KST 오늘을 쓴다
    sd = sd or {}
    stage = get_stage(sd) or ""
    if not stage:
        return []

    template = get_task_templates()
    stages = (template.get("stages") or {}) if isinstance(template.get("stages"), dict) else {}
    items = stages.get(stage) or []
    if not isinstance(items, list):
        return []

    recommended_team = (sd.get("assignments") or {}).get("owner_team") or recommend_owner_team(sd)
    out: List[AutoTaskSpec] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        key = (item.get("key") or "").strip()
        title = (item.get("title") or "").strip()
        if not key or not title:
            continue
        owner = item.get("owner_team") or recommended_team
        due_date = _resolve_due_date(item.get("due") or {}, sd, now_dt)
        auto_key = f"TEMPLATE_{stage}_{key}"
        out.append(
            AutoTaskSpec(
                auto_key=auto_key,
                title=title,
                owner_team=owner,
                due_date=due_date,
                meta={"auto_key": auto_key, "template_stage": stage, "template_key": key},
            )
        )
    return out
