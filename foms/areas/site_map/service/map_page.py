"""카카오 지도가 안 뜰 때 서버가 지도 쪽을 만들어 준다."""

import html

import folium
from folium import plugins

from foms.areas.site_map.schemas.map_page_pieces import EMPTY_HTML, LEGEND_HTML
from foms.areas.site_map.schemas.map_page_script import _MAP_ROUTE_JS
from foms.areas.site_map.schemas.map_page_style import _MAP_MARKER_STYLE, OVERLAP_MARKER_COLOR
from foms.areas.site_map.service.map_pins import build_pin
from foms.services.common.geocode_config import DEFAULT_CENTER


class FOMSMapGenerator:
    """주문을 핀으로 꽂은 지도 한 장을 만든다."""

    def _calculate_center(self, order_data):
        """유효한 좌표들의 중심점 계산"""
        valid_coords = [
            (order['latitude'], order['longitude'])
            for order in order_data
            if order['latitude'] is not None and order['longitude'] is not None
        ]

        if not valid_coords:
            return DEFAULT_CENTER

        avg_lat = sum(coord[0] for coord in valid_coords) / len(valid_coords)
        avg_lng = sum(coord[1] for coord in valid_coords) / len(valid_coords)

        return [avg_lat, avg_lng]

    def _calculate_zoom_level(self, order_data):
        """좌표 분포에 따른 적절한 줌 레벨 계산"""
        valid_coords = [
            (order['latitude'], order['longitude'])
            for order in order_data
            if order['latitude'] is not None and order['longitude'] is not None
        ]

        if len(valid_coords) <= 1:
            return 10

        # 좌표 범위 계산
        lats = [coord[0] for coord in valid_coords]
        lngs = [coord[1] for coord in valid_coords]

        lat_range = max(lats) - min(lats)
        lng_range = max(lngs) - min(lngs)

        # 범위에 따른 줌 레벨 결정
        max_range = max(lat_range, lng_range)

        if max_range > 2:
            return 6
        elif max_range > 1:
            return 7
        elif max_range > 0.5:
            return 8
        elif max_range > 0.1:
            return 9
        elif max_range > 0.05:
            return 10
        else:
            return 11

    def _get_status_color(self, status):
        """주문 상태에 따른 마커 색상 반환"""
        status_colors = {
            'RECEIVED': '#007bff',      # 파란색 - 접수
            'MEASURE': '#28a745',       # 초록색 - 실측
            'MEASURED': '#28a745',      # 초록색 - 실측(옛 상태 값)
            'DRAWING': '#6f42c1',       # 보라색 - 도면
            'CONFIRM': '#0d6efd',       # 파란색 - 고객컨펌
            'PRODUCTION': '#fd7e14',    # 주황색 - 생산
            'CONSTRUCTION': '#20c997',  # 민트색 - 시공
            'CS': '#dc3545',            # 빨간색 - CS
            'CONFIRMED': '#28a745',     # 초록색 - 확인
            'IN_PRODUCTION': '#ffc107', # 노란색 - 제작중
            'COMPLETED': '#6c757d',     # 회색 - 완료
            'SHIPPED': '#17a2b8',       # 청록색 - 배송
            'DELIVERED': '#20c997',     # 민트색 - 배송완료
            'CANCELLED': '#dc3545',     # 빨간색 - 취소
            'ON_HOLD': '#fd7e14',       # 주황색 - 보류
            'AS_RECEIVED': '#dc3545',   # 빨간색 - AS 접수
            'AS': '#fd7e14',            # 주황색 - AS 처리중
            'AS_COMPLETED': '#6c757d'   # 회색 - AS 완료(미완료 탭엔 완료일 공란 행만)
        }
        return status_colors.get(status, '#6c757d')

    def _duplicate_group_key(self, order):
        """중복 위치를 묶기 위한 안정적인 키를 만든다."""
        if not isinstance(order, dict):
            return None

        explicit_key = order.get('duplicate_group_key')
        if explicit_key:
            return f"meta:{explicit_key}"

        address = str(order.get('address') or '').strip()
        if address and address not in {'-', '주소없음'}:
            normalized_address = ' '.join(address.split()).lower()
            return f"addr:{normalized_address}"

        lat = order.get('latitude')
        lng = order.get('longitude')
        if lat is None or lng is None:
            return None

        try:
            return f"coord:{round(float(lat), 6):.6f}:{round(float(lng), 6):.6f}"
        except (TypeError, ValueError):
            return None

    def _fill_duplicate_fields(self, item):
        """겹친 자리 표시를 한 이름으로 모은다. 자리가 같은 것과 주소가 같은 것을 함께 본다."""
        duplicate_location_size = int(item.get('duplicate_location_group_size') or 0)
        duplicate_address_size = int(item.get('duplicate_address_group_size') or 0)
        item['is_duplicate_location'] = bool(
            item.get('is_duplicate_location')
            or duplicate_location_size > 1
            or duplicate_address_size > 1
        )
        item['duplicate_group_size'] = int(
            item.get('duplicate_group_size')
            or duplicate_location_size
            or duplicate_address_size
            or 0
        )
        item['duplicate_group_index'] = int(
            item.get('duplicate_group_index')
            or item.get('duplicate_location_group_index')
            or item.get('duplicate_address_group_index')
            or 0
        )
        existing_group_key = (
            item.get('duplicate_group_key')
            or item.get('duplicate_location_group_key')
            or item.get('duplicate_address_group_key')
            or ''
        )
        if existing_group_key:
            item['duplicate_group_key'] = existing_group_key

    def _prepare_marker_data(self, order_data):
        """입력 마커를 복사하고 중복 위치 메타데이터를 부여한다."""
        prepared = []
        groups = {}

        for order in order_data:
            if not isinstance(order, dict):
                continue
            item = dict(order)
            self._fill_duplicate_fields(item)
            key = self._duplicate_group_key(item)
            if key:
                groups.setdefault(key, []).append(item)
                item['duplicate_group_key'] = key
            prepared.append(item)

        for group_items in groups.values():
            if len(group_items) <= 1:
                continue
            group_size = len(group_items)
            for index, item in enumerate(group_items, 1):
                item['is_duplicate_location'] = True
                item['duplicate_group_size'] = group_size
                item['duplicate_group_index'] = index

        return prepared

    def _get_marker_theme(self, order):
        """실측 담당자색 또는 상태색 기반 마커 테마를 반환한다."""
        manager_bg = str(order.get('manager_bg_color') or '').strip()
        manager_bg_source = str(order.get('manager_bg_source') or '').strip()
        manager_text = str(order.get('manager_text_color') or '#000000').strip() or '#000000'
        if manager_bg and manager_bg_source == 'palette':
            return {
                'background': manager_bg,
                'border': '#ffffff',
                'text': manager_text,
                'shadow': 'rgba(0, 0, 0, 0.18)',
                'badge_bg': '#ffffff',
                'badge_text': '#0f172a',
                'label_prefix': '담당',
            }

        if order.get('is_duplicate_location') or int(order.get('duplicate_group_size') or 0) > 1:
            return {
                'background': OVERLAP_MARKER_COLOR,
                'border': '#e29ab7',
                'text': '#6c2845',
                'shadow': 'rgba(232, 160, 186, 0.35)',
                'badge_bg': '#f5b7cd',
                'badge_text': '#5a1f38',
                'label_prefix': '중복',
            }

        return {
            'background': self._get_status_color(order.get('status')),
            'border': '#ffffff',
            'text': '#ffffff',
            'shadow': 'rgba(0,0,0,0.25)',
            'badge_bg': '#ffffff',
            'badge_text': '#0d6efd',
            'label_prefix': '',
        }

    def _new_map(self, center, zoom_level):
        """전체 화면 단추가 달린 빈 지도."""
        m = folium.Map(
            location=center,
            zoom_start=zoom_level,
            width="100%",
            height="100vh",
            tiles='OpenStreetMap'
        )
        plugins.Fullscreen(
            position='topright',
            title='전체화면',
            title_cancel='전체화면 해제',
            force_separate_button=True
        ).add_to(m)
        return m

    def _add_html(self, m, text):
        """지도 쪽의 몸통에 HTML 토막을 붙인다."""
        m.get_root().html.add_child(folium.Element(text))

    def create_map(self, order_data, title="주문 지도"):
        """주문을 핀으로 꽂은 지도. 좌표가 있는 주문이 하나도 없으면 None."""
        valid_data = [
            dict(order)
            for order in order_data or []
            if isinstance(order, dict)
            and order.get('latitude') is not None
            and order.get('longitude') is not None
        ]
        if not valid_data:
            return None

        render_data = self._prepare_marker_data(valid_data)
        m = self._new_map(self._calculate_center(render_data), self._calculate_zoom_level(render_data))
        m.add_child(plugins.MiniMap(toggle_display=True))
        for idx, order in enumerate(render_data, 1):
            build_pin(
                idx,
                order,
                theme=self._get_marker_theme(order),
                status_color=self._get_status_color(order.get('status', 'UNKNOWN')),
            ).add_to(m)

        self._add_html(m, LEGEND_HTML.format(
            title=html.escape(str(title), quote=False),
            count=len(valid_data),
            overlap_color=OVERLAP_MARKER_COLOR,
        ))
        self._add_html(m, _MAP_MARKER_STYLE)
        self._add_html(m, _MAP_ROUTE_JS)
        return m

    def create_empty_map(self, title="지도"):
        """주문이 없을 때 안내 글만 띄운 서울 지도."""
        m = self._new_map([37.5665, 126.9780], 10)
        self._add_html(m, EMPTY_HTML.format(title=html.escape(str(title), quote=False)))
        return m
