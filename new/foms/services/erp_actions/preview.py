"""할 일마다 막는 조건 · 바뀌는 칸 · 끝난 조건 · 차례 · 고를 값 — **이름 → 함수 표 한 곳**(설계서 2026-11-14-foms-graft 3.3 · 3.6).

- :data:`FUNCTIONS` — 할 일 이름 → :class:`ActionFns`(``check`` 막는 까닭 | None · ``preview`` 바뀌는 칸 · ``verify`` 끝난 조건 ·
  ``steps`` 승인하면 차례로 · ``ran`` 이 제안의 실행 흔적 — 없으면 ``verify`` · ``deadline`` 제안 기간이 끝나는 날 · ``scope``
  겹침 열쇠 상황 — 바뀌면 옛 제안은 낡음, :mod:`.freshness`). 뒤 일감(T14 · T15)은 할 일 목록을 고치는 대신
  이 표에 줄을 더하거나 바꾼다. :data:`CHOICE_SOURCES` — (할 일, 넣을 값) → 고를 값 목록 함수(없으면 넣을 값의 ``choices``).
- 모두 순수 함수다 — 주문 줄 하나와 넣을 값만 읽는다(DB 질의 없음). ``steps`` 는 감싼 기능이 실제로 하는 일만 적는다.
  예외는 고를 값 목록(도면 담당 고르기 — 승인 창을 열 때 사용자 표 질의 하나)뿐이다.
- 화면 말은 코드가 정한 말 + 날짜 · 시간대 · 가림 검사를 지난 글뿐 — 손님 · 직원 이름 · 전화 · 주소 · 금액 · 시공 팀 · 인원 없음(D211).
"""

from __future__ import annotations

import copy
import datetime
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional
from sqlalchemy.orm import object_session

from db import db_session
from foms.services.as_content_safety import sanitize_as_content_html
from foms.services.auth.partner_scope import is_partner_order
from foms.services.cs_agent.masking import MaskLeak, require_masked
from foms.services.cs_agent.order_block import AS_LABELS
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_actions.registry import ActionShapeError, get
from foms.services.erp_actions import as_warranty  # 무상 AS 기간(D224 · D235 — 점검 2차 w6-07)
from foms.services.erp_actions import construction_notice as notice  # 시공일 안내 알림톡 줄(T15 — 3.13 · D213)
from foms.services.erp_actions import measure_notice as measure  # 실측 예약 알림톡(점검 2차 w6-01)
from foms.services.erp_actions.measure_notice import action_key as alimtalk_action_key  # 실행기가 쓰는 이름 그대로
from foms.services.erp_order_flags import is_erp_order_draft
from foms.services.kakao_alimtalk import _env_flag, _ineligible_reason  # 발송 자격 · 자동 스위치 정본(갈리면 안 된다)
from foms.services.notifications.drawing_order_change import should_alert_drawing_team
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.change_reason import is_reason_required
from foms.services.orders.final_drawing_gate import handover_block  # 확정 + 최종 도면 올림(넘기기 승인과 같은 판정)
from foms.services.orders.construction_note import note_lines, note_problem
from foms.services.orders.construction_schedule import (ScheduleInputError, move_landed, move_preview_day,
                                                       validate_schedule_input)
from foms.services.orders.erp_policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.erp_policy_data_access import get_stage
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.quest_transition_service import find_stage_quest_for_approve, stage_advance_target
from foms.services.orders.stage_override import MAIN_PIPELINE_CODES
from foms.services.orders.state_axes import read_as_status, read_deleted, read_main_stage
from foms.services.orders.structured_diff import diff_structured
from foms.services.partners.schedule_request import request_open
from foms.services.production_change_alerts import PROD_STAGES
from models import User

__all__ = [
    "ActionFns", "CHOICE_SOURCES", "FUNCTIONS", "NONE_LABEL", "alimtalk_action_key", "check", "date_label", "deadline",
    "functions", "param_choices", "preview", "ran", "reason_required", "scope", "steps", "verify",
]

