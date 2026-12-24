# 기능 목록: 완료

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (5)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /erp/completion | foms/web/cs/completion_dashboard.py:422 | 권한 login_required, 안에서 category_upload_allowed / 표 order_assignments, system_settings |  |  |
| GET /erp/completion/tablet-sheet/<int:order_id> | foms/web/cs/completion_dashboard.py:468 | 권한 login_required / 표 order_attachments, order_freelancer_links, orders, system_settings |  |  |
| GET /erp/completion/export.csv | foms/web/cs/completion_dashboard.py:487 | 권한 login_required / 표 order_freelancer_links, orders, system_settings |  |  |
| GET /api/orders/completion | foms/api/cs/dashboard.py:350 | 권한 login_required / 표 order_attachments, order_construction_attempts, order_freelancer_links, orders, system_settings, users |  |  |
| POST /api/orders/<int:order_id>/cash-receipt/issue | foms/api/cs/dashboard.py:417 | 권한 login_required, 정책 FINANCE_MUTATION, 안에서 _ensure_dict / 저장 · 표 order_events, orders, security_logs, users |  |  |

## 빌려 쓰는 곳 (10)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/cs/__init__.py → dashboard.erp_orders_completion_bp | foms/api/cs/__init__.py | AS |  |  |
| foms/api/cs/settlement_deductions.py → dashboard.erp_orders_completion_bp | foms/api/cs/settlement_deductions.py | 정산 |  |  |
| foms/services/settlement_aggregation.py → completion_dashboard.SETTLEMENT_DEPARTMENT_OPTIONS | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_aggregation.py → completion_dashboard._cash_receipt_issued | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_aggregation.py → completion_dashboard._cash_receipt_state | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_aggregation.py → completion_dashboard._completion_month_key | foms/services/settlement_aggregation.py | 정산 |  |  |
| foms/services/settlement_rows.py → completion_dashboard._cash_receipt_issued | foms/services/settlement_rows.py | 정산 |  |  |
| foms/services/settlement_rows.py → completion_dashboard._cash_receipt_state | foms/services/settlement_rows.py | 정산 |  |  |
| foms/web/cs/__init__.py → completion_dashboard.erp_completion_page_bp | foms/web/cs/__init__.py | AS |  |  |
| foms/web/cs/settlement_dashboard.py → completion_dashboard.SETTLEMENT_DEPARTMENT_OPTIONS | foms/web/cs/settlement_dashboard.py | 정산 |  |  |

## 빌려 쓰는 화면 파일 (3)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/services/common/template_warm.py → templates/cs/partials/tablet_completion_grid_body.html | foms/services/common/template_warm.py | 공용 틀 · 로그인 |  |  |
| static/js/settlement/operations.js → static/js/foms/tablet-completion-sheet.js | static/js/settlement/operations.js | 정산 |  |  |
| templates/partials/shared/css_bundles/foms-tablet-bundle.html → static/css/foundation/foms-tablet-completion-grid.css | templates/partials/shared/css_bundles/foms-tablet-bundle.html | 파일 · 공유 링크 |  |  |

