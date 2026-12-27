"""유상 · 무상을 정하고 주문 문서에 적는다."""

from foms.areas.as_visits.service.cycle_run import resync_completed_cycle_billing
from foms.areas.as_visits.service.log import append_system_log
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_utils import ensure_path

# --------------------------------------------------------------------------- #
# AS 비용 판정(as_billing) — 무상/유상/미정 상태기계
# --------------------------------------------------------------------------- #
_AS_BILLING_TYPES = ("free", "paid", "undecided")

# 타임라인 system 문구용 표기. 최초 판정과 전환은 **다른 사건**이라 어휘를 분리한다
# (기본값 free 를 이전 판정으로 읽어 첫 유상 확정을 "무상→유상 전환"으로 남기면 감사 기록 오기).
_AS_BILLING_LABELS = {"free": "무상", "paid": "유상", "undecided": "미정"}
_AS_BILLING_FIRST_EVENTS = {"free": "무상 확정", "paid": "유상 확정", "undecided": "미정 처리"}


def _prior_cycle_billing_sealed(sd: dict) -> bool:
    """현재(방금 발급된) 건 **직전** cycle 에 그 시점 비용 판정이 봉인돼 있는가.

    새 건 접수의 비용 재시드는 "지난 건 판정이 다른 곳에 남아 있다"가 전제다
    (cycle.billing_snapshot — as_cycle_service._seal_billing_snapshot 이 새 cycle 발급·
    완료 시 봉인). 레거시 AS 주문(as_lifecycle 없이 status 만 AS_*)은 직전 건이 cycle 로
    존재하지 않아 봉인분도 없다 — 그런 주문에서 덮으면 확정된 유상 판정이 흔적 없이
    사라진다(test_register_preserves_existing_confirmed_billing 이 핀하는 회귀).

    Args:
        sd: 새 cycle 발급 **후**의 structured_data 사본.

    Returns:
        직전 cycle 이 있고 그 cycle 에 billing_snapshot 이 봉인돼 있으면 True.
    """
    lifecycle = (sd or {}).get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return False
    cycles = [c for c in (lifecycle.get("cycles") or []) if isinstance(c, dict)]
    current_id = str(lifecycle.get("current_cycle_id") or "")
    idx = next(
        (i for i, c in enumerate(cycles) if str(c.get("cycle_id") or "") == current_id), -1
    )
    if idx < 1:
        return False
    return isinstance(cycles[idx - 1].get("billing_snapshot"), dict)


def _default_as_billing() -> dict[str, object]:
    """as_billing 기본값(무상 추정·미확정)."""
    return {
        "type": "free",
        "confirmed": False,
        "amount": None,
        "reason": "",
        "decided_by": "",
        "decided_at": "",
    }


def _coerce_billing_type(raw: object) -> str:
    """billing 유형을 허용 enum으로 정규화. 미허용/빈값은 'free'."""
    value = str(raw or "").strip().lower()
    return value if value in _AS_BILLING_TYPES else "free"


def _coerce_billing_amount(raw: object) -> int | None:
    """금액을 0 이상 정수 또는 None으로 정규화. 음수/비정수는 ValueError."""
    if raw in (None, ""):
        return None
    try:
        amount = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("금액은 정수여야 합니다.") from exc
    if amount < 0:
        raise ValueError("금액은 0 이상이어야 합니다.")
    return amount


def read_billing_decision(sd: dict, data: dict) -> tuple[str, str]:
    """비용 판정 요청에서 (유형, 사유)를 읽고 검사한다.

    확정할 때는 관대한 폴백(_coerce_billing_type 의 free 강등)을 쓰지 않는다. 오타 하나가
    조용히 "무상 확정"으로 굳으면 매출 판정이 바뀐다.

    Args:
        sd: 잠그기 전에 읽은 structured_data.
        data: 요청 본문.

    Raises:
        ValueError: 유형이 틀렸거나, 확정한 판정을 사유 없이 바꾸거나, 금액이 틀렸다(호출부에서 400).
    """
    new_type = str(data.get("type") or "").strip().lower()
    if new_type not in _AS_BILLING_TYPES:
        raise ValueError(f"판정 유형이 올바르지 않습니다. ({'/'.join(_AS_BILLING_TYPES)} 중 하나)")
    reason = str(data.get("reason") or "").strip()
    prev = (sd.get("shipment") or {}).get("as_billing")
    prev = prev if isinstance(prev, dict) else {}
    if prev.get("confirmed") is True and str(prev.get("type") or "free") != new_type and not reason:
        raise ValueError("판정 전환 시 사유는 필수입니다.")
    if new_type == "paid" and "amount" in data:
        _coerce_billing_amount(data["amount"])
    return new_type, reason


