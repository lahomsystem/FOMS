/** 가까운 일정 찾기 창을 열고, 찾은 일정에 잇는다. */
import { buildAsDashboardUrl } from './config';
import { orderIdOf } from './orders';
import { postScheduleLink, scheduleLinkErrorText } from './schedule-link';
import { refAddress, refLat, refLng, runSearch } from './search';
import { showFeedback } from './state';

// 재검색 시 사용할 현재 주문 컨텍스트.
// linkedRefId = 이 AS 건에 이미 걸려 있는 기준 주문 id(서버 렌더 data-linked-ref-order-id).
// /api/orders/nearby 는 링크를 모르므로 이 값이 없으면 모달을 다시 열 때마다
// 이미 매칭된 후보가 미매칭('이 일정에 매칭')으로 그려진다.
export let searchState = { excludeId: null, lat: null, lng: null, linkedRefId: '' };

export function esc(s) {
  if (s == null) return '';
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

export function fmtDate(d) {
  const m = d && d.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  return m ? `${parseInt(m[2])}월 ${parseInt(m[3])}일` : esc(d || '');
}

export function localDateIso() {
  const d = new Date();
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, '0'),
    String(d.getDate()).padStart(2, '0')
  ].join('-');
}

export function parseYmdDate(value) {
  const m = String(value || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return null;
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
}

async function onFindScheduleClick(e) {
  const btn = e.target.closest('.find-schedule-btn');
  if (!btn) return;
  const addr = btn.dataset.address;
  const orderId = orderIdOf(btn);
  const btnLat = btn.dataset.lat;
  const btnLng = btn.dataset.lng;
  const modalEl = document.getElementById('scheduleSearchModal');
  if (!modalEl) { alert('페이지를 새로고침(F5) 해주세요.'); location.reload(); return; }

  const addrEl = document.getElementById('scheduleSearchAddr');
  if (addrEl) addrEl.value = addr;
  searchState = {
    excludeId: orderId,
    lat: btnLat,
    lng: btnLng,
    linkedRefId: String(btn.dataset.linkedRefOrderId || ''),
  };
  new bootstrap.Modal(modalEl).show();
  await runSearch(addr, orderId, btnLat, btnLng);
}

// 주소 수정 후 재검색 — 잘못된 주소 직접 고쳐서 다시 검색 가능
const retryBtn = document.getElementById('scheduleSearchRetryBtn');

async function onSearchRetry() {
  const addrEl = document.getElementById('scheduleSearchAddr');
  const newAddr = addrEl ? addrEl.value.trim() : '';
  if (!newAddr) return;
  // 재검색 시 lat/lng는 초기화 (새 주소 기준 geocoding)
  await runSearch(newAddr, searchState.excludeId, null, null);
}

/**
 * 매칭 상태 표시의 단일 경로 — 걸린 버튼은 '매칭됨'(눌러서 해제), 나머지는 '매칭 변경'
 * (1 AS = 1 링크). 매칭 직후와 모달 최초 렌더가 이 함수를 공유한다(renderResults 말미 호출).
 * activeBtn=null 이면 전부 '매칭 변경'. '매칭됨' 버튼은 글자는 그대로 두고 누르면 해제 확인이
 * 뜬다(js-as-schedule-unlink — 마우스를 올리면 안내 말풍선).
 */
export function markScheduleLinkApplied(activeBtn) {
  const resList = document.getElementById('scheduleSearchResults');
  if (!resList) return;
  resList.querySelectorAll('.js-as-schedule-link').forEach(function (b) {
    const isActive = b === activeBtn;
    b.textContent = isActive ? '매칭됨' : '매칭 변경';
    b.disabled = false;
    b.classList.toggle('btn-outline-primary', !isActive);
    b.classList.toggle('btn-success', isActive);
    b.classList.toggle('js-as-schedule-unlink', isActive);
    if (isActive) b.title = '눌러서 매칭을 해제합니다';
    else b.removeAttribute('title');
  });
}

// 결과 행 전체가 <a href="/edit/...">라 stopPropagation+preventDefault가 첫 줄이어야 한다
// (지도 버튼 선례). 없으면 요청은 날아가지만 화면이 편집 페이지로 이탈해 결과를 못 본다.
//
// 매칭 = 출고 탭 [넣기]와 같은 길(서버가 방문일 · 담당 · 연결 기록을 한 번에 쓴다) — 화면이 방문일을
// 따로 저장하지 않는다. 방문일이 이미 다르면 서버가 409(AS_VISIT_CONFLICT)로 알려 주고,
// 확인을 받으면 force 로 다시 보낸다.
async function onScheduleLinkClick(e) {
  const btn = e.target.closest('.js-as-schedule-link');
  if (!btn) return;
  e.stopPropagation();
  e.preventDefault();
  const asOrderId = searchState.excludeId;
  if (!asOrderId) return;
  const row = btn.closest('.list-group-item');
  const msgEl = row ? row.querySelector('.as-schedule-link-msg') : null;
  function notify(text) {
    if (msgEl) msgEl.textContent = text;
    else showFeedback(text, true);
  }
  if (msgEl) msgEl.textContent = '';
  const isUnlink = btn.classList.contains('js-as-schedule-unlink');
  if (isUnlink && !window.confirm('이 기준 일정 매칭을 해제할까요? 출고 일정에 넣어 바뀐 방문일과 담당은 매칭 전으로 되돌립니다(그 뒤 직접 바꾼 값은 그대로 둡니다).')) return;
  btn.disabled = true;
  try {
    let res;
    if (isUnlink) {
      res = await postScheduleLink(asOrderId, { action: 'unlink' });
    } else {
      const body = { action: 'link', ref_order_id: parseInt(btn.dataset.refOrderId, 10) };
      res = await postScheduleLink(asOrderId, body);
      if (!res.ok && res.data && res.data.code === 'AS_VISIT_CONFLICT') {
        const current = res.data.existing_visit_date || '';
        const refDate = res.data.ref_date || btn.dataset.refDate || '';
        if (!window.confirm('AS 방문일이 ' + current + '로 지정돼 있습니다. 기준 일정(' + refDate + ')으로 바꿀까요?')) {
          btn.disabled = false;
          notify('방문일을 바꾸지 않아 매칭하지 않았습니다.');
          return;
        }
        body.force = true;
        res = await postScheduleLink(asOrderId, body);
      }
    }
    if (!res.ok || res.data.success !== true) {
      throw new Error(scheduleLinkErrorText(res, isUnlink ? '매칭 해제에 실패했습니다.' : '매칭에 실패했습니다.'));
    }
    // 연결만 풀고 방문일은 둔 경우(직접 바꾼 값이 있을 때) 서버가 안내 문구를 준다 — 이동 전에 보여 준다.
    if (isUnlink && res.data.message) window.alert(res.data.message);
  } catch (err) {
    // 라벨은 손대지 않는다 — 실패 시 되돌리면 아이콘(<i>)까지 지워진다.
    btn.disabled = false;
    notify(String((err && err.message) || err || (isUnlink ? '매칭 해제 중 오류가 발생했습니다.' : '매칭 중 오류가 발생했습니다.')));
    return;
  }
  if (isUnlink) {
    searchState.linkedRefId = '';
    markScheduleLinkApplied(null);
  } else {
    searchState.linkedRefId = String(btn.dataset.refOrderId || '');
    markScheduleLinkApplied(btn);
  }
  // 배지·배너 문구의 SSOT 는 서버(as_dashboard_display) — 행 액션과 같은 방식으로
  // 목록을 다시 받아 재계산시킨다.
  window.location.href = buildAsDashboardUrl({ focus_order: asOrderId });
}

// 지도 렌더·SDK 주입·경로 조회·정리는 공용 모듈 static/js/common/foms-schedule-map.js 소관
// (출고 대시보드와 공유). 여기서는 기준 좌표 + 버튼 data-* 만 넘긴다.
function onScheduleMapClick(e) {
  const btn = e.target.closest('.schedule-map-btn');
  if (!btn) return;
  e.stopPropagation();
  e.preventDefault();
  const modalEl = document.getElementById('scheduleMapModal');
  if (!modalEl || !window.FOMS_SCHEDULE_MAP) return;
  const targetLat = parseFloat(btn.dataset.lat);
  const targetLng = parseFloat(btn.dataset.lng);
  if (!refLat || !refLng) return;
  if (!Number.isFinite(targetLat) || !Number.isFinite(targetLng)) return;
  window.FOMS_SCHEDULE_MAP.open({
    modalEl: modalEl,
    ref: { lat: refLat, lng: refLng, address: refAddress },
    target: {
      lat: targetLat,
      lng: targetLng,
      address: btn.dataset.address || '',
      name: btn.dataset.name || ''
    },
    scoreText: btn.dataset.scoreText || ''
  });
}
