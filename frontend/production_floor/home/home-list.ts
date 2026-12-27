/** 전체 주문 탭에서 날짜 묶음을 접고 펴고, 보기 칸과 찾는 글에 맞는 주문만 남긴다. 서버에 다시 묻지 않는다. */

import { root } from '../lib/home';
import { T } from '../lib/words';
import { attr } from '../lib/dom';
import { followAddress, replaceAddress } from './home-page';

const LONGEST_SEARCH = 80;

let view = 'all';
let term = '';

const groups = (): HTMLElement[] => Array.from(root.querySelectorAll<HTMLElement>('[data-foms-home-grp]'));
const jobsIn = (node: Element): HTMLElement[] => Array.from(node.querySelectorAll<HTMLElement>('[data-foms-home-job]'));
const isClosed = (group: Element): boolean => group.classList.contains('is-closed');

function setOpen(group: Element, open: boolean): void {
  group.classList.toggle('is-closed', !open);
  group.querySelector('[data-foms-home-tog]')?.setAttribute('aria-expanded', String(open));
}

/** 펼친 묶음 수와 [모두 펼치기] · [모두 접기] 글을 맞춘다. */
function showOpenCount(): void {
  const visible = groups().filter((group) => !group.hidden);
  const closed = visible.filter(isClosed).length;
  const count = root.querySelector('[data-foms-home-open-count]');
  if (count) count.textContent = String(visible.length - closed);
  root.querySelector('[data-foms-home-all]')?.setAttribute('data-foms-home-all', closed ? 'open' : 'close');
  const label = root.querySelector('[data-foms-home-all-label]');
  if (label) label.textContent = closed ? T('모두 펼치기') : T('모두 접기');
}

function matches(job: Element): boolean {
  if (view === 'prod' && attr(job, 'data-view') !== 'prod') return false;
  if (view === 'changed' && attr(job, 'data-changed') !== '1') return false;
  return attr(job, 'data-q').includes(term);
}

/** 거르는 중에는 맞는 주문이 있는 묶음을 펼쳐 둔다. */
function showGroup(group: HTMLElement): void {
  const hits = jobsIn(group).filter((job) => !job.hidden).length;
  group.hidden = hits === 0;
  const count = group.querySelector('[data-foms-home-grp-count]');
  if (count) count.textContent = `${hits}건`;
  if (hits > 0 && (view !== 'all' || term)) setOpen(group, true);
}

function filterJobs(): void {
  const jobs = jobsIn(root);
  for (const job of jobs) job.hidden = !matches(job);
  groups().forEach(showGroup);
  const none = root.querySelector<HTMLElement>('[data-foms-home-none]');
  if (none) none.hidden = jobs.length === 0 || jobs.some((job) => !job.hidden);
  showOpenCount();
}

/** 찾던 글을 주소에 담아 둔다. 주문을 열었다가 뒤로 와도 같은 목록이 보인다. */
function keepSearch(text: string): void {
  try {
    const url = new URL(window.location.href);
    if (text) url.searchParams.set('q', text);
    else url.searchParams.delete('q');
    const href = url.pathname + url.search + url.hash;
    replaceAddress(href);
    followAddress(href);
  } catch {
    // 주소를 바꾸지 못해도 찾기는 된다.
  }
}

export function toggleGroup(button: Element): void {
  const group = button.closest('[data-foms-home-grp]');
  if (!group) return;
  setOpen(group, isClosed(group));
  showOpenCount();
}

export function toggleAllGroups(button: Element): void {
  const open = attr(button, 'data-foms-home-all') === 'open';
  for (const group of groups()) if (!group.hidden) setOpen(group, open);
  showOpenCount();
}

export function selectView(button: Element): void {
  view = attr(button, 'data-foms-home-view') || 'all';
  for (const other of root.querySelectorAll('[data-foms-home-view]')) {
    other.classList.toggle('is-on', other === button);
    other.setAttribute('aria-pressed', String(other === button));
  }
  filterJobs();
}

export function startSearch(): void {
  const field = root.querySelector<HTMLInputElement>('[data-foms-home-q]');
  if (!field) return;
  field.addEventListener('input', () => {
    const text = field.value.trim();
    term = text.toLowerCase();
    filterJobs();
    keepSearch(text.slice(0, LONGEST_SEARCH));
  });
  const kept = (new URL(window.location.href).searchParams.get('q') ?? '').trim().slice(0, LONGEST_SEARCH);
  if (!kept) return;
  field.value = kept;
  term = kept.toLowerCase();
  filterJobs();
}
