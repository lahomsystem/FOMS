/** AS 한 건의 상세. 목록 줄을 누르면 화면 위에 덮고, 사진과 도면 탭을 바꾼다. */
import { html, Html, setHtml } from '../shell/html';
import { stopWhenRemoved } from '../shell/screen';
import { toast } from './toast';

const LOAD_FAILED = 'AS 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
const SWAPPED = 'foms:main-content-swapped';

const LOADING = html`<div class="asi-dpane">
  <div class="asi-dhead"><div class="asi-dhead-row"><button type="button" data-asi-close aria-label="뒤로">←</button><h2></h2></div></div>
  <div class="asi-loading">불러오는 중입니다.</div>
</div>`;

/** 지금 화면의 상세 칸. 답을 기다리는 사이 화면이 바뀌기도 해서 쓸 때마다 찾는다. */
function detailBox(): HTMLElement | null {
  return document.querySelector<HTMLElement>('[data-asi-root] [data-asi-detail]');
}

/** 상세가 덮은 동안 뒤의 목록이 밀리지 않게 하던 것을 푼다. */
function unlock(): void {
  document.body.classList.remove('asi-lock');
}

export function closeDetail(): void {
  const box = detailBox();
  if (!box) return;
  box.hidden = true;
  box.innerHTML = '';
  unlock();
}

async function fetchDetail(orderId: string): Promise<Html> {
  const response = await fetch(`/erp/as/installer-detail/${encodeURIComponent(orderId)}`, {
    credentials: 'same-origin',
    headers: { Accept: 'text/html' },
  });
  if (!response.ok) throw new Error(String(response.status));
  return new Html(await response.text());
}

export async function openDetail(orderId: string): Promise<void> {
  const box = detailBox();
  if (!box || !orderId) return;
  setHtml(box, LOADING);
  box.hidden = false;
  document.body.classList.add('asi-lock');
  try {
    const detail = await fetchDetail(orderId);
    if (box.hidden) return;
    setHtml(box, detail);
    const scroller = box.querySelector('.asi-dscroll');
    if (scroller) scroller.scrollTop = 0;
  } catch {
    closeDetail();
    toast(LOAD_FAILED, 'error');
  }
}

function pickTab(tab: HTMLElement): void {
  const group = tab.closest('[data-asi-ptabs]');
  group?.querySelectorAll('.asi-ptab').forEach((other) => other.setAttribute('aria-selected', String(other === tab)));
  group?.querySelectorAll<HTMLElement>('.asi-ppanel').forEach((panel) => { panel.hidden = panel.dataset.asiP !== tab.dataset.asiP; });
}

export function bindDetail(root: HTMLElement): void {
  const box = root.querySelector('[data-asi-detail]') as HTMLElement;
  box.addEventListener('click', (event) => {
    const target = event.target as Element;
    const tab = target.closest<HTMLElement>('.asi-ptab');
    if (target.closest('[data-asi-close]')) closeDetail();
    else if (tab) pickTab(tab);
  });
  const onKey = (event: KeyboardEvent): void => {
    if (event.key === 'Escape' && !box.hidden && !root.querySelector('[data-asi-vsheet]:not([hidden])')) closeDetail();
  };
  document.addEventListener('keydown', onKey);
  document.addEventListener(SWAPPED, unlock);
  stopWhenRemoved(root, [
    () => document.removeEventListener('keydown', onKey),
    () => document.removeEventListener(SWAPPED, unlock),
    unlock,
  ]);
}
