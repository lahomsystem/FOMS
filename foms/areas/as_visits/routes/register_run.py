"""AS 접수를 받아 주문 문서에 적는다."""

import copy
import datetime
import uuid
from typing import Any, Dict, List, Optional

from flask import jsonify
from sqlalchemy.orm.attributes import flag_modified

from foms.api.erp_orders_structured import _finalize_draft_state
from foms.areas.as_visits.routes.answers import (
    _as_error_response,
    _idempotency_key,
    _load_active_order,
    _run_sd_mutation,
)
from foms.areas.as_visits.schemas.policies import POLICY_AS_REREGISTER
from foms.areas.as_visits.service.assignees import build_history_line, last_assigned_names
from foms.areas.as_visits.service.billing import (
    _coerce_billing_amount,
    _coerce_billing_type,
    _default_as_billing,
    _prior_cycle_billing_sealed,
)
from foms.areas.as_visits.service.content import sanitize_as_content_html
from foms.areas.as_visits.service.cycle_register import register_as_cycle, register_workers_plan
from foms.areas.as_visits.service.cycle_view import current_cycle_ordinal
from foms.areas.as_visits.service.fault import set_fault
from foms.areas.as_visits.service.log import (
    append_client_log,
    append_system_log,
    current_reception_entry,
    migrate_legacy_into_log,
)
from foms.areas.as_visits.service.log_edit import _clean_as_log_text, _guard_as_log_raw_size
from foms.areas.as_visits.service.receipts import _request_hash, _scope_hash
from foms.areas.as_visits.service.save import (
    _audit_as,
    _invalidate_drawing_dashboards,
    _invalidate_shipment_asrec_caches,
    _open_drawing_round_on_register,
)
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status
from foms.areas.as_visits.service.upload_anchor import (
    bind_reception_attachments,
    carry_over_reception_attachments,
    promote_parked_as_attachments,
)
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.construction.undo import capture
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.erp_utils import ensure_path
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders.as_drawing import (
    SOURCE_AS_REQUEST,
    STATUS_WAITING,
    current_round as current_drawing_round,
    is_as_drawing_stage,
    round_no as drawing_round_no,
    round_view as drawing_round_view,
)
from foms.services.orders.as_drawing_notify import enqueue_as_drawing_push, notify_as_drawing
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.structured_diff import diff_structured
from foms.services.shipment.item_workers import clean_names, order_names, pop_item_workers
from foms.services.shipment.main_installers import main_names
from models import Order


def _undo_before(order_id, data, construction):
    """시공 탭에서 한 접수면 [AS 접수 취소]에 쓸 앞 값을 떠 둔다. 반환 ``(order, before)`` 또는 ``(None, None)``."""
    if not construction and data.get("source_screen") != "erp_construction_dashboard":
        return None, None
    order = get_db().get(Order, order_id)
    return (order, capture(get_db(), order)) if order is not None else (None, None)


def _names_to_notify(old_sd: Dict[str, Any], new_sd: Dict[str, Any], picked: List[str]) -> List[str]:
    """접수 뒤 배정 알림을 받을 이름 — 새 건에서 고른 기사는 지금 시공자와 같은 분이어도 받는다(사장님 2026-12-23).

    ``picked`` 는 새 건 접수 창에서 고른 이름이다. 시공이 남은 단계라 차수에 안 적힌 이름은 뺀다(AS 기사로 안 정해졌다).
    그 밖(다시 접수 · 현장 접수)은 시공자 칸에 새로 들어간 이름만.
    """
    assigned = last_assigned_names(current_cycle(new_sd)) if picked else []
    if assigned:
        return assigned
    return added_names(order_names(old_sd), order_names(new_sd))


