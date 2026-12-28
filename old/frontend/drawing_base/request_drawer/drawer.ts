/** 서랍 화면. 줄을 받아 와 그리고, 여닫고, 누른 것을 처리한다. */
import { html, NOTHING, setHtml } from '../../shell/html';
import { startOnce, targetOf } from '../customer/dom';
import { listHtml, SOURCES } from './cards';
import type { Item } from './item';
import { CHIPS, counts, isFreshRequest, type Counts } from './rows';
import { sharedSend, WRITE_HEADER } from './writer';

interface Loaded {
  success?: boolean;
  data?: { items?: Item[]; today?: string; watch?: boolean };
}

/** 위쪽 종의 알림 목록. */
type WithCenter = Window & { FOMSNotificationCenter?: { open?: () => void } };

/** 한 번 1.2초씩 두 번 반짝인다. CSS 의 .is-flash 와 같은 값이다. */
const FLASH_MS = 2400;
/** 서랍을 감추는 휴대폰 폭. CSS 와 같은 값이다. */
const NARROW = '(max-width: 767.98px)';

const S = {
  items: [] as Item[],
  today: '',
  src: 'all',
  unseen: false,
  open: false,
  mine: false,
  isOpen: false,
  /** 도면팀이 받은 알림을 관리자가 보는 중. 읽었다고 적지 않는다. */
  watch: false,
  inFlight: null as Promise<Item[] | null> | null,
  again: false,
  againReason: '',
  flashId: '',
  flashEnd: 0,
};

function q<T extends Element = HTMLElement>(sel: string): T | null { return document.querySelector<T>(sel); }

function rootEl(): HTMLElement | null { return q('[data-dwrd-root]'); }

function narrow(): boolean { return !!(window.matchMedia && window.matchMedia(NARROW).matches); }

function chipName(chip: string): string {
  if (chip === 'all') return '전체';
  return chip === 'done' ? '끝남' : SOURCES[chip]!;
}

function drawTab(root: HTMLElement, { unseen, urgent, open }: Counts): void {
  const part = (name: string): HTMLElement => root.querySelector<HTMLElement>(`[data-dwrd-${name}]`)!;
  part('cnt').textContent = String(unseen);
  part('cnt').hidden = !unseen;
  setHtml(part('urg'), html`긴급<br>${urgent}`);
  part('urg').hidden = !urgent;
  part('sum').textContent = `안 본 것 ${unseen} · 미완료 ${open}`;
  part('tab').classList.toggle('is-open', S.isOpen);
  part('tab').setAttribute('aria-expanded', String(S.isOpen));
  part('drawer').hidden = !S.isOpen;
}

function drawChips(chips: Element, { chips: numbers }: Counts): void {
  setHtml(chips, html`${CHIPS.map((chip) => html`<button type="button"
    class="dwrd-chip${chip === 'urgent' ? ' dwrd-chip--urgent' : ''}" data-dwrd-src="${chip}"
    aria-pressed="${String(S.src === chip)}">${chipName(chip)}${numbers[chip] ? html`<i>${numbers[chip]}</i>` : NOTHING}</button>`)}`);
}

function render(): void {
  const root = rootEl();
  if (!root) return;
  const numbers = counts(S.items);
  drawTab(root, numbers);
  if (!S.isOpen) return;
  drawChips(root.querySelector('[data-dwrd-chips]')!, numbers);
  setHtml(root.querySelector('[data-dwrd-body]')!, listHtml(S.items, S, S.today));
  paintFlash();
}

function setOpen(on: boolean): void { S.isOpen = !!on; render(); }

function emit(reason: string): void {
  document.dispatchEvent(new CustomEvent('foms:dwrd-loaded', { detail: { items: S.items, reason: reason } }));
}

async function receive(root: HTMLElement, reason: string): Promise<Item[] | null> {
  const response = await fetch(root.getAttribute('data-dwrd-url')!, {
    credentials: 'same-origin', headers: { Accept: 'application/json' },
  });
  // 꺼져 있거나 볼 수 없는 사람이면 아무것도 그리지 않는다.
  if (response.status === 404 || response.status === 403) {
    root.hidden = true;
    S.isOpen = false;
    return null;
  }
  const answer = await response.json() as Loaded | null;
  if (!answer?.success || !answer.data) return null;
  S.items = Array.isArray(answer.data.items) ? answer.data.items : [];
  S.today = answer.data.today || '';
  S.watch = !!answer.data.watch;
  render();
  emit(reason);
  return S.items;
}

/** 못 받아 와도 작업실은 그대로 쓸 수 있으니 조용히 넘어간다. */
async function load(root: HTMLElement, reason: string): Promise<Item[] | null> {
  try {
    return await receive(root, reason);
  } catch {
    return null;
  } finally {
    S.inFlight = null;
    if (S.again) {
      const why = S.againReason;
      S.again = false;
      S.againReason = '';
      reload(why);
    }
  }
}

/**
 * 받아 온다. 한 번에 하나만 돌고, 도는 중에 또 부르면 끝난 뒤 한 번 더 돈다.
 *
 * 도는 중에 온 소켓 신호는 나중 신호에 덮이지 않는다. 덮이면 새 요청이 와도 서랍이 열리지 않는다.
 */
