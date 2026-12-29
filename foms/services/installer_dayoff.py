"""시공팀 휴무 신청 — 신청 · 취소 · 받아 주기 · 안 됨(설계서 2026-12-17-installer-dayoff-and-notices §1).

규칙(설계서 글 그대로 옮김):

* 기사님(CONSTRUCTION 팀)만 신청한다. 이름은 출고 설정 시공자 이름과 :func:`norm_name` 으로 맞춘다(이름 · 아이디 둘 다 —
  :mod:`foms.services.construction.my_drawings` 와 같은 규칙). 맞는 이름이 없으면 막는다.
* 7일 규칙: 오늘(KST)+7일보다 앞선 날은 받지 않는다(화면도 서버도).
* 이미 쉬는 날(출고 설정 ``off_dates``)이나 기다리는 · 받은 신청에 든 날은 다시 신청할 수 없다.
* 한 달 휴무(받음 + 기다림)가 4번 이상이 돼도 막지 않는다 — 안내만 한다.
* 받아 주기: 출고 설정 줄을 ``FOR UPDATE`` 로 잠그고 그 기사님 ``off_dates`` 에만 날짜를 더한 뒤 버전 +1
  (:func:`~foms.services.shipment_reference.update_shipment_reference_lists` 와 같은 잠금 · 버전 규칙, 목록 통째 바꾸기 없음).
* 안 됨은 까닭이 있어야 한다. 취소는 신청한 본인만 — 기다리는 신청과 받은 휴무 모두. 받은 휴무를 취소하면 출고 설정
  ``off_dates`` 에서도 그 날짜를 뺀다(지난 날은 남긴다, 2026-12-29).

모든 함수는 커밋하지 않는다(라우트가 커밋 · 캐시 비우기 · 알림을 맡는다).
"""
from __future__ import annotations

import copy
import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import format_datetime_kst, get_today_kst, now_utc_naive
from foms.services.erp_shipment_settings import DEFAULT_ERP_WORKER_CAPACITY, load_erp_shipment_settings
from foms.services.installer_dayoff_schedule import worker_day_counts, worker_work_dates
from foms.services.shipment.item_workers import norm_name
from foms.services.shipment_reference import SHIPMENT_REFERENCE_SETTING_KEY, _normalize_off_dates
from models import InstallerDayoffRequest, SecurityLog, SystemSetting, User

WAITING, APPROVED, REJECTED, CANCELED = "WAITING", "APPROVED", "REJECTED", "CANCELED"
STATUSES = (WAITING, APPROVED, REJECTED, CANCELED)
#: 같은 날을 다시 못 고르게 하는 신청 상태.
LIVE_STATUSES = (WAITING, APPROVED)
#: 오늘부터 며칠 뒤부터 신청할 수 있나(사장님 안내 문구 "최소 7일전에").
LEAD_DAYS = 7
#: 한 달 휴무가 이 수 이상이면 안내만 띄운다(막지 않음).
MONTH_WARN_COUNT = 4
MAX_DATES = 31
MAX_AHEAD_DAYS = 366
MAX_TEXT = 500

MSG_TOO_SOON = "휴무는 7일 전까지 신청해 주셔야 합니다."
MSG_NO_WORKER = "출고 설정에 이름이 없습니다. 출고 담당에게 말씀해 주세요."
MSG_NOT_CONSTRUCTION = "시공팀 기사님만 휴무를 신청할 수 있습니다."
MSG_NO_DATES = "쉬려는 날을 골라 주세요."
MSG_BAD_DATE = "날짜를 알아볼 수 없습니다. 달력에서 다시 골라 주세요."
MSG_TOO_MANY = f"한 번에 {MAX_DATES}일까지만 신청할 수 있습니다."
MSG_TOO_FAR = "1년 안의 날짜만 신청할 수 있습니다."
MSG_TEXT_LONG = f"글은 {MAX_TEXT}자까지 적을 수 있습니다."
MSG_TAKEN = "{days}은 이미 쉬는 날이거나 신청해 둔 날입니다."
MSG_NOT_FOUND = "휴무 신청을 찾을 수 없습니다."
MSG_NOT_OWNER = "본인이 낸 신청만 취소할 수 있습니다."
MSG_NOT_WAITING = "이미 처리된 신청입니다."
MSG_PAST = "이미 지난 휴무는 취소할 수 없습니다."
MSG_NEED_REASON = "안 되는 까닭을 적어 주세요."
MSG_WORKER_GONE = "출고 설정 시공자 목록에 {name} 님이 없습니다. 시공자 이름을 먼저 확인해 주세요."
MSG_MONTH_WARN = "이번 달 휴무가 {n}번이 됩니다. 물량 배정에 불리하실 수 있습니다."


