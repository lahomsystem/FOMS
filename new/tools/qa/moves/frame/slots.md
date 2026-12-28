# 공용 틀이 끼우는 조각과 꽂는 자리

공용 틀(`frame`)을 옮기며 지킬 차례를 적은 표다. 줄 번호는 옮기기를 시작한 날의 옛 틀 조각을 가리킨다. 틀을 다 옮기고 옛 코드를 지울 때 이 파일도 지운다.

## 1. 구역 틀 열 개

모두 `layout_head` → `head` · `styles` 자리 → `layout_nav` → `layout_flash` → `content` 자리 → `layout_scripts` → `scripts` 자리 차례로 끼운다. 다른 점만 적는다.

| 구역 틀 | 대표 화면 | 다른 점 |
| --- | --- | --- |
| admin | `/admin` | 없음 |
| auth | `/login` · `/profile` | 로그인 전에도 연다 |
| construction | `/erp/construction/dashboard` | 없음 |
| cs | `/erp/completion` · `/erp/settlement` | `head` 와 `styles` 사이에 `head_extra` 자리 |
| drawing | `/erp/drawing-workbench` | `styles` 뒤에 `head_extra` 자리 |
| measurement | `/erp/measurement` | 없음 |
| orders | `/erp/dashboard` · `/erp/history/` · `/add` | body 에 `erp-mobile-v2-layout` · `foms-wizard-active` · `foms-edit-embedded`(`embedded=1`) · `foms-edit-pane`(`pane=1`) 이 붙는다 |
| production · production_base | `/erp/production/home` · `/erp/production/materials` | 옛것과 새것 한 쌍. 줄 안에 쓴 모양 대신 `foms-layout-frame` 을 쓴다 |
| shipment | `/erp/shipment` | 없음 |
| wdcalculator | `/wdcalculator` | 없음 |

틀을 쓰지 않는 화면이 둘 있다. 협력사 화면(`partner` · `partner_portal`)과 회사 지식 화면(`brain/ds`)은 저마다 제 틀이 있고 기초 CSS 만 옛 주소에서 싣는다. 손님이 보는 공유 화면(`templates/orders/share_*.html` · `templates/share/*.html`)도 `foms-drawing-mobile.css` · `foms-lightbox.css` 를 옛 주소에서 바로 싣는다. 사진 크게 보기 스크립트는 그 화면과 틀이 모두 새것이면 `dist/frame-lightbox.js`, 하나라도 옛것이면 옛 `lightbox.js` 다. 그래서 옛 파일은 옮긴 뒤에도 그 자리에 둔다.

## 2. 끼우는 차례

`꽂는 자리` 칸이 찬 줄은 다른 구역의 조각이다. 새 틀도 같은 자리에서 같은 조건으로 부른다. 빈 줄은 틀의 것이거나 바깥 파일이다.


### 머리 `layout_head.html`