## 화면 요소 (79)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| completion-as-visit.js <button> data-cmp-pick= + ns.attr(v.id) + ' + ' | static/js/cs/completion-as-visit.js:62 | type=button |  |  |
| completion-as-visit.js <button> data-cmp-vview= + ns.attr(v.id) + ' + ' | static/js/cs/completion-as-visit.js:71, static/js/cs/completion-as-visit.js:119 | type=button |  |  |
| completion-as-visit.js <a> data-order-id= + v.order_id + ' + ' | static/js/cs/completion-as-visit.js:76 |  |  |  |
| completion-as-visit.js <a> href=/erp/as?focus_order=' + v.order_id + AS 탭에서 열기 | static/js/cs/completion-as-visit.js:104 |  |  |  |
| completion-as-visit.js <button> data-action=open-settlement-modal 비용 청구 | static/js/cs/completion-as-visit.js:105 | type=button |  |  |
| completion-as-visit.js <a> href=/edit/' + v.order_id + '?open=erp-order 주문 자세히 열기 | static/js/cs/completion-as-visit.js:108, static/js/cs/completion-as-visit.js:127 |  |  |  |
| completion-cards.js <button> data-cmp-view= + order.id + +' + (n - 3) + ' | static/js/cs/completion-cards.js:54 | type=button |  |  |
| completion-cards.js <button> data-cmp-view= + order.id + ' + thumbInner(p) + ' | static/js/cs/completion-cards.js:57 | type=button |  |  |
| completion-cards.js <button> data-cmp-view= + o.id + ' + ICON.photo + (count ? '사진 ' + count | static/js/cs/completion-cards.js:94 | type=button |  |  |
| completion-cards.js <button> data-cmp-upload= + o.id + ' + ICON.camera + '사진 더 올리기 | static/js/cs/completion-cards.js:96 | type=button |  |  |
| completion-cards.js <button> data-cmp-view= + o.id + ' + thumbInner(it.p) + ' | static/js/cs/completion-cards.js:118 | type=button |  |  |
| completion-cards.js <a> href=tel:' + escapeAttr(String(o.phone).replace(/[^0-9+]/g, '')) + ' + ICON.phone + '전화 | static/js/cs/completion-cards.js:125 |  |  |  |
| completion-cards.js <button> class=foms-cmp-btn ' + ICON.phone + '전화 | static/js/cs/completion-cards.js:126 | type=button |  |  |
| completion-cards.js <a> href=https://map.kakao.com/link/search/' + encodeURIComponent(o.address) + ' + ICON.route + '길찾기 | static/js/cs/completion-cards.js:127 |  |  |  |
| completion-cards.js <button> class=foms-cmp-btn ' + ICON.route + '길찾기 | static/js/cs/completion-cards.js:128 | type=button |  |  |
| completion-cards.js <button> data-cmp-as= + o.id + ' + ICON.wrench + 'AS 접수 | static/js/cs/completion-cards.js:146 | type=button |  |  |
| completion-cards.js <button> data-cmp-view= + o.id + ' + (dateMd ? ' | static/js/cs/completion-cards.js:163 | type=button |  |  |
| completion-cards.js <button> data-cmp-view= + o.id + ' + ' | static/js/cs/completion-cards.js:172 | type=button |  |  |
| completion-cards.js <button> class=foms-cmp-day' + (on ? ' is-active' : '') + ' + ' | static/js/cs/completion-cards.js:246 | type=button |  |  |
| completion-cards.js <input> aria-label=달력에서 날짜 고르기 달력에서 날짜 고르기 | static/js/cs/completion-cards.js:261 | type=date |  |  |
| completion-day-rows.js <button> data-cmp-view= + o.id + ' + ' | static/js/cs/completion-day-rows.js:35 | type=button |  |  |
| completion-desk.js <button> data-cmp-pick= + o.id + ' + ' | static/js/cs/completion-desk.js:59 | type=button |  |  |
| completion-desk.js <button> data-cmp-asfilter= + t[0] + ' + t[1] + ' ' + t[2] + ' | static/js/cs/completion-desk.js:80 | type=button |  |  |
| completion-desk.js <button> data-cmp-asmore ' + (more > 0 ? more + '건 더 보기' : '다 봤습니 | static/js/cs/completion-desk.js:83 | type=button |  |  |
| completion-desk.js <button> data-cmp-view= + o.id + 고객 사인 크게 보기 | static/js/cs/completion-desk.js:105 | type=button |  |  |
| completion-desk.js <button> data-cmp-as= + o.id + AS 접수 | static/js/cs/completion-desk.js:107 | type=button |  |  |
| completion-desk.js <button> data-action=open-settlement-modal 비용 청구 | static/js/cs/completion-desk.js:108 | type=button |  |  |
| completion-desk.js <a> href=/edit/' + o.id + '?open=erp-order 주문 자세히 열기 | static/js/cs/completion-desk.js:111, static/js/cs/completion-desk.js:147 |  |  |  |
| completion-desk.js <button> data-cmp-view= + o.id + ' + inner + ' | static/js/cs/completion-desk.js:123 | type=button |  |  |
| completion-desk.js <button> data-viewer-close ' + X_SVG + '닫기 | static/js/cs/completion-desk.js:141 | type=button |  |  |
| completion-desk.js <button> data-viewer-upload 사진 더 올리기 | static/js/cs/completion-desk.js:145 | type=button |  |  |
| completion-desk.js <a> href= + ns.attr(href) + 원본 내려받기 | static/js/cs/completion-desk.js:146 |  |  |  |
| completion-desk.js <input> class= | static/js/cs/completion-desk.js:289 |  |  |  |
| completion-viewer.js <button> data-viewer-step=-1 ' + PREV_SVG + ' | static/js/cs/completion-viewer.js:135 | type=button |  |  |
| completion-viewer.js <button> data-viewer-step=1 ' + NEXT_SVG + ' | static/js/cs/completion-viewer.js:136 | type=button |  |  |
| completion-viewer.js <button> data-viewer-go= + i + ' + inner + ' | static/js/cs/completion-viewer.js:141 | type=button |  |  |
| completion-viewer.js <button> data-viewer-upload 사진 더 올리기 | static/js/cs/completion-viewer.js:146 | type=button |  |  |
| completion-viewer.js <button> data-viewer-close ' + CLOSE_SVG + ' | static/js/cs/completion-viewer.js:152 | type=button |  |  |
| completion-viewer.js <form> class=foms-cmp-sheet__panel ' + ' | static/js/cs/completion-viewer.js:256 |  |  |  |
| completion-viewer.js <textarea> name=as_content aria-label=고칠 것 고칠 것 | static/js/cs/completion-viewer.js:259 |  |  |  |
| completion-viewer.js <button> data-sheet-cancel 취소 | static/js/cs/completion-viewer.js:261 | type=button |  |  |
| completion-viewer.js <button> class=foms-cmp-btn is-as 접수 | static/js/cs/completion-viewer.js:262 | type=submit |  |  |
| completion-viewer.js <div> aria-label=사진 크게 보기 사진 크게 보기 | static/js/cs/completion-viewer.js:183 |  |  |  |
| completion-viewer.js <input> data-foms-no-capture | static/js/cs/completion-viewer.js:208 |  |  |  |
| completion-viewer.js <div> aria-label=AS 접수 AS 접수 | static/js/cs/completion-viewer.js:251 |  |  |  |
| tablet-completion-sheet.js <div> class=foms-completion-sheet__issue-result | static/js/foms/tablet-completion-sheet.js:52 |  |  |  |
| tablet-completion-sheet.js <span> data-foms-cash-receipt-badge 발행됨 | static/js/foms/tablet-completion-sheet.js:269 |  |  |  |
| completion_dashboard_body.html <select> data-cmp-worker | templates/cs/partials/completion_dashboard_body.html:30, templates/cs/partials/completion_dashboard_body.html:54 |  |  |  |
| completion_dashboard_body.html <select> data-cmp-manager | templates/cs/partials/completion_dashboard_body.html:33, templates/cs/partials/completion_dashboard_body.html:57 |  |  |  |
| completion_dashboard_body.html <input> data-cmp-search 고객 이름 · 주문 번호 | templates/cs/partials/completion_dashboard_body.html:36 | type=search |  |  |
| completion_dashboard_body.html <button> data-tab={{ key }} | templates/cs/partials/completion_dashboard_body.html:64 | type=button |  |  |
| completion_dashboard_body.html <button> data-cmp-more | templates/cs/partials/completion_dashboard_body.html:76 | type=button |  |  |
| completion_dashboard_body.html <button> data-bs-dismiss=modal 닫기 | templates/cs/partials/completion_dashboard_body.html:91 | type=button |  |  |
| completion_dashboard_body.html <input> id=erp-settlement-order-id | templates/cs/partials/completion_dashboard_body.html:95 | type=hidden |  |  |
| completion_dashboard_body.html <select> id=erp-settlement-department | templates/cs/partials/completion_dashboard_body.html:98 |  |  |  |
| completion_dashboard_body.html <select> id=erp-settlement-charge-to-user | templates/cs/partials/completion_dashboard_body.html:109 |  |  |  |
| completion_dashboard_body.html <input> id=erp-settlement-amount | templates/cs/partials/completion_dashboard_body.html:115 | type=number |  |  |
| completion_dashboard_body.html <textarea> id=erp-settlement-reason | templates/cs/partials/completion_dashboard_body.html:119 |  |  |  |
| completion_dashboard_body.html <button> data-bs-dismiss=modal 취소 | templates/cs/partials/completion_dashboard_body.html:123 | type=button |  |  |
| completion_dashboard_body.html <button> id=erp-settlement-submit | templates/cs/partials/completion_dashboard_body.html:124 | type=button |  |  |
| tablet_completion_grid_body.html <a> href={{ meta.export_url }} CSV 내보내기 | templates/cs/partials/tablet_completion_grid_body.html:37 |  |  |  |
| tablet_completion_grid_body.html <form> action={{ url_for('erp_completion_page.erp_completion_dashboard') }} | templates/cs/partials/tablet_completion_grid_body.html:42 |  |  |  |
| tablet_completion_grid_body.html <input> name=fbar | templates/cs/partials/tablet_completion_grid_body.html:44 | type=hidden |  |  |
| tablet_completion_grid_body.html <input> name=q aria-label=검색 검색 | templates/cs/partials/tablet_completion_grid_body.html:45 | type=search |  |  |
| tablet_completion_grid_body.html <select> name=period | templates/cs/partials/tablet_completion_grid_body.html:49 |  |  |  |
| tablet_completion_grid_body.html <select> name=settlement | templates/cs/partials/tablet_completion_grid_body.html:58 |  |  |  |
| tablet_completion_grid_body.html <input> name=as_include | templates/cs/partials/tablet_completion_grid_body.html:65 | type=checkbox |  |  |
| tablet_completion_grid_body.html <button> class=foms-completion-grid__apply 적용 | templates/cs/partials/tablet_completion_grid_body.html:68 | type=submit |  |  |
| tablet_completion_grid_body.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard') }} 초기화 | templates/cs/partials/tablet_completion_grid_body.html:69 |  |  |  |
| tablet_completion_grid_body.html <tr> data-order-id={{ row.id }} {{ row.customer_name }} 정산 상세 열기 | templates/cs/partials/tablet_completion_grid_body.html:117 |  |  |  |
| tablet_completion_grid_body.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard', q=meta.filters.q or None, period=meta.filters.period or None, settlement=meta.filters.settlement or None, as_include=('1' if meta.filters.as_include else '0'), fbar='1', page=meta.page.page - 1) }} 이전 | templates/cs/partials/tablet_completion_grid_body.html:162 |  |  |  |
| tablet_completion_grid_body.html <a> href={{ url_for('erp_completion_page.erp_completion_dashboard', q=meta.filters.q or None, period=meta.filters.period or None, settlement=meta.filters.settlement or None, as_include=('1' if meta.filters.as_include else '0'), fbar='1', page=meta.page.page + 1) }} 다음 | templates/cs/partials/tablet_completion_grid_body.html:169 |  |  |  |
| tablet_completion_sheet.html <button> data-foms-cash-receipt-issue 현금영수증 발행 | templates/cs/partials/tablet_completion_sheet.html:49 | type=button |  |  |
| tablet_completion_sheet.html <form> data-foms-settlement-form | templates/cs/partials/tablet_completion_sheet.html:85 |  |  |  |
| tablet_completion_sheet.html <select> name=department | templates/cs/partials/tablet_completion_sheet.html:95 |  |  |  |
| tablet_completion_sheet.html <input> name=amount | templates/cs/partials/tablet_completion_sheet.html:103 | type=number |  |  |
| tablet_completion_sheet.html <textarea> name=reason | templates/cs/partials/tablet_completion_sheet.html:107 |  |  |  |
| tablet_completion_sheet.html <button> class=btn btn-primary foms-completion-sheet__issue-submit 비용 청구 등록 | templates/cs/partials/tablet_completion_sheet.html:109 | type=submit |  |  |
| tablet_completion_sheet.html <a> href={{ p.view_url }} | templates/cs/partials/tablet_completion_sheet.html:118 |  |  |  |

