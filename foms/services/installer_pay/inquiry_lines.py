"""기사님 문의 — 보낸 줄이 정말 그 기사님 몫인지, 답 없는 같은 문의가 이미 있는지 확인한다.

``inquiries.py`` 는 줄 수 래칫에 가까워 줄 확인만 여기로 뺐다. 폰 명세서가 보이는 줄과 같은 줄 만들기
(``phone_view_lines._day_lines``)를 쓰므로 화면에 없는 줄은 문의할 수 없다. 열린 달은 ``live_cache`` 기억(무겁지 않게),
마감한 달은 마감 사본에서 줄을 구한다. 커밋하지 않는다.
"""
from __future__ import annotations

from typing import Any, Mapping

from foms.services.installer_pay import phone_view
from foms.services.installer_pay.inquiries import MSG_BAD_LINE, OPEN, InquiryError
from foms.services.installer_pay.phone_daily import daily_person
from foms.services.installer_pay.phone_edits import attach_edits
from foms.services.installer_pay.phone_view_lines import _day_lines, _ref_key, is_month_wide
from foms.services.installer_pay.settings_phone import PHONE_DAILY, phone_level_of
from foms.services.installer_pay.statements import is_month_closed
from models import InstallerPayInquiry

MSG_DUP_OPEN = "이 줄은 이미 문의하셨습니다. 답을 기다려 주세요."
MSG_DUP_OPEN_MONTH = "이 달 문의는 이미 보내셨습니다. 답을 기다려 주세요."


def _key(ref: Mapping[str, Any]) -> tuple:
    """줄 가리키기 열쇠 — 문의에 저장된 글자 수 한도(item_name 120자)에 맞춰 같은 잣대로 잰다."""
    return _ref_key({**ref, "item_name": str(ref.get("item_name") or "")[:120]})


_is_month_wide = is_month_wide


def _my_line_keys(db: Any, user_id: int, name: str, month: str) -> set[tuple]:
    keys = phone_view.linked_keys(db, name)
    row = phone_view.my_statement(db, user_id, month, keys)
    if phone_level_of(phone_view.settings_value(db)) == PHONE_DAILY:   # 폰에 보이는 줄 = 일 마감한 줄
        person = daily_person(db, month, keys)
    elif row is not None:
        person = phone_view._closed_person(row)
    elif is_month_closed(db, month):
        person = None
    else:
        person = phone_view._live_person(db, month, keys)
    person = attach_edits(db, month, person, keys)
    out: set[tuple] = set()
    for day in (person or {}).get("days") or []:
        if isinstance(day, Mapping):
            out.update(_key(ln.get("ref") or {}) for ln in _day_lines(day, True))
    return out


def assert_my_line(db: Any, *, user_id: int, name: str, month: str, ref: Mapping[str, Any]) -> None:
    """그 줄이 내 줄이 아니면 400(``MSG_BAD_LINE``), 같은 줄에 답 안 한 문의가 있으면 400(``MSG_DUP_OPEN``).

    달 전체 문의는 줄을 가리키지 않으니 줄 확인은 건너뛰고, 그 달에 답 안 한 달 전체 문의가 이미 있으면 400
    (``MSG_DUP_OPEN_MONTH``)이다 — 날짜 줄 문의와 같은 결.
    """
    month_wide = _is_month_wide(ref)
    if not month_wide and _key(ref) not in _my_line_keys(db, user_id, name, month):
        raise InquiryError(MSG_BAD_LINE)
    rows = (db.query(InstallerPayInquiry.line_ref)
            .filter(InstallerPayInquiry.user_id == int(user_id), InstallerPayInquiry.month == month,
                    InstallerPayInquiry.status == OPEN).all())
    if month_wide:
        if any(isinstance(r[0], Mapping) and _is_month_wide(r[0]) for r in rows):
            raise InquiryError(MSG_DUP_OPEN_MONTH)
        return
    if any(isinstance(r[0], Mapping) and not _is_month_wide(r[0]) and _key(r[0]) == _key(ref) for r in rows):
        raise InquiryError(MSG_DUP_OPEN)
