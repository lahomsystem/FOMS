/** 가까운 일정을 찾아 그린다. */
import { esc, fmtDate, localDateIso, markScheduleLinkApplied, parseYmdDate, searchState } from './nearby';

// 탭별 pre-computed 리스트 (백엔드에서 각각 계산해 내려줌)
let lists = { distance: [], date: [], combined: [] };

// 일정찾기 성공 응답 기준 좌표 (지도 모달 출발점)
export let refLat = null;
export let refLng = null;
export let refAddress = '';

// 정렬은 백엔드 담당 — renderResults는 표시만 수행
function renderResults(items, sortType) {
  const resList = document.getElementById('scheduleSearchResults');
  if (!resList) return;
  const today = localDateIso();
  resList.innerHTML = '';
  if (!items || items.length === 0) {
    resList.innerHTML = `<div class="text-center py-5 text-muted">
            <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
            <p>해당 기준으로 조회된 일정이 없습니다.</p></div>`;
    return;
  }
  items.forEach(item => {
    const el = document.createElement('a');
    el.className = 'list-group-item list-group-item-action p-3';
    el.href = `/edit/${esc(item.id)}?open=erp-order`;
    let badgeClass = 'bg-secondary';
    if (item.type === '상차') badgeClass = 'bg-warning text-dark';
    else if (item.type === '시공') badgeClass = 'bg-success';
    let extraBadge = '';
    if (sortType === 'distance' && item.dist_km != null) {
      extraBadge = `<span class="badge bg-info text-dark ms-1">직선 ${esc(item.dist_km)}km</span>`;
    } else if (sortType === 'date' && item.date) {
      const itemDate = parseYmdDate(item.date);
      const todayDate = parseYmdDate(today);
      if (itemDate && todayDate) {
        const days = Math.round((itemDate - todayDate) / 86400000);
        if (days >= 0) extraBadge = `<span class="badge bg-info text-dark ms-1">D+${days}</span>`;
      }
    } else if (sortType === 'combined') {
      extraBadge = `<span class="badge bg-secondary ms-1">거리+날짜 최적</span>`;
    }
    const itemLat = Number(item.lat);
    const itemLng = Number(item.lng);
    const mapBtnHtml = (Number.isFinite(itemLat) && Number.isFinite(itemLng))
      ? `<button type="button" class="btn btn-sm btn-outline-info schedule-map-btn"
                data-lat="${itemLat}" data-lng="${itemLng}"
                data-address="${esc(item.address)}" data-name="${esc(item.customer_name)}"
                data-score-text="${esc(item.score_text || '')}">
                <i class="fas fa-map"></i> 지도
              </button>`
      : '<span></span>';
    // '이 일정에 매칭'(T3) — 기준 AS id는 모달을 연 버튼이 남긴 _searchState.excludeId.
    // 없으면(주소 재검색 등으로 컨텍스트 유실) 버튼 자체를 렌더하지 않는다: 대상 없는
    // 버튼이 눌리면 어디에도 못 쓰고 조용히 실패한다.
    const linkBtnHtml = searchState.excludeId
      ? `<button type="button" class="btn btn-sm btn-outline-primary js-as-schedule-link"
                data-ref-order-id="${esc(item.id)}" data-ref-date="${esc(item.date)}">
                <i class="fas fa-link"></i> 이 일정에 매칭
              </button>`
      : '';
    el.innerHTML = `
            <div class="d-flex w-100 justify-content-between align-items-center mb-2">
              <div>
                <span class="badge ${badgeClass} me-2">${esc(item.type)}</span>
                <span class="fw-bold">${fmtDate(item.date)}</span>
                <span class="mx-2 text-muted">|</span>
                <span class="fw-semibold">${esc(item.customer_name)}</span>
                ${extraBadge}
              </div>
              <small class="text-muted">#${esc(item.id)}</small>
            </div>
            <p class="mb-1 text-dark">
              <i class="fas fa-map-marker-alt text-danger me-1"></i> ${esc(item.address)}
              ${item.score_text ? `<span class="badge bg-light text-dark border ms-2"><i class="fas fa-car-side me-1"></i>${esc(item.score_text)}</span>` : ''}
            </p>
            <div class="d-flex justify-content-between align-items-end mt-1">
              <span class="as-schedule-result__btns">${mapBtnHtml}${linkBtnHtml}</span>
              <small class="text-primary fw-bold"><i class="fas fa-external-link-alt"></i> 바로가기</small>
            </div>
            ${linkBtnHtml ? '<div class="as-schedule-link-msg text-danger small mt-1" role="alert"></div>' : ''}`;
    resList.appendChild(el);
  });
  // 기존 링크 표시는 매칭 직후와 **같은 함수**를 탄다 — 라벨/비활성/클래스를 여기서
  // 따로 조립하면 두 구현이 반드시 갈라진다(모달 재오픈 시 '매칭됨' 소실 회귀).
  // 링크는 있는데 후보 목록에 그 주문이 없으면 activeBtn=null → 전부 '매칭 변경'(정확한 표시).
  if (searchState.linkedRefId) {
    markScheduleLinkApplied(
      Array.from(resList.querySelectorAll('.js-as-schedule-link'))
        .find((b) => b.dataset.refOrderId === searchState.linkedRefId) || null
    );
  }
}