## JS 듣는 움직임 (18)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| completion-as-visit.js click | static/js/cs/completion-as-visit.js:139 |  |  |  |
| completion-as-visit.js popstate | static/js/cs/completion-as-visit.js:150 |  |  |  |
| completion-as-visit.js foms:main-content-swapped | static/js/cs/completion-as-visit.js:154 |  |  |  |
| completion-desk.js resize | static/js/cs/completion-desk.js:249 |  |  |  |
| completion-desk.js click | static/js/cs/completion-desk.js:255 |  |  |  |
| completion-desk.js change | static/js/cs/completion-desk.js:285 |  |  |  |
| completion-desk.js input | static/js/cs/completion-desk.js:289 |  |  |  |
| completion-feed.js click | static/js/cs/completion-feed.js:262 |  |  |  |
| completion-feed.js change | static/js/cs/completion-feed.js:286 |  |  |  |
| completion-settle.js change | static/js/cs/completion-settle.js:70 |  |  |  |
| completion-settle.js click | static/js/cs/completion-settle.js:81 |  |  |  |
| completion-viewer.js load | static/js/cs/completion-viewer.js:161 |  |  |  |
| completion-viewer.js keydown | static/js/cs/completion-viewer.js:193 |  |  |  |
| completion-viewer.js click | static/js/cs/completion-viewer.js:194, static/js/cs/completion-viewer.js:268 |  |  |  |
| completion-viewer.js change | static/js/cs/completion-viewer.js:216 |  |  |  |
| completion-viewer.js submit | static/js/cs/completion-viewer.js:271 |  |  |  |
| tablet-completion-sheet.js submit | static/js/foms/tablet-completion-sheet.js:301 |  |  |  |
| tablet-completion-sheet.js click | static/js/foms/tablet-completion-sheet.js:309 |  |  |  |

