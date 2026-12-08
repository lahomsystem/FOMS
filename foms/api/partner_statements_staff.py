"""협력사 거래명세서 — 우리 CS JSON API(설계서 docs/specs/2026-11-03-partner-statement_SPEC.md §5.5 · §6).

접두 ``/api/partner-statements``:

- ``GET /pending`` 발행 대기(도면 · 옵션 확정, 발행 명세서 없음) · ``GET /issued`` 최근 발행 · 취소.
- ``POST /orders/<order_id>/draft`` 주문 초안 열기(없으면 확정 옵션으로 만든다) · ``GET /<id>`` 명세서 하나.
- ``POST /<id>/save`` CS 가 넣은 값 ``{version, edits}``(줄마다 ``ref`` + ``amount`` | ``unit_price``+``reason`` |
  ``width_minus``+``width_reason``) · ``/recalc`` 다시 계산(응답 ``lost_edits`` = 다시 붙이지 못해 풀린 값 글 목록) · ``/issue`` 발행 ``{version, date?}`` ·
  ``/revise`` 수정본 ``{reason}`` · ``/void`` 취소 ``{reason}`` · ``/discard`` 초안 지우기 ``{version}``.
- ``GET/POST /<id>/options`` 확정한 옵션 고치기(초안 · 수정본 초안만) ``{version, items: {uid: {state, lines, customs, reason}}}`` —
  저장하면 같은 트랜잭션에서 초안을 다시 센다(설계서 docs/specs/2026-11-11-partner-confirmed-option-fix_SPEC.md).
- ``POST /issue-complete`` 금액이 다 찬 대기 주문만 한꺼번에 발행.
- ``POST /<id>/questions/<question_id>/answer`` 협력사 금액 문의에 답 ``{text}``(협력사 화면에 보인다).

ADMIN, 또는 CS 권한 팀의 STAFF · MANAGER 만(:func:`foms.services.partners.statements.can_manage_statements` — 쓰기 정책
``PARTNER_STATEMENT`` 게이트와 같은 함수). 협력사 계정은 문지기 허용 목록에 없어 막힌다. 발행 · 수정본 · 취소 · 초안 저장은
감사 한 줄씩. 응답은 ``{"success", "data", "error"}``.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from flask import Blueprint, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.partner_staff_gate import fail as _fail, staff as _staff
from foms.api.files.routes import build_file_view_url
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.upload_ticket import _file_type as attachment_file_type  # 확장자→image/video/file (첨부 정본)
from foms.services.partners.drawing_confirm import final_drawings_for_partner
from foms.services.partners.option_correct import correct_options, correction_view
from foms.services.partners.statement_partner import answer, questions
from foms.services.partners.statement_view import issued_rows, pending_rows, statement_json
from foms.services.partners.statements import (
    StatementError,
    discard_draft,
    issue,
    open_draft,
    recalc_draft,
    save_draft,
    start_revision,
    take_notes,
    void,
)
from foms.services.partners.width_presets import PresetError, load_presets, product_names, save_presets
from models import Order, PartnerOrg, PartnerStatement, SecurityLog

logger = logging.getLogger(__name__)

partner_statements_staff_api_bp = Blueprint("partner_statements_staff_api", __name__,
                                            url_prefix="/api/partner-statements")

_FAILED = "처리하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _ok(data: Any, status: int = 200):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _body() -> dict[str, Any]:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _order(db, order_id: int) -> Optional[Order]:
    return db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.partner_org_id.isnot(None)).first()


def _log(db, actor: Any, action: str, stmt: PartnerStatement, message: str, **detail: Any) -> None:
    db.add(SecurityLog(user_id=actor.id, action=action, target_type="partner_statement", target_id=int(stmt.id),
                       message=message, detail={"order_id": stmt.order_id, "partner_org_id": stmt.partner_org_id,
                                                "doc_no": stmt.doc_no, "total": int(stmt.total or 0), **detail}))


def _full(db, stmt: PartnerStatement) -> dict[str, Any]:
    order = db.get(Order, stmt.order_id)
    sd = order.structured_data if order is not None and isinstance(order.structured_data, dict) else {}
    # 도면마다 묶인 품목 uid(마법사 제품 시트 · 명시 연결) — 화면이 고른 도면의 묶음만 보인다. 모르면 빈 목록 = 전체.
    drawings = [{**drawing_card(f["no"], f), "no": f["no"], "uids": file_item_uids(sd, f)}
                for f in (final_drawings_for_partner(order) if order else []) if f.get("key")]
    return {**statement_json(db, stmt), "drawings": drawings, "questions": questions(db, stmt),
            "partner_org_id": stmt.partner_org_id, "width_presets": load_presets(db, stmt.partner_org_id)["presets"]}


def drawing_card(no: int, f: dict) -> dict[str, Any]:
    """최종 도면 한 장 — 그림이면 썸네일로 보인다(협력사 주문 도면 탭과 같은 판정 · 같은 보기 주소).

    ``url`` = 원본(큰 그림 · 누르면 원본), ``thumb_url`` = 98x62 띠 칸 ``<img src>`` 전용 320px 작은 그림 길
    (SPEC 2026-11-19, 만들 수 없는 key 면 원본).
    """
    name = f.get("filename") or f.get("name") or str(f.get("key") or "").rsplit("/", 1)[-1] or f"{no}번 도면"
    url = build_file_view_url(f["key"])
    return {"name": f"{no}번 · {name}", "url": url, "thumb_url": list_thumb_url(f["key"]) or url,
            "is_image": attachment_file_type(name) == "image"}


def _run(work):
    """쓰기 한 번 — 거부 이유는 그대로, DB 오류는 되돌리고 한 줄 기록."""
    db = get_db()
    try:
        result = work(db)
        db.commit()
    except StatementError as exc:
        db.rollback()
        return _fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[PARTNER_STATEMENT] 쓰기 실패")
        return _fail(500, _FAILED)
    return _ok(result)


@partner_statements_staff_api_bp.route("/pending", methods=["GET"], endpoint="pending")
def api_pending():
    """발행 대기 목록."""
    _actor, denied = _staff()
    if denied:
        return denied
    return _ok({"rows": pending_rows(get_db())})


@partner_statements_staff_api_bp.route("/issued", methods=["GET"], endpoint="issued")
def api_issued():
    """최근 발행 · 취소 명세서."""
    _actor, denied = _staff()
    if denied:
        return denied
    return _ok({"rows": issued_rows(get_db())})


@partner_statements_staff_api_bp.route("/<int:statement_id>", methods=["GET"], endpoint="detail")
def api_detail(statement_id: int):
    """명세서 하나(묶음 · 줄 · 합계 · 최종 도면 이름)."""
    _actor, denied = _staff()
    if denied:
        return denied
    db = get_db()
    stmt = db.get(PartnerStatement, statement_id)
    if stmt is None:
        return _fail(404, "명세서를 찾을 수 없습니다.")
    return _ok(_full(db, stmt))


@partner_statements_staff_api_bp.route("/orders/<int:order_id>/draft", methods=["POST"], endpoint="open_draft")
def api_open_draft(order_id: int):
    """주문 초안 열기 — 없으면 확정 옵션 × 단가표로 만든다."""
    actor, denied = _staff()
    if denied:
        return denied

    def work(db):
        order = _order(db, order_id)
        if order is None:
            raise StatementError("협력사 주문을 찾을 수 없습니다.", 404)
        stmt = open_draft(db, order, actor.id)
        _log(db, actor, "PARTNER_STATEMENT_DRAFT_OPENED", stmt, f"협력사 명세서 초안 열기: 주문 {order_id}")
        return _full(db, stmt)
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/save", methods=["POST"], endpoint="save")
def api_save(statement_id: int):
    """CS 가 넣은 값(커스텀 금액 · 고친 단가 + 이유 · 가로에서 뺄 폭 + 이유) 저장. 가로를 고친 줄은 감사 기록에도 남긴다."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = save_draft(db, statement_id, body.get("edits"), body.get("version"))
        width_edits = take_notes(stmt)["width_edits"]
        extra = {"width_edits": width_edits} if width_edits else {}
        _log(db, actor, "PARTNER_STATEMENT_DRAFT_SAVED", stmt, f"협력사 명세서 초안 저장: 주문 {stmt.order_id}",
             edits=len(body.get("edits") or []), **extra)
        return _full(db, stmt)
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/recalc", methods=["POST"], endpoint="recalc")
def api_recalc(statement_id: int):
    """다시 계산(넣은 값은 같은 줄에 다시 붙는다)."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        head = db.get(PartnerStatement, statement_id)
        order = _order(db, head.order_id) if head is not None else None
        if order is None:
            raise StatementError("명세서를 찾을 수 없습니다.", 404)
        stmt = recalc_draft(db, order, statement_id, body.get("version"))
        lost = take_notes(stmt)["lost_edits"]
        _log(db, actor, "PARTNER_STATEMENT_DRAFT_SAVED", stmt, f"협력사 명세서 다시 계산: 주문 {stmt.order_id}",
             **({"lost_edits": lost} if lost else {}))
        return {**_full(db, stmt), "lost_edits": lost}
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/options", methods=["GET"], endpoint="options")
def api_options(statement_id: int):
    """확정한 옵션 고치기 창 — 품목마다 확정 옵션 · 협력사 원문 · 고를 목록(이름 · 단위만)."""
    _actor, denied = _staff()
    if denied:
        return denied
    db = get_db()
    stmt = db.get(PartnerStatement, statement_id)
    order = _order(db, stmt.order_id) if stmt is not None else None
    if order is None:
        return _fail(404, "명세서를 찾을 수 없습니다.")
    try:
        return _ok(correction_view(db, stmt, order))
    except StatementError as exc:
        return _fail(exc.status, str(exc))


@partner_statements_staff_api_bp.route("/<int:statement_id>/options", methods=["POST"], endpoint="correct_options")
def api_correct_options(statement_id: int):
    """확정한 옵션 고치기 저장(바뀐 품목은 이유 필수 — 협력사에게 보인다) → 다시 센 명세서."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt, detail = correct_options(db, statement_id, body.get("items"), body.get("version"), actor.id)
        lost = take_notes(stmt)["lost_edits"]
        _log(db, actor, "PARTNER_OPTIONS_CORRECTED", stmt, f"협력사 확정 옵션 고치기: 주문 {stmt.order_id}",
             **detail, **({"lost_edits": lost} if lost else {}))
        return {**_full(db, stmt), "lost_edits": lost}
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/issue", methods=["POST"], endpoint="issue")
def api_issue(statement_id: int):
    """발행 — 번호 · 일자 · 잔액을 정하고 잠근다. 협력사 화면에 보인다."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = issue(db, statement_id, actor.id, base_version=body.get("version"), statement_date=body.get("date"))
        _log(db, actor, "PARTNER_STATEMENT_ISSUED", stmt, f"협력사 명세서 발행: {stmt.doc_no}",
             revision_of=stmt.revision_of)
        return _full(db, stmt)
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/revise", methods=["POST"], endpoint="revise")
def api_revise(statement_id: int):
    """수정본 초안 만들기(이유 필수). 발행 전까지 협력사는 옛 명세서를 본다."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = start_revision(db, statement_id, actor.id, body.get("reason"))
        _log(db, actor, "PARTNER_STATEMENT_REVISED", stmt, f"협력사 명세서 수정본 만들기: 옛 명세서 {statement_id}",
             revision_of=statement_id, reason=stmt.reason)
        return _full(db, stmt)
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/void", methods=["POST"], endpoint="void")
def api_void(statement_id: int):
    """발행 취소(이유 필수)."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = void(db, statement_id, actor.id, body.get("reason"))
        _log(db, actor, "PARTNER_STATEMENT_VOIDED", stmt, f"협력사 명세서 취소: {stmt.doc_no}", reason=stmt.reason)
        return _full(db, stmt)
    return _run(work)


@partner_statements_staff_api_bp.route("/<int:statement_id>/discard", methods=["POST"], endpoint="discard")
def api_discard(statement_id: int):
    """초안 지우기(발행 전만)."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = db.get(PartnerStatement, statement_id)
        if stmt is not None and stmt.status == "DRAFT":
            _log(db, actor, "PARTNER_STATEMENT_DRAFT_DISCARDED", stmt, f"협력사 명세서 초안 지우기: 주문 {stmt.order_id}")
        return {"order_id": discard_draft(db, statement_id, body.get("version"))}
    return _run(work)


