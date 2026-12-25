/** 주소 찾기 창에서 고른 주소를 주문서에 넣는다. */
import { escapeHtml } from './words';

export function bindAddressSearch(): void {
  // ERP Order: 주소 입력 (통합 - 찾기 버튼으로 주소 검색 또는 직접 입력 가능)
  const addrInput = document.getElementById('erp-address');

  // ERP Order: 주소 검색 모달 (선택 후 '입력' 버튼으로 한꺼번에 적용)
  const addrModalEl = document.getElementById('erpAddressSearchModal');
  const addrModal = addrModalEl ? new bootstrap.Modal(addrModalEl) : null;
  const addrModalQuery = document.getElementById('erp-address-modal-query');
  const addrModalSearchBtn = document.getElementById('erp-address-modal-search-btn');
  const addrModalStatus = document.getElementById('erp-address-modal-status');
  const addrModalResults = document.getElementById('erp-address-modal-results');
  const addrModalApplyBtn = document.getElementById('erp-address-modal-apply-btn');
  const openSearchBtn = document.getElementById('erp-address-search-btn');

  let selectedModalAddress = '';

  async function doAddressSearch(query) {
      if (!query || !query.trim()) return;
      selectedModalAddress = '';
      if (addrModalStatus) addrModalStatus.textContent = '검색 중...';
      if (addrModalResults) addrModalResults.innerHTML = '';
      try {
          const qs = new URLSearchParams({ q: query.trim(), size: '10' });
          const res = await fetch(`/api/address/search?${qs.toString()}`);
          const data = await res.json();
          if (!data.success) {
              if (addrModalStatus) addrModalStatus.textContent = data.message || '검색 실패';
              return;
          }
          const results = data.results || [];
          if (addrModalStatus) addrModalStatus.textContent = `${results.length}건 검색됨. 주소를 선택한 뒤 상세주소 입력 후 '입력' 버튼을 누르세요.`;
          results.forEach(r => {
              const item = document.createElement('button');
              item.type = 'button';
              item.className = 'list-group-item list-group-item-action';
              const base = r.road_address_name || r.address_name || '-';
              const main = r.building_name ? `${base}, ${r.building_name}` : base;
              const sub = [r.building_name, r.region_3depth_name].filter(Boolean).join(' · ');
              item.innerHTML = `<div class="fw-semibold">${escapeHtml(main)}</div>${sub ? `<div class="small text-muted">
${escapeHtml(sub)}</div>` : ''}`;
              item.addEventListener('click', () => {
                  selectedModalAddress = main;
                  addrModalResults.querySelectorAll('.list-group-item').forEach(el => el.classList.remove('active'));
                  item.classList.add('active');
              });
              addrModalResults.appendChild(item);
          });
      } catch (e) {
          if (addrModalStatus) addrModalStatus.textContent = `검색 실패: ${String(e?.message || e)}`;
      }
  }

  if (addrModalApplyBtn) {
      addrModalApplyBtn.addEventListener('click', () => {
          const detailEl = document.getElementById('erp-address-modal-detail');
          const detail = detailEl ? (detailEl.value || '').trim() : '';
          const full = selectedModalAddress ? (detail ? `${selectedModalAddress} ${detail}` : selectedModalAddress) : detail;
          if (addrInput) addrInput.value = full;
          if (addrModal) addrModal.hide();
      });
  }

  if (openSearchBtn && addrModal) {
      openSearchBtn.addEventListener('click', () => {
          selectedModalAddress = '';
          if (addrModalQuery) addrModalQuery.value = addrInput?.value || '';
          if (addrModalStatus) addrModalStatus.textContent = '';
          if (addrModalResults) addrModalResults.innerHTML = '';
          const detailEl = document.getElementById('erp-address-modal-detail');
          if (detailEl) detailEl.value = '';
          addrModal.show();
          setTimeout(() => addrModalQuery?.focus(), 200);
      });
  }

  if (addrModalEl) {
      addrModalEl.addEventListener('hidden.bs.modal', () => { selectedModalAddress = ''; });
  }

  if (addrModalSearchBtn) {
      addrModalSearchBtn.addEventListener('click', () => doAddressSearch(addrModalQuery?.value || ''));
  }
  if (addrModalQuery) {
      addrModalQuery.addEventListener('keydown', (e) => {
          if (e.key === 'Enter') {
              e.preventDefault();
              doAddressSearch(addrModalQuery.value);
          }
      });
  }
}
