/** 방문할 수 있는 요일과 시간을 고르는 작은 창. */
import { pageZoom } from '../shell/zoom';
import { closestOf } from './listen';
import { findInOrderScopes, orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { messageOf, showFeedback } from './state';

/** 방문할 수 있는 때. */
interface Availability {
  days: string;
  time: string;
  note?: string;
}

interface AvailabilityAnswer {
  success?: boolean;
  message?: string;
  normalized_value?: Availability | '';
}

type Choice = [string, string];

const DAY_OPTS: Choice[] = [['any', '무관'], ['weekday', '평일'], ['weekend', '주말']];
const TIME_OPTS: Choice[] = [['any', '무관'], ['am', '오전'], ['pm', '오후'], ['evening', '저녁']];
const DAY_LABELS: Record<string, string> = { any: '요일무관', weekday: '평일', weekend: '주말' };
const TIME_LABELS: Record<string, string> = { any: '시간무관', am: '오전', pm: '오후', evening: '저녁' };

function availLabel(v: Availability): string {
  const parts = [DAY_LABELS[v.days] || '', TIME_LABELS[v.time] || ''].filter(Boolean);
  let label = parts.join('·');
  if (v.note) label = label ? `${label} (${v.note})` : `(${v.note})`;
  return label;
}

/**
 * 열려 있는 창. body 에 붙어 화면을 갈아 끼워도 남으므로, 다시 켠 스크립트도 화면에서 찾는다.
 * 도면팀 부탁 창도 같은 모양의 class 를 쓰므로 뺀다.
 */
function openedPop(): HTMLElement | null {
  return document.querySelector<HTMLElement>('.erp-as-avail-pop:not(.erp-as-drawing-req-pop)');
}

function closePop(): void {
  openedPop()?.remove();
  document.removeEventListener('click', closeOnOutside);
  document.removeEventListener('keydown', closeOnEscape);
}

/** 가능시간 단추를 누른 것은 `onAvailabilityClick` 이 맡는다. */
function closeOnOutside(e: MouseEvent): void {
  if (closestOf(e, '.erp-as-avail-chip') || openedPop()?.contains(e.target as Node)) return;
  closePop();
}

function closeOnEscape(e: KeyboardEvent): void {
  if (e.key === 'Escape') closePop();
}

function segmentHtml(name: string, opts: Choice[], current: string): string {
  return opts.map(([val, label]) =>
    `<button type="button" class="erp-as-avail-pop__opt${val === current ? ' is-active' : ''}"
             data-seg="${name}" data-val="${val}">${label}</button>`).join('');
}

/** 휴대폰 카드의 단추는 앞에 붙일 글과 비었을 때의 글을 스스로 들고 있다. */
function applyChipState(orderId: string, value: Availability | null): void {
  findInOrderScopes(orderId, '.erp-as-avail-chip').forEach((chip) => {
    chip.dataset.availDays = value ? value.days : '';
    chip.dataset.availTime = value ? value.time : '';
    chip.dataset.availNote = value?.note || '';
    chip.classList.toggle('erp-as-avail-chip--set', !!value);
    const labelEl = chip.querySelector('.erp-as-avail-chip__label');
    const prefix = chip.dataset.availLabelPrefix || '';
    const emptyText = chip.dataset.availLabelEmpty || '가능시간';
    if (labelEl) labelEl.textContent = value ? `${prefix}${availLabel(value)}` : emptyText;
  });
}

async function saveAvailability(orderId: string, value: Availability | null): Promise<AvailabilityAnswer> {
  const res = await fetch('/api/update_order_field', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order_id: orderId, field: 'as_visit_availability', value }),
  });
  const data = (await res.json()) as AvailabilityAnswer;
  if (!data.success) throw new Error(data.message || '가능시간 저장 실패');
  return data;
}

