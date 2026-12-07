"""발주사 로고 API — 출고 설정 '발주사 로고' 탭 · 도면 마법사가 쓴다.

목록 · 그림은 로그인한 직원 누구나, 추가 · 고치기 · 지우기는 SHIPMENT_REFERENCE 정책(출고 설정 저장과 같은 권한).
그림은 앱을 거쳐 같은 출처로 내린다(도면 PNG 는 html2canvas 로 만들어져 다른 출처 그림이 빠진다).
"""
from __future__ import annotations

from flask import Response, jsonify, request

from db import get_db
from foms.api.shipment.settings import _reference_policy_decision, erp_shipment_bp, login_required
from foms.services.shipment import orderer_logos as svc
from foms.services.storage import get_storage


def _fail(message: str, status: int, code: str | None = None):
    body = {"success": False, "data": None, "error": message, "message": message}
    if code:
        body["code"] = code
    return jsonify(body), status


def _denied():
    _user, decision = _reference_policy_decision()
    if decision.allowed:
        return None
    return _fail(decision.reason, decision.status, decision.code)


def _ok(entries):
    return jsonify({"success": True, "data": {"items": svc.public_view(entries)}, "error": None})


def _name_and_file():
    name = request.form.get("name")
    file = request.files.get("file")
    return name, (file if file is not None and (file.filename or "") else None)


@erp_shipment_bp.route("/api/erp/orderer-logos", methods=["GET"])
@login_required
def api_orderer_logos_list():
    return _ok(svc.load_entries(get_db()))


@erp_shipment_bp.route("/api/erp/orderer-logos", methods=["POST"])
@login_required
def api_orderer_logos_add():
    denied = _denied()
    if denied:
        return denied
    db = get_db()
    name, file = _name_and_file()
    try:
        svc.add_logo(db, get_storage(), name, file)
    except svc.OrdererLogoError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    return _ok(svc.load_entries(db))


@erp_shipment_bp.route("/api/erp/orderer-logos/<logo_id>", methods=["POST"])
@login_required
def api_orderer_logos_update(logo_id: str):
    denied = _denied()
    if denied:
        return denied
    db = get_db()
    name, file = _name_and_file()
    if name is None and file is None:
        return _fail("바꿀 이름이나 그림을 보내 주세요.", 400)
    try:
        svc.update_logo(db, get_storage(), logo_id, name, file)
    except svc.OrdererLogoError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    return _ok(svc.load_entries(db))


@erp_shipment_bp.route("/api/erp/orderer-logos/<logo_id>", methods=["DELETE"])
@login_required
def api_orderer_logos_delete(logo_id: str):
    denied = _denied()
    if denied:
        return denied
    db = get_db()
    try:
        svc.delete_logo(db, logo_id)
    except svc.OrdererLogoError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    return _ok(svc.load_entries(db))


@erp_shipment_bp.route("/api/erp/orderer-logos/<logo_id>/image", methods=["GET"])
@login_required
def api_orderer_logos_image(logo_id: str):
    entry = next((e for e in svc.load_entries(get_db()) if e["id"] == logo_id), None)
    found = svc.read_logo_image(get_storage(), entry)
    if found is None:
        return _fail("로고 그림이 없습니다.", 404)
    data, mimetype = found
    response = Response(data, mimetype=mimetype)
    response.headers["Cache-Control"] = "private, max-age=300"
    return response
