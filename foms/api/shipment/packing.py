"""ERP 출고 패킹 체크리스트 API. (B6)

스키마: ``sd['shipment']['packing']`` =
``{items:[{key, label, qty, checked, at, by_name, issue, issue_at, issue_by_name}],
updated_at, departed_at, departed_by_name}``. ``issue``는 누락 신고 사유
(``missing``/``damaged``/``short`` 또는 ``None`` 해제)로, 화이트리스트 검증을 거친다.
``departed_at``/``departed_by_name``은 "상차 완료 → 출발 보고"(POST ``{departed: true}``)
로 기록되며, 전 항목 체크가 아니면 서버가 400으로 차단한다(멱등: 재보고 시 갱신).

최초 GET 시 저장된 packing이 없으면 ``sd['items']``에서 파생한다(제품별
"본체 패널 / 도어 / 철물" 3항). 파생 결과는 읽기 시 메모리에만 존재하며,
실제 저장은 첫 POST 때 이뤄진다(JSONB 오염 방지).

JSONB 쓰기는 ``copy.deepcopy`` + ``flag_modified`` + ``db.commit()`` 규약을 따르고,
저장 시 OrderEvent ``PACKING_UPDATED``(출발 보고는 ``PACKING_DEPARTED``)를 남긴다.

2공장(설계서 2026-11-23 '승인 때 고친 것' 6): 2공장 장이 섞인 주문(또는 공장 꼴로 저장한 주문)은 목록을 공장마다 묶고 도면 한 장 = 한 줄
+ 공장마다 "철물 · 기타" 한 줄로 그린다 — 규칙 · 자료 모양은 ``foms/services/shipment/packing_factory.py``. 공장마다 상차 완료
(POST ``{loaded: 1|2}``, 이벤트 ``PACKING_FACTORY_LOADED``)가 모두 되는 순간 출발 보고가 처리된다(``PACKING_DEPARTED``). 1공장뿐인 주문은
위 지금 길 그대로다. 누가 보고 체크하나(생산팀 파트 계정 · 반장은 자기 공장 줄만)는 ``foms/services/shipment/packing_access.py`` 한 곳.
"""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import logging
import re
from functools import wraps
from typing import Any, Callable, List, Mapping, Optional

from flask import jsonify, request, session
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from db import get_db
from foms.api.shipment.settings import erp_shipment_bp
from foms.services.orders.order_mutation_policy import (
    POLICY_REGISTRY,
    evaluate_policy,
)
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.production.factory_constants import normalize_factory
from foms.services.shipment import packing_factory as pf
# 기본 목록(품목마다 3줄)은 서비스 순수 함수 — 출고 준비 상태(세부 창 "패킹 0/6")가 같은 목록으로 센다(설계서 2026-12-03-mobile-shipment §3).
from foms.services.shipment.packing_items import PACKING_PART_SUFFIXES as _DERIVED_PART_SUFFIXES  # noqa: F401 — 옛 이름
from foms.services.shipment.packing_items import day_rows
from foms.services.shipment.packing_items import derive_packing_items as _derive_packing_items
from foms.services.shipment_dashboard_helpers import visible_items_for_dates
from foms.services.shipment.packing_access import (
    PACKING_DENIED_MESSAGE,
    can_view_packing,
    packing_factories,
    single_factory_can_check,
)
from foms.web.auth import get_request_user, get_user_by_id, log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderEvent

logger = logging.getLogger(__name__)

#: §2.1 canonical packing write 정책(AUTH-01). route manifest·UI 은닉·이 핸들러가 공유한다
#: (사장님 2026-11-25 "생산 · 시공 · 관리자만": ADMIN · 시공팀 STAFF/MANAGER · 생산팀 파트 계정 · 반장(자기 공장 줄);
#: 출고 · CS · 영업 · 다른 팀 MANAGER · 파트도 반장도 아닌 생산팀 · VIEWER deny — 판정 = 문지기 ``packing_access.can_write_packing``).
PACKING_WRITE_POLICY_ID = "PACKING_WRITE"


