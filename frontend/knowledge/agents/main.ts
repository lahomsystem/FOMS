/**
 * AI 직원 화면. 첫 값 GET /api/ai-staff 로 왼쪽 목록을 그리고, 고른 직원(주소 ?agent=, 없으면 첫 직원)을 읽어 가운데 · 오른쪽을
 * 그린다. 고른 것은 주소(?tab=agents&agent=)에 남긴다. 수준 고치기와 지시문 보기는 그 주소가 있을 때(관리자)만 된다. 수준은
 * 확인 창 없이 바로 저장되므로 바꾼 줄에 [되돌리기]를 붙인다. 다 그리면 document 에 'ds:agents-detail' 알림({key, data})을 낸다
 * ('AI 시험' · 채점 · 고친 답 칸이 듣는다). 글은 textContent 만.
 */

import { clear, el, getJson, postJson, setStatus } from '../shell/dom';
import { startEvals } from './evals';
import { startGrow } from './grow';
import { duties, failures, head, navItem, reads, trace, usage } from './kit';
import { startMarks } from './marks';
import type { AgentItem, AgentPage, HeadRefs, Instructions, TraceRefs } from './types';

interface Refs extends HeadRefs {
  readsNote: Element;
  reads: Element;
  tools: Element;
  duties: Element;
  failures: Element;
  usage: Element;
}

/** 화면에서 한 번 찾아 두는 자리와 주소. */
interface Screen {
  root: Element;
  listUrl: string;
  levelsUrl: string;
  promptUrl: string;
  promptBox: HTMLDialogElement | null;
  pageUrl: string;
  status: Element | null;
  nav: Element | null;
  heading: Element | null;
  refs: Refs;
  runRefs: TraceRefs | null;
}

interface Saved {
  agent: string;
  duty: string;
  from?: number | null;
  undone: boolean;
}

let page: Screen;
const state: { agents: AgentItem[]; current: string; seq: number; saving: boolean;
               levels: Record<string, number | null>; saved: Saved | null } =
  { agents: [], current: '', seq: 0, saving: false, levels: {}, saved: null };

function headRefs(root: Element): Refs {
  const find = (name: string): Element => root.querySelector('[data-ds-agents-' + name + ']')!;
  return {
    name: find('name'), tags: find('tags'), about: find('about'), readsNote: find('reads-note'), reads: find('reads'),
    tools: find('tools'), duties: find('duties'), failures: find('failures'), usage: find('usage')
  };
}

/** 오른쪽 '실행 기록' 자리(없으면 null). */
function traceRefs(): TraceRefs | null {
  const aside = document.querySelector('[data-ds-agents-aside]');
  if (!aside) return null;
  const find = (name: string): HTMLElement => aside.querySelector<HTMLElement>('[data-ds-agents-' + name + ']')!;
  return { list: find('trace'), sum: find('run-sum'), text: find('run-text'), title: find('run-title'),
           foot: find('foot'), who: find('run-who') };
}

function findScreen(root: Element): Screen {
  const side = document.querySelector('[data-ds-agents-side]');
  return {
    root: root,
    listUrl: root.getAttribute('data-list-url') || '/api/ai-staff',
    levelsUrl: root.getAttribute('data-levels-url') || '',
    promptUrl: root.getAttribute('data-prompt-url') || '',
    promptBox: root.querySelector<HTMLDialogElement>('[data-ds-agents-prompt]'),
    pageUrl: root.getAttribute('data-page-url') || '/brain',
    status: root.querySelector('[data-ds-agents-status]'),
    nav: side && side.querySelector('[data-ds-agents-nav]'),
    heading: side && side.querySelector('[data-ds-agents-heading]'),
    refs: headRefs(root),
    runRefs: traceRefs()
  };
}


function href(key: string): string {
  return page.pageUrl + '?tab=agents&agent=' + encodeURIComponent(key);
}

