"""서버가 만들어 주는 지도 쪽의 핀 모양과 스타일 글."""

# 지도 마커 이름 최대 표시 글자 수 (모바일 시인성 고려)
MAP_MARKER_NAME_MAX_LEN = 8
OVERLAP_MARKER_COLOR = "#f8c8d8"

# 지도에 넣는 고정 스타일 · 경로 계산 스크립트(지역 값 없음)
_MAP_MARKER_STYLE = """
        <style>
        .foms-map-marker { -webkit-tap-highlight-color: transparent; }
        @media (max-width: 768px) {
            .leaflet-marker-icon .foms-map-marker,
            .foms-map-marker {
                font-size: 16px !important;
                padding: 8px 14px !important;
                min-height: 44px;
                box-sizing: border-box;
                display: inline-flex;
                align-items: center;
                justify-content: center;
            }
        }
        </style>
        """