def drawing_request_round(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """접수 요청의 ``drawing_request`` 를 차수 사양으로 바꾼다(없거나 형식이 다르면 None)."""
    req = data.get("drawing_request") if isinstance(data, dict) else None
    if not isinstance(req, dict):
        return None
    return {
        "source": SOURCE_AS_REQUEST,
        "status": STATUS_WAITING,
        "memo": str(req.get("memo") or "").strip()[:2000],   # 여러 줄(설계서 §4.4 2판)
        "registered_as": False,
    }


def register_as_from_payload(order_id, data, user_id, *, drawing_round=None,
                              actor_label=None, system_text="AS 접수됨", reception_extra=None,
                              keep_workers=False, undo_hook=None):
    """AS 접수 본체 — 접수 API 와 도면팀 AS 도면 시작(``/drawing/as/start``)이 같이 부른다.

    권한은 부르는 쪽이 먼저 판정한다(접수 API = ``erp_construction_edit_required``, AS 도면 시작 =
    도면팀 정책). ``drawing_round`` 가 있으면 접수와 **같은 mutation** 안에서 AS 도면 차수를 연다 —
    접수만 되고 차수가 빠지는 반쪽 상태가 생기지 않는다.

    Args:
        order_id: 대상 주문.
        data: 접수 요청 본문(``as_content``·``billing_type``·``source_screen`` …).
        user_id: 접수자 id.
        drawing_round: ``{"source", "status", "memo", "registered_as"}`` 또는 None.
        actor_label: 접수 줄 ``by`` 에 남길 이름(없으면 접수자 이름). 협력사 접수는 "이름 (협력사)".
        system_text: 접수 "사실" 시스템 줄 글(협력사 접수는 "AS 접수됨 (협력사)").
        reception_extra: 새로 쌓는 접수 줄에 더할 칸(협력사 완공 사진 ``ref_attachment_ids`` 만 쓴다).
            설계서 docs/specs/2026-11-13-partner-as-intake-edit-push_SPEC.md §4.
        keep_workers: 새 건 접수에서도 시공자 칸을 비우지 않는다(시공팀 접수 — 접수 앞에서 시공을 끝내 완료로
            닫은 주문의 시공자 이름을 남긴다. :func:`clears_workers_on_register` 의 ``keep``).
        undo_hook: 새 건일 때 접수와 같은 거래에서 부르는 ``hook(sd)``(시공 탭 [AS 접수 취소] 기록).

    Returns:
        Flask 응답(라우트가 그대로 돌려준다).
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    as_stage = is_as_drawing_stage(order)
    try:
        # 파싱 전 원문 크기 선가드. register 는 자체 sanitize 가 먼저라 _clean_as_log_text
        # 안의 선가드만으로는 거대 페이로드가 이미 한 번 파싱된 뒤다.
        _guard_as_log_raw_size(data.get("as_content"))
        as_content = sanitize_as_content_html(data.get("as_content"))
        if as_content:
            # 접수 원문도 reception 로그가 되므로 quick-add와 같은 본문 캡을 지나야 한다
            # (안 그러면 register가 AS_LOG_TEXT_MAX 우회로가 된다). 빈 값은 register 계약상 허용.
            as_content = _clean_as_log_text(as_content)
        billing_type = _coerce_billing_type(data.get("billing_type") or "free")
        billing_amount = (
            _coerce_billing_amount(data.get("amount")) if billing_type == "paid" else None
        )
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400
    source_screen = str(data.get("source_screen") or "").strip()
    # 재발 표식: "같은 하자가 또 났다"는 접수자 판단. 새 cycle core 에만 봉인한다
    # (열린 건 재접수는 같은 건의 기록 갱신이라 재발 대상이 아니다 — 아래 분기 참조).
    recurrence = bool(data.get("recurrence"))
    # 사무실 접수 창에서 고른 AS 기사(선택) — 고르면 시공자 칸을 비우는 대신 이름을 넣는다. 기사 폰 접수 창은 안 보낸다.
    as_worker_names = clean_names(data.get("as_worker_names"))
    # 시공 잘못 표시: 접수자가 "시공자 잘못으로 난 AS"라고 적은 것. 새 건에만 남기고(재발과 같은 규칙),
    # 열린 건 재접수에는 쓰지 않는다. 나중에 AS 탭 · 정산 화면에서 api_as_fault 로 바꿀 수 있다.
    installer_fault = data.get("installer_fault") is True
    shipping = str(data.get("shipping_scheduled_date") or "").strip() or None
    if shipping:
        try:
            # 지방주문 AS 재상차 상차일. 재접수 분기는 register_as_cycle 을 타지 않으므로
            # 여기서 걸러 두 경로가 같은 검증을 받게 한다. 상태코드는 409 — 이 필드의 형식
            # 오류는 양측 공통으로 409였고 test_as_received_date_kst 가 핀으로 고정한다
            # (본 파일의 일반 규칙 "검증 실패=400"의 기존 계약 예외).
            datetime.datetime.strptime(shipping, "%Y-%m-%d")
        except ValueError:
            return jsonify({
                "success": False, "message": "상차일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}), 409

    user = get_user_by_id(user_id)
    today = get_today_kst().strftime("%Y-%m-%d")
    old_sd = copy.deepcopy(order.structured_data or {})
    # meta['finalized_at']로 JSONB에 남는 값 — naive 타임스탬프는 UTC 규약(전역 규약 2).
    now = now_utc_naive()

    # /add draft 주문은 structured PUT 없이 AS 모달만 완료하므로 draft meta 를 먼저 정리한다
    # (남으면 Order.active_filter 에서 제외돼 AS 탭에 안 보임). 이후 register 의 projection 이
    # order.status 를 AS_RECEIVED overlay 로 최종 확정한다(finalize 의 stage 배정을 덮어씀).

    draft_cleared = _finalize_draft_state(order, order.structured_data, now, old_sd)
    if draft_cleared:
        flag_modified(order, "structured_data")

    # AS-FRESH-01 T3: 접수 모달이 올린 첨부를 접수 기록에 결합하려면 항목 id 가 필요하다.
    # append 를 건너뛴 무편집 재접수에서도 **기존 항목 id** 를 돌려줘야 그 파일이 고아가 되지 않는다.
    captured_register: Dict[str, Any] = {}

    # AUDIT-GAP-01: 이번 접수 저장 1회를 묶는 원장 id. 아래 _audit_as 의
    # detail['change_set'] 과 **같은 값**이어야 관리자 감사 화면이 헤더와 항목을 잇는다
    # (foms/web/admin/audit.py 의 detail->>'change_set' 조인).
    change_set_id = str(uuid.uuid4())

    def _record_as_ledger(before_sd: Dict[str, Any], after_sd: Dict[str, Any]) -> None:
        """접수 저장의 화이트리스트 변경을 ``order_field_changes`` 원장에 싣는다.

        경로를 손으로 적지 않고 :func:`diff_structured` 엔진에 맡긴다 — 손으로 적으면
        화이트리스트(``SCALAR_PATHS``)와 어긋나 원장이 감사 화면과 다른 말을 한다.
        ``max_changes=-1`` 은 상한 없는 전량(화면 40건 상한은 표를 읽기 위한 것이지 기록을
        줄이기 위한 것이 아니다). 변경이 없으면 행을 만들지 않는다.

        ``db`` 는 :func:`execute_order_mutation` 이 mutation 에 넘기는 세션과 **같은 객체**라
        (revision.py: ``mutation(session, locked)``) 이 쓰기는 sd 쓰기와 같은 tx·같은 row lock
        안이다. 호출은 전부 mutation **안**에서만 한다(호출부 주석 참조).

        Args:
            before_sd: 쓰기 **전** structured_data 사본.
            after_sd: 쓰기 후 structured_data(또는 저장될 모습을 투영한 사본).
        """
        changes = diff_structured(before_sd, after_sd, max_changes=-1).changes
        if not changes:
            return
        record_field_changes(
            db, changes, order_id=order_id, actor_user_id=user_id,
            change_set_id=change_set_id,
        )

    def _register_ledger_after(sd: Dict[str, Any]) -> Dict[str, Any]:
        """새 건 접수에서 **서비스가 hook 뒤에 쓸** 값을 투영한 비교용 사본.

        :func:`register_as_cycle` 의 apply 는 sd_hook 이 돈 **뒤**에
        ``shipment['as_content']`` (와 시공자)를 쓴다 — 이 순서는 legacy 영구화 계약이라
        바꿀 수 없다(``as_cycle_service._run_as_command`` docstring). 그래서 hook 안에서 실제
        sd 만 비교하면 접수 본문 변경이 통째로 안 보인다. 투영값은 이 라우트가 서비스에 넘긴
        값 **그대로**이고, 실제 저장 sd 는 건드리지 않는다 — 여기서 미리 쓰면 위
        ``already_logged`` 판정(직전 저장 본문과의 비교)이 무너진다.

        서비스가 자체 파생으로 쓰는 값(``_apply_classification_projection`` 의
        ``as_pending``·``sales_delivery`` 초기화)은 **투영하지 않는다** — 라우트가 모르는
        규칙을 흉내 내면 서비스가 바뀌는 날 원장이 거짓말을 한다(없는 기록보다 나쁘다).

        Args:
            sd: hook 이 부수 기록까지 마친 잠긴 sd 사본.

        Returns:
            비교 전용 사본(저장되지 않는다).
        """
        projected = copy.deepcopy(sd)
        shipment = ensure_path(projected, "shipment")
        shipment["as_content"] = as_content
        # 서비스가 새 건 접수에서 시공자 칸을 비우거나 고른 AS 기사로 바꾸는 규칙 그대로(같은 함수) — 원장에 "시공 인원: 누구 → 비움 · 이름" 이 남는다.
        planned_workers = register_workers_plan(order, shipment, keep=keep_workers, names=as_worker_names)
        if planned_workers is not None:
            shipment["construction_workers"] = planned_workers
            pop_item_workers(shipment)  # 품목마다 나눈 주문은 품목 칸도 같이 비운다(같은 규칙 — 제품별 시공자 §5.4)
        return projected

    def _register_side_records(sd: Dict[str, Any], *, new_cycle: bool) -> None:
        """cycle 전이와 같은 sd 사본에 접수 기록(reception·system·billing 시드)을 남긴다.

        Args:
            sd: 잠긴 row 의 structured_data 사본.
            new_cycle: 새 AS 건(cycle)으로 접수하는가. 열린 건 재접수면 False —
                비용 판정 재시드 여부가 이 값 하나로 갈린다(아래 billing 블록).
        """
        shipment = ensure_path(sd, "shipment")
        # 덮어쓰기 전에 이전 원문을 legacy로 굳힌다. append_client_log도 같은 마이그레이션을
        # 하지만 그건 원문이 **있을 때만** 돈다 — 빈 원문 재접수는 append가 없어 register 의
        # as_content 덮어쓰기가 이전 기록을 보존 없이 지웠다(멱등: 이미 as_log가 있으면 no-op).
        migrate_legacy_into_log(sd)
        # 재접수 모달은 기존 as_content 를 프리필한다(erp-order-shared.js) — 무편집 제출이면
        # 같은 본문이 그대로 돌아온다. 그 본문은 직전 reception 또는 방금 굳힌 legacy 로 이미
        # 로그에 있으므로 append 하면 append-only 리스트에 영구 중복이 남는다. "as_content 가
        # 그대로 + 같은 본문이 로그에 이미 존재" 둘 다일 때만 건너뛴다. 접수 "사실"은 아래
        # system 이벤트가 계속 남긴다.
        same_text_ids = [
            str(e.get("id") or "")
            for e in (shipment.get("as_log") or [])
            if isinstance(e, dict) and e.get("text") == as_content and e.get("id")
        ]
        already_logged = bool(as_content) and as_content == shipment.get("as_content") and bool(
            same_text_ids
        )
        # 열린 건 재접수는 새 접수 항목을 쌓는다(타임라인 계약). 그 전 접수 항목에 붙은
        # 첨부는 새 항목으로 옮겨야 한다 — 안 그러면 "수정하면 사진이 사라진다"(운영 #5736).
        prior_reception = None if new_cycle else current_reception_entry(sd)
        if prior_reception is not None:
            captured_register["prior_reception_log_id"] = str(prior_reception.get("id") or "")
        if as_content and not already_logged:
            entry = append_client_log(
                sd, log_type="reception", text=as_content,
                by=(actor_label or (user.name if user else "")), by_id=(user.id if user else None))
            if reception_extra:
                entry.update(reception_extra)
            captured_register["reception_log_id"] = entry["id"]
        elif same_text_ids:
            # 무편집 재접수: 방금 올린 첨부는 직전 동일 본문 항목에 붙인다.
            captured_register["reception_log_id"] = same_text_ids[-1]
        # 접수 원문(수기 reception)과 별개로 접수 "사실"을 이벤트로 남긴다 — 원문 없이
        # 접수만 하는 흐름에서도 타임라인 첫 줄이 비지 않는다.
        append_system_log(sd, text=system_text)
        # billing 시드 규칙(S4). as_billing 은 주문당 1슬롯이라 무조건 덮으면 위 경고대로
        # 확정된 유상 금액이 free/미확정으로 되돌아간다. 세 경우를 갈라 처리한다:
        #  * 판정이 아직 없다: 그대로 시드(종전 "최초 접수" 동작).
        #  * 열린 건 재접수(new_cycle=False): 같은 AS 건의 기록 갱신이므로 **잠금 유지**
        #    — 기존 판정에 손대지 않는다(지방 재상차 회귀 방지, 종전 동작 그대로).
        #  * 새 건 접수 + **직전 건 판정이 봉인됨**: 이번 접수에서 고른 판정으로 재시드.
        #    덮어도 지난 건 근거는 그 cycle 의 billing_snapshot 에 남는다. 봉인이 없는
        #    레거시 주문은 잠금을 유지한다(_prior_cycle_billing_sealed docstring 참조).
        # 확정·전환은 계속 전용 API 소관(스펙 §3.2).
        reseed_billing = new_cycle and _prior_cycle_billing_sealed(sd)
        if reseed_billing or not isinstance(shipment.get("as_billing"), dict):
            billing = _default_as_billing()
            billing["type"] = billing_type
            billing["amount"] = billing_amount
            shipment["as_billing"] = billing
        rec_id = str(captured_register.get("reception_log_id") or "")
        if rec_id:
            carry_over_reception_attachments(
                db, order, captured_register.get("prior_reception_log_id") or "", rec_id,
            )
            promote_parked_as_attachments(
                db, order, sd, rec_id,
                deleted_by=(user.name if user else "") or "시스템",
            )
            # 화면이 접수 직전에 올린 사진(끝난 AS 뒤 다시 접수면 옛 접수 줄에 붙어 있다)을 새 줄로.
            bind_reception_attachments(
                db, order, rec_id, data.get("reception_attachment_ids"), user_id=user_id)
        if drawing_round is not None:
            captured_register["as_drawing"] = _open_drawing_round_on_register(
                sd, drawing_round, user, as_stage=as_stage)

    def _register_with_ledger(sd: Dict[str, Any]) -> None:
        """새 건 접수 hook: 부수 기록 + 변경 원장(같은 tx·같은 sd 사본).

        원장 쓰기가 REV-00 mutation **안**이어야 하는 이유 — 밖(서비스 호출이 반환한 뒤)에
        두면 두 경로에서 어긋난다: ① 같은 Idempotency-Key replay 는 mutation 을 아예 실행하지
        않고 저장된 응답만 돌려주고(revision.py ``_lookup_receipt`` → ``_replay``), ② receipt
        insert 의 IntegrityError backstop 은 ``session.rollback()`` 뒤 replay 를 반환한다. 두
        경우 모두 sd 는 그대로인데 바깥 쓰기만 살아남아 **유령 행**이 된다(regional.py 가
        먼저 내린 같은 판단). 안에서 쓰면 replay 는 애초에 도달하지 않고 rollback 은 함께 지운다.

        비교 기준(before)은 hook 진입 시점이다 — 그 앞에서 도는 것은 새 cycle 발급
        (``as_lifecycle``)뿐이고 그 경로는 원장 화이트리스트가 아니다.

        Args:
            sd: 잠긴 row 의 structured_data 사본.
        """
        before_sd = copy.deepcopy(sd)
        captured_register["new_cycle"] = True  # 같은 요청 재생이면 안 돈다 — 배정 알림이 두 번 안 가게
        _register_side_records(sd, new_cycle=True)
        if installer_fault:
            # hook 진입 시점에 새 건이 이미 발급돼 있어 current_cycle 이 그 건이다.
            set_fault(current_cycle(sd), True, by=user_id, at=now.isoformat())
        _record_as_ledger(before_sd, _register_ledger_after(sd))
        if undo_hook is not None:
            undo_hook(sd)

    def _apply_reregistration(sd: Dict[str, Any], locked: Order) -> None:
        """열린 cycle 이 있는 재접수: 새 cycle 없이 접수 기록만 갱신한다.

        지방주문 AS 재상차는 같은 AS 건을 다시 접수하는 정상 업무 흐름이라, 여기서 새 cycle
        을 열면 한 건이 두 건으로 갈라진다. 상태·cycle 은 그대로 두고 접수 원문·타임라인·
        상차일만 갱신한다(서비스의 "중복 open cycle 거부" 불변식은 유지 — 라우트가 중재).
        """
        if photos_only:  # 사진만 다시 올렸다 — 처음 적은 내용 · 접수일은 그대로(사장님 2026-12-23)
            append_system_log(sd, text="AS 사진을 다시 올렸습니다")
            locked.as_received_date = received_date
            return
        before_sd = copy.deepcopy(sd)  # AUDIT-GAP-01: 원장 비교 기준은 쓰기 **전**이다.
        # as_content 를 덮기 전에 먼저(legacy 영구화 순서 계약). 같은 건이므로 새 cycle
        # 아님 → 비용 판정 잠금 유지, recurrence 도 스탬프하지 않는다.
        _register_side_records(sd, new_cycle=False)
        shipment = ensure_path(sd, "shipment")
        shipment["as_content"] = as_content
        # 다시 접수는 시공자 칸을 건드리지 않는다 — 이미 정해 둔 AS 담당을 지우거나 접수한 사람 이름으로 덮지 않는다(2026-11-23).
        locked.as_received_date = today
        locked.as_completed_date = None
        if shipping:
            locked.shipping_scheduled_date = shipping
        # AUDIT-GAP-01: 원장 쓰기는 이 apply 안 = _run_sd_mutation 의 mutation 안이다
        # (바깥에 두면 replay·rollback backstop 에서 유령 행 — _register_with_ledger 주석).
        _record_as_ledger(before_sd, sd)

    open_cycle = current_cycle(order.structured_data or {})
    reregistering = open_cycle is not None and cycle_status(open_cycle) in (
        AS_RECEIVED, AS_IN_PROGRESS)
    photos_only = reregistering and not as_content and source_screen == "erp_construction_dashboard"
    received_date = (photos_only and str(order.as_received_date or "").strip()) or today
    try:
        if reregistering:
            _run_sd_mutation(
                db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_REREGISTER,
                command_id="AS_REREGISTER", apply=_apply_reregistration, body=data,
            )
        else:
            register_as_cycle(
                db, order_id=order_id, actor_user_id=user_id, as_content=as_content,
                shipping_scheduled_date=shipping, source_screen=source_screen or None,
                received_date=today, as_worker_names=as_worker_names,
                recurrence=recurrence,
                scope_hash=_scope_hash("AS_REGISTER", order_id), request_hash=_request_hash(data),
                idempotency_key=_idempotency_key(data),
                sd_hook=_register_with_ledger,
                keep_workers=keep_workers,
            )
    except Exception as exc:  # noqa: BLE001 — 계약 위반은 409, 그 외 500 으로 분기
        return _as_error_response(db, exc)

    _audit_as(order, "AS_RECEIVED", user_id, note=f"접수일 {received_date}",
              extra={"received_date": str(received_date), "change_set": change_set_id})
    opened_round = None
    drawing_notices: list = []
    if captured_register.get("as_drawing") == "opened":
        db.refresh(order)
        sd_now = order.structured_data if isinstance(order.structured_data, dict) else {}
        opened_round = current_drawing_round(sd_now)
        if opened_round is not None:
            drawing_notices = notify_as_drawing(
                db, order,
                "registered" if opened_round.get("registered_as") else "request",
                round_no=drawing_round_no(sd_now, opened_round), actor=user,
                text=str(opened_round.get("memo") or ""),
            )
    db.commit()
    enqueue_as_drawing_push(db, drawing_notices)   # 흐름 1 부탁은 도면 담당 폰에도(커밋 뒤)
    _invalidate_shipment_asrec_caches("api_as_register")
    if opened_round is not None:
        _invalidate_drawing_dashboards()
    db.refresh(order)
    # 접수 창에서 고른 AS 기사에게 배정 알림(주문 화면 저장과 같은 길, 커밋 뒤).
    picked = as_worker_names if captured_register.get("new_cycle") and not keep_workers else []
    notify_installer_assigned(db, order, _names_to_notify(old_sd, order.structured_data or {}, picked),
                              actor_user_id=user_id)

    shipment = (order.structured_data or {}).get("shipment") or {}
    # 현재 건 순번(1-기반, 0=건 없음)·새 건 여부. 프런트가 "2번째 AS 접수됨" 안내와
    # "기존 접수 내용을 갱신했습니다"를 이 두 값으로 가른다(투영 SSOT = as_cycle_view).
    cycle_no = current_cycle_ordinal(order.structured_data or {})
    return jsonify({
        "success": True,
        "message": "AS 접수가 등록되었습니다.",
        "cycle_no": cycle_no,
        "is_new_cycle": not reregistering,
        "as_received_date": received_date,
        "new_status": order.status,
        "shipping_scheduled_date": getattr(order, "shipping_scheduled_date", None) or "",
        "construction_workers": shipment.get("construction_workers") or [],
        # 실제로 적힌 AS 기사(시공이 남은 단계면 고른 이름을 안 적으니 빈 목록) · 본 시공자 — 화면이 새로 고침 없이 바꾼다.
        "as_worker_names": last_assigned_names(current_cycle(order.structured_data or {})),
        "as_main_names": main_names(order.structured_data or {}),
        "as_history_line": build_history_line(order.structured_data or {}),
        "as_drawing": captured_register.get("as_drawing"),
        "as_drawing_round": drawing_round_view(
            order.structured_data or {}, current_drawing_round(order.structured_data or {})),
        "draft_cleared": draft_cleared,
        "reception_log_id": captured_register.get("reception_log_id") or "",
        "mutation_version": getattr(order, "mutation_version", None),
    })
