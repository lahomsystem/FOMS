"""설치 시공비 — 기사님 문의(설계서 ``docs/specs/2026-12-19-installer-pay-phone-dashboard_SPEC.md`` §3.4).

기사님이 폰 명세서 줄을 보고 사무실에 묻고(:func:`create_inquiry`), 회계 담당이 답한다(:func:`answer_inquiry`).

- 기사님 신원은 로그인 계정에서 서버가 구한다: 시공비 설정 ``workers[].user_id`` 로 붙은 기사님 이름 → ``worker_key``
  (:func:`~foms.services.installer_pay.names.norm_name`, 상세 창 열쇠와 같음). 요청 몸의 ``worker_key`` 는 받지 않는다.
- 계정이 기사님에게 안 붙었으면 :class:`InquiryError` 403.
- 모든 함수는 커밋하지 않는다(라우트가 커밋 · 알림을 맡는다).
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Optional

from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.settings import SETTINGS_KEY, load_settings
from foms.services.installer_pay.settings_phone import linked_names_from_value
from models import InstallerPayInquiry, Order, SystemSetting, User

OPEN, DONE = "OPEN", "DONE"
REASONS = {
    "UNITS": "자수가 다릅니다",
    "MATE": "같이 간 사람이 다릅니다",
    "MISSING_DAY": "빠진 날이 있습니다",
    "FREIGHT_EXTRA": "운임 · 추가 금액이 다릅니다",
    "OTHER": "그 밖에 궁금합니다",
}
LINE_KINDS = ("item", "fill", "as", "remake", "manual", "freight", "extra")
MAX_MESSAGE = 500
MAX_ANSWER = 1000
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")

MSG_UNLINKED = "이 아이디가 아직 기사님 명세서와 연결되지 않았습니다. 사무실에 말씀해 주세요."
MSG_BAD_MONTH = "달은 2026-11 처럼 연도-월로 적어 주세요."
MSG_BAD_REASON = "무엇이 이상한지 골라 주세요."
MSG_BAD_LINE = "문의할 줄을 알아볼 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
MSG_LONG = f"글은 {MAX_MESSAGE}자까지 적을 수 있습니다."
MSG_ANSWER_EMPTY = "답을 적어 주세요."
MSG_ANSWER_LONG = f"답은 {MAX_ANSWER}자까지 적을 수 있습니다."
MSG_NOT_FOUND = "문의를 찾을 수 없습니다."
MSG_ALREADY_DONE = "이미 답을 보낸 문의입니다."


class InquiryError(Exception):
    """문의 규칙 위반 — 라우트가 ``status_code`` 와 글을 그대로 돌려준다."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# --------------------------------------------------------------------------- #
# 신원 · 입력 거르기
# --------------------------------------------------------------------------- #
def valid_month(month: Any) -> bool:
    """``YYYY-MM`` 꼴인가."""
    return isinstance(month, str) and bool(_MONTH_RE.match(month))


def linked_worker_name(db: Any, user_id: int) -> Optional[str]:
    """계정이 붙은 기사님 이름(시공비 설정을 바로 읽음). 기존 내 시공비 화면과 같은 함수를 쓴다. 없으면 None."""
    value = (db.query(SystemSetting.setting_value)
             .filter(SystemSetting.setting_key == SETTINGS_KEY).scalar())
    return linked_names_from_value(value).get(int(user_id))


def _text(value: Any, limit: int) -> str:
    return str(value or "").strip()[:limit]


def clean_line_ref(raw: Any, month: str) -> dict[str, Any]:
    """줄 가리키기 값을 거른다: ``day · kind · order_id · item_ref · item_name · amount`` 만 남긴다."""
    if not isinstance(raw, Mapping):
        raise InquiryError(MSG_BAD_LINE)
    out: dict[str, Any] = {}
    day = raw.get("day")
    if day not in (None, ""):
        if not isinstance(day, str) or not _DAY_RE.match(day) or day[:7] != month:
            raise InquiryError(MSG_BAD_LINE)
        out["day"] = day
    kind = raw.get("kind")
    if kind not in (None, ""):
        if kind not in LINE_KINDS:
            raise InquiryError(MSG_BAD_LINE)
        out["kind"] = kind
    for key in ("order_id", "amount"):
        value = raw.get(key)
        if value in (None, ""):
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise InquiryError(MSG_BAD_LINE)
        try:
            out[key] = int(value)
        except ValueError as exc:
            raise InquiryError(MSG_BAD_LINE) from exc
    for key, limit in (("item_ref", 80), ("item_name", 120)):
        if raw.get(key) not in (None, ""):
            out[key] = _text(raw.get(key), limit)
    return out


