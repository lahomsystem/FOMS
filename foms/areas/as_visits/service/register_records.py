"""AS 접수를 주문 문서에 적는다(접수 기록 · 비용 판정 · 사진 · 도면 차수)."""

from __future__ import annotations

import copy
from typing import Any, Dict, List

from foms.areas.as_visits.schemas.register import RegisterJob, RegisterOutcome
from foms.areas.as_visits.service.billing import _default_as_billing, _prior_cycle_billing_sealed
from foms.areas.as_visits.service.fault import set_fault
from foms.areas.as_visits.service.log import (
    append_client_log,
    append_system_log,
    current_reception_entry,
    migrate_legacy_into_log,
)
from foms.areas.as_visits.service.register_ledger import expected_after_register, record_changes
from foms.areas.as_visits.service.save import _open_drawing_round_on_register
from foms.areas.as_visits.service.status import current_cycle
from foms.areas.as_visits.service.upload_anchor import (
    bind_reception_attachments,
    carry_over_reception_attachments,
    promote_parked_as_attachments,
)
from foms.services.erp_utils import ensure_path
from models import Order


def write_new_cycle(job: RegisterJob, outcome: RegisterOutcome, sd: Dict[str, Any]) -> None:
    """새 건 접수 기록을 적는다. ``register_as_cycle`` 이 새 건을 만든 바로 뒤에 같은 거래에서 부른다."""
    before_sd = copy.deepcopy(sd)
    outcome.new_cycle = True
    _write_records(job, outcome, sd, new_cycle=True)
    if job.values.installer_fault:
        # 새 건이 이미 만들어져 있어 지금 건이 곧 이번 접수다.
        set_fault(current_cycle(sd), True, by=job.user_id, at=job.now.isoformat())
    record_changes(job, before_sd, expected_after_register(job, sd))
    if job.options.undo_hook is not None:
        job.options.undo_hook(sd)


def write_again(job: RegisterJob, outcome: RegisterOutcome, sd: Dict[str, Any], locked: Order) -> None:
    """열린 건에 다시 접수한다. 새 건을 만들지 않고 접수 내용 · 기록 · 상차일만 바꾼다.

    지방 주문을 다시 상차하는 접수는 같은 AS 건이라, 새 건을 만들면 한 건이 둘로 갈라진다. 이미 정한 AS 담당을
    지우지 않게 시공자 칸은 건드리지 않는다.
    """
    if job.photos_only:  # 처음 적은 내용과 접수일은 그대로 둔다
        append_system_log(sd, text="AS 사진을 다시 올렸습니다")
        locked.as_received_date = job.received_date
        return
    before_sd = copy.deepcopy(sd)
    # 접수 내용을 덮기 전에 적어야 옛 내용이 기록으로 남는다.
    _write_records(job, outcome, sd, new_cycle=False)
    ensure_path(sd, "shipment")["as_content"] = job.values.as_content
    locked.as_received_date = job.today
    locked.as_completed_date = None
    if job.values.shipping:
        locked.shipping_scheduled_date = job.values.shipping
    record_changes(job, before_sd, sd)


def _write_records(job: RegisterJob, outcome: RegisterOutcome, sd: Dict[str, Any], *, new_cycle: bool) -> None:
    """접수 기록 · 비용 판정 · 사진 · 도면 차수를 차례로 적는다. ``new_cycle`` 은 새 건으로 접수하는가."""
    shipment = ensure_path(sd, "shipment")
    # 내용 없이 다시 접수하면 새 접수 줄이 없으므로, 덮어쓰기 전에 옛 내용을 먼저 기록으로 옮긴다.
    migrate_legacy_into_log(sd)
    _write_reception(job, outcome, sd, new_cycle=new_cycle)
    # 내용 없이 접수해도 기록의 첫 줄이 비지 않게 접수했다는 사실을 따로 남긴다.
    append_system_log(sd, text=job.options.system_text)
    _seed_billing(job, sd, shipment, new_cycle=new_cycle)
    if outcome.reception_log_id:
        _attach_photos(job, outcome, sd)
    if job.options.drawing_round is not None:
        outcome.as_drawing = _open_drawing_round_on_register(
            sd, job.options.drawing_round, job.user, as_stage=job.as_stage)


