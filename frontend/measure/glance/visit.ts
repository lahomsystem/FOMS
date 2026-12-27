/** 휴대폰 목록의 체크 칸. 누르면 '실측 다녀옴'을 저장하고 담당자마다의 숫자를 고친다. 도면을 넘기는 '실측 완료'와는 다른 표시다. */
import { shell } from '../../shell/bridges/shell';
import { listen } from '../../shell/listen';
import { OPEN_CLASS } from './sheet-state';

const MSG_MS = 4000;
const FAIL_MSG = '체크를 저장하지 못했어요. 다시 눌러 주세요';
const ROW = '.foms-meas-glance__row';
const ROW_DONE = '.foms-meas-glance__row.is-done';

interface Count {
  n: number;
  d: number;
}

interface VisitAnswer {
  success?: boolean;
  data?: { done?: boolean };
  error?: string;
  message?: string;
}

const msgTimers = new WeakMap<Element, number>();

function setProgress(prog: HTMLProgressElement | null, done: number, total: number): void {
  if (!prog) return;
  prog.max = total;
  prog.value = done;
}

/** 담당 이름이 같은 묶음 전부(한 담당이 두 묶음으로 갈릴 수 있다). */
function groupsNamed(panel: Element, name: string): Element[] {
  return [...panel.querySelectorAll('[data-meas-glance-grp]')].filter((g) => g.getAttribute('data-meas-glance-grp') === name);
}

function countIn(nodes: Element[]): Count {
  let n = 0;
  let d = 0;
  nodes.forEach((node) => {
    n += node.querySelectorAll(ROW).length;
    d += node.querySelectorAll(ROW_DONE).length;
  });
  return { n, d };
}

function isFull(c: Count): boolean {
  return c.n > 0 && c.d === c.n;
}

function refreshGroup(grp: Element): void {
  const c = countIn([grp]);
  setProgress(grp.querySelector<HTMLProgressElement>('progress.foms-meas-glance__prog'), c.d, c.n);
  const grpCount = grp.querySelector('[data-meas-glance-grp-count]');
  if (!grpCount) return;
  grpCount.textContent = `실측 ${c.d}/${c.n}`;
  grpCount.classList.toggle('is-full', isFull(c));
}

function refreshTab(panel: Element, tab: Element): void {
  const name = tab.getAttribute('data-meas-glance-tab');
  const c = countIn(name ? groupsNamed(panel, name) : [panel]);
  const tabCount = tab.querySelector('[data-meas-glance-tab-count]');
  if (tabCount) tabCount.textContent = `${c.d}/${c.n}`;
  setProgress(tab.querySelector('progress'), c.d, c.n);
  tab.classList.toggle('is-full', isFull(c));
}

function refreshCounts(panel: Element | null): void {
  if (!panel) return;
  panel.querySelectorAll('[data-meas-glance-grp]').forEach(refreshGroup);
  panel.querySelectorAll('[data-meas-glance-tab]').forEach((tab) => refreshTab(panel, tab));
  const all = countIn([panel]);
  const handed = panel.querySelectorAll(`${ROW}[data-meas-glance-handed]`).length;
  const count = panel.querySelector('[data-meas-glance-count]');
  if (count) count.textContent = `${all.n}곳 · 실측 ${all.d} · 넘김 ${handed}`;
}

function applyState(btn: Element, done: boolean): void {
  btn.setAttribute('aria-pressed', done ? 'true' : 'false');
  btn.closest(ROW)?.classList.toggle('is-done', done);
  refreshCounts(btn.closest('[data-meas-glance]'));
  document.dispatchEvent(new CustomEvent('foms:meas-glance:visit', {
    detail: { orderId: btn.getAttribute('data-meas-visit-toggle'), done },
  }));
}

function showMsg(panel: Element | null, text: string): void {
  // 아래 창이 열려 있으면 목록의 안내 줄이 창 뒤에 가려진다.
  const flashToast = (window as Window & { fomsFlashToast?: (text: string) => void }).fomsFlashToast;
  if (document.documentElement.classList.contains(OPEN_CLASS) && typeof flashToast === 'function') {
    flashToast(text);
    return;
  }
  const msg = panel?.querySelector<HTMLElement>('[data-meas-glance-msg]');
  if (!msg) return;
  msg.textContent = text;
  msg.hidden = false;
  window.clearTimeout(msgTimers.get(msg));
  msgTimers.set(msg, window.setTimeout(() => {
    msg.hidden = true;
  }, MSG_MS));
}

/** 저장된 값을 돌려준다. 저장하지 못했으면 던진다. */
async function saveVisit(orderId: string, date: string, done: boolean): Promise<boolean> {
  const res = await fetch(`/api/orders/${encodeURIComponent(orderId)}/measurement-visit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ date, done }),
  });
  const data = await res.json().catch(() => null) as VisitAnswer | null;
  if (!res.ok || data?.success !== true) throw new Error(data?.error || data?.message || `HTTP ${res.status}`);
  return Boolean(data.data?.done);
}

async function toggleVisit(btn: HTMLButtonElement): Promise<void> {
  if (btn.disabled || btn.getAttribute('aria-busy') === 'true') return;
  const orderId = btn.getAttribute('data-meas-visit-toggle');
  const date = btn.getAttribute('data-meas-visit-date');
  if (!orderId || !date) return;

  const prev = btn.getAttribute('aria-pressed') === 'true';
  const panel = btn.closest('[data-meas-glance]');
  applyState(btn, !prev);
  btn.setAttribute('aria-busy', 'true');
  try {
    applyState(btn, await saveVisit(orderId, date, !prev));
    // 다른 화면에 갔다 와도 방금 바꾼 체크가 보이게, 받아 둔 화면을 버린다.
    shell()?.invalidatePrimaryNavFragmentCache();
  } catch (error) {
    console.warn('실측 체크를 저장하지 못했습니다.', error);
    applyState(btn, prev);
    showMsg(panel, FAIL_MSG);
  } finally {
    btn.removeAttribute('aria-busy');
  }
}

export function startVisit(leaving: AbortSignal): void {
  listen(leaving, document, 'click', (event) => {
    if (!(event.target instanceof Element)) return;
    // 담당자에게 거는 전화 링크는 그대로 둔다.
    if (event.target.closest('a[href^="tel:"]')) return;
    const btn = event.target.closest<HTMLButtonElement>('[data-meas-visit-toggle]');
    if (!btn) return;
    event.preventDefault();
    void toggleVisit(btn);
  });
}