# --------------------------------------------------------------------------- #
# 보기(JSON 꼴)
# --------------------------------------------------------------------------- #
def _stamp(value: Any) -> Optional[str]:
    return format_datetime_kst(value, "%Y-%m-%d %H:%M") if value else None


def inquiry_view(row: Any, *, worker_name: Optional[str] = None, answered_by_name: Optional[str] = None,
                 for_accounting: bool = False, customer_name: str = "") -> dict[str, Any]:
    """문의 한 건의 JSON 꼴. 회계용(``for_accounting``)이면 ``worker_key · worker_name · answered_by_name · customer_name`` 도 담는다."""
    data = {
        "id": int(row.id), "month": row.month, "status": row.status, "reason": row.reason,
        "reason_label": REASONS.get(row.reason, ""), "message": row.message or "",
        "line_ref": dict(row.line_ref or {}), "created_at": _stamp(row.created_at),
        "answer": row.answer, "answered_at": _stamp(row.answered_at),
    }
    if for_accounting:
        data.update(worker_key=row.worker_key, worker_name=worker_name or row.worker_key,
                    answered_by_name=answered_by_name, customer_name=customer_name)
    return data


def _names_by_user(db: Any, ids: set[int]) -> dict[int, str]:
    if not ids:
        return {}
    rows = db.query(User.id, User.name).filter(User.id.in_(ids)).all()
    return {int(uid): str(name or "") for uid, name in rows}


def _customer_names(db: Any, rows: list[Any]) -> dict[int, str]:
    """문의가 가리키는 주문의 고객 이름 — 한 번에 읽는다."""
    ids = {int(r.line_ref["order_id"]) for r in rows if (r.line_ref or {}).get("order_id")}
    if not ids:
        return {}
    return {int(oid): str(name or "").strip()
            for oid, name in db.query(Order.id, Order.customer_name).filter(Order.id.in_(ids)).all()}


def _worker_names(db: Any) -> dict[str, str]:
    """``{worker_key: 지금 이름}`` — 시공비 설정 기사님 줄."""
    _version, value = load_settings(db)
    out: dict[str, str] = {}
    for worker in value.get("workers") or []:
        name = str((worker or {}).get("name") or "").strip()
        if name:
            out.setdefault(norm_name(name), name)
    return out


# --------------------------------------------------------------------------- #
# 쓰기 · 읽기
# --------------------------------------------------------------------------- #
def create_inquiry(db: Any, *, user: Any, month: Any, line_ref: Any, reason: Any, message: Any,
                   check_line: Any = None) -> Any:
    """문의 한 건을 만든다(커밋 안 함). 기사님은 계정에서 찾고 요청 값은 쓰지 않는다.

    ``check_line`` 은 그 줄이 정말 이 기사님 몫인지 재는 함수(API 가 ``inquiry_lines.assert_my_line`` 을 넘긴다).
    """
    if not valid_month(month):
        raise InquiryError(MSG_BAD_MONTH)
    name = linked_worker_name(db, int(user.id))
    if name is None:
        raise InquiryError(MSG_UNLINKED, 403)
    if reason not in REASONS:
        raise InquiryError(MSG_BAD_REASON)
    text = str(message or "").strip()
    if len(text) > MAX_MESSAGE:
        raise InquiryError(MSG_LONG)
    ref = clean_line_ref(line_ref, month)
    if check_line is not None:
        check_line(db, user_id=int(user.id), name=name, month=month, ref=ref)
    row = InstallerPayInquiry(month=month, worker_key=norm_name(name), user_id=int(user.id),
                              line_ref=ref, reason=reason, message=text or None,
                              status=OPEN, created_at=now_utc_naive())
    db.add(row)
    db.flush()
    return row


