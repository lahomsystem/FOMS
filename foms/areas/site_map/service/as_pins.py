"""AS 지도 핀에 보일 글을 만든다."""

from foms.areas.site_map.queries.as_orders import _AS_MAP_BUCKET_PRECEDENCE, _load_as_bucket_id_sets
from foms.areas.site_map.service.snapshot import _format_date
from foms.services.as_content_safety import as_content_html_to_text
from foms.services.as_dashboard_display import _as_visit_dday, as_billing_badge_kind, as_billing_state_text
from foms.services.erp_display import get_today_kst
from foms.services.orders.as_log import build_as_timeline_view
from foms.services.orders.as_schedule_link import read_as_visit_date

# 지도 카드와 말풍선의 배지에 적는 이름. AS 화면 위쪽 요약(as_dashboard_body.html)의 이름과 똑같이 맞춘다.
AS_MAP_BUCKET_LABELS = {
    'visit_confirmed': '방문 확정',
    'pending': '미결',
    'unassigned': '아직 미정',
    'paid_unconfirmed': '유상 미확정',
}


def _truncate_preview(text):
    """개행을 공백으로 접고 60자 초과 시 말줄임."""
    text = str(text or '').replace('\n', ' ').strip()
    if len(text) > 60:
        return text[:60].rstrip() + '…'
    return text


def _as_content_preview(shipment):
    """AS 내용 HTML → 60자 plain text 요약.

    Args:
        shipment: structured_data['shipment'] dict(비 dict 허용).

    Returns:
        요약 문자열. 내용 없으면 빈 문자열.
    """

    raw = (shipment or {}).get('as_content') if isinstance(shipment, dict) else None
    return _truncate_preview(as_content_html_to_text(raw))


def _as_recent_log_preview(sd):
    """가장 최근 AS 기록 하나를 60자로 줄인다. AS 대시보드의 '최근 기록' 칸과 같은 기록을 본다.

    접수 내용과 옛 방식으로 적힌 기록은 _as_content_preview 가 보여 주므로 여기서는 뺀다.

    Args:
        sd: 주문 structured_data dict.

    Returns:
        줄인 글. 기록이 없으면 빈 문자열.
    """

    # 가능 시간이나 방문일을 정할 때 저절로 남는 기록은 뺀다. 지도 카드와 말풍선에
    # 그 값을 보이는 줄이 따로 있어 같은 내용이 두 번 나온다.
    view = build_as_timeline_view(sd, recent_limit=8)
    recent = next((e for e in view['stream'] if e.get('type') != 'system'), None)
    if not recent:
        return ''
    # 기록의 글은 저장할 때 이미 위험한 태그를 걸러 두었다.
    return _truncate_preview(as_content_html_to_text(recent.get('text'), already_sanitized=True))


def _as_fields(order, bucket_id_sets, today):
    """주문 한 건의 AS 표시 값. 여러 칸에 들면 앞선 칸 하나만 배지로 보인다."""
    sd = getattr(order, 'structured_data', None)
    sd = sd if isinstance(sd, dict) else {}
    shipment = sd.get('shipment') if isinstance(sd.get('shipment'), dict) else {}
    bucket = next(
        (k for k in _AS_MAP_BUCKET_PRECEDENCE if order.id in bucket_id_sets.get(k, ())),
        'unassigned',
    )
    visit_date = read_as_visit_date(sd)
    billing = shipment.get('as_billing')
    return {
        'as_bucket': bucket,
        'as_bucket_label': AS_MAP_BUCKET_LABELS[bucket],
        'as_visit_date': visit_date,
        'as_visit_dday': _as_visit_dday(visit_date, today),
        'as_content_preview': _as_content_preview(shipment),
        'as_recent_log_preview': _as_recent_log_preview(sd),
        'as_billing_badge': as_billing_badge_kind(billing),
        'as_billing_text': as_billing_state_text(billing),
        'as_received_date': _format_date(getattr(order, 'as_received_date', None)),
    }


def apply_as_map_display_fields(snapshot, orders, db):
    """AS 지도의 목록과 핀에 AS 표시 값을 붙인다(받은 snapshot 을 그대로 고친다).

    화면은 `as_bucket` 이 있으면 AS 지도로 안다. 그래서 실측 지도에는 이 함수를 쓰지 않는다.
    """
    order_map = {o.id: o for o in orders}
    bucket_id_sets = _load_as_bucket_id_sets(db, list(order_map.keys()))
    today = get_today_kst()
    # 같은 주문이 목록과 핀에 두 번 나오니 한 번만 만든다.
    per_order = {oid: _as_fields(order, bucket_id_sets, today) for oid, order in order_map.items()}
    empty = {
        'as_bucket': 'unassigned',
        'as_bucket_label': AS_MAP_BUCKET_LABELS['unassigned'],
        'as_visit_date': None, 'as_visit_dday': None,
        'as_content_preview': '', 'as_recent_log_preview': '',
        'as_billing_badge': None, 'as_billing_text': as_billing_state_text(None),
        'as_received_date': None,
    }
    for item in list(snapshot['orders']) + list(snapshot['markers']):
        item.update(per_order.get(item['id'], empty))