NONE_LABEL = "없음"
_WEEKDAYS = "월화수목금토일"
_OPEN_AS = ("RECEIVED", "IN_PROGRESS")
_TIME_LIMIT, _SNIPPET = 20, 30
_ALIMTALK_REASONS = {
    "order_not_found": "주문을 찾을 수 없습니다.", "partner_order": "협력사 주문은 협력사가 고객에게 안내합니다.",
    "not_configured": "알림톡 설정이 없어 보낼 수 없습니다.", "not_eligible": "실측 날짜가 없어 보낼 수 없습니다.",
    "no_valid_phone": "고객 휴대폰 번호가 없어 보낼 수 없습니다.", "brand_profile_missing": "이 브랜드의 알림톡 서식이 아직 없습니다.",
}
_DRAWING_ALERT = "도면팀에 알림(도면 작업이 걸린 주문)"
_CODE_TO_NAME = {code: name for name, code in STAGE_NAME_TO_CODE.items()}  # 승인 본체와 같은 역표
_OTHER_PATH = {"DRAWING": "도면 단계는 도면 전달과 고객컨펌 완료로 넘어갑니다.", "COMPLETED": "더 넘길 단계가 없습니다.",
               "PRODUCTION": "생산 단계는 생산 완료로 넘어갑니다.", "CONSTRUCTION": "시공 단계는 시공 완료로 넘어갑니다."}

Params = Mapping[str, Any]


@dataclass(frozen=True)
class ActionFns:
    """할 일 하나의 함수 넷(+ 선택 셋). ``(주문, 넣을 값)`` 을 받는다(``ran`` 은 제안 번호까지 · ``scope`` 는 주문만)."""

    check: Callable[[Any, Params], Optional[str]]
    preview: Callable[[Any, Params], list[dict[str, str]]]
    verify: Callable[[Any, Params], bool]
    steps: Callable[[Any, Params], list[str]]
    ran: Optional[Callable[[Any, Params, int], bool]] = None
    deadline: Optional[Callable[[Any, Params], Optional[str]]] = None  # 'YYYY-MM-DD' — 그 날 한국 자정에 기간이 끝난다
    scope: Optional[Callable[[Any], str]] = None  # 넣을 값이 없는 할 일의 겹침 열쇠 상황(실측 일정 · 시공일)


# ── 공통 도우미 ──────────────────────────────────────────────────────────
def _sd(order: Any) -> dict[str, Any]:
    data = getattr(order, "structured_data", None)
    return data if isinstance(data, dict) else {}


def _node(data: Any, *path: str) -> dict[str, Any]:
    for name in path:
        data = data.get(name) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def _text(value: Any) -> str:
    return str(value if value is not None else "").strip()


def _masked(value: Any, limit: int = _TIME_LIMIT) -> str:
    """사람이 적은 짧은 글(시간대 등) — 한 줄 · 상한 · 가림 검사를 지난 것만, 아니면 빈 글."""
    text = " ".join(_text(value).split())
    if not text or len(text) > limit:
        return ""
    try:
        return require_masked(text)
    except MaskLeak:
        return ""


def date_label(value: Any) -> str:
    """'YYYY-MM-DD…' → '11-20(금)'(못 읽으면 빈 글)."""
    try:
        day = datetime.date.fromisoformat(_text(value)[:10])
    except ValueError:
        return ""
    return f"{day:%m-%d}({_WEEKDAYS[day.weekday()]})"


def _when(day: Any, time: Any = "") -> str:
    """날 + 시간대 화면 말(둘 다 없으면 '없음')."""
    return " ".join(part for part in (date_label(day), _masked(time)) if part) or NONE_LABEL


def _row(field: str, before: str, after: str) -> list[dict[str, str]]:
    return [{"field": field, "before": before, "after": after}]


def _gate(order: Any) -> Optional[str]:
    """모든 할 일의 공통 막는 조건 — 없는 주문 · 삭제된 주문 · 승격 전 초안 주문."""
    if order is None:
        return "주문을 찾을 수 없습니다."
    if read_deleted(order) == "DELETED":
        return "삭제된 주문입니다."
    return "아직 등록 전인 초안 주문입니다." if is_erp_order_draft(order) else None