class _PackingGateError(Exception):
    """출발 보고 전제(전 항목 체크) 위반 — mutation 내부에서 raise, 호출부가 400 으로 매핑."""


class _PackingNoChange(Exception):
    """공장 꼴 — 이미 산 상차 완료 · 이미 한 출발 보고를 다시 보냄(그 밖에 바꾼 것 없음). 되감고 지금 자료로 200 — 쓰기 · 버전 ·
    영수증 · 이벤트 · 감사 줄 0."""

    def __init__(self, data: dict[str, Any]) -> None:
        super().__init__("no change")
        self.data = data

# 누락 신고 사유 화이트리스트(허용 값 외 요청은 400). None/"" 는 해제로 취급.
_ALLOWED_ISSUES = frozenset({"missing", "damaged", "short"})


def _can_edit_packing(user: Any) -> bool:
    """출고 패킹 체크리스트를 열(GET) 수 있는 사용자인지 — ``packing_access.can_view_packing`` 한 곳.

    쓰기 정책(``PACKING_WRITE`` 문지기 ``can_write_packing``)이 받는 사람은 모두 읽는다(생산팀 파트 계정 · 반장 포함). 거기에
    예전 읽기 문이 열어 주던 출고 · CS(회계) · 영업 · 시공 팀 직원 · 매니저 · 조회 전용(VIEWER)은 보기만 그대로 두고, 팀과 상관없이 켜진
    MANAGER 도 보기만 연다(2026-11-25).
    """
    return can_view_packing(user)


def _packing_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """출고 패킹 read/write 권한 데코레이터(모듈 로컬 — 통합 후보).

    로그인 세션이 없으면 401, 권한 팀이 아니면 403 JSON을 반환한다.
    """

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "error": "로그인이 필요합니다."}), 401
        if not _can_edit_packing(user):
            return jsonify({"success": False, "error": PACKING_DENIED_MESSAGE}), 403
        return f(*args, **kwargs)

    return wrapped


