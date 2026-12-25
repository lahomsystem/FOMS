"""단가표를 누가 고쳤는지 기록에 남긴다."""

from flask import session

from foms.areas.estimate_catalog.schemas.catalog import _CATALOG_KINDS
from foms.services.audit_message_display import describe_action
from foms.web.auth import log_access


def _audit_catalog(kind: str, deleted: bool, item_id=None, name: str | None = None) -> None:
    """단가표(마스터데이터) 편집 1건을 구조화 감사로 남긴다.

    단가표는 견적·매출로 직결되는데 지금까지 누가 바꿨는지 기록이 없었다. 값 전체는 남기지
    않는다(항목 스냅샷이 원장을 부풀린다) — 종류·식별자·이름까지가 추적에 필요한 최소다.

    :param kind: 항목 종류 키(:data:`_CATALOG_KINDS`).
    :param deleted: 삭제면 True, 저장이면 False.
    :param item_id: 항목 식별자(있으면).
    :param name: 항목 이름(있으면 문장에 붙는다).
    """
    action = "CATALOG_ITEM_DELETED" if deleted else "CATALOG_ITEM_SAVED"
    label = _CATALOG_KINDS.get(kind, kind)
    log_access(
        describe_action(action, target_label=f"단가표 {label}", note=name),
        session.get("user_id"),
        action=action, target_type="wdc_catalog",
        target_id=(int(item_id) if isinstance(item_id, int) else None),
        detail={"kind": kind, "item_id": item_id, "name": name},
    )