def _past(value: Any) -> Optional[str]:
    """날짜 넣을 값 — 'YYYY-MM-DD' 이고 오늘 이후가 아니면 그 까닭."""
    text = _text(value)
    try:
        day = datetime.date.fromisoformat(text) if len(text) == 10 else None
    except ValueError:
        day = None
    if day is None:
        return "날짜를 골라 주세요."
    return "지난 날짜입니다." if day < get_today_kst() else None


def _drawing_alert(order: Any) -> list[str]:
    return [_DRAWING_ALERT] if should_alert_drawing_team(order, _sd(order)) else []


# ── 시공 잡기 · 방문 옮기기(시공) ─────────────────────────────────────────
def _construction(order: Any) -> tuple[str, str]:
    node = _node(_sd(order), "schedule", "construction")
    return _text(node.get("date")) or _text(getattr(order, "erp_construction_date", "")), _text(node.get("time"))


def _kept_time(order: Any, params: Params, first: bool) -> str:
    """승인하면 남을 시간대 — 협력사 주문 첫 시공일은 이미 있는 시간대를 그대로 둔다(희망 확정 길)."""
    current = _construction(order)[1]
    return current if first and is_partner_order(order) and current else _text(params.get("time"))


def _check_schedule(order: Any, params: Params, *, first: bool) -> Optional[str]:
    gate = _gate(order)
    if gate:
        return gate
    day, time = _construction(order)
    if first and day:
        return "이미 시공일이 있습니다. '방문 옮기기(시공)'로 제안해야 합니다."
    if not first and not day:
        return "아직 시공일이 없습니다. '시공 잡기'로 제안해야 합니다."
    if first and is_partner_order(order) and not request_open(_sd(order), getattr(order, "erp_stage_code", "") or ""):
        return "시공이 시작된 협력사 주문입니다."
    try:
        validate_schedule_input(params.get("date"), params.get("time"))
    except ScheduleInputError as exc:
        return str(exc)
    if not first and day == _text(params.get("date")) and time == _text(params.get("time")):
        return "이미 같은 날짜와 시간대로 잡혀 있습니다."
    return None


def _preview_schedule(order: Any, params: Params, *, first: bool) -> list[dict[str, str]]:
    day, time = _construction(order)
    day = day if first else move_preview_day(_sd(order), day)  # 나눠 시공이면 "옮길 날 → 새 날"
    rows = _row("시공 날짜", _when(day, time), _when(params.get("date"), _kept_time(order, params, first)))
    return rows + notice.notice_rows(order, params)


def _verify_schedule(order: Any, params: Params, *, first: bool) -> bool:
    day, time = _construction(order)
    wanted = _text(params.get("time"))
    return move_landed(day, _text(params.get("date"))) and (not wanted or time == _kept_time(order, params, first))


def _schedule_reason_required(order: Any, params: Params, *, first: bool) -> bool:
    """시공일 쓰기가 끝나면 사유를 물을 변경인가 — 쓰기와 같은 판정(:func:`is_reason_required`)을 미리 돌린다."""
    old_sd = _sd(order)
    new_sd = copy.deepcopy(old_sd)
    if not isinstance(new_sd.get("schedule"), dict):
        new_sd["schedule"] = {}
    if not isinstance(new_sd["schedule"].get("construction"), dict):
        new_sd["schedule"]["construction"] = {}
    node = new_sd["schedule"]["construction"]
    node["date"], node["time"] = _text(params.get("date")), _kept_time(order, params, first)
    return is_reason_required(diff_structured(old_sd, new_sd, max_changes=-1).changes, stage=read_main_stage(order))


def _steps_schedule(order: Any, params: Params, *, first: bool) -> list[str]:
    partner = is_partner_order(order)
    out = ["협력사 희망 시공일 확정(출고 화면의 [확정]과 같은 기능)" if first and partner
           else "시공일과 시간대 저장(주문 화면의 시공일 입력과 같은 기능)", *_drawing_alert(order)]
    if getattr(order, "is_erp_order", False) and (getattr(order, "erp_stage_code", "") or "") in PROD_STAGES:
        out.append("생산팀에 시공일 변경 알림")
    if partner:
        out.append("협력사 직원 휴대폰에 시공일 안내 알림")
    if _schedule_reason_required(order, params, first=first):
        out.append("변경 사유 기록(승인 창에서 고른 사유)")
    return out + notice.notice_steps(order, params)