@partner_statements_staff_api_bp.route("/issue-complete", methods=["POST"], endpoint="issue_complete")
def api_issue_complete():
    """금액이 다 찬 발행 대기 주문만 한꺼번에 발행(주문마다 따로 커밋 — 하나가 막혀도 나머지는 나간다)."""
    actor, denied = _staff()
    if denied:
        return denied
    db = get_db()
    issued, skipped = [], []
    for row in [r for r in pending_rows(db) if r["complete"] and r["date"]]:
        try:
            order = _order(db, row["order_id"])
            stmt = open_draft(db, order, actor.id)
            stmt = issue(db, stmt.id, actor.id)
            _log(db, actor, "PARTNER_STATEMENT_ISSUED", stmt, f"협력사 명세서 발행(한꺼번에): {stmt.doc_no}", bulk=True)
            db.commit()
            issued.append(stmt.doc_no)
        except StatementError as exc:
            db.rollback()
            skipped.append({"order_id": row["order_id"], "error": str(exc)})
        except SQLAlchemyError:
            db.rollback()
            logger.exception("[PARTNER_STATEMENT] 한꺼번에 발행 실패 order=%s", row["order_id"])
            skipped.append({"order_id": row["order_id"], "error": _FAILED})
    return _ok({"issued": issued, "skipped": skipped})