| 줄 | 무엇 | 파일 | 꽂는 자리 | 언제 |
| --- | --- | --- | --- | --- |
| 2 | 스크립트 | (줄 안 스크립트) |  |  |
| 17 | 조각 | `partials/shared/csrf_bootstrap.html` |  |  |
| 18 | 스크립트 | (줄 안 스크립트) |  |  |
| 52 | 스크립트 | (줄 안 스크립트) |  |  |
| 71 | 스크립트 | (줄 안 스크립트) |  |  |
| 163 | 스크립트 | (줄 안 스크립트) |  |  |
| 211 | 스크립트 | (줄 안 스크립트) |  |  |
| 232 | 스크립트 | (줄 안 스크립트) |  |  |
| 274 | 스크립트 | (줄 안 스크립트) |  |  |
| 298 | link | `favicon.svg` |  |  |
| 299 | link | 탭 그림 |  |  |
| 300 | link | `icons/foms-icon-192.png` |  |  |
| 301 | link | `icons/foms-icon-180.png` |  |  |
| 302 | link | `manifest.json` |  |  |
| 309 | link | `https://cdn.jsdelivr.net` |  |  |
| 310 | link | `https://cdnjs.cloudflare.com` |  |  |
| 311 | link | `https://cdn.socket.io` |  |  |
| 316 | link | `https://dapi.kakao.com` |  | 카카오 지도 열쇠가 있음 |
| 317 | link | `https://mts.daumcdn.net` |  | 카카오 지도 열쇠가 있음 |
| 318 | link | `https://t1.daumcdn.net` |  | 카카오 지도 열쇠가 있음 |
| 321 | CSS | `https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/css/bootstrap.min.css` |  |  |
| 323 | CSS | `https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css` |  |  |
| 325 | CSS | `css/foundation/style-pro-max.css` |  |  |
| 326 | CSS | `css/components/foms-theme-toggle.css` |  |  |
| 327 | CSS | `css/components/foms-ui-zoom.css` |  |  |
| 331 | CSS | `css/foundation/foms-tokens.css` |  |  |
| 333 | 조각 | `partials/shared/css_bundles/erp-pro.html` |  |  |
| 338 | CSS | (줄 안 CSS) |  | v2 셸의 업무 화면 |
| 362 | CSS | `https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css` |  | v2 셸의 업무 화면 |
| 363 | 조각 | `partials/shared/css_bundles/foms-mobile-surfaces.html` |  | v2 셸의 업무 화면 |
| 370 | 조각 | `partials/shared/css_bundles/foms-tablet-bundle.html` |  | 모바일 v2 가 켜진 업무 화면 |
| 379 | CSS | `css/foundation/foms-mobile-v2-surfaces-hide.css` |  | erp_mobile_v2_enabled |
| 381 | CSS | `css/foms/photo-capture.css` |  |  |
| 382 | CSS | `css/components/foms-sticky-action-bar.css` |  |  |
| 383 | CSS | `css/components/foms-mobile-select.css` |  |  |
| 386 | CSS | `dist/alerts-panel.css` | alerts_style | 새 alerts 켜짐 |
| 386 | CSS | `css/components/foms-notification-center.css` | alerts_style | 새 alerts 꺼짐 |
| 388 | CSS | `css/components/foms-change-reason.css` |  |  |
| 393 | CSS | `css/components/foms-channel-mark.css` |  |  |
| 395 | CSS | `css/components/foms-graft-cells.css` |  | graft_cells_any() |
| 398 | CSS | `https://cdn.jsdelivr.net/npm/flatpickr@4.6.13/dist/flatpickr.min.css` |  |  |
| 399 | CSS | `css/components/foms-flatpickr-theme.css` |  |  |
| 400 | CSS | (줄 안 CSS) |  |  |
| 673 | CSS | `dist/alerts-urgent.css` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 673 | CSS | `css/components/foms-urgent-alert.css` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 675 | 스크립트 | `dist/alerts-urgent.js` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 677 | 스크립트 | `js/foms/urgent-sound.js` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 678 | 스크립트 | `js/foms/foms-urgent-keytrap.js` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 679 | 스크립트 | `js/foms/foms-urgent-alert.js` | alerts_urgent | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 681 | 스크립트 | `js/erp-sub-nav-sticky.js` |  | 로그인했고 작은 창이 아님 |
| 686 | 스크립트 | `https://cdn.socket.io/4.5.4/socket.io.min.js` |  | 로그인했고 작은 창이 아니며 관리자 화면이 아님 |
| 687 | 스크립트 | (줄 안 스크립트) |  | 로그인했고 작은 창이 아니며 관리자 화면이 아님 |
| 689 | 스크립트 | (줄 안 스크립트) |  | 로그인했고 작은 창이 아니며 관리자 화면이 아님 |
| 851 | 스크립트 | (줄 안 스크립트) |  | 앞의 조건이 아닐 때 |

### 메뉴 `layout_nav.html`

| 줄 | 무엇 | 파일 | 꽂는 자리 | 언제 |
| --- | --- | --- | --- | --- |
| 73 | 조각 | `partials/shared/foms_ui_zoom_control.html` |  | 로그인함 |
| 242 | 조각 | `partials/shared/foms_tablet_rail.html` |  | 모바일 v2 가 켜진 업무 화면 |
| 243 | 스크립트 | `js/foms/tablet-rail-nav.js` |  | 모바일 v2 가 켜진 업무 화면 |

