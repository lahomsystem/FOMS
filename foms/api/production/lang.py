"""생산 화면 언어 바꾸기 API — 본인 계정만(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §4-5 · §4-6).

``POST /api/production/lang`` JSON ``{"lang": "ko" | "en"}`` → ``{success, data: {lang}, error}``.

* 스위치(``production.lang.enabled``)가 꺼져 있으면 없는 길과 같은 404 다(화면에도 [한 | EN] 단추가 없다).
* 문: 로그인했고 생산 첫 화면을 볼 수 있는 계정(:func:`can_view_production_home` — 협력사 · 켜진 프리랜서는 문지기가 먼저 막는다).
  바꾸는 칸은 늘 로그인한 계정 행이다(남의 계정 번호를 받지 않는다). 값은 ``ko`` · ``en`` 만 — 한글은 칸을 비운다(NULL = 한글).
* 보안 기록 한 줄(``PRODUCTION_LANG_CHANGED`` — 관리자 화면의 '생산 화면 언어' 바꿈과 같은 낱말, 저장되는 글은 늘 한글). 같은 값이면
  쓰지 않고 그대로 성공을 돌려준다.
* 쓰기는 before_request 의 CSRF · 정책 가드(매니페스트 두 곳 — ``ACCOUNT_SELF``: 로그인한 본인)가 먼저 건다. API 층은 웹 층을 부르지 않는다.
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.services.audit_writer import normalize_security_detail
from foms.services.production import lang as prod_lang
from foms.services.production.home_access import can_view_production_home
from models import SecurityLog

production_lang_bp = Blueprint("production_lang", __name__, url_prefix="/api/production")

#: 보안 기록 낱말(관리자 화면 감사 글과 같은 말 — 저장되는 글이라 한글).
LANG_LABELS = {prod_lang.KO: "한글", prod_lang.EN: "영어"}


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _ok(lang: str):
    response = jsonify({"success": True, "data": {"lang": lang}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


def _security_row(user: Any, before: str, after: str) -> SecurityLog:
    """본인이 바꾼 생산 화면 언어 보안 기록 한 줄(글은 늘 한글)."""
    return SecurityLog(
        user_id=user.id, message=f"생산 화면 언어 {LANG_LABELS[before]} → {LANG_LABELS[after]} (본인)",
        action="PRODUCTION_LANG_CHANGED", target_type="user", target_id=user.id,
        detail=normalize_security_detail({"changes": [{"field": "production_lang", "from": before, "to": after}], "by": "self"}),
    )


@production_lang_bp.route("/lang", methods=["POST"])
def api_production_lang():
    """내 생산 화면 언어 저장 — 누른 뒤 화면이 다시 받는다(foms-production-home.js)."""
    if not prod_lang.enabled():
        abort(404)
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "LOGIN_REQUIRED", "다시 로그인해 주세요.")
    now = prod_lang.user_lang(user)  # 거절 글은 누른 계정의 지금 언어로(설계서 §4-3)
    if not can_view_production_home(user):
        return _fail(403, "FORBIDDEN", prod_lang.t("생산 화면을 볼 수 있는 직원만 바꿀 수 있어요.", now))
    lang = prod_lang.normalize_lang((request.get_json(silent=True) or {}).get("lang"))
    if lang is None:
        return _fail(400, "BAD_LANG", prod_lang.t("언어는 한글(ko) 또는 영어(en)만 고를 수 있어요.", now))
    before = prod_lang.stored_lang(user) or prod_lang.KO
    if before == lang:
        return _ok(lang)
    db = get_db()
    try:
        user.production_lang = prod_lang.column_value(lang)
        db.add(_security_row(user, before, lang))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "SAVE_FAILED", prod_lang.t("언어를 저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.", now))
    return _ok(lang)


__all__ = ["LANG_LABELS", "api_production_lang", "production_lang_bp"]
