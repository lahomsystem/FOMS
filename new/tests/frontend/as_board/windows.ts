/** 일정 찾기 · 영업 택배 · 사진 창. 템플릿이 그리는 것 가운데 스크립트가 찾는 자리만 담는다. */

const sortTabs = (id: string, name: string, more = ''): string => `<ul class="nav nav-tabs" id="${id}"${more}>
  ${['distance', 'date', 'combined'].map((sort, at) => `<li class="nav-item"><button type="button" class="nav-link${at ? '' : ' active'}" ${name}="${sort}">
    <i class="fas"></i>${sort}</button></li>`).join('')}</ul>`;

/** 가까운 일정 찾기 창과 지도 창. */
export const SEARCH = `<div class="modal fade" id="scheduleSearchModal"><a id="scheduleMapLink" href="#" style="display:none;">카카오지도 보기</a>
  <input type="text" id="scheduleSearchAddr"><button type="button" id="scheduleSearchRetryBtn">재검색</button>
  <div id="scheduleSearchFallbackAlert" style="display:none;">주소를 찾을 수 없습니다.</div>
  <div id="scheduleSearchRadiusBadge" style="display:none;"><span id="scheduleSearchRadiusText"></span></div>
  ${sortTabs('scheduleSortTabs', 'data-sort', ' style="display:none;"')}<div class="list-group" id="scheduleSearchResults"></div></div>`;
export const MAP = '<div class="modal fade" id="scheduleMapModal"></div>';

export const findButton = ({ address = '서울시 중구 1', lat = '37.5', lng = '127.1', linked = '' } = {}): string => `<button type="button"
  class="find-schedule-btn" data-order-id="7" data-address="${address}" data-lat="${lat}" data-lng="${lng}" data-linked-ref-order-id="${linked}">
  <i class="fas fa-search"></i></button>`;

/** 영업 택배를 실측 일정에 태우는 창. */
export const DELIVERY = `<div class="modal fade" id="salesDeliveryModal"><div id="salesDeliveryModalSubtitle"></div><span id="salesDeliveryModalAddress"></span>
  <span id="salesDeliveryRadius"></span>${sortTabs('salesDeliverySortTabs', 'data-sd-sort')}<div id="salesDeliveryResults"></div>
  <div class="d-none" id="salesDeliveryEmpty"><button type="button" class="js-as-sd-parcel in-empty">택배로 보내기</button>
  <input type="text" id="salesDeliveryCarrier"><input type="text" id="salesDeliveryTracking"></div>
  <button type="button" class="js-as-sd-parcel in-footer">택배로 보내기</button><span class="js-as-sd-modal-msg"></span></div>`;

export const openButton = ({ address = '서울시 중구 1', lat = '37.5', lng = '127.1', customer = '홍길동', reassign = false } = {}): string => `<button
  type="button" class="js-as-sd-open" data-address="${address}" data-lat="${lat}" data-lng="${lng}" data-customer-name="${customer}"
  ${reassign ? 'data-reassign="1"' : ''}><i class="fas"></i></button>`;

/** 영업 택배 칸. */
export const deliveryCell = (...buttons: string[]): string =>
  `<div class="erp-as-sd-cell" data-as-sd-cell="7">${buttons.join('')}<span class="js-as-sd-msg"></span></div>`;
export const actionButton = (hook: string): string => `<button type="button" class="erp-as-sd-icon ${hook}"><i class="fas"></i></button>`;

/** 사진 창. */
export const PHOTOS = `<div class="modal fade" id="asErpAttachmentsCategoryModal"><div id="erp-attachments-category-tabs"></div>
  <input type="file" id="as-modal-upload-input" multiple><button type="button" id="as-modal-upload-btn">AS 사진 추가</button>
  <div id="as-modal-upload-status" style="display: none;"></div><div id="erp-attachments-category-gallery"></div>
  <button type="button" id="as-modal-channel-push-btn">AS PUSH</button></div>`;