class DayoffError(Exception):
    """휴무 신청 규칙 위반 — 라우트가 ``status_code`` 와 글을 그대로 돌려준다."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# --------------------------------------------------------------------------- #
# 이름 · 날짜
# --------------------------------------------------------------------------- #
def min_request_date(today: Optional[datetime.date] = None) -> datetime.date:
    """신청할 수 있는 첫날(오늘 KST + 7일)."""
    return (today or get_today_kst()) + datetime.timedelta(days=LEAD_DAYS)


def is_construction_user(user: Any) -> bool:
    """시공팀 계정인가(시공 화면 · 시공 API 와 같은 ``team`` 판정)."""
    return (getattr(user, "team", None) or "") == "CONSTRUCTION"


def match_worker(user: Any, workers: Optional[list[dict]] = None) -> Optional[dict]:
    """로그인한 사람과 이름이 맞는 출고 설정 시공자(없으면 None).

    Args:
        user: 로그인한 사람(``name`` · ``username`` 을 견준다).
        workers: 정규화된 시공자 목록(없으면 출고 설정에서 읽는다).
    """
    mine = {norm_name(getattr(user, key, None)) for key in ("name", "username")} - {""}
    if workers is None:
        workers = load_erp_shipment_settings().get("construction_workers") or []
    for worker in workers:
        if isinstance(worker, dict) and norm_name(worker.get("name")) in mine:
            return worker
    return None


def parse_dates(raw: Any, today: datetime.date) -> list[str]:
    """신청 날짜 검사 — 형식 · 개수 · 7일 규칙 · 1년 안. 중복 없이 날짜 차례로 돌려준다.

    Raises:
        DayoffError: 비었거나 형식이 틀렸거나 7일 안이거나 너무 먼 날(400).
    """
    if not isinstance(raw, list) or not raw:
        raise DayoffError(MSG_NO_DATES)
    days: set[datetime.date] = set()
    for value in raw:
        try:
            days.add(datetime.date.fromisoformat(str(value).strip()))
        except (TypeError, ValueError):
            raise DayoffError(MSG_BAD_DATE)
    if len(days) > MAX_DATES:
        raise DayoffError(MSG_TOO_MANY)
    if min(days) < min_request_date(today):
        raise DayoffError(MSG_TOO_SOON)
    if max(days) > today + datetime.timedelta(days=MAX_AHEAD_DAYS):
        raise DayoffError(MSG_TOO_FAR)
    return [d.isoformat() for d in sorted(days)]


def _clean_text(raw: Any) -> Optional[str]:
    """메모 · 까닭 — 앞뒤 공백 빼고, 비면 None, 너무 길면 400."""
    text = str(raw or "").strip()
    if len(text) > MAX_TEXT:
        raise DayoffError(MSG_TEXT_LONG)
    return text or None


def _korean_day(iso: str) -> str:
    """'2026-12-24' → '12월 24일'."""
    day = datetime.date.fromisoformat(iso)
    return f"{day.month}월 {day.day}일"


# --------------------------------------------------------------------------- #
# 같은 기사님 신청 · 달 횟수
# --------------------------------------------------------------------------- #
def _live_requests(db: Any, worker_name: str, user_id: Optional[int]) -> list[InstallerDayoffRequest]:
    """이 기사님의 기다리는 · 받은 신청(이름 또는 계정이 같은 것)."""
    cond = InstallerDayoffRequest.worker_name == worker_name
    if user_id is not None:
        cond = or_(cond, InstallerDayoffRequest.user_id == user_id)
    rows = db.query(InstallerDayoffRequest).filter(
        InstallerDayoffRequest.status.in_(LIVE_STATUSES), cond).all()
    me = norm_name(worker_name)
    return [r for r in rows if r.user_id == user_id or norm_name(r.worker_name) == me]


def month_counts(off_dates: Iterable[str], requests: Iterable[InstallerDayoffRequest]) -> dict[str, dict[str, int]]:
    """달마다 휴무 날 수 ``{"YYYY-MM": {"approved": n, "waiting": n}}``.

    받음 = 출고 설정 ``off_dates`` 와 받은 신청 날의 합(같은 날은 한 번). 기다림 = 기다리는 신청 날 가운데 받음에 없는 날.
    """
    approved = {str(d)[:10] for d in off_dates if d}
    waiting: set[str] = set()
    for req in requests:
        target = approved if req.status == APPROVED else waiting if req.status == WAITING else None
        if target is not None:
            target.update(str(d)[:10] for d in (req.dates or []))
    waiting -= approved
    out: dict[str, dict[str, int]] = {}
    for key, days in (("approved", approved), ("waiting", waiting)):
        for day in days:
            bucket = out.setdefault(day[:7], {"approved": 0, "waiting": 0})
            bucket[key] += 1
    return out


def month_breakdown(req: InstallerDayoffRequest, counts: dict[str, dict[str, int]]) -> list[dict[str, Any]]:
    """이 신청이 걸친 달마다 ``받음 n + 이번 n = 합 n``(시안 ③ "이번 달 휴무: 받음 2번 + 이번 신청 1번 = 3번").

    합(``total``)은 그 달 받음 + 기다림 전부(이번 신청 포함)다.
    """
    mine: dict[str, int] = {}
    for day in req.dates or []:
        mine[str(day)[:7]] = mine.get(str(day)[:7], 0) + 1
    rows = []
    for month in sorted(mine):
        bucket = counts.get(month, {"approved": 0, "waiting": 0})
        total = bucket["approved"] + bucket["waiting"]
        rows.append({"month": month, "approved": bucket["approved"], "this_request": mine[month],
                     "total": total, "warn": total >= MONTH_WARN_COUNT})
    return rows


def _month_count(breakdown: list[dict[str, Any]]) -> int:
    """신청이 걸친 달 가운데 가장 많은 달의 휴무 수."""
    return max((row["total"] for row in breakdown), default=0)


# --------------------------------------------------------------------------- #
# 화면 자료
# --------------------------------------------------------------------------- #
def request_view(req: InstallerDayoffRequest) -> dict[str, Any]:
    """신청 한 건 → JSON(시각은 KST 'YYYY-MM-DD HH:MM')."""
    return {
        "id": req.id,
        "user_id": req.user_id,
        "worker_name": req.worker_name,
        "dates": list(req.dates or []),
        "memo": req.memo,
        "status": req.status,
        "reject_reason": req.reject_reason,
        "canceled_by_shipment": req.status == CANCELED and req.decided_by_user_id != req.user_id,
        "created_at": format_datetime_kst(req.created_at, "%Y-%m-%d %H:%M"),
        "decided_at": format_datetime_kst(req.decided_at, "%Y-%m-%d %H:%M"),
    }


def _next_month_end(today: datetime.date) -> datetime.date:
    """다음 달 마지막 날."""
    first_after = datetime.date(today.year + (today.month + 1) // 12, (today.month + 1) % 12 + 1, 1)
    return first_after - datetime.timedelta(days=1)


def worker_view(db: Any, user: Any, today: Optional[datetime.date] = None) -> dict[str, Any]:
    """기사님 폰 휴무 화면 자료(시안 ① 신청 창 · ② 내 휴무).

    Returns:
        ``{worker_name, today, min_date, off_dates, month_counts, requests, work_dates}`` — ``work_dates`` 는 이번 달 1일부터
        다음 달 끝날까지 내 시공이 잡힌 날.

    Raises:
        DayoffError: 시공팀이 아님(403) · 출고 설정에 이름 없음(400).
    """
    if not is_construction_user(user):
        raise DayoffError(MSG_NOT_CONSTRUCTION, 403)
    worker = match_worker(user)
    if worker is None:
        raise DayoffError(MSG_NO_WORKER)
    today = today or get_today_kst()
    off_dates = sorted(str(d) for d in worker.get("off_dates") or [])
    mine = (db.query(InstallerDayoffRequest).filter(InstallerDayoffRequest.user_id == user.id)
            .order_by(InstallerDayoffRequest.created_at.desc(), InstallerDayoffRequest.id.desc()).limit(200).all())
    live = _live_requests(db, worker["name"], user.id)
    return {
        "worker_name": worker["name"],
        "today": today.isoformat(),
        "min_date": min_request_date(today).isoformat(),
        "off_dates": off_dates,
        "month_counts": month_counts(off_dates, live),
        "requests": [request_view(r) for r in mine],
        "work_dates": worker_work_dates(db, worker["name"], today.replace(day=1), _next_month_end(today)),
    }


def shipment_list(db: Any, status: str = WAITING) -> dict[str, Any]:
    """출고 담당 신청 목록 — 기다리는 것만(``WAITING``) 또는 전부(``ALL``, 마지막으로 바뀐 차례로 200건).

    쿼리: 신청 목록 1 + 기다리는 수 1 + 신청한 날 시공 수 1(날짜는 목록에 든 날만) + 기사님마다 횟수 읽기 1.
    """
    query = db.query(InstallerDayoffRequest)
    if status != "ALL":
        query = query.filter(InstallerDayoffRequest.status == WAITING)
    # 오래전에 낸 신청이라도 방금 취소했으면 맨 위에 보인다.
    last_change = func.coalesce(InstallerDayoffRequest.decided_at, InstallerDayoffRequest.created_at)
    rows = query.order_by(last_change.desc(), InstallerDayoffRequest.id.desc()).limit(200).all()
    waiting_count = db.query(InstallerDayoffRequest).filter(InstallerDayoffRequest.status == WAITING).count()
    day_counts = worker_day_counts(db, {d for r in rows if r.status == WAITING for d in (r.dates or [])})
    workers = load_erp_shipment_settings().get("construction_workers") or []
    off_by_name = {norm_name(w.get("name")): w.get("off_dates") or [] for w in workers if isinstance(w, dict)}
    counts_cache: dict[str, dict] = {}
    items = []
    for req in rows:
        key = norm_name(req.worker_name)
        if key not in counts_cache:
            counts_cache[key] = month_counts(off_by_name.get(key, []), _live_requests(db, req.worker_name, req.user_id))
        breakdown = month_breakdown(req, counts_cache[key])
        view = request_view(req)
        view.update(month_count=_month_count(breakdown), month_breakdown=breakdown, clashes=[
            {"date": d, "count": day_counts.get(d, {}).get(key, 0)}
            for d in (req.dates or []) if day_counts.get(d, {}).get(key, 0) > 0
        ] if req.status == WAITING else [])
        items.append(view)
    return {"waiting_count": waiting_count, "requests": items}


# --------------------------------------------------------------------------- #
# 신청 · 취소
# --------------------------------------------------------------------------- #
def create_request(db: Any, *, user: Any, dates: Any, memo: Any = None,
                   today: Optional[datetime.date] = None) -> dict[str, Any]:
    """기사님 휴무 신청 한 건을 넣는다(커밋 안 함).

    Returns:
        ``{"request": 신청 JSON, "month_count": 가장 많은 달 수, "month_breakdown": [...], "warning": 글|None}``.

    Raises:
        DayoffError: 시공팀이 아님(403) · 이름 없음(400) · 날짜 규칙(400) · 이미 쉬거나 신청한 날(409).
    """
    if not is_construction_user(user):
        raise DayoffError(MSG_NOT_CONSTRUCTION, 403)
    worker = match_worker(user)
    if worker is None:
        raise DayoffError(MSG_NO_WORKER)
    today = today or get_today_kst()
    days = parse_dates(dates, today)
    memo_text = _clean_text(memo)
    # 같은 사람이 두 창에서 동시에 내도 날짜 검사가 겹치지 않게 사람 줄을 잠근다(SQLite 는 그냥 지나간다).
    db.query(User).filter(User.id == user.id).with_for_update().one_or_none()
    off_dates = [str(d) for d in worker.get("off_dates") or []]
    live = _live_requests(db, worker["name"], user.id)
    taken = set(off_dates) | {str(d) for r in live for d in (r.dates or [])}
    clash = [d for d in days if d in taken]
    if clash:
        raise DayoffError(MSG_TAKEN.format(days=", ".join(_korean_day(d) for d in clash)), 409)
    req = InstallerDayoffRequest(user_id=user.id, worker_name=worker["name"], dates=days,
                                 memo=memo_text, status=WAITING)
    db.add(req)
    db.flush()
    breakdown = month_breakdown(req, month_counts(off_dates, live + [req]))
    count = _month_count(breakdown)
    return {"request": request_view(req), "month_count": count, "month_breakdown": breakdown,
            "warning": MSG_MONTH_WARN.format(n=count) if count >= MONTH_WARN_COUNT else None}


def _locked_request(db: Any, request_id: int) -> InstallerDayoffRequest:
    """신청 줄을 잠가 읽는다(없으면 404)."""
    req = (db.query(InstallerDayoffRequest).filter(InstallerDayoffRequest.id == request_id)
           .with_for_update().one_or_none())
    if req is None:
        raise DayoffError(MSG_NOT_FOUND, 404)
    return req


def cancel_days(db: Any, req: InstallerDayoffRequest, days: list[str], actor_user_id: Optional[int]) -> InstallerDayoffRequest:
    """신청에서 이 날들을 취소한다. 남는 날이 있으면 취소한 날만 다른 줄로 떼어 ``CANCELED`` 로 남긴다.

    Returns:
        취소한 날이 든 줄(모두 취소했으면 ``req`` 그대로).
    """
    kept = [str(d) for d in req.dates or [] if str(d) not in days]
    canceled = req
    if kept:
        req.dates = kept
        canceled = InstallerDayoffRequest(user_id=req.user_id, worker_name=req.worker_name, dates=list(days),
                                          memo=req.memo, created_at=req.created_at)
        db.add(canceled)
    canceled.status = CANCELED
    canceled.decided_by_user_id = actor_user_id
    canceled.decided_at = now_utc_naive()
    db.flush()
    return canceled


def cancel_request(db: Any, *, request_id: int, actor: Any,
                   today: Optional[datetime.date] = None) -> tuple[InstallerDayoffRequest, bool, bool]:
    """본인 신청을 취소한다. 받은 휴무면 출고 설정 휴무일에서도 뺀다. 이미 취소된 것은 그대로 둔다.

    받은 휴무 가운데 지난 날은 이미 쉰 날이라 ``APPROVED`` 로 남기고, 취소한 날만 떼어 낸다(:func:`cancel_days`).

    Returns:
        ``(취소한 날이 든 신청, 이미 취소돼 있었나, 받은 휴무였나)``.

    Raises:
        DayoffError: 없음(404) · 남의 신청(403) · 안 됨으로 끝났거나 모두 지난 휴무(409).
    """
    # 출고 설정 저장과 같은 차례(설정 → 신청)로 잠근다. 차례가 다르면 둘이 서로를 기다리다 멈춘다.
    db.query(SystemSetting).filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY).with_for_update().one_or_none()
    req = _locked_request(db, request_id)
    if req.user_id != getattr(actor, "id", None):
        raise DayoffError(MSG_NOT_OWNER, 403)
    if req.status == CANCELED:
        return req, True, False
    was_approved = req.status == APPROVED
    days = [str(d) for d in req.dates or []]
    if was_approved:
        first = (today or get_today_kst()).isoformat()
        days = [d for d in days if d >= first]
        if not days:
            raise DayoffError(MSG_PAST, 409)
        _remove_off_dates(db, worker_name=req.worker_name, dates=days, actor_user_id=actor.id)
    elif req.status != WAITING:
        raise DayoffError(MSG_NOT_WAITING, 409)
    return cancel_days(db, req, days, actor.id), False, was_approved


# --------------------------------------------------------------------------- #
# 받아 주기 · 안 됨
# --------------------------------------------------------------------------- #
def _add_off_dates(db: Any, *, worker_name: str, dates: list[str], actor_user_id: Optional[int]) -> int:
    """출고 설정 줄을 잠그고 그 기사님 ``off_dates`` 에만 날짜를 더한 뒤 버전 +1. 새 버전을 돌려준다.

    목록 통째 바꾸기가 아니라 잠근 저장값을 복사해 그 사람 칸 하나만 고친다(다른 기사님 · 다른 목록은 그대로).

    Raises:
        DayoffError: 출고 설정 줄이 없거나 그 이름의 시공자가 없음(409).
    """
    setting = (db.query(SystemSetting).filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY)
               .with_for_update().one_or_none())
    value = copy.deepcopy(setting.setting_value) if setting is not None and isinstance(setting.setting_value, dict) else None
    workers = value.get("construction_workers") if value is not None else None
    target = norm_name(worker_name)
    index = next((i for i, w in enumerate(workers or [])
                  if norm_name(w.get("name") if isinstance(w, dict) else w) == target), None)
    if index is None:
        raise DayoffError(MSG_WORKER_GONE.format(name=worker_name), 409)
    entry = workers[index]
    if not isinstance(entry, dict):  # 옛 저장 형태(이름 글자만) — 읽기 정본과 같은 기본 자수로 펼친다.
        entry = {"name": str(entry).strip(), "capacity": DEFAULT_ERP_WORKER_CAPACITY, "off_dates": []}
    entry = dict(entry)
    entry["off_dates"] = sorted(set(_normalize_off_dates(list(entry.get("off_dates") or []) + list(dates))))
    workers[index] = entry
    setting.setting_value = value
    flag_modified(setting, "setting_value")
    setting.version = int(setting.version or 0) + 1
    db.add(SecurityLog(user_id=actor_user_id, message=(
        f"SHIPMENT_REFERENCE_UPDATE key={SHIPMENT_REFERENCE_SETTING_KEY} version={setting.version} "
        f"source=INSTALLER_DAYOFF_APPROVE worker={entry['name']}")))
    return setting.version


def _remove_off_dates(db: Any, *, worker_name: str, dates: list[str], actor_user_id: Optional[int]) -> None:
    """출고 설정 줄을 잠그고 그 기사님 ``off_dates`` 에서만 날짜를 뺀 뒤 버전 +1.

    출고 담당이 이미 뺐거나 시공자 목록에서 지운 이름이면 뺄 것이 없으니 그대로 둔다.
    """
    setting = (db.query(SystemSetting).filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY)
               .with_for_update().one_or_none())
    if setting is None or not isinstance(setting.setting_value, dict):
        return
    value = copy.deepcopy(setting.setting_value)
    target = norm_name(worker_name)
    entry = next((w for w in value.get("construction_workers") or []
                  if isinstance(w, dict) and norm_name(w.get("name")) == target), None)
    before = _normalize_off_dates(list(entry.get("off_dates") or [])) if entry is not None else []
    after = sorted(set(before) - set(dates))
    if entry is None or len(after) == len(set(before)):
        return
    entry["off_dates"] = after
    setting.setting_value = value
    flag_modified(setting, "setting_value")
    setting.version = int(setting.version or 0) + 1
    db.add(SecurityLog(user_id=actor_user_id, message=(
        f"SHIPMENT_REFERENCE_UPDATE key={SHIPMENT_REFERENCE_SETTING_KEY} version={setting.version} "
        f"source=INSTALLER_DAYOFF_CANCEL worker={entry['name']}")))


def approve_request(db: Any, *, request_id: int, actor_user_id: Optional[int]) -> tuple[InstallerDayoffRequest, bool]:
    """받아 주기 — 출고 설정 휴무일에 더하고 신청을 ``APPROVED`` 로. 이미 받은 것은 그대로(``replayed=True``).

    Raises:
        DayoffError: 없음(404) · 이미 다른 처리(409) · 시공자 이름 없음(409).
    """
    # 출고 설정 저장과 같은 차례(설정 → 신청)로 잠근다. 차례가 다르면 둘이 서로를 기다리다 멈춘다.
    db.query(SystemSetting).filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY).with_for_update().one_or_none()
    req = _locked_request(db, request_id)
    if req.status == APPROVED:
        return req, True
    if req.status != WAITING:
        raise DayoffError(MSG_NOT_WAITING, 409)
    _add_off_dates(db, worker_name=req.worker_name, dates=list(req.dates or []), actor_user_id=actor_user_id)
    req.status = APPROVED
    req.decided_by_user_id = actor_user_id
    req.decided_at = now_utc_naive()
    return req, False


def reject_request(db: Any, *, request_id: int, actor_user_id: Optional[int],
                   reason: Any) -> tuple[InstallerDayoffRequest, bool]:
    """안 됨 — 까닭 필수. 이미 안 됨인 것은 그대로(``replayed=True``).

    Raises:
        DayoffError: 까닭 없음(400) · 없음(404) · 이미 다른 처리(409).
    """
    reason_text = _clean_text(reason)
    if not reason_text:
        raise DayoffError(MSG_NEED_REASON)
    req = _locked_request(db, request_id)
    if req.status == REJECTED:
        return req, True
    if req.status != WAITING:
        raise DayoffError(MSG_NOT_WAITING, 409)
    req.status = REJECTED
    req.reject_reason = reason_text
    req.decided_by_user_id = actor_user_id
    req.decided_at = now_utc_naive()
    return req, False


__all__ = [
    "WAITING", "APPROVED", "REJECTED", "CANCELED", "STATUSES", "LEAD_DAYS", "MONTH_WARN_COUNT",
    "MSG_TOO_SOON", "MSG_NO_WORKER", "DayoffError",
    "min_request_date", "is_construction_user", "match_worker", "parse_dates", "month_counts",
    "month_breakdown", "request_view", "worker_view", "shipment_list", "create_request", "cancel_days", "cancel_request",
    "approve_request", "reject_request",
]