## JS 누르는 자리 (25)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| completion-as-visit.js [data-cmp-vview] | static/js/cs/completion-as-visit.js:142 |  |  |  |
| completion-desk.js .foms-cmp-day.is-cal input | static/js/cs/completion-desk.js:256 |  |  |  |
| completion-desk.js [data-cmp-desk-day] | static/js/cs/completion-desk.js:258 |  |  |  |
| completion-desk.js [data-cmp-asfilter] | static/js/cs/completion-desk.js:266 |  |  |  |
| completion-desk.js [data-cmp-asmore] | static/js/cs/completion-desk.js:273 |  |  |  |
| completion-desk.js [data-cmp-pick] | static/js/cs/completion-desk.js:278 |  |  |  |
| completion-desk.js [data-cmp-desk-day-pick] | static/js/cs/completion-desk.js:286 |  |  |  |
| completion-desk.js [data-cmp-search] | static/js/cs/completion-desk.js:290 |  |  |  |
| completion-feed.js [data-cmp-tabs] [data-tab] | static/js/cs/completion-feed.js:263 |  |  |  |
| completion-feed.js [data-cmp-day] | static/js/cs/completion-feed.js:265 |  |  |  |
| completion-feed.js [data-cmp-more] | static/js/cs/completion-feed.js:267 |  |  |  |
| completion-feed.js [data-cmp-view] | static/js/cs/completion-feed.js:268 |  |  |  |
| completion-feed.js [data-cmp-upload] | static/js/cs/completion-feed.js:273 |  |  |  |
| completion-feed.js [data-cmp-as] | static/js/cs/completion-feed.js:275 |  |  |  |
| completion-feed.js [data-action="open-settlement-modal"] | static/js/cs/completion-feed.js:277 |  |  |  |
| completion-feed.js [data-cmp-day-pick] | static/js/cs/completion-feed.js:287 |  |  |  |
| completion-feed.js [data-cmp-worker], [data-cmp-manager] | static/js/cs/completion-feed.js:289 |  |  |  |
| completion-viewer.js [data-viewer-close] | static/js/cs/completion-viewer.js:195 |  |  |  |
| completion-viewer.js [data-viewer-step] | static/js/cs/completion-viewer.js:196 |  |  |  |
| completion-viewer.js [data-viewer-go] | static/js/cs/completion-viewer.js:198 |  |  |  |
| completion-viewer.js [data-viewer-upload] | static/js/cs/completion-viewer.js:200 |  |  |  |
| completion-viewer.js .foms-cmp-viewer__frame img | static/js/cs/completion-viewer.js:201 |  |  |  |
| completion-viewer.js [data-sheet-cancel] | static/js/cs/completion-viewer.js:269 |  |  |  |
| tablet-completion-sheet.js .foms-completion-sheet | static/js/foms/tablet-completion-sheet.js:47, static/js/foms/tablet-completion-sheet.js:71, static/js/foms/tablet-completion-sheet.js:99 |  |  |  |
| tablet-completion-sheet.js [data-foms-cash-receipt] | static/js/foms/tablet-completion-sheet.js:236 |  |  |  |