@partner_statements_staff_api_bp.route("/<int:statement_id>/questions/<int:question_id>/answer", methods=["POST"],
                                       endpoint="answer")
def api_answer(statement_id: int, question_id: int):
    """협력사 금액 문의에 답(고쳐 쓸 수 있다 — 마지막 답이 보인다)."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()

    def work(db):
        stmt = db.get(PartnerStatement, statement_id)
        question = answer(db, question_id, actor.id, body.get("text"))
        if stmt is None or question.statement_id != stmt.id:
            raise StatementError("문의를 찾을 수 없습니다.", 404)
        _log(db, actor, "PARTNER_STATEMENT_ANSWERED", stmt, f"협력사 명세서 문의 답: {stmt.doc_no}", question_id=question_id)
        return _full(db, stmt)
    return _run(work)


def _presets_payload(db, org: PartnerOrg) -> dict[str, Any]:
    return {"org": {"id": org.id, "name": org.name}, **load_presets(db, org.id), "product_names": product_names(db, org.id)}


@partner_statements_staff_api_bp.route("/width-presets/<int:org_id>", methods=["GET"], endpoint="get_width_presets")
def api_get_width_presets(org_id: int):
    """빼는 폭 단추 목록 읽기(+ 단가표 자 단가 제품 이름)."""
    _actor, denied = _staff()
    if denied:
        return denied
    db = get_db()
    org = db.get(PartnerOrg, org_id)
    if org is None:
        return _fail(404, "협력사를 찾을 수 없습니다.")
    return _ok(_presets_payload(db, org))


@partner_statements_staff_api_bp.route("/width-presets/<int:org_id>", methods=["POST"], endpoint="save_width_presets")
def api_save_width_presets(org_id: int):
    """빼는 폭 단추 목록 저장 ``{presets, version}`` — 감사 한 줄(바뀐 단추 이름)."""
    actor, denied = _staff()
    if denied:
        return denied
    body = _body()
    db = get_db()
    org = db.get(PartnerOrg, org_id)
    if org is None:
        return _fail(404, "협력사를 찾을 수 없습니다.")
    try:
        version, changed = save_presets(db, org_id, body.get("presets"), base_version=body.get("version"))
        db.add(SecurityLog(user_id=actor.id, action="PARTNER_WIDTH_PRESETS_SAVED", target_type="partner_org",
                           target_id=org_id, message=f"협력사 명세서 빼는 폭 단추 저장: {org.name}",
                           detail={"partner_org_id": org_id, "version": version, "changed": changed}))
        db.commit()
    except PresetError as exc:
        db.rollback()
        return _fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[PARTNER_STATEMENT] 빼는 폭 단추 저장 실패 org=%s", org_id)
        return _fail(500, _FAILED)
    return _ok(_presets_payload(db, org))