### 꼬리 `layout_scripts.html`

| 줄 | 무엇 | 파일 | 꽂는 자리 | 언제 |
| --- | --- | --- | --- | --- |
| 4 | 스크립트 | (줄 안 스크립트) |  |  |
| 62 | 스크립트 | `https://cdn.jsdelivr.net/npm/bootstrap@5.3.0-alpha1/dist/js/bootstrap.bundle.min.js` |  |  |
| 63 | 스크립트 | `js/foms/photo-capture.js` |  |  |
| 64 | 스크립트 | `dist/alerts-write.js` | alerts_write | 새 alerts 켜짐 |
| 64 | 스크립트 | `js/foms/notification-write.js` | alerts_write | 새 alerts 꺼짐 |
| 65 | 스크립트 | `js/foms/visual-viewport.js` |  |  |
| 66 | 스크립트 | `js/foms/theme.js` |  |  |
| 67 | 스크립트 | `js/foms/ui-zoom.js` |  |  |
| 68 | 스크립트 | `js/foms/font-scale.js` |  |  |
| 75 | 스크립트 | `js/foms/sync.js` |  |  |
| 76 | 스크립트 | `js/foms/offline-queue.js` |  |  |
| 80 | 조각 | `alerts/panel.html` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 80 | 조각 | `partials/shared/erp_mobile_notification_panel.html` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 81 | 스크립트 | `dist/alerts-panel.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 81 | 스크립트 | `js/foms/mobile-notification.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 83 | 스크립트 | `dist/alerts-focus.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 83 | 스크립트 | `js/foms/mobile-notification-focus.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 85 | 조각 | `alerts/urgent_call.html` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 85 | 조각 | `partials/shared/urgent_call.html` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 86 | 스크립트 | `dist/alerts-urgent-call.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 86 | 스크립트 | `js/foms/urgent-call-order.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 87 | 스크립트 | `js/foms/urgent-call.js` | alerts_windows | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 89 | CSS | `css/components/foms-drawing-alert.css` |  | 로그인했고 작은 창이 아님 |
| 90 | 스크립트 | `js/foms/foms-drawing-alert.js` |  | 로그인했고 작은 창이 아님 |
| 92 | 조각 | `notice_board/popup.html` | notices | 로그인했고 작은 창이 아님 그리고 새 notice_board 켜짐 |
| 92 | 조각 | `partials/shared/notice_popup.html` | notices | 로그인했고 작은 창이 아님 그리고 새 notice_board 꺼짐 |
| 93 | 스크립트 | `dist/overlay-fab.js` | overlay_button | 로그인했고 작은 창이 아님 |
| 94 | 조각 | `my_tasks/shell.html` | my_tasks | 로그인했고 작은 창이 아님 그리고 flag_my_tasks |
| 97 | 스크립트 | `dist/alerts-sync.js` | alerts_live | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 97 | 스크립트 | `js/foms/foms-alert-sync.js` | alerts_live | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 98 | 스크립트 | `dist/alerts-push.js` | alerts_live | 로그인했고 작은 창이 아님 그리고 새 alerts 켜짐 |
| 98 | 스크립트 | `js/foms/mobile-push.js` | alerts_live | 로그인했고 작은 창이 아님 그리고 새 alerts 꺼짐 |
| 103 | 스크립트 | `js/foms/a2hs-prompt.js` |  |  |
| 104 | 스크립트 | `js/components/foms-mobile-select.js` |  |  |
| 105 | 스크립트 | `js/foms/fragment-loader.js` |  |  |
| 106 | 스크립트 | `js/foms/tablet-side-sheet.js` |  |  |
| 107 | 스크립트 | `js/foms/tablet-density-toggle.js` |  |  |
| 108 | 스크립트 | `js/foms/tablet-measure-form.js` | measure_form | 새 measure_form 꺼짐 |
| 111 | 스크립트 | `dist/alimtalk-trace.js` | alimtalk | 새 alimtalk 켜짐 |
| 111 | 스크립트 | `js/orders/erp-alimtalk-trace.js` | alimtalk | 새 alimtalk 꺼짐 |
| 113 | 스크립트 | `js/orders/order-change-reason.js` | order_reasons |  |
| 114 | 스크립트 | `js/orders/order-delete-reason.js` | order_reasons |  |
| 115 | 스크립트 | `js/foms/tablet-measurement.js` | measure_form | 새 measure_form 꺼짐 |
| 117 | 스크립트 | `js/foms/rum-baseline.js` |  | flag_rum_baseline |
| 119 | 스크립트 | `js/foms/scroll-stuck-probe.js` |  | flag_rum_baseline |
| 122 | 스크립트 | `js/runtime/script.js` |  |  |
| 123 | 스크립트 | `js/runtime/upload-progress.js` |  |  |
| 124 | 스크립트 | `js/foms/as-kind-toggle.js` |  |  |
| 127 | 스크립트 | (줄 안 스크립트) |  |  |
| 392 | 스크립트 | (줄 안 스크립트) |  |  |
| 1087 | CSS | (줄 안 CSS) |  |  |
| 1456 | 스크립트 | (줄 안 스크립트) |  |  |
| 1660 | 스크립트 | `https://cdn.jsdelivr.net/npm/flatpickr@4.6.13/dist/flatpickr.min.js` |  |  |
| 1661 | 스크립트 | `https://cdn.jsdelivr.net/npm/flatpickr@4.6.13/dist/l10n/ko.js` |  |  |
| 1665 | 스크립트 | `js/runtime/foms-release-watch.js` |  | 로그인함 |
| 1666 | 스크립트 | `js/foms/partner-order-filter.js` |  | 로그인함 |
| 1667 | 스크립트 | `js/global-nav-runtime.js` |  | 로그인함 |
| 1670 | 스크립트 | `js/foms/foms-nav-triage-badge.js` |  | 로그인함 |
| 1672 | 스크립트 | `js/foms/graft-cells.js` |  | 로그인함 그리고 graft_cells_any() |
| 1685 | 스크립트 | `js/foms/erp-mine-only.js` |  | 주소가 `/erp/` 로 시작 |
| 1686 | 스크립트 | `js/foms/erp-quest-approve.js` | order_board | 주소가 `/erp/` 로 시작 |
| 1687 | 스크립트 | `js/runtime/erp-shell.js` |  | 주소가 `/erp/` 로 시작 |
| 1688 | 조각 | `partials/shared/js_chains/erp-dashboard-entry.html` | order_board | 주소가 `/erp/` 로 시작 |
| 1688 | 스크립트 | `js/orders/erp-dashboard-entry.js` | order_board | 주소가 `/erp/` 로 시작 |
| 1690 | 스크립트 | `js/foms/order-items-md.js` | order_board | 주소가 `/erp/` 로 시작 |
| 1691 | 스크립트 | `js/foms/draft_resume.js` | order_board | 주소가 `/erp/` 로 시작 |