async function reload(reason?: string): Promise<Item[] | null> {
  const r = rootEl();
  if (!r || narrow()) return null;
  if (S.inFlight) {
    S.again = true;
    if (S.againReason !== 'socket') S.againReason = reason || 'load';
    return S.inFlight;
  }
  S.inFlight = load(r, reason || 'load');
  return S.inFlight;
}

/** 반짝이는 중에 목록을 다시 그리면 같은 줄에 남은 시간만큼 다시 붙인다. */
function paintFlash(): HTMLElement | null {
  const left = S.flashEnd - Date.now();
  const el = S.flashId && left > 0 ? q('[data-dwrd-item="' + S.flashId + '"]') : null;
  if (!el) return null;
  el.classList.remove('is-flash'); void el.offsetWidth; el.classList.add('is-flash'); // 크기를 읽어야 움직임이 처음부터 다시 돈다
  window.setTimeout(function () { if (Date.now() >= S.flashEnd - 30) el.classList.remove('is-flash'); }, left);
  return el;
}

function flash(id: number): void {
  S.flashId = String(id).replace(/[^0-9]/g, ''); S.flashEnd = Date.now() + FLASH_MS;
  const el = paintFlash();
  if (el && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' });
}

/** 읽었다고 적는다. 적지 못해도 던지지 않고 false 를 준다. */
async function markRead(id: number): Promise<boolean> {
  const url = `/erp/api/notifications/${encodeURIComponent(id)}/read`;
  const send = sharedSend();
  try {
    const response = send
      ? await send(url, { method: 'POST' })
      : await fetch(url, { method: 'POST', credentials: 'same-origin', headers: WRITE_HEADER });
    const answer = await response.json() as { success?: boolean } | null;
    return !!answer?.success;
  } catch {
    return false;
  }
}

/** 한 줄로 합쳐진 알림은 모두 읽었다고 적는다. 서버가 하나씩만 받는다. */
async function markAllRead(item: Item): Promise<void> {
  const ids = Array.isArray(item.note_ids) && item.note_ids.length ? item.note_ids : [item.id];
  let isAllRead = true;
  for (const id of ids) isAllRead = await markRead(id) && isAllRead;
  if (isAllRead) item.unseen = false;
}

async function openItem(id: string | null): Promise<void> {
  const item = S.items.find((one) => String(one.id) === String(id));
  if (!item) return;
  if (item.unseen && !S.watch) await markAllRead(item);
  if (item.open_url) window.location.assign(item.open_url);
}

function openCenter(event: Event): void {
  event.preventDefault();
  setOpen(false);
  (window as WithCenter).FOMSNotificationCenter?.open?.();
}

/** 서랍 안에서 누르면 하는 일. 위에서부터 처음 맞는 하나만 한다. */
const PRESSES: [string, (pressed: Element, event: Event) => void][] = [
  ['[data-dwrd-tab]', () => setOpen(!S.isOpen)],
  ['[data-dwrd-close]', () => setOpen(false)],
  ['[data-dwrd-src]', (chip) => {
    S.src = chip.getAttribute('data-dwrd-src')!;
    render();
  }],
  ['[data-dwrd-open]', (button) => void openItem(button.getAttribute('data-dwrd-open'))],
  ['[data-dwrd-bell]', (_, event) => openCenter(event)],
];

function onClick(event: Event): void {
  const target = targetOf(event);
  if (!target) return;
  if (!target.closest('[data-dwrd-root]')) {
    // 다시 그리면서 떨어져 나간 요소는 서랍 바깥으로 치지 않는다.
    if (S.isOpen && document.contains(target)) setOpen(false);
    return;
  }
  for (const [selector, press] of PRESSES) {
    const pressed = target.closest(selector);
    if (pressed) {
      press(pressed, event);
      return;
    }
  }
}

function onChange(e: Event): void {
  const target = targetOf(e) as HTMLInputElement | null;
  const opt = target?.getAttribute('data-dwrd-opt') as 'unseen' | 'open' | 'mine' | null | undefined;
  if (!opt || !target?.closest('[data-dwrd-root]')) return;
  S[opt] = target.checked;
  render();
}

/** 화면이 뜨거나 바뀔 때마다 닫힌 채로 시작하고 거르기를 처음으로 돌린다. */
function init(): void {
  S.isOpen = false; S.src = 'all'; S.unseen = false; S.open = false; S.mine = false;
  if (!rootEl()) return;
  render();
  reload('init');
}

export function boot(): void {
  startOnce('__FOMS_REQUEST_DRAWER_BOUND', () => {
    document.addEventListener('click', onClick); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    document.addEventListener('change', onChange); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    document.addEventListener('foms:erp-shell-fragment-swapped', init); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    // 화면을 돌려 폭이 넓어지면 못 받아 온 자료를 받아 온다.
    const mq = window.matchMedia?.(NARROW);
    mq?.addEventListener?.('change', () => {
      if (!mq.matches && rootEl()) reload('init');
    });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    else init();
  });
}

/** 새 신호를 듣는 코드 · [확인] · 내 할 일 화면이 부르는 것. */
export const requestDrawer = {
  isFreshRequest,
  reload,
  open: (): void => setOpen(true),
  close: (): void => setOpen(false),
  isOpen: (): boolean => S.isOpen,
  flash,
  items: (): Item[] => S.items,
};

declare global {
  interface Window {
    FOMSRequestDrawer?: typeof requestDrawer;
  }
}
