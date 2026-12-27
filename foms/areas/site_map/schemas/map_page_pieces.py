"""서버가 만드는 지도 쪽에 들어가는 HTML 토막. 중괄호 자리는 부르는 쪽이 채운다.

줄 앞뒤의 빈칸도 나가는 글이다. 고치면 지도 쪽이 달라지니 손대지 않는다.
"""

#: 핀을 눌렀을 때 뜨는 표.
POPUP_HTML = """
            <div style="width: 300px; font-family: 'Malgun Gothic', sans-serif;">
                <h4 style="margin: 0 0 10px 0; color: {text};">주문 #{order_id}{duplicate_badge}</h4>
                <table style="width: 100%; border-collapse: collapse;">
                    <tr><td style="padding: 3px; font-weight: bold;">고객명:</td><td style="padding: 3px;">{customer_name}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">담당자:</td><td style="padding: 3px;">{manager_name}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">연락처:</td><td style="padding: 3px;">{phone}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">주소:</td><td style="padding: 3px;">{address}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">제품:</td><td style="padding: 3px;">{product}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">상태:</td><td style="padding: 3px; color: {status_color};">{status}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">접수일:</td><td style="padding: 3px;">{received_date}</td></tr>
                    <tr><td style="padding: 3px; font-weight: bold;">좌표:</td><td style="padding: 3px;">{lat:.6f}, {lng:.6f}</td></tr>
                    {duplicate_row}
                </table>
            </div>
            """

#: 핀 하나. data- 값은 경로 계산 스크립트가 읽는다.
PIN_HTML = """
            <div class="foms-map-marker"
                data-marker-index="{idx}"
                data-order-id="{order_id}"
                data-customer-name="{customer_name}"
                data-lat="{lat}"
                data-lng="{lng}"
                data-base-background="{background}"
                data-base-border="{border}"
                data-base-border-width="2px"
                data-base-text="{text}"
                data-base-shadow="{shadow}"
                data-overlap-background="{overlap_color}"
                data-overlap-border="#e29ab7"
                data-overlap-border-width="2px"
                data-overlap-text="#6c2845"
                data-overlap-shadow="rgba(232, 160, 186, 0.35)"
                data-duplicate-group-key="{group_key}"
                data-duplicate-group-size="{group_size}"
                data-duplicate-group-index="{group_index}"
                data-route-state="none"
                data-visual-overlap="false"
                style="
                background: {background};
                color: {text};
                border-radius: 9999px;
                padding: 6px 12px;
                font-weight: 600;
                font-size: 14px;
                line-height: 1.2;
                display: inline-flex;
                align-items: center;
                white-space: nowrap;
                max-width: 160px;
                overflow: hidden;
                text-overflow: ellipsis;
                border: 2px solid {border};
                box-shadow: 0 2px 8px {shadow};
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans KR', sans-serif;
                transition: transform 0.12s ease-out;
            "><span>{short_name}</span>{duplicate_badge}</div>
            """

#: 왼쪽 아래 범례.
LEGEND_HTML = """
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 200px; height: auto; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 10px; font-family: 'Malgun Gothic', sans-serif;
                    box-shadow: 0 2px 6px rgba(0,0,0,0.3); border-radius: 5px;">
        <h4 style="margin-top: 0;">{title}</h4>
        <p><strong>총 {count}개 주문</strong></p>
        <div style="margin-top: 10px;">
            <div style="margin: 3px 0;"><span style="color: #007bff;">●</span> 접수</div>
            <div style="margin: 3px 0;"><span style="color: #28a745;">●</span> 확인</div>
            <div style="margin: 3px 0;"><span style="color: #ffc107;">●</span> 제작중</div>
            <div style="margin: 3px 0;"><span style="color: #17a2b8;">●</span> 배송</div>
            <div style="margin: 3px 0;"><span style="color: #20c997;">●</span> 배송완료</div>
            <div style="margin: 3px 0;"><span style="color: #6c757d;">●</span> 완료</div>
            <div style="margin: 3px 0;"><span style="color: #dc3545;">●</span> 취소</div>
            <div style="margin: 3px 0;"><span style="color: #fd7e14;">●</span> 보류</div>
            <div style="margin: 3px 0;"><span style="color: {overlap_color};">●</span> 동일 주소 중첩</div>
        </div>
        </div>
        """

#: 찍을 주문이 없을 때 뜨는 안내.
EMPTY_HTML = """
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 300px; height: auto; 
                    background-color: white; border:2px solid grey; z-index:9999; 
                    font-size:14px; padding: 20px; font-family: 'Malgun Gothic', sans-serif;
                    box-shadow: 0 2px 6px rgba(0,0,0,0.3); border-radius: 5px;">
        <h4 style="margin-top: 0; color: #007bff;">{title}</h4>
        <p><strong>표시할 주문이 없습니다</strong></p>
        <p>선택한 날짜에 해당하는 주문이 없거나<br/>
        좌표 변환에 실패했습니다.</p>
        <div style="margin-top: 15px; color: #666;">
            <i class="fas fa-info-circle"></i> 
            다른 날짜를 선택해보세요
        </div>
        </div>
        """
