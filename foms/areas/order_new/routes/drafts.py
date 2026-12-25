"""쓰다 만 주문을 읽고 저장하고 주문으로 올리는 주소."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import jsonify, request, session

from foms.areas.order_new.queries.drafts import delete_draft, get_draft
from foms.areas.order_new.service.draft_payload import draft_list_row, enqueue_draft_attachment_cleanup
from foms.areas.order_new.service.draft_save import save_draft, upload_draft_attachment
from foms.areas.order_new.service.draft_submit import submit_draft
from foms.areas.order_new.service.drafts import draft_to_api_dict, list_open_drafts
from foms.core.auth import login_required, role_required
from foms.core.clock import now_utc_naive
from foms.core.db import get_db
from foms.services.feature_flags import wizard_new_order_enabled


def _wizard_enabled() -> bool:
    # 새 주문 화면을 보여 줄 때와 같은 기준이다. 전체 스위치가 켜졌거나 휴대폰 새 화면을 쓰는 사람이면 된다.
    return wizard_new_order_enabled(_user_id())


def _require_wizard() -> tuple[Any, int] | None:
    if not _wizard_enabled():
        return jsonify({"success": False, "error": "WIZARD_DISABLED"}), 403
    return None


def _user_id() -> int | None:
    raw = session.get("user_id")
    return int(raw) if raw is not None else None


def _key_in_address() -> str:
    return (request.args.get("key") or "").strip()


def _key_in_form() -> str:
    return str(request.form.get("draft_key") or "").strip()


def _json_body() -> Any:
    return request.get_json(silent=True) or {}


def _key_in_body() -> str:
    body = _json_body()
    return str(body.get("draft_key") or body.get("key") or "").strip()


def _my_draft(read_key: Callable[[], str]) -> Callable[[Callable[[int, str], Any]], Callable[[], Any]]:
    """기능이 켜졌는지 · 초안 열쇠 · 로그인을 차례로 보고, 모두 맞으면 (사람 번호, 초안 열쇠)를 넘긴다."""
    def guard(view: Callable[[int, str], Any]) -> Callable[[], Any]:
        @wraps(view)
        def checked() -> Any:
            blocked = _require_wizard()
            if blocked is not None:
                return blocked
            draft_key = read_key()
            if not draft_key:
                return jsonify({"success": False, "error": "MISSING_KEY"}), 400
            uid = _user_id()
            if uid is None:
                return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401
            return view(uid, draft_key)
        return checked
    return guard


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@_my_draft(_key_in_address)
def api_get_order_draft(uid: int, draft_key: str) -> tuple[Any, int]:
    """Return saved draft for recovery toast on re-entry."""
    db = get_db()
    row = get_draft(db, uid, draft_key)
    if row is None:
        return jsonify({"success": True, "draft": None}), 200
    return jsonify({"success": True, "draft": draft_to_api_dict(row)}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_list_order_drafts() -> tuple[Any, int]:
    """아직 주문이 되지 않은 내 초안 목록(작성 중인 주문).

    볼 수 있는 사람은 다른 초안 주소와 같다. 남의 초안 · 이미 주문이 된 초안 · 기한이 지난 초안은
    :func:`list_open_drafts` 가 뺀다.
    """
    blocked = _require_wizard()
    if blocked is not None:
        return blocked

    uid = _user_id()
    if uid is None:
        return jsonify({"success": False, "error": "UNAUTHORIZED"}), 401

    rows = list_open_drafts(get_db(), uid, now=now_utc_naive())
    return jsonify({"success": True, "data": {"drafts": [draft_list_row(r) for r in rows]}}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@_my_draft(_key_in_body)
def api_put_order_draft(uid: int, draft_key: str) -> tuple[Any, int]:
    """초안을 저절로 저장한다. X-If-Match 를 보내면 그 판일 때만 덮어쓴다."""
    answer, status = save_draft(
        uid,
        draft_key,
        _json_body(),
        if_match=request.headers.get("X-If-Match"),
        late=bool(request.headers.get("X-Foms-Late")),
    )
    return jsonify(answer), status


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@_my_draft(_key_in_address)
def api_delete_order_draft(uid: int, draft_key: str) -> tuple[Any, int]:
    """Discard a wizard draft: clean up its orphaned attachments and hard-delete the row.

    Enqueues a STORAGE_DELETE outbox row per draft-scoped attachment tmp_key, then
    hard-deletes only the draft row (finalized Orders are never touched) — all in one tx.
    """
    db = get_db()
    row = get_draft(db, uid, draft_key)
    if row is not None:
        enqueue_draft_attachment_cleanup(db, uid, draft_key, row)
        delete_draft(db, uid, draft_key)
    db.commit()
    return jsonify({"success": True}), 200


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@_my_draft(_key_in_form)
def api_upload_order_draft_attachment(uid: int, draft_key: str) -> tuple[Any, int]:
    """초안에 붙일 파일을 올리고 초안에 적어 둘 tmp_key 를 준다."""
    answer, status = upload_draft_attachment(uid, draft_key, request.files.get("file"))
    return jsonify(answer), status


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@_my_draft(_key_in_body)
def api_submit_order_draft(uid: int, draft_key: str) -> tuple[Any, int]:
    """초안으로 주문을 만들고 초안을 지운다."""
    answer, status = submit_draft(uid, draft_key, _json_body().get("payload"))
    return jsonify(answer), status