## 3. 꽂는 자리

| 이름 | 무엇이 들어가나 |
| --- | --- |
| alerts_style | 알림 묶음의 모양. 머리 CSS 가운데 자리 |
| alerts_urgent | 긴급 알림 창의 모양과 스크립트. 머리 끝 |
| alerts_write | 알림 쓰기 요청 도우미. 꼬리 맨 앞 |
| alerts_windows | 알림 창 · 긴급 호출 창과 그 스크립트 |
| notices | 공지 팝업 |
| overlay_button | 떠 있는 단추(바탕의 새 코드) |
| my_tasks | 내 할 일 창 |
| alerts_live | 실시간 알림 맞추기 · 푸시 받기 |
| measure_form | 태블릿 실측 입력. 새 실측 입력이 켜지면 비운다 |
| alimtalk | 알림톡 보낸 자취 |
| order_reasons | 주문 바꾸는 · 지우는 까닭 묻기 |
| order_board | `/erp/` 화면에서만: 현황판 · 퀘스트 승인 · 이어 쓰기 |

## 4. 다른 코드가 찾는 전역 이름

틀의 옛 스크립트가 `window` 에 내놓고 틀 밖의 코드가 부르는 이름이다. 새 틀도 같은 이름과 같은 꼴로 내놓는다. `__FOMS_…_BOUND` 꼴은 두 번 묶이지 않게 막는 표시라 새 코드도 그대로 세운다. 그래야 옛 것과 새 것이 한 문서에 함께 실려도 한쪽만 돈다.

