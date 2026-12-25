"""주문 문서에 적힌 견적 번호를 지운다."""

import copy


def _clear_wdc_estimate_meta_link(foms_db, order, estimate_id=None):
    """주문 structured_data.meta.wdc_estimate_id 링크를 제거한다.

    Args:
        foms_db: FOMS DB 세션.
        order: 대상 Order ORM.
        estimate_id: 지정 시 동일 id일 때만 제거. None이면 링크가 있으면 제거.

    Returns:
        meta에서 링크를 제거했으면 True.
    """
    from sqlalchemy.orm.attributes import flag_modified

    sd = copy.deepcopy(order.structured_data or {})
    meta = sd.get('meta')
    if not isinstance(meta, dict):
        return False
    linked = meta.get('wdc_estimate_id')
    if linked is None:
        return False
    if estimate_id is not None and linked != estimate_id:
        return False
    meta.pop('wdc_estimate_id', None)
    sd['meta'] = meta
    order.structured_data = sd
    flag_modified(order, 'structured_data')
    foms_db.commit()
    return True