function drawNav(): void {
  const nav = page.nav;
  if (!nav) return;
  clear(nav);
  state.agents.forEach(function (agent) {
    nav.appendChild(navItem(agent, agent.key === state.current, href(agent.key)));
  });
  if (page.heading) page.heading.textContent = 'AI 직원 ' + state.agents.length + '명';
}

/** 목록 읽기 — 못 읽으면 거짓(알림 줄에 까닭). */
async function loadList(): Promise<boolean> {
  const res = await getJson<{ agents?: AgentItem[] }>(page.listUrl);
  if (!res.ok) {
    setStatus(page.status, res.error || '불러오지 못했습니다.', 'error');
    return false;
  }
  state.agents = res.data.agents || [];
  drawNav();
  return true;
}

/** 바꾼 줄의 '저장했어요 · [되돌리기]'(되돌린 뒤에는 '되돌렸어요'만) — 그 직원 그 할 일 줄에만. */
function drawSaved(): void {
  const saved = state.saved;
  if (!saved || saved.agent !== state.current || !page.refs.duties) return;
  const row = page.refs.duties.querySelector('[data-ds-agents-duty="' + saved.duty + '"]');
  const cell = row && row.children[0];  // 이름 칸 아래 — 수준 칸 폭을 흔들지 않는다
  if (!cell) return;
  const line = el('div', { cls: 'f-small f-muted fb-agents-saved', attrs: { role: 'status' },
                             children: [el('span', { text: saved.undone ? '되돌렸습니다' : '저장했습니다' })] });
  if (!saved.undone) {
    line.appendChild(el('span', { text: '·', attrs: { 'aria-hidden': 'true' } }));
    line.appendChild(el('button', { cls: 'f-btn f-btn-minimal f-btn-small', text: '되돌리기',
                                        attrs: { type: 'button', 'data-ds-agents-undo': '' } }));
  }
  cell.appendChild(line);
}

function draw(data: AgentPage): void {
  const refs = page.refs;
  head(refs, data);
  refs.readsNote.textContent = data.reads_note || '';
  reads(refs.reads, refs.tools, data);
  duties(refs.duties, data.duties || []);
  state.levels = {};
  (data.duties || []).forEach(function (row) { state.levels[row.key] = row.level; });
  drawSaved();
  failures(refs.failures, data.failures || []);
  usage(refs.usage, data.usage || {});
  if (page.runRefs) trace(page.runRefs, data.run, data.foot);
  document.dispatchEvent(new CustomEvent('ds:agents-detail', { detail: { key: data.key, data: data } }));
}

/** 직원 하나 열기 — 늦게 온 옛 답은 버린다. */
async function open(key: string): Promise<boolean> {
  state.current = key;
  drawNav();
  if (window.history && window.history.replaceState) window.history.replaceState(null, '', href(key));
  const mine = ++state.seq;
  setStatus(page.status, '불러오는 중입니다…');
  const res = await getJson<AgentPage>(page.listUrl + '/' + encodeURIComponent(key));
  if (mine !== state.seq) return false;
  if (!res.ok) {
    setStatus(page.status, res.error || '불러오지 못했습니다.', 'error');
    return false;
  }
  setStatus(page.status, '');
  draw(res.data);
  return true;
}

/** 수준 하나 저장(관리자만) → 목록 · 자세히 다시 읽기 → 바꾼 줄에 '저장했어요 · 되돌리기'. undo 면 앞 값으로 되돌린 것. */
async function saveLevel(duty: string, value: number, control: HTMLSelectElement | HTMLButtonElement, undo: boolean): Promise<void> {
  if (!page.levelsUrl || state.saving) return;
  const body: { levels: Record<string, Record<string, number>> } = { levels: {} };
  const agent = state.current;
  const before = state.levels[duty];
  body.levels[agent] = {};
  body.levels[agent]![duty] = value;
  state.saving = true;
  if (control) control.disabled = true;
  setStatus(page.status, '저장하는 중입니다…');
  const res = await postJson(page.levelsUrl, body);
  state.saving = false;
  if (control) control.disabled = false;
  if (!res.ok) {
    await open(agent);
    setStatus(page.status, res.error || '저장하지 못했습니다.', 'error');
    return;
  }
  state.saved = undo ? { agent: agent, duty: duty, undone: true }
    : { agent: agent, duty: duty, from: before, undone: false };
  await loadList();
  await open(agent);
}