| 작업 | 이름 | 내놓는 파일 | 부르는 파일 수 | 예 |
| --- | --- | --- | --- | --- |
| f1 | `FOMS_DEBUG` | layout_head.html | 7 | `urgent.ts` |
| f1 | `__appSocket` | layout-head-init.js, layout_head.html | 6 | `live.ts` |
| f1 | `fomsCsrfToken` | csrf_bootstrap.html | 15 | `urgent.ts` |
| f1 | `fomsH2cOptions` | layout_head.html | 7 | `capture.ts` |
| f1 | `fomsUiZoom` | layout_head.html | 28 | `capture.ts` |
| f1 | `getAppSocket` | layout-head-init.js, layout_head.html | 2 | `live-socket.ts` |
| f2 | `MY_ROLE` | layout_scripts.html | 7 | `foms-admin-override.js` |
| f2 | `fomsFlashToast` | alpine-store.js | 5 | `visit.ts` |
| f2 | `fomsShowToast` | alpine-store.js | 31 | `send_preview.ts` |
| f3 | `FOMSNotificationBadge` | layout-scripts-chat.js, layout_scripts.html | 13 | `panel.ts` |
| f3 | `GlobalImageViewer` | layout-scripts-core.js, layout_scripts.html | 39 | `peek-view.ts` |
| f3 | `downloadBlueprint` | blueprint-viewer-global.js, layout_scripts.html | 1 | `blueprint.ts` |
| f3 | `erpReplaceThumbnailsWithPresigned` | layout-scripts-core.js, layout_scripts.html | 2 | `erp-dashboard-attachments.js` |
| f3 | `escapeHtml` | layout-scripts-chat.js, layout_scripts.html | 28 | `html.ts` |
| f3 | `fomsIsMobileImageViewer` | layout-scripts-core.js, layout_scripts.html | 1 | `mobile-detail-attachments.js` |
| f3 | `openBlueprintViewer` | blueprint-viewer-global.js, layout_scripts.html | 7 | `blueprint.ts` |
| f4 | `FOMS_ERP_SHELL` | erp-shell.js | 17 | `overlay.ts` |
| f6 | `fomsMutationFetch` | foms-write.js | 20 | `parts-request.ts` |
| f6 | `fomsOfflineEnqueueRequest` | sync.js | 2 | `draft-device.js` |
| f6 | `fomsOfflineForget` | sync.js | 2 | `draft-device.js` |
| f6 | `fomsOfflineHold` | sync.js | 1 | `draft-device.js` |
| f6 | `fomsOfflineSendKey` | offline-queue.js | 1 | `draft-device.js` |
| f6 | `fomsOfflineStore` | sync.js | 1 | `draft-device.js` |
| f6 | `fomsRegisterServiceWorker` | sync.js | 2 | `push_device.ts` |
| f6 | `fomsWriteFetch` | foms-write.js | 10 | `requests.ts` |
| f7 | `FOMSDrawingAlert` | foms-drawing-alert.js | 4 | `sync.ts` |
| f7 | `FOMSPhotoCapture` | photo-capture.js | 2 | `as-camera-bar.js` |
| f7 | `FOMS_ERP_MINE_ONLY` | erp-mine-only.js | 2 | `tower.ts` |
| f7 | `FOMS_SCHEDULE_MAP` | foms-schedule-map.js | 3 | `map.ts` |
| f7 | `FomsInspectViewer` | inspect-photo-viewer.js | 2 | `inspect-photos-draft.ts` |
| f7 | `FomsReasonSheet` | foms-reason-sheet.js | 8 | `reason-sheet.ts` |
| f7 | `FomsSaveImage` | save-image.js | 5 | `save-image.ts` |
| f7 | `FomsVoiceInput` | voice-input.js | 1 | `wizard.js` |
| f7 | `compressImageFile` | upload-progress.js | 10 | `photos.ts` |
| f7 | `fomsAsKindValue` | as-kind-toggle.js | 2 | `as-dashboard.js` |
| f7 | `fomsBindAttachmentPreviewImageZoom` | attachment-preview-zoom.js | 4 | `mobile-detail-attachments.js` |
| f7 | `fomsBindAttachmentPreviewModalZoomReset` | attachment-preview-zoom.js | 3 | `mobile-detail-attachments.js` |
| f7 | `fomsEnsureAsUploadAnchor` | upload-progress.js | 2 | `as-dashboard.js` |
| f7 | `fomsGetUploadQueuePolicy` | upload-progress.js | 3 | `upload.ts` |
| f7 | `fomsIsPhotoCategory` | upload-progress.js | 2 | `photos.ts` |
| f7 | `fomsMountErpAttachmentPreviewGalleries` | erp-attachment-preview-open.js | 4 | `drawings.ts` |
| f7 | `fomsMountLightboxes` | lightbox.js | 1 | `order_detail_split_panel.html` |
| f7 | `fomsOpenAttachmentPreviewFromRecord` | attachment-preview-modal-bridge.js | 1 | `dashboard.js` |
| f7 | `fomsOpenErpAttachmentPreviewModal` | erp-attachment-preview-open.js | 1 | `wizard-attachments.js` |
| f7 | `fomsPrepareUploadFiles` | upload-progress.js | 3 | `upload.ts` |
| f7 | `fomsRunLimitedQueue` | upload-progress.js | 2 | `erp-dashboard-drawing.js` |
| f7 | `fomsUploadOrderAttachmentsBatch` | upload-progress.js | 17 | `photo-upload.ts` |
| f7 | `openAttachmentPreviewModal` | attachment-preview-modal-bridge.js | 2 | `erp-dashboard-attachments.js` |
| f7 | `uploadWithProgress` | upload-progress.js | 2 | `workbench_detail_body.html` |