# ── 방문 옮기기(AS) · AS 접수 ────────────────────────────────────────────
def _as_visit(order: Any) -> tuple[str, str]:
    node = _node(_sd(order), "schedule", "as_visit")
    return _text(node.get("date")), _text(node.get("time"))


def _check_as_visit(order: Any, params: Params) -> Optional[str]:
    gate = _gate(order)
    if gate:
        return gate
    if read_as_status(order) not in _OPEN_AS:
        return "진행 중인 AS가 없습니다. AS 접수를 먼저 해 주세요."
    same = _as_visit(order)[0] == _text(params.get("date"))
    return _past(params.get("date")) or ("이미 같은 날짜로 잡혀 있습니다." if same else None)


def _preview_as_visit(order: Any, params: Params) -> list[dict[str, str]]:
    day, time = _as_visit(order)
    return _row("AS 방문 날짜", _when(day, time), _when(params.get("date")))


def _check_register_as(order: Any, params: Params) -> Optional[str]:
    gate = _gate(order)
    if gate:
        return gate
    if read_as_status(order) in _OPEN_AS:
        return "이미 진행 중인 AS가 있습니다. AS 화면에서 확인해 주세요."
    return None if _text(params.get("as_content")) else "증상을 입력해 주세요."


def _preview_register_as(order: Any, params: Params) -> list[dict[str, str]]:
    """AS 건 줄 + 무상 AS 줄(시공일로부터 1년 — 지남 · 모름이면 무상 · 유상은 미정으로 접수, D224 · D235)."""
    content = " ".join(_text(params.get("as_content")).split())
    snippet = content if len(content) <= _SNIPPET else content[:_SNIPPET] + "…"
    free = as_warranty.billing_for_register(order, get_today_kst()) == "free"
    return _row("AS 건", AS_LABELS.get(read_as_status(order), NONE_LABEL), f"접수 · {snippet}") + _row(
        "무상 AS", as_warranty.label(order, get_today_kst()), "무상 추정(확정 전)" if free else "미정 — 무상 · 유상은 사람이 정해요")


def _verify_register_as(order: Any, params: Params) -> bool:
    cycle = current_cycle(_sd(order))
    if cycle is None or read_as_status(order) not in _OPEN_AS:
        return False
    return cycle.get("initial_content") == sanitize_as_content_html(params.get("as_content"))


# ── 알림톡 보내기(실측 예약) — 나머지 함수는 :mod:`.measure_notice` ───────────────
def _check_alimtalk(order: Any, _params: Params) -> Optional[str]:
    """삭제 · 초안 · 발송 자격(자동 발송과 같은 정본) → 실측일이 지났나 · 지금 일정으로 이미 나갔나(점검 2차 w6-01)."""
    gate = _gate(order)
    code = None if gate else _ineligible_reason(order, _sd(order))
    if gate or code:
        return gate or _ALIMTALK_REASONS.get(code, "알림톡을 보낼 수 없는 주문입니다.")
    return measure.check(order)


# ── 시공 메모 더하기 ─────────────────────────────────────────────────────
def _preview_note(order: Any, params: Params) -> list[dict[str, str]]:
    count = len(note_lines(_sd(order)))
    return _row("시공 메모", f"{count}줄" if count else NONE_LABEL, f"+ {_text(params.get('note'))}")


# ── 단계 넘기기 · 도면 담당 맡기기 · 방문 옮기기(실측) — 요청에서 떼어 낸 지금 처리기 본체(D206) ─────────
def _stage(order: Any) -> str:
    return _text(getattr(order, "erp_stage_code", "")).upper()


def _advance(order: Any) -> tuple[str, Optional[str]]:
    """(지금 단계 원문, 승인 본체의 재전이가 넘길 단계) — 전이표 셋(접수 · 실측 · 고객컨펌)과 CS 최종 완료만, 그 밖은 None."""
    stage = _text(get_stage(_sd(order)))
    return stage, ("COMPLETED" if stage == "CS" else stage_advance_target(stage))


