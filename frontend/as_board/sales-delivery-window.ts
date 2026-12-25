/** 영업 택배를 태울 실측 일정을 찾는 창. */
import { html, setHtml } from '../shell/html';
import { showModal } from '../shell/shared-scripts';

import { hasCandidates, lightTab, listFor, listsOf, noCandidates, type NearbyAnswer } from './candidates';
import { failureText, parseJsonResponse, succeeded } from './json-answer';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { candidateRow } from './sales-delivery-list';
import { errorText, showFeedback } from './state';

/** 창을 연 주문. `reassign` 은 이미 태운 일정을 바꾸는 것이다. */
export const opened = { orderId: '', address: '', lat: '', lng: '', reassign: false };

let lists = noCandidates();

const byId = (id: string) => document.getElementById(id);

export function showWindowNote(text: string, isError: boolean): void {
  const note = document.querySelector('#salesDeliveryModal .js-as-sd-modal-msg');
  if (!note) return;
  note.textContent = text;
  note.classList.toggle('is-error', isError);
}

function showHint(text: string, isError = false): void {
  const list = byId('salesDeliveryResults');
  if (!list) return;
  setHtml(list, html`<div class="erp-as-sd-modal__hint${isError ? ' erp-as-sd-modal__hint--error' : ''}">${text}</div>`);
}

/** 찾은 일정이 없으면 목록 대신 택배로 보내기를 권하는 칸을 보여 준다. */
function showEmpty(isEmpty: boolean): void {
  byId('salesDeliveryEmpty')?.classList.toggle('d-none', !isEmpty);
  byId('salesDeliverySortTabs')?.classList.toggle('d-none', isEmpty);
  byId('salesDeliveryResults')?.classList.toggle('d-none', isEmpty);
}

function showList(sort: string | undefined): void {
  const list = byId('salesDeliveryResults');
  const items = listFor(lists, sort);
  if (!items.length) showHint('이 정렬에는 후보가 없습니다.');
  else if (list) setHtml(list, html`${items.map(candidateRow)}`);
}

async function fetchCandidates(): Promise<NearbyAnswer> {
  const params = new URLSearchParams({ kind: 'measurement', address: opened.address });
  if (opened.orderId) params.append('exclude_id', opened.orderId);
  if (opened.lat && opened.lng) {
    params.append('lat', opened.lat);
    params.append('lng', opened.lng);
  }
  const res = await fetch(`/api/orders/nearby?${params.toString()}`, { credentials: 'same-origin' });
  const answer = await parseJsonResponse<NearbyAnswer>(res);
  if (!succeeded(answer)) throw new Error(failureText(answer, '후보를 불러오지 못했습니다.'));
  return answer.data;
}

async function findCandidates(): Promise<void> {
  const radius = byId('salesDeliveryRadius');
  const tabs = byId('salesDeliverySortTabs');
  showEmpty(false);
  showHint('근처 실측 일정을 찾는 중입니다...');
  if (radius) radius.textContent = '';
  try {
    const data = await fetchCandidates();
    lists = listsOf(data);
    if (!hasCandidates(lists)) {
      showEmpty(true);
      return;
    }
    if (radius && data.search_radius_km) radius.textContent = `반경 ${data.search_radius_km}km`;
    if (tabs) lightTab(tabs, tabs.querySelector('.nav-link'));
    showList('distance');
  } catch (error) {
    showHint(errorText(error) || '오류가 발생했습니다.', true);
  }
}

function rememberOrder(button: HTMLElement): void {
  const { address = '', lat = '', lng = '', reassign } = button.dataset;
  Object.assign(opened, { orderId: orderIdOf(button), address, lat, lng, reassign: reassign === '1' });
  lists = noCandidates();
}

export async function onAssignOpen(e: MouseEvent): Promise<void> {
  const button = closestOf(e, '.js-as-sd-open');
  if (!button) return;
  e.preventDefault();
  e.stopPropagation();
  const modal = byId('salesDeliveryModal');
  if (!modal) {
    showFeedback('화면이 오래되었습니다. 새로고침(F5) 해주세요.', true);
    return;
  }
  rememberOrder(button);
  const customer = button.dataset.customerName;
  const subtitle = byId('salesDeliveryModalSubtitle');
  if (subtitle) subtitle.textContent = `AS #${opened.orderId}${customer ? ` · ${customer}` : ''}`;
  const address = byId('salesDeliveryModalAddress');
  if (address) address.textContent = opened.address || '주소 없음';
  showWindowNote('', false);
  showModal(modal);
  if (opened.address) await findCandidates();
  else showHint('주소가 없어 근처 실측 일정을 찾을 수 없습니다. 주문 주소를 먼저 채워주세요.', true);
}

export function onAssignSort(e: MouseEvent): void {
  const tab = closestOf(e, '[data-sd-sort]');
  if (!tab) return;
  lightTab(e.currentTarget as Element, tab);
  showList(tab.dataset.sdSort);
}