`fetch` 도 감싼다. 새 버전 알림(`foms-release-watch.js`)과 CSRF 조각(`csrf_bootstrap.html`)이 차례로 감싸므로 그 차례를 지킨다.

### 틀이 보내는 이벤트

| 이름 | 보내는 파일 | 듣는 파일 수 |
| --- | --- | --- |
| `resize` | ui-zoom.js | 60 |
| `foms:main-content-swapped` | erp-shell.js | 63 |
| `foms:erp-shell-fragment-swapped` | fragment-loader.js, erp-shell.js | 84 |
| `foms:shell-fragment-checked` | erp-shell.js | 2 |
| `foms:sync-changed` | foms-write.js, sync.js | 0 |
| `foms:erp-mine-only-changed` | erp-mine-only.js | 2 |
| `input` | foms-mobile-select.js, voice-input.js | 375 |
| `change` | foms-mobile-select.js, photo-capture.js | 266 |

## 5. 아무도 싣지 않는 옛 파일

아래 파일은 어느 화면도 싣지 않는다. 같은 일을 하는 스크립트가 틀 조각 안에 들어 있고, 화면에서 도는 것은 그쪽이다. 그래서 틀 조각 안의 것을 옮기고 이 파일들은 옮기지 않는다.

- `layout-head-init.js` — 머리 689줄부터
- `foms-pointer-hint-boot.js · foms-screen-hint-boot.js · foms-viewport-hint-boot.js` — 머리의 줄 안 스크립트
- `foms-shell-mode-boot.js · foms-theme-boot.js` — 머리의 줄 안 스크립트
- `layout-scripts-core.js` — 꼬리 392줄부터
- `layout-scripts-chat.js` — 꼬리 1456줄부터
- `blueprint-viewer-global.js` — 꼬리 127줄부터
