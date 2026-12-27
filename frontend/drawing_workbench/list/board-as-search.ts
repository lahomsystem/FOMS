/** 판에 없는 지난 주문을 찾는다. 찾는 칸에 글을 치고 잠깐 멈추면 서버에 물어 칸 아래에 작은 목록으로 보인다. */
import { reasonText, type Envelope } from '../../shell/api';
import { ROOT_SEL } from './board-actions';

const API = '/erp/api/drawing-workbench/as-search';
const DETAIL_PREFIX = '/erp/drawing-workbench/';
const WAIT_MS = 300;
const MIN_CHARS = 2;

interface Found {
  id: number;
  customer?: string;
  stage_label?: string;
  /** AS 도면을 그리는 중이다. */
  as_open?: boolean;
  url?: string;
}

/** 찾는 칸 하나가 들고 있는 것. */
interface Search {
  root: HTMLElement;
  input: HTMLInputElement;
  panel: HTMLElement;
  timer: number;
  /** 마지막으로 찾은 차례. 늦게 온 앞의 답을 버릴 때 본다. */
  seq: number;
  ctrl: AbortController | null;
}

function parseRows(root: HTMLElement): ({ id?: number } | null)[] {
  try {
    const rows = JSON.parse(root.getAttribute('data-board-rows') || '[]') as unknown;
    return Array.isArray(rows) ? rows : [];
  } catch {
    return [];
  }
}

function boardIds(root: HTMLElement): Set<string> {
  const ids = new Set<string>();
  parseRows(root).forEach((r) => { if (r && r.id != null) ids.add(String(r.id)); });
  return ids;
}

function el(tag: string, cls: string, text?: string): HTMLElement {
  const node = document.createElement(tag);
  node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}

function safeUrl(url: string | undefined, id: number): string {
  const s = String(url || '');
  return s.indexOf(DETAIL_PREFIX) === 0 ? s : DETAIL_PREFIX + Number(id);
}

function itemNode(it: Found): HTMLElement {
  const a = el('a', 'b4-as-it');
  a.setAttribute('href', safeUrl(it.url, it.id));
  a.appendChild(el('span', 'nm', it.customer || '이름 없음'));
  a.appendChild(el('span', 'no', ' #' + it.id));
  a.appendChild(el('span', 'stg', ' · ' + (it.stage_label || '')));
  if (it.as_open) a.appendChild(el('span', 'open', 'AS 도면 진행 중'));
  return a;
}

function show(panel: HTMLElement, nodes: HTMLElement[]): void {
  panel.textContent = '';
  nodes.forEach(function (n) { panel.appendChild(n); });
  panel.hidden = !nodes.length;
}

function hide(search: Search): void {
  search.seq += 1;
  search.ctrl?.abort();
  search.ctrl = null;
  show(search.panel, []);
}

async function fetchFound(q: string, signal: AbortSignal): Promise<Found[]> {
  const resp = await fetch(API + '?q=' + encodeURIComponent(q), {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
    signal,
  });
  const answer = await resp.json() as Envelope<{ items?: (Found | null)[] }> | null;
  if (!answer?.success) throw new Error(reasonText(answer?.error) || 'as-search failed');
  return (answer.data?.items || []).filter((it): it is Found => !!it);
}

/** 이미 판에 있는 주문은 뺀다. */
function showFound({ root, panel }: Search, found: Found[]): void {
  const onBoard = boardIds(root);
  const items = found.filter((it) => !onBoard.has(String(it.id)));
  const head = el('p', 'b4-as-h', '지난 기록에서 찾았어요 · 누르면 주문 화면으로 가요');
  show(panel, items.length ? [head, ...items.map(itemNode)] : []);
}

async function find(search: Search, q: string): Promise<void> {
  const mine = ++search.seq;
  search.ctrl?.abort();
  search.ctrl = new AbortController();
  try {
    const found = await fetchFound(q, search.ctrl.signal);
    if (mine === search.seq) showFound(search, found);
  } catch (err) {
    if (mine !== search.seq || (err as Error | null)?.name === 'AbortError') return;
    show(search.panel, [el('p', 'b4-as-h', '지난 기록은 지금 찾지 못했어요. 잠시 뒤 다시 입력해 주세요.')]);
    console.error('[drawing-board-as-search]', err);
  }
}

function schedule(search: Search): void {
  window.clearTimeout(search.timer);
  const q = (search.input.value || '').trim();
  if (q.replace(/\s+/g, '').length < MIN_CHARS) { hide(search); return; }
  search.timer = window.setTimeout(() => { void find(search, q); }, WAIT_MS);
}

function bind(root: HTMLElement): void {
  if (root.getAttribute('data-b4-as-bound') === '1') return;
  const input = root.querySelector<HTMLInputElement>('[data-b4-q]');
  const panel = root.querySelector<HTMLElement>('[data-b4-as]');
  if (!input || !panel) return;
  root.setAttribute('data-b4-as-bound', '1');
  const search: Search = { root, input, panel, timer: 0, seq: 0, ctrl: null };
  input.addEventListener('input', () => { schedule(search); });
  // 이미 글이 적혀 있으면 바로 찾는다.
  if ((input.value || '').trim()) schedule(search);
}

/** 문서에 있는 찾는 칸을 모두 켠다. 이미 켠 칸은 건너뛴다. */
export function init(): void {
  document.querySelectorAll<HTMLElement>(ROOT_SEL).forEach(bind);
}