function popHtml(state: Availability): string {
  return `<div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">요일</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('days', DAY_OPTS, state.days)}</div></div>
           <div class="erp-as-avail-pop__row"><span class="erp-as-avail-pop__label">시간</span>
             <div class="erp-as-avail-pop__seg">${segmentHtml('time', TIME_OPTS, state.time)}</div></div>
           <input type="text" class="erp-pro-input erp-as-avail-pop__note" maxlength="80"
             placeholder="메모 (예: 3시 이후, 경비실 경유)">
           <div class="erp-as-avail-pop__actions">
             <button type="button" class="erp-pro-btn erp-pro-btn--ghost" data-act="clear">초기화</button>
             <button type="button" class="erp-pro-btn erp-pro-btn--primary" data-act="save">저장</button>
           </div>`;
}

/** 단추 바로 아래에 놓는다. 화면을 키우면 재는 값은 키운 뒤의 크기, 적는 값은 키우기 전 크기라 배율로 나눈다. */
function placeUnder(chip: HTMLElement, box: HTMLElement): void {
  const rect = chip.getBoundingClientRect();
  const uiZoom = pageZoom();
  const popW = (box.offsetWidth || 240) * uiZoom;
  const left = Math.max(8, Math.min(window.scrollX + rect.left, window.scrollX + window.innerWidth - popW - 8));
  box.style.top = `${(window.scrollY + rect.bottom + 4) / uiZoom}px`;
  box.style.left = `${left / uiZoom}px`;
}

async function saveAndClose(orderId: string, value: Availability | null): Promise<void> {
  try {
    const data = await saveAvailability(orderId, value);
    const saved = data.normalized_value;
    applyChipState(orderId, saved && typeof saved === 'object' ? saved : null);
    void refreshRoundChart(orderId);
    showFeedback(value ? '가능시간을 저장했습니다.' : '가능시간을 초기화했습니다.');
  } catch (err) {
    showFeedback(messageOf(err) || '가능시간 저장 실패', true);
  }
  closePop();
}

function openPop(chip: HTMLElement, orderId: string): void {
  closePop();
  const state: Availability = {
    days: chip.dataset.availDays || 'any',
    time: chip.dataset.availTime || 'any',
    note: chip.dataset.availNote || '',
  };
  const box = document.createElement('div');
  box.className = 'erp-as-avail-pop';
  box.dataset.forOrder = orderId;
  box.innerHTML = popHtml(state);
  const note = box.querySelector<HTMLInputElement>('.erp-as-avail-pop__note');
  if (note) note.value = state.note || '';
  document.body.appendChild(box);
  placeUnder(chip, box);
  // 화면을 떠나도 창이 남아 있는 동안은 닫을 수 있어야 해서, 화면이 아니라 창이 닫힐 때 뗀다.
  document.addEventListener('click', closeOnOutside);
  document.addEventListener('keydown', closeOnEscape);
  box.addEventListener('click', (e) => {
    const seg = closestOf(e, '[data-seg]');
    if (seg) {
      state[seg.dataset.seg as 'days' | 'time'] = seg.dataset.val || '';
      seg.parentElement?.querySelectorAll('.erp-as-avail-pop__opt').forEach((b) => {
        b.classList.toggle('is-active', b === seg);
      });
      return;
    }
    const act = closestOf(e, '[data-act]');
    if (!act) return;
    const isClear = act.dataset.act === 'clear';
    void saveAndClose(orderId, isClear ? null : { ...state, note: note?.value.trim() || '' });
  });
}

/** 단추를 누르면 창을 열고, 같은 단추를 또 누르면 닫는다. */
export function onAvailabilityClick(e: MouseEvent): void {
  const chip = closestOf(e, '.erp-as-avail-chip');
  if (!chip) return;
  e.preventDefault();
  e.stopPropagation();
  const orderId = orderIdOf(chip);
  if (openedPop()?.dataset.forOrder === orderId) closePop();
  else openPop(chip, orderId);
}