## JS 부르는 주소 (9)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| completion-as-visit.js /edit/ | static/js/cs/completion-as-visit.js:75, static/js/cs/completion-as-visit.js:108, static/js/cs/completion-as-visit.js:127 |  |  |  |
| completion-as-visit.js /erp/as?focus_order= | static/js/cs/completion-as-visit.js:104 |  |  |  |
| completion-desk.js /edit/ | static/js/cs/completion-desk.js:111, static/js/cs/completion-desk.js:147 |  |  |  |
| completion-desk.js /api/orders/completion? | static/js/cs/completion-desk.js:226 |  |  |  |
| completion-feed.js /api/orders/completion? | static/js/cs/completion-feed.js:212 |  |  |  |
| completion-settle.js /erp/api/users?team= | static/js/cs/completion-settle.js:27 |  |  |  |
| completion-settle.js /api/orders/ | static/js/cs/completion-settle.js:101 |  |  |  |
| completion-viewer.js /api/orders/ | static/js/cs/completion-viewer.js:278 |  |  |  |
| tablet-completion-sheet.js /api/orders/ | static/js/foms/tablet-completion-sheet.js:157, static/js/foms/tablet-completion-sheet.js:242 |  |  |  |

## JS 붙이는 표지 (8)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| completion-desk.js data-cmp-desk-day | static/js/cs/completion-desk.js:177 |  |  |  |
| completion-desk.js data-shown | static/js/cs/completion-desk.js:196 |  |  |  |
| completion-feed.js data-cmp-day | static/js/cs/completion-feed.js:171 |  |  |  |
| completion-settle.js data-cmp-bound | static/js/cs/completion-settle.js:66 |  |  |  |
| completion-viewer.js data-full | static/js/cs/completion-viewer.js:33 |  |  |  |
| completion-viewer.js data-foms-no-capture | static/js/cs/completion-viewer.js:213 |  |  |  |
| tablet-completion-sheet.js data-foms-label | static/js/foms/tablet-completion-sheet.js:87 |  |  |  |
| tablet-completion-sheet.js data-foms-cash-receipt-badge | static/js/foms/tablet-completion-sheet.js:271 |  |  |  |