def list_mine(db: Any, *, user_id: int, month: str) -> list[dict[str, Any]]:
    """내 문의(그 달, 보낸 차례 거꾸로)."""
    rows = (db.query(InstallerPayInquiry)
            .filter(InstallerPayInquiry.user_id == int(user_id), InstallerPayInquiry.month == month)
            .order_by(InstallerPayInquiry.id.desc()).all())
    return [inquiry_view(r) for r in rows]


def _waiting_rows(db: Any) -> list[Any]:
    """답을 기다리는 문의 줄 — 달을 가리지 않고 먼저 온 것부터."""
    return db.query(InstallerPayInquiry).filter(InstallerPayInquiry.status == OPEN).order_by(InstallerPayInquiry.id).all()


def _desk_view(row: Any, names: Mapping[str, str], customers: Mapping[int, str],
               answered_by_name: Optional[str] = None) -> dict[str, Any]:
    """회계용 문의 한 건의 JSON 꼴."""
    return inquiry_view(row, worker_name=names.get(row.worker_key), for_accounting=True, answered_by_name=answered_by_name,
                        customer_name=customers.get((row.line_ref or {}).get("order_id"), ""))


def list_month(db: Any, *, month: str, worker: Optional[str] = None) -> dict[str, Any]:
    """회계용 — 그 달 문의(``worker`` 가 있으면 그 기사님 것만)와 기사님마다 기다리는 문의 수.

    ``waiting`` 은 달을 가리지 않고 답을 기다리는 문의 전부다 — 이름을 누르지 않아도 화면 위에 보인다(2027-01-01 사장님).
    """
    base = db.query(InstallerPayInquiry).filter(InstallerPayInquiry.month == month)
    rows_query = base.filter(InstallerPayInquiry.worker_key == norm_name(worker)) if worker else base
    rows = rows_query.order_by(InstallerPayInquiry.id.desc()).all()
    waiting = _waiting_rows(db)
    open_by_worker: dict[str, int] = {}
    for row in waiting:
        if row.month == month:
            open_by_worker[row.worker_key] = open_by_worker.get(row.worker_key, 0) + 1
    users = _names_by_user(db, {int(r.answered_by) for r in rows if r.answered_by})
    names, customers = _worker_names(db), _customer_names(db, [*rows, *waiting])
    return {
        "inquiries": [_desk_view(r, names, customers,
                                 answered_by_name=users.get(int(r.answered_by)) if r.answered_by else None) for r in rows],
        "open_by_worker": open_by_worker,
        "waiting": [_desk_view(r, names, customers) for r in waiting],
    }


def waiting_inquiries(db: Any) -> list[dict[str, Any]]:
    """답을 기다리는 문의 전부(달을 가리지 않고 먼저 온 것부터). 회계용 — '내 할 일'이 읽는다."""
    rows = _waiting_rows(db)
    if not rows:
        return []
    names, customers = _worker_names(db), _customer_names(db, rows)
    return [_desk_view(r, names, customers) for r in rows]


def answer_inquiry(db: Any, *, inquiry_id: int, actor: Any, answer: Any) -> Any:
    """회계 담당이 답한다 → ``DONE``(커밋 안 함). 이미 답한 문의는 409."""
    text = str(answer or "").strip()
    if not text:
        raise InquiryError(MSG_ANSWER_EMPTY)
    if len(text) > MAX_ANSWER:
        raise InquiryError(MSG_ANSWER_LONG)
    row = db.query(InstallerPayInquiry).filter(InstallerPayInquiry.id == int(inquiry_id)).with_for_update().first()
    if row is None:
        raise InquiryError(MSG_NOT_FOUND, 404)
    if row.status == DONE:
        raise InquiryError(MSG_ALREADY_DONE, 409)
    row.status, row.answer = DONE, text
    row.answered_by, row.answered_at = int(actor.id), now_utc_naive()
    db.flush()
    return row