def _stuck(order: Any) -> bool:
    """승인을 다 받았는데 단계가 그대로인가 — 승인 본체가 잡을 지금 단계 현재 작업(같은 고르기)이 COMPLETED."""
    stage, target = _advance(order)
    quest = find_stage_quest_for_approve(_sd(order), _CODE_TO_NAME.get(stage, stage), stage)[0] if target else None
    return quest is not None and str(quest.get("status", "OPEN")).upper() == "COMPLETED"


def _check_advance(order: Any, _params: Params) -> Optional[str]:
    """승인 본체의 재전이 길만 지난다(설계서 3.10 O2) — 사람 대신 팀 승인을 새로 적는 길은 열지 않는다."""
    gate = _gate(order)
    if gate:
        return gate
    stage, target = _advance(order)
    if target is None:
        return _OTHER_PATH.get(STAGE_NAME_TO_CODE.get(stage, stage), "이 단계는 주문 화면에서 넘겨 주세요.")
    block = handover_block(order) if stage == "CONFIRM" else None
    if block is not None:
        return block.reason
    return None if _stuck(order) else "아직 승인하지 않은 현재 작업이 있습니다. 주문 화면에서 승인해 주세요."


def _preview_advance(order: Any, _params: Params) -> list[dict[str, str]]:
    stage, target = _advance(order)
    return _row("주문 단계", STAGE_LABELS.get(STAGE_NAME_TO_CODE.get(stage, stage), NONE_LABEL),
                STAGE_LABELS.get(target or "", NONE_LABEL))


def _steps_advance(order: Any, _params: Params) -> list[str]:
    stage, target = _advance(order)
    move = f"{STAGE_LABELS.get(stage, stage)} 단계에서 {STAGE_LABELS.get(target or '', NONE_LABEL)} 단계로 넘김"
    if stage == "CS":
        return ["최종 완료 처리(CS 완료와 같은 기능, 보류나 진행 중인 AS가 있으면 처리되지 않음)", move]
    return ["현재 작업 승인 다시 적용(주문 화면의 [승인]과 같은 기능, 승인 기록은 그대로 유지)", move,
            *(["실측 단계의 현재 작업 새로 등록"] if target == "MEASURE" else [])]


def _preview_assign(order: Any, params: Params) -> list[dict[str, str]]:
    count, chosen = len(get_assignee_ids(order, "DRAWING_DOMAIN")), list(params.get("user_ids") or [])
    return _row("도면 담당", f"{count}명" if count else NONE_LABEL, f"{len(chosen)}명" if chosen else "승인하는 사람이 고름")


def _verify_assign(order: Any, params: Params) -> bool:
    """고른 사람이 있으면 그 사람들이 담당인가, 없으면(AI 제안 그대로) 담당이 생겼나."""
    current, chosen = get_assignee_ids(order, "DRAWING_DOMAIN"), list(params.get("user_ids") or [])
    return sorted(current) == sorted(chosen) if chosen else bool(current)


def _drawing_people(order: Any) -> list[dict[str, Any]]:
    """도면 담당으로 고를 사람 — 지정 본체가 받는 사람과 같은 잣대(켜진 계정 · 팀 DRAWING). 승인 창을 열 때만 읽는다."""
    session = (object_session(order) if order is not None else None) or db_session
    rows = (session.query(User.id, User.name, User.team)
            .filter(User.is_active == True, User.team.isnot(None)).all())  # noqa: E712 — 지정 본체와 같은 비교
    people = sorted((str(name or ""), int(uid)) for uid, name, team in rows if (team or "").strip() == "DRAWING")
    return [{"value": uid, "label": name} for name, uid in people]


def _measurement(order: Any) -> tuple[list[str], str]:
    node = _node(_sd(order), "schedule", "measurement")
    days = [part.strip() for part in _text(node.get("date") or getattr(order, "erp_measurement_date", "")).split(",")]
    return [day for day in days if day], _text(node.get("time"))


