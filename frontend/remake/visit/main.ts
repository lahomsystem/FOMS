/** 출고 화면 맨 위의 재방문 줄. 날짜와 기사를 골라 저장한다. */

import { reasonText } from '../../shell/api';
import { toast } from '../../shell/shared-scripts';
import { bodyOf, newKey, OFFLINE, post, remakeUrl } from '../lib/server';
import { chosenWorkers, closeWorkers, toggleWorker, toggleWorkers } from './workers';

type SharedWindow = Window & { __FOMS_SHIP_REMAKE_BOUND?: boolean };

/** 저장하고 직원에게 보일 까닭을 돌려준다. 저장됐으면 null 이다. */
async function saveVisit(orderId: string, visit: object): Promise<string | null> {
  try {
    const headers = { 'X-Requested-With': 'XMLHttpRequest', 'Idempotency-Key': newKey('rmk') };
    const response = await post(remakeUrl(orderId, '/visit'), headers, visit);
    const body = await bodyOf(response);
    return response.ok && body?.success ? null : reasonText(body?.error) || body?.message || '저장하지 못했어요';
  } catch {
    return OFFLINE;
  }
}

async function save(row: Element, button: HTMLButtonElement): Promise<void> {
  const input = row.querySelector<HTMLInputElement>('[data-rmk-date]');
  if (!input) return;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(input.value)) {
    input.classList.add('is-bad');
    input.focus();
    toast('달력에서 재방문 날짜를 골라 주세요');
    return;
  }
  const workers = chosenWorkers(row);
  if (!workers.length) {
    toast('시공자를 한 명 이상 골라 주세요');
    return;
  }
  button.disabled = true;
  const time = row.querySelector<HTMLSelectElement>('[data-rmk-time]')?.value ?? '';
  const refused = await saveVisit(row.getAttribute('data-order') ?? '', { date: input.value, time, workers });
  toast(refused ?? '재방문을 저장했습니다');
  if (refused === null) window.location.reload();
  else button.disabled = false;
}

function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const opener = target.closest<HTMLButtonElement>('[data-ship-rmk] [data-rmk-wk]');
  if (opener && !opener.disabled) {
    toggleWorkers(opener);
    return;
  }
  const pill = target.closest<HTMLElement>('[data-ship-rmk] [data-rmk-pill]');
  if (pill) {
    toggleWorker(pill);
    return;
  }
  if (!target.closest('[data-rmk-pop]')) closeWorkers();
  const button = target.closest<HTMLButtonElement>('[data-ship-rmk] [data-rmk-save]');
  const row = button?.closest('[data-rmk-row]');
  if (button && row && !button.disabled) void save(row, button);
}

const shared = window as SharedWindow;
if (!shared.__FOMS_SHIP_REMAKE_BOUND) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__FOMS_SHIP_REMAKE_BOUND = true;
  document.addEventListener('click', onClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  document.addEventListener('change', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    const target = event.target as Element;
    if (target.matches('[data-ship-rmk] [data-rmk-date]')) target.classList.remove('is-bad');
  });
  document.addEventListener('keydown', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    if (event.key === 'Escape') closeWorkers();
  });
}