def _write_as_billing(sd: dict, *, billing_type: str, amount: int | None,
                      confirmed: bool, reason: str, user) -> dict:
    """sd['shipment']['as_billing']를 기존값 병합 후 갱신하고 반환."""
    shipment = ensure_path(sd, "shipment")
    billing = _default_as_billing()
    existing = shipment.get("as_billing")
    if isinstance(existing, dict):
        billing.update(existing)
    billing["type"] = billing_type
    billing["amount"] = amount
    billing["confirmed"] = bool(confirmed)
    if reason:
        billing["reason"] = reason
    billing["decided_by"] = (user.name if user else "") or ""
    billing["decided_at"] = now_utc_naive().isoformat()
    shipment["as_billing"] = billing
    return billing


def _apply_billing_decision(sd: dict, *, data: dict, new_type: str, reason: str, user) -> dict:
    """잠긴 sd 에 판정을 확정하고 최초확정/전환 system 로그를 남긴다.

    기준은 **확정 여부**다. type 만 보면 register 가 심은 미확정 추정값이 "이전 판정"으로
    둔갑해 첫 확정이 전환으로 기록된다. 확정 상태에서의 동일 유형 재확정(금액만 변경 등)은
    무기록 — 타임라인이 노이즈로 찬다. 사유는 사용자 입력이지만 append_system_log 가
    생성 지점에서 escape·절단한다.

    Args:
        sd: 잠긴 row 의 structured_data 사본. data: 요청 payload. new_type: 확정 유형.
        reason: 판정 사유(빈 값 허용). user: actor.

    현재 건이 이미 **완료**됐다면 그 cycle 의 ``billing_snapshot`` 도 같은 tx 에서 새 판정으로
    다시 봉인한다 — 봉인은 완료 시점 값을 고정하지만 완료 뒤 정정은 그 건의 최종 판정이
    바뀐 것이고, 안 따라가면 다음 건 접수의 비용 재시드가 flat 값을 덮는 순간 정정값이
    화면·스냅샷 양쪽에서 사라진다(실매출 소실).

    Returns:
        ``{"billing": 갱신된 as_billing, "entry": append 된 system 항목 또는 None}``.
    """
    prev = (sd.get("shipment") or {}).get("as_billing")
    prev = prev if isinstance(prev, dict) else {}
    prev_type = str(prev.get("type") or "free")
    # amount 키가 없으면 기존 금액을 보존한다(reason 빈값 보존과 대칭). 금액 없이 재확정하는
    # 요청이 확정된 청구액을 지우면 안 된다. 명시적 {"amount": null}은 의도적 삭제로 허용.
    if new_type != "paid":
        amount = None
    elif "amount" in data:
        amount = _coerce_billing_amount(data["amount"])
    else:
        amount = prev.get("amount")

    billing = _write_as_billing(
        sd, billing_type=new_type, amount=amount, confirmed=True, reason=reason, user=user,
    )
    suffix = f": {reason}" if reason else ""
    if prev.get("confirmed") is not True:
        event = _AS_BILLING_FIRST_EVENTS[new_type]
    elif prev_type != new_type:
        event = (f"{_AS_BILLING_LABELS.get(prev_type, prev_type)}"
                 f"→{_AS_BILLING_LABELS[new_type]} 전환")
    else:
        event = ""
    entry = append_system_log(sd, text=f"{event}{suffix}") if event else None
    resync_completed_cycle_billing(sd)
    return {"billing": billing, "entry": entry}