/** 지시문 보기 — 읽기만 하는 창. 못 읽으면 알림 줄에 서버가 정한 말. */
async function showPrompt(): Promise<void> {
  const { promptUrl, promptBox } = page;
  if (!promptUrl || !promptBox) return;
  const res = await getJson<Instructions>(promptUrl.replace('__KEY__', encodeURIComponent(state.current)));
  if (!res.ok || !res.data) {
    setStatus(page.status, res.error || '지시문을 불러오지 못했습니다.', 'error');
    return;
  }
  promptBox.querySelector('[data-ds-agents-prompt-title]')!.textContent = res.data.label + ' 지시문';
  promptBox.querySelector('[data-ds-agents-prompt-note]')!.textContent = res.data.note || '';
  const body = promptBox.querySelector('[data-ds-agents-prompt-body]')!;
  clear(body);
  (res.data.sections || []).forEach(function (part) {
    body.appendChild(el('h2', { cls: 'f-h6', text: part.title }));
    body.appendChild(el('pre', { cls: 'fb-agents-prompt__text', text: part.text }));
  });
  if (typeof promptBox.showModal === 'function') promptBox.showModal();
  else promptBox.setAttribute('open', '');
}

/** 왼쪽 목록에서 직원 고르기. */
function onPickAgent(event: Event): void {
  const click = event as MouseEvent;
  const link = (event.target as Element).closest('[data-ds-agent]');
  if (!link || click.metaKey || click.ctrlKey || click.shiftKey) return;
  event.preventDefault();
  state.saved = null;
  open(link.getAttribute('data-ds-agent')!);
}

function onLevelChange(event: Event): void {
  const select = (event.target as Element).closest<HTMLSelectElement>('[data-ds-agents-level]');
  if (select) saveLevel(select.getAttribute('data-ds-agents-level')!, Number(select.value), select, false);
}

function onUndo(event: Event): void {
  const undo = (event.target as Element).closest<HTMLButtonElement>('[data-ds-agents-undo]');
  const saved = state.saved;
  if (!undo || !saved || saved.undone || saved.from === null || saved.from === undefined) return;
  saveLevel(saved.duty, saved.from, undo, true);
}

function closePrompt(): void {
  const box = page.promptBox!;
  if (typeof box.close === 'function') box.close();
  else (box as HTMLElement).removeAttribute('open');
}

function listen(): void {
  if (page.nav) page.nav.addEventListener('click', onPickAgent);
  if (page.refs.duties) {
    page.refs.duties.addEventListener('change', onLevelChange);
    page.refs.duties.addEventListener('click', onUndo);
  }
  const promptOpen = page.root.querySelector('[data-ds-agents-prompt-open]');
  if (promptOpen) promptOpen.addEventListener('click', showPrompt);
  if (page.promptBox) page.promptBox.querySelector('[data-ds-agents-prompt-close]')!.addEventListener('click', closePrompt);
}

async function boot(): Promise<void> {
  if (!(await loadList()) || !state.agents.length) return;
  const start = page.root.getAttribute('data-start') || '';
  const known = state.agents.some(function (agent) { return agent.key === start; });
  await open(known ? start : state.agents[0]!.key);
}

/** 직원 목록 · 자세히를 켠다. 화면마다 한 번만 부른다. */
export function startAgents(root: Element): void {
  page = findScreen(root);
  listen();
  boot();
}

// 듣는 차례: 시험 칸 → 채점 칸 → 고친 답 칸이 먼저 귀를 열고, 그다음에 직원을 읽는다.
startEvals();
startMarks();
startGrow();
const root = document.querySelector('[data-ds-agents]');
if (root) startAgents(root);