## 화면이 넘기는 주소 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| tablet_completion_grid_body.html data-foms-sheet-url | templates/cs/partials/tablet_completion_grid_body.html | {{ url_for('erp_completion_page.erp_completion_tablet_sheet', order_id=row.id) }} |  |  |
| tablet_completion_sheet.html data-endpoint | templates/cs/partials/tablet_completion_sheet.html | /api/orders/{{ order_id }}/settlement/issue |  |  |

## DB 칸 (49)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| orders.id | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_chosung_scan.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| orders.status | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_feed.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| orders.created_at | foms/api/cs/dashboard.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| orders.is_erp_order | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py |  |  |  |
| orders.structured_data | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_chosung_scan.py, foms/services/cs/completion_feed.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| orders.erp_construction_date | foms/api/cs/dashboard.py, foms/services/cs/completion_feed.py |  |  |  |
| order_attachments.id | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.order_id | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.filename | foms/api/cs/dashboard.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.file_type | foms/api/cs/dashboard.py |  |  |  |
| order_attachments.category | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.as_log_id | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py |  |  |  |
| order_attachments.storage_key | foms/api/cs/dashboard.py, foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.created_at | foms/api/cs/dashboard.py, foms/services/cs/completion_work_days.py, foms/web/cs/completion_dashboard.py |  |  |  |
| order_attachments.user_id | foms/api/cs/dashboard.py |  |  |  |
| order_events.id | foms/api/cs/dashboard.py |  |  |  |
| order_events.order_id | foms/api/cs/dashboard.py |  |  |  |
| order_events.event_type | foms/api/cs/dashboard.py |  |  |  |
| order_events.payload | foms/api/cs/dashboard.py |  |  |  |
| order_events.created_by_user_id | foms/api/cs/dashboard.py |  |  |  |
| order_events.created_at | foms/api/cs/dashboard.py |  |  |  |
| security_logs.id | foms/api/cs/dashboard.py |  |  |  |
| security_logs.user_id | foms/api/cs/dashboard.py |  |  |  |
| security_logs.message | foms/api/cs/dashboard.py |  |  |  |
| users.id | foms/api/cs/dashboard.py |  |  |  |
| users.username | foms/api/cs/dashboard.py |  |  |  |
| users.name | foms/api/cs/dashboard.py |  |  |  |
| users.team | foms/api/cs/dashboard.py |  |  |  |
| users.created_at | foms/api/cs/dashboard.py |  |  |  |
| orders.customer_name | foms/services/cs/completion_as_visits.py, foms/services/cs/completion_chosung_scan.py, foms/services/cs/completion_work_days.py |  |  |  |
| orders.deleted_at | foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py |  |  |  |
| orders.as_axis_status | foms/services/cs/completion_as_visits.py |  |  |  |
| order_attachments.deleted_at | foms/services/cs/completion_as_visits.py, foms/services/cs/completion_work_days.py |  |  |  |
| orders.phone | foms/services/cs/completion_chosung_scan.py |  |  |  |
| orders.address | foms/services/cs/completion_chosung_scan.py |  |  |  |
| orders.product | foms/services/cs/completion_chosung_scan.py |  |  |  |
| orders.manager_name | foms/services/cs/completion_chosung_scan.py, foms/services/cs/completion_feed.py |  |  |  |
| orders.erp_phone_digits | foms/services/cs/completion_chosung_scan.py |  |  |  |
| orders.remake_status | foms/services/cs/completion_feed.py |  |  |  |
| order_construction_attempts.order_id | foms/services/cs/completion_feed.py, foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.status | foms/services/cs/completion_feed.py, foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.completed_at | foms/services/cs/completion_feed.py, foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.completion_note | foms/services/cs/completion_feed.py |  |  |  |
| order_construction_attempts.id | foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.started_at | foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.completed_by | foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.fail_reason | foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.evidence | foms/services/cs/completion_work_days.py |  |  |  |
| order_construction_attempts.created_at | foms/services/cs/completion_work_days.py |  |  |  |