// API 호출 + 결과 렌더링 — 버튼 클릭/재검색 공통 사용
export async function runSearch(address, excludeId, lat, lng) {
  const tabs = document.getElementById('scheduleSortTabs');
  if (tabs) {
    tabs.style.display = 'none';
    tabs.querySelectorAll('.nav-link').forEach((t, i) => t.classList.toggle('active', i === 0));
  }
  const radiusBadge = document.getElementById('scheduleSearchRadiusBadge');
  if (radiusBadge) radiusBadge.style.display = 'none';
  const mapLink = document.getElementById('scheduleMapLink');
  if (mapLink) mapLink.style.display = 'none';
  const fallbackAlert = document.getElementById('scheduleSearchFallbackAlert');
  if (fallbackAlert) fallbackAlert.style.display = 'none';
  const resList = document.getElementById('scheduleSearchResults');
  if (resList) resList.innerHTML = '<div class="text-center py-4"><div class="spinner-border text-primary" role="status"></div><div class="mt-2 text-muted small">주변 일정을 검색 중입니다...</div></div>';

  refLat = null;
  refLng = null;
  refAddress = '';

  try {
    const params = new URLSearchParams({ address });
    if (excludeId) params.append('exclude_id', excludeId);
    if (lat && lng) { params.append('lat', lat); params.append('lng', lng); }
    const res = await fetch(`/api/orders/nearby?${params.toString()}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    const hasAny = data.success &&
      ((data.by_distance && data.by_distance.length) ||
       (data.by_date && data.by_date.length) ||
       (data.by_combined && data.by_combined.length));

    if (!hasAny) {
      if (resList) resList.innerHTML = `
              <div class="text-center py-5 text-muted">
                <i class="fas fa-calendar-times mb-2" style="font-size:2rem;"></i>
                <p>30km 반경 내에 예정된 출고/시공 일정이 없습니다.</p>
              </div>`;
      return;
    }

    lists = {
      distance: data.by_distance || [],
      date:     data.by_date     || [],
      combined: data.by_combined || [],
    };

    if (typeof data.ref_lat === 'number' && Number.isFinite(data.ref_lat) &&
        typeof data.ref_lng === 'number' && Number.isFinite(data.ref_lng)) {
      refLat = data.ref_lat;
      refLng = data.ref_lng;
      refAddress = String(address || '');
    }

    // geocoding 실패(fallback) 시 경고 표시
    if (fallbackAlert) {
      fallbackAlert.style.display = data.search_radius_km ? 'none' : '';
    }
    if (radiusBadge && data.search_radius_km) {
      document.getElementById('scheduleSearchRadiusText').textContent =
        `반경 ${data.search_radius_km}km 내 검색 결과`;
      radiusBadge.style.display = 'block';
    }
    if (mapLink) {
      const kakaoUrl = (data.ref_lat && data.ref_lng)
        ? `https://map.kakao.com/link/to/${encodeURIComponent(address)},${data.ref_lat},${data.ref_lng}`
        : `https://map.kakao.com/?q=${encodeURIComponent(address)}`;
      mapLink.href = kakaoUrl;
      mapLink.style.display = '';
    }
    if (tabs) tabs.style.display = '';
    renderResults(lists.distance, 'distance');
  } catch (err) {
    console.error(err);
    if (resList) resList.innerHTML = '<div class="text-center py-3 text-danger">오류가 발생했습니다.</div>';
  }
}

function onSortClick(e) {
  const tab = e.target.closest('[data-sort]');
  if (!tab) return;
  this.querySelectorAll('.nav-link').forEach(t => t.classList.remove('active'));
  tab.classList.add('active');
  renderResults(lists[tab.dataset.sort] || [], tab.dataset.sort);
}