def _check_move_measurement(order: Any, params: Params) -> Optional[str]:
    problem = _gate(order) or _past(params.get("date"))
    if problem:
        return problem
    stage = _stage(order)
    if stage in MAIN_PIPELINE_CODES and MAIN_PIPELINE_CODES.index(stage) > MAIN_PIPELINE_CODES.index("MEASURE"):
        return "실측 단계가 지난 주문입니다."
    return "이미 같은 날짜로 잡혀 있습니다." if _measurement(order)[0] == [_text(params.get("date"))] else None


def _preview_move_measurement(order: Any, params: Params) -> list[dict[str, str]]:
    days, time = _measurement(order)
    before = f"{', '.join(date_label(day) or day for day in days)} {_masked(time)}".strip()
    return _row("실측 날짜", before or NONE_LABEL, _when(params.get("date")))


def _steps_move_measurement(order: Any, params: Params) -> list[str]:
    """칸 고치기 본체가 하는 일 — 실측일 쓰기 · 도면팀 알림 · 당일 실측 알림(오늘로 새로) · 커밋 뒤 자동 알림톡."""
    day = _text(params.get("date"))
    lines = ["실측일 저장(주문 화면의 실측일 입력과 같은 기능)", *_drawing_alert(order)]
    if day == get_today_kst().isoformat() and day not in _measurement(order)[0]:
        lines.append("영업팀 전체에 알림(오늘 실측이 새로 생김)")
    sd = copy.deepcopy(_sd(order))
    sd["schedule"] = {**_node(sd, "schedule"), "measurement": {**_node(sd, "schedule", "measurement"), "date": day}}
    if _env_flag("FOMS_ALIMTALK_AUTO_ENABLED") and not _ineligible_reason(order, sd):
        lines.append("손님 알림톡 1건 — 실측 예약 안내(자동 발송, 같은 일정 안내를 이미 보냈으면 보내지 않음)")
    return lines


def _fixed(lines: list[str]) -> Callable[[Any, Params], list[str]]:
    return lambda _order, _params: list(lines)


#: 할 일 이름 → 함수(한 곳). 할 일 목록 가운데 ``human``(사람만)은 제안 길이 없어 여기 없다.
FUNCTIONS: dict[str, ActionFns] = {
    "schedule_construction": ActionFns(
        lambda o, p: _check_schedule(o, p, first=True), lambda o, p: _preview_schedule(o, p, first=True),
        lambda o, p: _verify_schedule(o, p, first=True), lambda o, p: _steps_schedule(o, p, first=True)),
    "move_construction": ActionFns(
        lambda o, p: _check_schedule(o, p, first=False), lambda o, p: _preview_schedule(o, p, first=False),
        lambda o, p: _verify_schedule(o, p, first=False), lambda o, p: _steps_schedule(o, p, first=False)),
    "schedule_as_visit": ActionFns(
        _check_as_visit, _preview_as_visit, lambda o, p: _as_visit(o)[0] == _text(p.get("date")),
        _fixed(["AS 방문일 지정(AS 화면과 같은 기능)", "AS 기록에 '방문일 확정' 남김"])),
    "register_as": ActionFns(
        _check_register_as, _preview_register_as, _verify_register_as,
        _fixed(["AS 접수(AS 접수 창과 같은 기능)", "AS 기록에 접수 내용과 '접수됨' 남김"])),
    "send_measure_alimtalk": ActionFns(_check_alimtalk, measure.preview, measure.verify, measure.steps, measure.ran,
                                       measure.deadline, measure.scope),
    "add_construction_note": ActionFns(
        lambda o, p: _gate(o) or note_problem(_sd(o), p.get("note")), _preview_note,
        lambda o, p: " ".join(_text(p.get("note")).split()) in note_lines(_sd(o)),
        lambda o, p: ["시공 메모 끝에 한 줄 추가(기존 메모는 그대로 유지)", *_drawing_alert(o)]),
    "advance_stage": ActionFns(_check_advance, _preview_advance, lambda o, p: not _stuck(o), _steps_advance),
    "assign_draftsman": ActionFns(
        lambda o, p: _gate(o) or ("이미 도면 담당자가 있습니다." if get_assignee_ids(o, "DRAWING_DOMAIN") else None),
        _preview_assign, _verify_assign,
        _fixed(["도면 담당자 지정(주문 화면의 도면 담당 지정과 같은 기능)", "단계 이력에 '도면 담당자 지정' 남김"])),
    "move_measurement": ActionFns(
        _check_move_measurement, _preview_move_measurement,
        lambda o, p: _text(p.get("date")) in _measurement(o)[0], _steps_move_measurement),
    "send_construction_alimtalk": ActionFns(notice.check, notice.preview, notice.verify, notice.steps, notice.ran,
                                            notice.deadline, notice.scope),
}

