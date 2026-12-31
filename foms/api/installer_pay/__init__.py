"""설치 시공비 JSON API(설계서 ``docs/specs/2026-12-09-installer-pay_SPEC.md`` §5.3).

Blueprint ``installer_pay_api_bp`` · 앞머리 ``/api/installer-pay``. 파일은 하는 일마다 나눈다(파일마다 500줄 아래):

- :mod:`.read` — ``GET /month`` (달 화면 자료).
- :mod:`.year_api` — ``GET /year`` (연 보기 — 열두 달 사람별 합계, 읽기만).
- :mod:`.settings_api` — ``GET · PUT /settings`` · ``POST /settings/freight-preview`` · ``POST /distances/refresh``.
- :mod:`.entries_api` — ``POST /entries`` · ``POST /entries/<id>/void`` · ``POST /distances/manual`` (줄 입력 저장).
- :mod:`.closing_api` — ``PUT /checks`` · ``GET /closings/preview`` · ``POST /closings`` · ``POST /closings/<month>/reopen`` ·
  ``POST /statements/<id>/paid`` · ``…/paid/undo`` (확인 끝 · 마감 · 마감 풀기 · 돈 드림).
- :mod:`.export_api` — ``GET /export`` (엑셀 내려받기, 기사님마다 장 한 장).
- :mod:`.inquiries_api` — ``POST · GET /my/inquiries`` (기사님 문의) · ``GET /inquiries`` · ``PUT /inquiries/<id>`` (회계 답).
- :mod:`.ticks_api` — ``POST /ticks`` · ``POST /ticks/<id>/void`` (세부 창 품목 줄 회계 체크 넣기 · 풀기).
- :mod:`.manual_api` — ``POST /manual-lines`` · ``…/<id>/void`` · ``GET /manual-lines/order/<번호>`` (직접 넣는 줄).
- :mod:`.branch_api` — ``POST /branch/measures`` · ``/branch/monthly`` · ``/branch/entries/<id>/void`` · ``/branch/distances`` ·
  ``/branch/fee-preview`` (지사 실측비 · 월 운영비용).

권한은 관리자 · 회계만(:func:`~foms.services.settlement_channel_access.is_accounting_or_admin`, 협력사 계정은 따로 막음).
읽기(GET)는 공통 쓰기 가드에 닿지 않으므로 핸들러마다 직접 판정한다. 쓰기는 공용 CSRF · Origin 가드와 정책
``INSTALLER_PAY_WRITE`` 뒤에 있고 핸들러가 한 번 더 본다. 응답은 ``{"success", "data", "error"}``.
"""
from __future__ import annotations

from typing import Any, Optional

from flask import Blueprint, g, jsonify

from foms.services.settlement_channel_access import is_accounting_or_admin

installer_pay_api_bp = Blueprint("installer_pay_api", __name__, url_prefix="/api/installer-pay")


def ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def fail(status: int, error: str, data: Any = None):
    return jsonify({"success": False, "data": data, "error": error}), status


def accounting_user() -> tuple[Optional[Any], Optional[tuple[Any, int]]]:
    """관리자 · 회계만(정산 화면과 같은 게이트). 협력사 계정은 role 과 무관하게 거부."""
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "is_active", None) is False:
        return None, fail(401, "로그인이 필요합니다.")
    if not is_accounting_or_admin(user) or getattr(user, "partner_org_id", None) is not None:
        return None, fail(403, "회계팀과 관리자만 볼 수 있습니다.")
    return user, None


# 라우트를 붙인다(파일 끝 — 위 도우미를 먼저 만든 뒤).
from foms.api.installer_pay import read as _read  # noqa: E402,F401
from foms.api.installer_pay import year_api as _year_api  # noqa: E402,F401
from foms.api.installer_pay import settings_api as _settings_api  # noqa: E402,F401
from foms.api.installer_pay import entries_api as _entries_api  # noqa: E402,F401
from foms.api.installer_pay import closing_api as _closing_api  # noqa: E402,F401
from foms.api.installer_pay import export_api as _export_api  # noqa: E402,F401
from foms.api.installer_pay import inquiries_api as _inquiries_api  # noqa: E402,F401
from foms.api.installer_pay import ticks_api as _ticks_api  # noqa: E402,F401
from foms.api.installer_pay import manual_api as _manual_api  # noqa: E402,F401
from foms.api.installer_pay import branch_api as _branch_api  # noqa: E402,F401
