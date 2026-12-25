/** 방문할 수 있는 요일과 시간을 고르는 작은 창. */
import { findInOrderScopes, orderIdOf } from './orders';
import { showFeedback } from './state';

const DAY_OPTS = [['any', '무관'], ['weekday', '평일'], ['weekend', '주말']];
const TIME_OPTS = [['any', '무관'], ['am', '오전'], ['pm', '오후'], ['evening', '저녁']];
const DAY_LABELS = { any: '요일무관', weekday: '평일', weekend: '주말' };
const TIME_LABELS = { any: '시간무관', am: '오전', pm: '오후', evening: '저녁' };
let pop = null;

function availLabel(v) {
  if (!v) return '';
  const parts = [DAY_LABELS[v.days] || '', TIME_LABELS[v.time] || ''].filter(Boolean);
  let label = parts.join('·');
  if (v.note) label = label ? `${label} (${v.note})` : `(${v.note})`;
  return label;
}

function closePop() {
  if (pop) { pop.remove(); pop = null; }
}

function segmentHtml(name, opts, current) {
  return opts.map(([val, label]) =>
    `<button type="button" class="erp-as-avail-pop__opt${val === current ? ' is-active' : ''}"
             data-seg="${name}" data-val="${val}">${label}</button>`).join('');
}

function applyChipState(orderId, value) {
  findInOrderScopes(orderId, '.erp-as-avail-chip').forEach((chip) => {
    chip.dataset.availDays = value ? value.days : '';
    chip.dataset.availTime = value ? value.time : '';
    chip.dataset.availNote = value && value.note ? value.note : '';
    chip.classList.toggle('erp-as-avail-chip--set', !!value);
    const labelEl = chip.querySelector('.erp-as-avail-chip__label');
    // 모바일 v2 카드 칩만 문구가 길다('방문 가능 · 평일·오후' / '방문 가능 시간 입력') —
    // 칩이 data-avail-label-* 로 들고 온다. 없으면 PC·회차 차트 기존 문구 그대로.
    const prefix = chip.dataset.availLabelPrefix || '';
    const emptyText = chip.dataset.availLabelEmpty || '가능시간';
    if (labelEl) labelEl.textContent = value ? `${prefix}${availLabel(value)}` : emptyText;
  });
}

async function saveAvailability(orderId, value) {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field: 'as_visit_availability', value })
  });
  const data = await res.json();
  if (!data.success) throw new Error(data.message || '가능시간 저장 실패');
  return data;
}

function openPop(chip) {
  closePop();
  const orderId = orderIdOf(chip);
  const state = {
    days: chip.dataset.availDays || 'any',
    time: chip.dataset.availTime || 'any',
    note: chip.dataset.availNote || ''
  };
  pop = document.createElement('div');
  pop.className = 'erp-as-avail-pop';
  pop.innerHTML =
    `<div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">요일</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('days', DAY_OPTS, state.days)}</div></div>
           <div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">시간</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('time', TIME_OPTS, state.time)}</div></div>
           <input type="text" class="erp-pro-input erp-as-avail-pop__note" maxlength="80"
             placeholder="메모 (예: 3시 이후, 경비실 경유)">
           <div class="erp-as-avail-pop__actions">
             <button type="button" class="erp-pro-btn erp-pro-btn--ghost" data-act="clear">초기화</button>
             <button type="button" class="erp-pro-btn erp-pro-btn--primary" data-act="save">저장</button>
           </div>`;
  pop.querySelector('.erp-as-avail-pop__note').value = state.note;
  document.body.appendChild(pop);
  const rect = chip.getBoundingClientRect();
  // 화면 크기(--foms-ui-zoom)가 붙으면 rect · scroll · innerWidth 는 보이는 px, style 은 배율 전 px 다.
  const uiZoom = (window.fomsUiZoom ? window.fomsUiZoom() : 1);
  const popW = (pop.offsetWidth || 240) * uiZoom;
  const left = Math.max(8, Math.min(window.scrollX + rect.left, window.scrollX + window.innerWidth - popW - 8));
  pop.style.top = `${(window.scrollY + rect.bottom + 4) / uiZoom}px`;
  pop.style.left = `${left / uiZoom}px`;

  pop.addEventListener('click', async (e) => {
    const seg = e.target.closest('[data-seg]');
    if (seg) {
      state[seg.dataset.seg] = seg.dataset.val;
      seg.parentElement.querySelectorAll('.erp-as-avail-pop__opt').forEach((b) =>
        b.classList.toggle('is-active', b === seg));
      return;
    }
    const act = e.target.closest('[data-act]');
    if (!act) return;
    const isClear = act.dataset.act === 'clear';
    const value = isClear ? null : {
      days: state.days,
      time: state.time,
      note: pop.querySelector('.erp-as-avail-pop__note').value.trim()
    };
    try {
      const data = await saveAvailability(orderId, value);
      // 서버 에코 키는 normalized_value (초기화면 "")
      const saved = (data.normalized_value && typeof data.normalized_value === 'object')
        ? data.normalized_value : null;
      applyChipState(orderId, saved);
      // 회차 차트가 열려 있으면 상태 카드 현재값·이력(system 로그)도 함께 갱신.
      if (typeof window.__fomsRefreshRoundChart === 'function') {
        window.__fomsRefreshRoundChart(orderId);
      }
      showFeedback(isClear ? '가능시간을 초기화했습니다.' : '가능시간을 저장했습니다.');
    } catch (err) {
      showFeedback(err.message || '가능시간 저장 실패', true);
    }
    closePop();
  });
}

const onAvailabilityClick = (e) => {
  const chip = e.target.closest('.erp-as-avail-chip');
  if (chip) {
    e.preventDefault();
    e.stopPropagation();
    const chipOrderId = orderIdOf(chip);
    if (pop && pop.dataset.forOrder === chipOrderId) { closePop(); return; }
    openPop(chip);
    if (pop) pop.dataset.forOrder = chipOrderId;
    return;
  }
  if (pop && !pop.contains(e.target)) closePop();
};

const onAvailabilityKey = (e) => { if (e.key === 'Escape') closePop(); };