#: (할 일, 넣을 값) → 고를 값 목록 함수(주문을 받는다). 뒤 일감이 더한다.
CHOICE_SOURCES: dict[tuple[str, str], Callable[[Any], list[dict[str, Any]]]] = {
    ("assign_draftsman", "user_ids"): _drawing_people,
}


def functions(action: Any) -> ActionFns:
    """할 일 이름 → 함수 묶음(표에 없으면 :class:`ActionShapeError` — 칸 이름 ``action``)."""
    fns = FUNCTIONS.get(action) if isinstance(action, str) else None
    if fns is None:
        raise ActionShapeError(("action",))
    return fns


def check(action: Any, order: Any, params: Params) -> Optional[str]:
    """막는 까닭(코드가 정한 화면 말) — 없으면 ``None``."""
    return functions(action).check(order, params)


def preview(action: Any, order: Any, params: Params) -> list[dict[str, str]]:
    """바뀌는 칸 ``[{"field", "before", "after"}]``(지금 주문 기준)."""
    return functions(action).preview(order, params)


def verify(action: Any, order: Any, params: Params) -> bool:
    """끝난 조건 — 주문이 이미 그 값이면 참(바로가기 닫기 · 되맞추기)."""
    return bool(functions(action).verify(order, params))


def ran(action: Any, order: Any, params: Params, proposal_id: int) -> bool:
    """이 제안이 실행된 흔적이 주문에 있나(되맞추기) — 할 일에 ``ran`` 이 없으면 :func:`verify`."""
    fns = functions(action)
    return bool(fns.ran(order, params, proposal_id)) if fns.ran else bool(fns.verify(order, params))


def steps(action: Any, order: Any, params: Params) -> list[str]:
    """승인하면 차례로 — 감싼 기능이 실제로 하는 일만."""
    return list(functions(action).steps(order, params))


def deadline(action: Any, order: Any, params: Params) -> Optional[str]:
    """제안 기간이 끝나는 날('YYYY-MM-DD' — 그 날 한국 자정) — 할 일에 ``deadline`` 이 없거나 주문이 없으면 ``None``."""
    fn = functions(action).deadline
    return fn(order, params) if fn is not None and order is not None else None


def scope(action: Any, order: Any) -> Optional[str]:
    """겹침 열쇠 상황(:func:`.registry.dedupe_key` ``scope``) — 할 일에 ``scope`` 가 없거나 주문이 없으면 ``None``."""
    fn = functions(action).scope
    return fn(order) if fn is not None and order is not None else None


def reason_required(action: Any, order: Any, params: Params) -> bool:
    """승인하면 지금 사유 원장이 사유를 물을 변경인가(시공일 쓰기 두 할 일만 — 그 밖은 거짓)."""
    if action not in ("schedule_construction", "move_construction") or order is None:
        return False
    return _schedule_reason_required(order, params, first=action == "schedule_construction")


def param_choices(action: Any, param: str, order: Any) -> list[dict[str, Any]]:
    """넣을 값 하나의 고를 값 ``[{"value", "label"}]`` — :data:`CHOICE_SOURCES` 함수가 있으면 그 값, 아니면 넣을 값의
    ``choices``(시간대 등). 모르는 할 일 · 넣을 값은 빈 목록."""
    source = CHOICE_SOURCES.get((action, param))
    if source is not None:
        return list(source(order))
    try:
        spec = get(action)
    except ActionShapeError:
        return []
    found = next((p for p in spec.params if p.name == param), None)
    return [{"value": value, "label": value or "정하지 않음"} for value in found.choices] if found else []
