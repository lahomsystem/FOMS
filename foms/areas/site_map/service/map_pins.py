"""서버가 만드는 지도에 꽂을 핀을 하나씩 만든다."""

import html

import folium

from foms.areas.site_map.schemas.map_page_pieces import PIN_HTML, POPUP_HTML
from foms.areas.site_map.schemas.map_page_style import MAP_MARKER_NAME_MAX_LEN, OVERLAP_MARKER_COLOR


def _escape(value):
    """따옴표까지 바꿔 태그 속성에 넣어도 되는 글로 만든다."""
    return html.escape(str(value), quote=True)


def _title_badge(theme, group_size):
    """팝업 제목 옆의 '중복 위치' 표."""
    return (
        f'<span style="display:inline-block;margin-left:8px;padding:2px 8px;'
        f'border-radius:9999px;background:{theme["badge_bg"]};'
        f'color:{theme["badge_text"]};font-size:12px;font-weight:700;">'
        f'중복 위치 x{group_size}'
        f'</span>'
    )


def _pin_badge(theme, group_size):
    """핀 이름 옆의 겹친 건수."""
    return (
        f'<span style="display:inline-flex;align-items:center;justify-content:center;'
        f'min-width:22px;height:22px;margin-left:8px;padding:0 7px;border-radius:9999px;'
        f'background:{theme["badge_bg"]};color:{theme["badge_text"]};'
        f'font-size:12px;font-weight:700;border:1px solid rgba(0,0,0,0.08);">'
        f'{group_size}</span>'
    )


def _duplicate_row(theme, group_size):
    """팝업 표의 '중복' 줄."""
    return (
        f'<tr><td style="padding: 3px; font-weight: bold;">중복:</td>'
        f'<td style="padding: 3px; color: {theme["text"]};">{group_size}건 같은 주소</td></tr>'
    )


def _popup_html(order, order_id, *, theme, status_color, group_size, is_duplicate):
    """핀을 눌렀을 때 뜨는 표."""
    return POPUP_HTML.format(
        order_id=html.escape(order_id, quote=False),
        duplicate_badge=_title_badge(theme, group_size) if is_duplicate else '',
        text=theme['text'],
        customer_name=_escape(order.get('customer_name', '정보없음')),
        manager_name=_escape(order.get('manager_name') or '-'),
        phone=_escape(order.get('phone', '연락처없음')),
        address=_escape(order.get('address', '주소없음')),
        product=_escape(order.get('product', '제품없음')),
        status_color=status_color,
        status=_escape(order.get('status', 'UNKNOWN')),
        received_date=_escape(order.get('received_date', '날짜없음')),
        lat=order['latitude'],
        lng=order['longitude'],
        duplicate_row=_duplicate_row(theme, group_size) if is_duplicate else '',
    )


def _pin_html(idx, order, order_id, *, theme, short_name, group_size, is_duplicate):
    """핀 글. 경로 계산 스크립트는 주문 번호가 아니라 idx 로 핀을 찾는다."""
    return PIN_HTML.format(
        idx=idx,
        order_id=_escape(order_id),
        customer_name=_escape(order.get('customer_name', '정보없음')),
        lat=order['latitude'],
        lng=order['longitude'],
        background=theme['background'],
        border=theme['border'],
        text=theme['text'],
        shadow=theme['shadow'],
        overlap_color=OVERLAP_MARKER_COLOR,
        group_key=_escape(order.get('duplicate_group_key') or ''),
        group_size=group_size,
        group_index=int(order.get('duplicate_group_index') or 0),
        short_name=html.escape(short_name),
        duplicate_badge=_pin_badge(theme, group_size) if is_duplicate else '',
    )


def build_pin(idx, order, *, theme, status_color):
    """핀 하나. 긴 이름은 줄이고, 이름 길이에 맞춰 너비를 정한다."""
    order_id = str(order.get('id', idx))
    customer_name = order.get('customer_name', '정보없음')
    group_size = int(order.get('duplicate_group_size') or 0)
    is_duplicate = bool(order.get('is_duplicate_location') or group_size > 1)
    short_name = customer_name
    if len(customer_name) > MAP_MARKER_NAME_MAX_LEN:
        short_name = customer_name[:MAP_MARKER_NAME_MAX_LEN] + "…"
    width = max(80, min(184, len(short_name) * 14 + 24 + (32 if is_duplicate else 0)))
    height = 36
    duplicate_note = f'중복 위치 x{group_size} · ' if is_duplicate else ''
    return folium.Marker(
        location=[order['latitude'], order['longitude']],
        popup=folium.Popup(
            _popup_html(order, order_id, theme=theme, status_color=status_color,
                        group_size=group_size, is_duplicate=is_duplicate),
            max_width=350,
        ),
        tooltip=_escape(f"{customer_name} · {duplicate_note}{order.get('status', 'UNKNOWN')}"),
        icon=folium.DivIcon(
            html=_pin_html(idx, order, order_id, theme=theme, short_name=short_name,
                           group_size=group_size, is_duplicate=is_duplicate),
            icon_size=(width, height),
            icon_anchor=(width // 2, height),
        ),
    )
