/**
 * 휴대폰에는 PC 표 대신 빈 자리만 온다. 휴대폰을 눕혀 창이 넓어지면 같은 화면을 다시 받아 표만 끼운다.
 */
import { rebindLazyCard } from './card-lazy';
import { stops } from './listen';

const WIDE = '(min-width: 768px)';

async function fetchTable(src: string): Promise<Element> {
  const res = await fetch(src, { credentials: 'same-origin', headers: { 'X-FOMS-ERP-SHELL': '1', Accept: 'text/html' } });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  const page = document.createElement('template');
  page.innerHTML = await res.text();
  const table = page.content.querySelector('.erp-as-table-wrapper');
  if (!table?.querySelector('#as-dashboard-table')) throw new Error('응답에 PC 표가 없다');
  return table;
}

async function loadDeferredPcTable(): Promise<void> {
  const slot = document.querySelector<HTMLElement>('[data-as-pc-table-deferred]');
  const src = slot?.dataset.asPcTableSrc;
  if (!slot || !src || slot.dataset.loading === '1') return;
  if (!window.matchMedia(WIDE).matches) return;
  slot.dataset.loading = '1';
  try {
    const table = await fetchTable(src);
    // 받는 사이 화면이 바뀌었으면 새 화면이 제 자리를 스스로 채운다.
    if (!slot.isConnected) return;
    slot.replaceWith(table);
    rebindLazyCard(table);
    document.dispatchEvent(new CustomEvent('foms:as-pc-table-loaded'));
  } catch (error) {
    if (!slot.isConnected) return;
    slot.dataset.loading = '';
    slot.textContent = '표를 불러오지 못했습니다. 화면을 새로고침해 주세요.';
    console.warn('[as-dashboard] PC 표 받기 실패', error);
  }
}

/** 지금 넓으면 바로 받고, 아니면 넓어질 때 받는다. */
export function watchPcTable(): void {
  const wide = window.matchMedia(WIDE);
  const changed = (): void => void loadDeferredPcTable();
  wide.addEventListener('change', changed);
  stops.push(() => wide.removeEventListener('change', changed));
  changed();
}