def _load_packing_items(sd: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """저장된 패킹 items를 반환한다. 없으면 파생(저장 안 함).

    Returns:
        ``(items, persisted)`` — persisted가 ``False``면 파생 결과.
    """
    shipment = sd.get("shipment")
    if isinstance(shipment, dict):
        packing = shipment.get("packing")
        if isinstance(packing, dict) and isinstance(packing.get("items"), list):
            return packing["items"], True
    return _derive_packing_items(sd), False


def _packing_payload(
    items: list[dict[str, Any]],
    persisted: bool,
    departed_at: str | None = None,
    departed_by_name: str | None = None,
    can_check: list[int] | None = None,
) -> dict[str, Any]:
    """API 응답 data 블록을 구성한다(출발 보고 상태 departed_* 포함).

    ``can_check`` = 이 사람이 체크할 수 있는 공장들(``packing_access.single_factory_can_check`` — 공장 꼴 응답과 같은 뜻). 빈 목록이면
    화면(``foms-packing.js``)이 보기만 꼴(체크칸 꺼짐 · 누락 신고 · 줄 더하기 없음 · 출발 보고 꺼짐)으로 그린다.
    """
    checked = sum(1 for it in items if isinstance(it, dict) and it.get("checked"))
    issues = sum(1 for it in items if isinstance(it, dict) and it.get("issue"))
    return {
        "items": items,
        "checked_count": checked,
        "issues_count": issues,
        "total": len(items),
        "persisted": persisted,
        "departed_at": departed_at,
        "departed_by_name": departed_by_name,
        "can_check": list(can_check or []),
    }


_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _for_day(order: Any, data: dict[str, Any]) -> dict[str, Any]:
    """``?date=`` 가 있으면 그날 시공 품목 줄만 보낸다(사장님 2026-12-11 '패킹 목록 창도 그날 것만').

    저장은 늘 전체 목록에 하고(체크는 줄 열쇠로 찾는다) 응답 목록과 숫자만 그날 것으로 줄인다. 공장 꼴은 도면 장 단위라 그대로.
    """
    day = str(request.args.get("date") or "")
    rows = data.get("items")
    if not _DAY.match(day) or not isinstance(rows, list) or data.get("layout") == pf.LAYOUT_FACTORY:
        return data
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    kept = day_rows(sd, rows, visible_items_for_dates(order, target_date=day))
    if len(kept) == len(rows):
        return data
    return {**data, **_packing_payload(kept, data.get("persisted", False), data.get("departed_at"),
                                       data.get("departed_by_name"), data.get("can_check"))}


@erp_shipment_bp.route("/api/erp/shipment/packing/<int:order_id>", methods=["GET"])
@_packing_edit_required
def api_shipment_packing_get(order_id: int):
    """출고 패킹 체크리스트 조회(없으면 items[]에서 파생, 저장하지 않음)."""
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return jsonify({"success": True, "data": _for_day(order, _read_payload(sd))})


def _read_payload(sd: dict[str, Any]) -> dict[str, Any]:
    """응답 data — 공장 꼴이면 공장 묶음(packing_factory, 이 요청이 이미 읽은 사용자로 공장 몫), 아니면 지금 꼴 그대로(칸 · 쿼리 그대로)."""
    user = get_request_user(session.get("user_id"))
    if pf.is_factory_layout(sd):
        return pf.factory_payload(sd, packing_factories(user))
    items, persisted = _load_packing_items(sd)
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    packing = shipment.get("packing") if isinstance(shipment, dict) else None
    departed_at = packing.get("departed_at") if isinstance(packing, dict) else None
    departed_by_name = packing.get("departed_by_name") if isinstance(packing, dict) else None
    return _packing_payload(items, persisted, departed_at, departed_by_name, single_factory_can_check(user))


def _mutation_hashes(
    order_id: int, updates: Any, add: Any, departed_flag: bool, loaded: Optional[int] = None
) -> tuple[str, str]:
    """(scope_hash, request_hash) — receipt 저장·same-key/different-hash 감지용 sha256(loaded 는 있을 때만 — 지금 요청의 해시 그대로)."""
    scope = hashlib.sha256(f"{PACKING_WRITE_POLICY_ID}:{order_id}".encode()).hexdigest()
    body: dict[str, Any] = {"updates": updates, "add": add, "departed": departed_flag}
    if loaded is not None:
        body["loaded"] = loaded
    request_payload = json.dumps(
        body,
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return scope, hashlib.sha256(request_payload.encode()).hexdigest()


@erp_shipment_bp.route("/api/erp/shipment/packing/<int:order_id>", methods=["POST"])
def api_shipment_packing_save(order_id: int):
    """패킹 제출을 정본 command 로 원자 기록한다(REV-00 one-tx).

    packing 갱신(체크/항목 추가/출발 보고)을 REV-00 :func:`execute_order_mutation` 경유로
    §2.1 policy(``PACKING_WRITE``) + If-Match(mutation_version 낙관 잠금) + version bump +
    idempotency receipt + OrderEvent 를 **한 transaction** 에 묶는다. 같은 ``Idempotency-Key``
    재요청은 replay(중복 제출 0)로 수렴한다.

    Body: ``{updates?, add?, departed?, loaded?, order_id?}``(``loaded`` = 공장 상차 완료 1 · 2, 공장 꼴 주문만 — add 에 ``factory`` 선택 ·
    ``order_id`` = 화면이 보고 누른 줄의 주문). 이 주문의 것이 아닌 줄은 아무것도 쓰지 않고 409 ``PACKING_ROW_NOT_HERE``.
    optional 헤더 ``If-Match``·``Idempotency-Key``. 남의 공장 줄 · 1공장 줄(2공장 생산팀 계정)은 403 ``PACKING_FACTORY_FORBIDDEN``.
    반환: ``{success, data:{...packing payload, mutation_receipt}}`` + ``Cache-Control: no-store``.
    """
    db: Session = get_db()

    # 1) §2.1 canonical 권한 — PACKING_WRITE. AUTH-01 before_request 가드가 꺼진 컨텍스트
    #    (TESTING 등)에서도 payload 파싱 전에 항상 enforce 한다(우회 차단).
    user = get_user_by_id(session.get("user_id"))
    decision = evaluate_policy(POLICY_REGISTRY[PACKING_WRITE_POLICY_ID], user)
    if not decision.allowed:
        return jsonify({
            "success": False,
            "data": None,
            "error": decision.reason,
            "message": decision.reason,
            "code": decision.code,
        }), decision.status

    # 2) payload 검증(기존 계약 유지).
    payload = request.get_json(silent=True) or {}
    updates = payload.get("updates")
    add = payload.get("add")
    departed_flag = bool(payload.get("departed"))
    try:
        loaded = normalize_factory(payload.get("loaded"))
    except ValueError:
        return jsonify({"success": False, "data": {"code": "BAD_REQUEST"}, "error": "공장 값이 올바르지 않아요."}), 400
    if updates is None and add is None and not departed_flag and loaded is None:
        return jsonify({"success": False, "error": "updates·add·departed 중 하나가 필요합니다."}), 400
    if updates is not None and not isinstance(updates, list):
        return jsonify({"success": False, "error": "updates는 배열이어야 합니다."}), 400
    if add is not None and not isinstance(add, dict):
        return jsonify({"success": False, "error": "add는 객체여야 합니다."}), 400

    # 누락 사유(issue) 화이트리스트 검증(허용: missing/damaged/short, 또는 해제용 null/"").
    for upd in updates or []:
        if isinstance(upd, dict) and "issue" in upd:
            issue_val = upd.get("issue")
            if issue_val not in (None, "") and issue_val not in _ALLOWED_ISSUES:
                return jsonify({"success": False, "error": "허용되지 않은 issue 값입니다."}), 400

    add_label = ""
    add_qty = 1
    if add is not None:
        add_label = str(add.get("label") or "").strip()
        if not add_label:
            return jsonify({"success": False, "error": "추가 항목 label이 필요합니다."}), 400
        try:
            add_qty = int(add.get("qty") or 1)
        except (TypeError, ValueError):
            add_qty = 1
        if add_qty <= 0:
            add_qty = 1

    # 화면이 보고 누른 줄의 주문(order_id)이 이 주소의 주문과 다르면 받지 않는다 — '철물' 같은 줄은 열쇠가 주문마다 같아 열쇠로는 못 가린다.
    # 배포 전에 연 화면은 이 칸을 보내지 않는다(그대로 받는다).
    if str(payload.get("order_id") or order_id) != str(order_id):
        return jsonify({"success": False, "data": {"code": pf.ROW_NOT_HERE}, "error": pf.ROW_NOT_HERE_MESSAGE, "code": pf.ROW_NOT_HERE}), 409

    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404

    # 3) optional If-Match(mutation_version) — 형식 오류는 삼키지 않고 400.
    if_match_raw = (request.headers.get("If-Match") or "").strip().strip('"')
    expected_versions: Optional[Mapping[int, int]] = None
    if if_match_raw:
        try:
            expected_versions = {order_id: int(if_match_raw)}
        except ValueError:
            return jsonify({"success": False, "error": "If-Match 형식이 올바르지 않습니다."}), 400
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    user_id = getattr(user, "id", None)
    by_name = (getattr(user, "name", None) or getattr(user, "username", None) or "").strip()
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    scope_hash, request_hash = _mutation_hashes(order_id, updates, add, departed_flag, loaded)
    captured: dict[str, Any] = {}
    mine = packing_factories(user)

    def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
        """row lock 아래에서 packing JSONB 갱신 + OrderEvent parity(다른 축 불변)."""
        o = orders[0]
        sd = copy.deepcopy(o.structured_data if isinstance(o.structured_data, dict) else {})
        if pf.is_factory_layout(sd):
            return _mutate_factory(sess, o, sd)
        if loaded is not None:
            raise pf.PackingRefusal(400, "BAD_REQUEST", "공장마다 상차하는 주문이 아니에요. 화면을 다시 열어 주세요.")
        pf.require_first_factory(mine)  # 1공장뿐인 주문 = 모든 줄이 1공장 몫(2공장 생산팀 계정은 못 씀)
        shipment = sd.get("shipment")
        if not isinstance(shipment, dict):
            shipment = {}
            sd["shipment"] = shipment
        packing = shipment.get("packing")
        if not isinstance(packing, dict) or not isinstance(packing.get("items"), list):
            packing = {"items": _derive_packing_items(sd), "updated_at": None}
            shipment["packing"] = packing
        items = packing["items"]
        by_key = {it.get("key"): it for it in items if isinstance(it, dict)}

        for upd in updates or []:
            if not isinstance(upd, dict):
                continue
            row = by_key.get(upd.get("key"))
            if row is None:
                raise pf.row_not_here()
            # checked 와 issue 는 독립 필드 — 있는 키만 갱신(부분 업데이트로 서로 덮어쓰지 않음).
            if "checked" in upd:
                checked = bool(upd.get("checked"))
                row["checked"] = checked
                row["at"] = now_iso if checked else None
                row["by_name"] = by_name if checked else None
            if "issue" in upd:
                issue_val = upd.get("issue")
                if issue_val in (None, ""):
                    row["issue"] = None
                    row["issue_at"] = None
                    row["issue_by_name"] = None
                else:
                    row["issue"] = issue_val
                    row["issue_at"] = now_iso
                    row["issue_by_name"] = by_name

        if add_label:
            new_key = f"custom_{int(datetime.datetime.now().timestamp() * 1000)}_{len(items)}"
            items.append(
                {
                    "key": new_key,
                    "label": add_label,
                    "qty": add_qty,
                    "checked": False,
                    "at": None,
                    "by_name": None,
                    "issue": None,
                }
            )

        packing["updated_at"] = now_iso
        checked_count = sum(1 for it in items if it.get("checked"))
        issues_count = sum(1 for it in items if it.get("issue"))
        total = len(items)

        event_type = "PACKING_UPDATED"
        if departed_flag:
            # 서버 게이트: 전 항목 체크 없이는 출발 보고 불가(클라 disabled 우회 차단).
            # lock 아래에서 판정 → 호출부가 rollback 후 400(상태 미저장).
            if total == 0 or checked_count < total:
                raise _PackingGateError("전 항목 체크 후 출발 보고")
            # 멱등: 이미 departed여도 타임스탬프·담당을 재기록(재보고=갱신).
            packing["departed_at"] = now_iso
            packing["departed_by_name"] = by_name
            event_type = "PACKING_DEPARTED"

        o.structured_data = sd
        flag_modified(o, "structured_data")
        sess.add(
            OrderEvent(
                order_id=o.id,
                event_type=event_type,
                payload={
                    "checked_count": checked_count,
                    "total": total,
                    "issues_count": issues_count,
                },
                created_by_user_id=user_id,
            )
        )
        captured["items"] = items
        captured["departed_at"] = packing.get("departed_at")
        captured["departed_by_name"] = packing.get("departed_by_name")
        return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

    def _mutate_factory(sess: Session, o: Order, sd: dict[str, Any]) -> Mapping[int, List[str]]:
        """공장 꼴(2공장 장이 섞인 주문) — 같은 한 tx 안에서 packing_factory 규칙으로 쓰고 이벤트 하나."""
        stored = pf.stored_packing(sd)
        result = pf.apply_factory_write(
            sd, updates=updates, loaded=loaded, departed=departed_flag, mine=mine,
            add={"label": add_label, "qty": add_qty, "factory": (add or {}).get("factory")} if add_label else None,
            by_name=by_name, user_id=user_id, now_iso=now_iso,
            new_key=f"custom_{int(datetime.datetime.now().timestamp() * 1000)}_{len(stored['items']) if stored else 0}",
        )
        if not result["changed"]:
            raise _PackingNoChange(pf.factory_payload(o.structured_data if isinstance(o.structured_data, dict) else {}, mine))
        data = pf.factory_payload(sd, mine)
        o.structured_data = sd
        flag_modified(o, "structured_data")
        event_payload = {"checked_count": data["checked_count"], "total": data["total"],
                         "issues_count": data["issues_count"], "layout": pf.LAYOUT_FACTORY}
        event_payload.update({k: result[k] for k in ("factory", "factories") if k in result})
        sess.add(OrderEvent(order_id=o.id, event_type=result["event_type"], payload=event_payload,
                            created_by_user_id=user_id))
        captured["data"] = data
        return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

    # 4) REV-00 one-tx: policy(위)+If-Match+FOR UPDATE+version bump+idempotency+receipt+event.
    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=user_id,
            policy_id=PACKING_WRITE_POLICY_ID,
            order_ids=[order_id],
            expected_versions=expected_versions,
            idempotency_key=idempotency_key,
            scope_hash=scope_hash,
            request_hash=request_hash,
            mutation=_mutate,
        )
        packing_context = order_audit_context(order)
        log_access(
            describe_order_action(order_id=order_id, action="SHIPMENT_PACKING_SAVED",
                                  **packing_context),
            getattr(user, "id", None),
            auto_commit=False,
            action="SHIPMENT_PACKING_SAVED", target_type="order", target_id=int(order_id),
            detail=packing_context,
        )
        db.commit()
    except _PackingGateError as gate:
        db.rollback()
        return jsonify({"success": False, "error": str(gate)}), 400
    except _PackingNoChange as same:
        db.rollback()
        resp = jsonify({"success": True, "data": {**same.data, "mutation_receipt": None}})
        resp.headers["Cache-Control"] = "no-store"
        return resp
    except pf.PackingRefusal as refusal:
        db.rollback()
        return jsonify({"success": False, "data": {"code": refusal.code, **refusal.extra}, "error": refusal.message,
                        "code": refusal.code}), refusal.status
    except RevisionError as rev:
        db.rollback()
        return jsonify({"success": False, "error": str(rev), "code": rev.error_code}), rev.status_code
    except Exception as exc:  # noqa: BLE001 - 상위에서 롤백 후 500 반환
        db.rollback()
        logger.exception("[SHIPMENT_PACKING] save error: %s", exc)
        return jsonify({"success": False, "error": "패킹 내용을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500

    if outcome.replayed:  # same-key replay: 저장된 write 를 재조회해 응답 재구성(중복 제출 0).
        fresh = db.query(Order).filter(Order.id == order_id).first()
        sd = fresh.structured_data if isinstance(fresh.structured_data, dict) else {}
        if pf.is_factory_layout(sd):
            data = pf.factory_payload(sd, mine)
        else:
            items, _ = _load_packing_items(sd)
            packing = (sd.get("shipment") or {}).get("packing") or {}
            data = _packing_payload(
                items, True, packing.get("departed_at"), packing.get("departed_by_name"), single_factory_can_check(user)
            )
    elif "data" in captured:
        data = captured["data"]
    else:
        data = _packing_payload(
            captured["items"], True, captured.get("departed_at"), captured.get("departed_by_name"),
            single_factory_can_check(user),
        )
    data = _for_day(order, data)
    data["mutation_receipt"] = outcome.read_receipt_id

    resp = jsonify({"success": True, "data": data})
    for header, value in outcome.headers.items():
        resp.headers[header] = value
    return resp