def _write_reception(job: RegisterJob, outcome: RegisterOutcome, sd: Dict[str, Any], *, new_cycle: bool) -> None:
    """접수 내용을 기록 한 줄로 쌓고 그 번호를 남긴다.

    다시 접수하는 창에는 지난 내용이 미리 채워져 있다. 고치지 않고 보내면 같은 글이 또 쌓이므로, 내용이 그대로이고
    같은 글이 기록에 있으면 쌓지 않는다. 그때는 이미 있는 줄의 번호를 준다. 번호가 없으면 방금 올린 사진이 갈 곳이 없다.
    """
    as_content, shipment = job.values.as_content, sd["shipment"]
    same_text_ids = _logs_with_text(shipment, as_content)
    already_logged = bool(as_content) and as_content == shipment.get("as_content") and bool(same_text_ids)
    # 다시 접수하면 새 줄이 생긴다. 지난 줄에 붙은 사진을 옮기지 않으면 사진이 사라진 것처럼 보인다.
    prior_reception = None if new_cycle else current_reception_entry(sd)
    if prior_reception is not None:
        outcome.prior_reception_log_id = str(prior_reception.get("id") or "")
    if as_content and not already_logged:
        entry = append_client_log(
            sd, log_type="reception", text=as_content,
            by=(job.options.actor_label or (job.user.name if job.user else "")),
            by_id=(job.user.id if job.user else None))
        if job.options.reception_extra:
            entry.update(job.options.reception_extra)
        outcome.reception_log_id = entry["id"]
    elif same_text_ids:
        outcome.reception_log_id = same_text_ids[-1]


def _logs_with_text(shipment: Dict[str, Any], text: str) -> List[str]:
    """``text`` 와 글이 같은 기록의 번호(오래된 것부터)."""
    return [
        str(e.get("id") or "")
        for e in (shipment.get("as_log") or [])
        if isinstance(e, dict) and e.get("text") == text and e.get("id")
    ]


def _seed_billing(job: RegisterJob, sd: Dict[str, Any], shipment: Dict[str, Any], *, new_cycle: bool) -> None:
    """이번 접수에서 고른 비용 판정을 넣는다. 이미 있는 판정은 새 건일 때만, 지난 건의 판정을 봉인한 뒤에 덮는다.

    비용 판정은 주문에 한 칸뿐이다. 다시 접수할 때마다 덮으면 확정한 유상 금액이 무상으로 되돌아간다.
    봉인한 판정은 지난 건에 남아 있어 덮어도 근거가 사라지지 않는다.
    """
    reseed_billing = new_cycle and _prior_cycle_billing_sealed(sd)
    if reseed_billing or not isinstance(shipment.get("as_billing"), dict):
        billing = _default_as_billing()
        billing["type"] = job.values.billing_type
        billing["amount"] = job.values.billing_amount
        shipment["as_billing"] = billing


def _attach_photos(job: RegisterJob, outcome: RegisterOutcome, sd: Dict[str, Any]) -> None:
    """지난 접수 줄의 사진과 미리 올려 둔 사진을 이번 접수 줄에 붙인다."""
    log_id = outcome.reception_log_id
    carry_over_reception_attachments(job.db, job.order, outcome.prior_reception_log_id, log_id)
    promote_parked_as_attachments(
        job.db, job.order, sd, log_id,
        deleted_by=(job.user.name if job.user else "") or "시스템",
    )
    # 끝난 AS 뒤에 다시 접수하면, 접수 직전에 올린 사진이 옛 접수 줄에 붙어 있다.
    bind_reception_attachments(job.db, job.order, log_id, job.values.attachment_ids, user_id=job.user_id)
