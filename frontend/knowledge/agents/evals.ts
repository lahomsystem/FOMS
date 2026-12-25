/**
 * AI 직원 화면의 'AI 시험' 칸. 직원을 그릴 때마다 오는 'ds:agents-detail' 알림을 듣는다. 상담 AI 면 결과 줄 셋 · 마지막 시험 줄을
 * 그리고 틀린 차례는 '최근 실패' 목록 끝에 붙인다. 지식 물어보기는 마지막 점수 한 줄, 다른 직원이면 안내 한 줄이다.
 * 관리자에게는 [시험 다시 실행] · 설정 칸 · 문제 고정이 더 있다. 도는 중일 때만 15초마다 다시 읽는다(화면이 보일 때만,
 * 세 번 잇달아 못 읽으면 멈춘다). 글은 textContent 만.
 */

import { clear, el, getJson, postJson } from '../shell/dom';
import { textNode } from './short';
import type { EvalFailure, EvalRow, EvalSettings, EvalsData, LastRun } from './types';

const POLL_MS = 15000;
const MAX_FAILS = 3;
const FIELDS = ['past_size', 'risk_size', 'past_target_pct', 'repeats'] as const;
const state: { key: string; evals: EvalsData | null; timer: number; busy: boolean; fails: number } =
  { key: '', evals: null, timer: 0, busy: false, fails: 0 };

function root(): HTMLElement | null { return document.querySelector('[data-ds-evals]'); }

function part(name: string): HTMLElement | null {
  const box = root();
  return box ? box.querySelector<HTMLElement>('[data-ds-evals-' + name + ']') : null;
}

/** 아이콘(장식). */
function icon(cls: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-i ' + cls + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
}

/** 설정 칸의 이름 하나. */
function field(form: HTMLFormElement, name: string): HTMLInputElement {
  return form.elements.namedItem(name) as HTMLInputElement;
}

/** 저장된 설정이 지금 문제로 고정돼 있는가. */
function isFixed(): boolean {
  return Boolean(state.evals && state.evals.settings && state.evals.settings.fixed);
}

/** 알림 줄 — 오류면 빨강. */
function note(text: string | null | undefined, isError?: boolean): void {
  const node = part('note');
  if (!node) return;
  node.textContent = text || '';
  node.hidden = !text;
  node.classList.toggle('is-error', Boolean(isError));
}

function stopPoll(): void {
  if (state.timer) window.clearTimeout(state.timer);
  state.timer = 0;
}

/** 도는 중이고 · 상담 AI 를 보고 · 화면이 보일 때만 다음 읽기를 건다. */
function schedulePoll(): void {
  stopPoll();
  if (!state.evals || !state.evals.running || state.key !== 'cs' || state.fails >= MAX_FAILS) return;
  if (document.visibilityState === 'hidden') return;
  state.timer = window.setTimeout(refresh, POLL_MS);
}

/** GET data-detail-url → evals 만 다시 그린다. */
async function refresh(): Promise<void> {
  state.timer = 0;
  const box = root();
  if (!box || state.key !== 'cs') return;
  const res = await getJson<{ evals?: EvalsData | null }>(box.getAttribute('data-detail-url')!);
  if (state.key !== 'cs') return;
  if (res.ok && res.data && res.data.evals) {
    state.fails = 0;
    draw(res.data.evals);
    return;
  }
  state.fails += 1;
  note(res.error || '불러오지 못했습니다.', true);
  schedulePoll();
}

/** 줄 하나 — 이름 · 막대 · 결과 글 · 꼬리표. */
function row(item: EvalRow): HTMLDivElement {
  const tone = item.verdict.tone;
  return el('div', { cls: 'fb-evals-row', attrs: { 'data-ds-evals-row': item.key }, children: [
    el('span', { cls: 'f-strong', text: item.label }),
    el('progress', { cls: 'fb-evals-bar is-' + tone,
                     attrs: { max: '100', value: String(item.pct === null ? 0 : item.pct), 'aria-label': item.label } }),
    item.key === 'cq' ? textNode(item, root()!.getAttribute('data-fill-url'))
      : el('span', { cls: 'f-small', text: item.text }),
    el('span', { cls: 'f-tag f-tag-minimal f-tag-' + tone + ' fb-evals-tag', text: item.verdict.text })] });
}

/** 마지막 시험 줄 — 도는 중이면 진행, 아니면 때 · 상태(까닭) · 모델 · (관리자만) 쓴 돈. */
function lastLine(last: LastRun | null, running: boolean): void {
  const box = part('last');
  if (!box) return;
  clear(box);
  if (!last) {
    box.hidden = true;
    return;
  }
  const parts = running ? ['시험 진행 중', last.progress]
    : ['마지막 시험 ' + (last.at || ''), last.status_label + (last.reason ? '(' + last.reason + ')' : '')];
  if (last.model) parts.push(last.model);
  if (last.cost) parts.push('비용 ' + last.cost);
  box.appendChild(icon(running ? 'i-refresh' : 'i-time'));
  box.appendChild(el('span', { text: parts.join(', ') }));
  box.hidden = false;
}

/** 틀린 차례를 '최근 실패' 목록 끝에 — 앞에 붙인 것은 걷고 새로. */
function failures(items: EvalFailure[]): void {
  const list = document.querySelector('[data-ds-agents-failures]');
  if (!list) return;
  Array.prototype.slice.call(list.querySelectorAll('[data-ds-evals-failure]')).forEach(function (li) {
    list.removeChild(li);
  });
  if (items.length && !list.querySelector('.i-cross')) clear(list);  // '실패가 없어요' 한 줄을 걷는다
  if (!items.length && !list.firstChild) {
    list.appendChild(el('li', { cls: 'f-small f-muted', text: '지난 2주 동안 실패한 건이 없습니다.' }));
  }
  items.forEach(function (item) {
    const li = el('li', { cls: 'f-row-nw', attrs: { 'data-ds-evals-failure': item.code } });
    li.appendChild(icon('i-cross', 'f-i-danger'));
    li.appendChild(el('span', { text: item.label }));
    li.appendChild(el('span', { cls: 'f-small f-muted', text: item.reason }));
    list.appendChild(li);
  });
}

/** 설정 칸(관리자) — 고치는 중이 아니면 저장된 값으로 채운다. */
function fillForm(settings: EvalSettings | null): void {
  const form = part('form') as HTMLFormElement | null;
  if (!form) return;
  form.hidden = !settings;
  if (!settings || form.contains(document.activeElement)) return;
  field(form, 'cap_usd').value = String(settings.cap_usd);
  FIELDS.forEach(function (name) { field(form, name).value = String(settings[name] || (name === 'repeats' ? 1 : 0)); });
}

/** 문제 고정 줄(관리자) — 고정됐으면 '고정됨 · 몇 문제 · 고정한 날' 과 [고정 풀기], 아니면 [지금 문제로 고정]. */
function fixLine(settings: EvalSettings | null): void {
  const box = part('fix');
  if (!box) return;
  box.hidden = !settings;
  if (!settings) return;
  const fixed = settings.fixed;
  box.querySelector('[data-ds-evals-fix-btn]')!.textContent = fixed ? '고정 풀기' : '지금 문제로 고정';
  box.querySelector('[data-ds-evals-fix-state]')!.textContent = fixed
    ? '고정됨 · ' + fixed.count + '문제' + (fixed.day ? ' · ' + fixed.day : '') : '시험할 때마다 최근 상담에서 문제를 새로 뽑습니다';
}

async function fix(): Promise<void> {
  const box = root();
  if (!box || state.busy) return;
  const fixed = isFixed();
  state.busy = true;
  const res = await postJson(box.getAttribute('data-fix-url')!, fixed ? { clear: true } : {});
  state.busy = false;
  if (!res.ok) {
    note(res.error || '문제를 고정하지 못했습니다.', true);
    return;
  }
  await refresh();
  if (!(state.evals && state.evals.blocked)) note(fixed ? '문제 고정을 풀었습니다.' : '지금 문제로 고정했습니다.');
}

/** [시험 다시 실행] 단추를 머리 단추 자리 맨 앞에 만든다. */
function runButton(holder: Element): HTMLButtonElement {
  const button = el('button', { cls: 'f-btn f-btn-primary', attrs: { type: 'button', 'data-ds-evals-run': '' } });
  button.appendChild(icon('i-play'));
  button.appendChild(el('span', { attrs: { 'data-ds-evals-run-label': '' } }));
  button.addEventListener('click', run);
  holder.insertBefore(button, holder.firstChild);  // [시험 다시 실행] [지시문 보기] 차례
  return button;
}

/** [시험 다시 돌리기] — 관리자이고 상담 AI 일 때만 보인다. 도는 중 · 막힘 · 보내는 중이면 꺼짐. */
function paint(): void {
  const box = root();
  const holder = document.querySelector('[data-ds-agents-actions]');
  if (!box || !holder || !box.getAttribute('data-run-url')) return;
  const button = holder.querySelector<HTMLButtonElement>('[data-ds-evals-run]') || runButton(holder);
  const evals = state.evals;
  const running = Boolean(evals && evals.running);
  button.hidden = state.key !== 'cs' || !evals || !evals.can_run;
  button.disabled = running || state.busy || Boolean(evals && evals.blocked);
  button.querySelector('[data-ds-evals-run-label]')!.textContent = running ? '시험 진행 중…' : '시험 다시 실행';
}

/** 상담 AI 의 evals 로 칸 전체를 그린다. */
function draw(evals: EvalsData): void {
  state.evals = evals;
  const rows = part('rows')!;
  clear(rows);
  (evals.rows || []).forEach(function (item) { rows.appendChild(row(item)); });
  rows.hidden = !(evals.rows || []).length;
  lastLine(evals.last, evals.running);
  failures(evals.failures || []);
  note(evals.blocked ? evals.blocked.message : (evals.note || ''));
  fillForm(evals.settings || null);
  fixLine(evals.settings || null);
  paint();
  schedulePoll();
}

/** 다른 직원 — 상담 AI 말고는 아직 시험 묶음이 없다. */
function other(): void {
  state.evals = null;
  stopPoll();
  const rows = part('rows')!;
  clear(rows);
  rows.hidden = true;
  part('last')!.hidden = true;
  fillForm(null);
  fixLine(null);
  note('이 AI 직원은 아직 시험이 없습니다.');
  paint();
}

async function run(): Promise<void> {
  const box = root();
  if (!box || state.busy) return;
  state.busy = true;
  paint();
  const res = await postJson(box.getAttribute('data-run-url')!, {});
  state.busy = false;
  if (!res.ok) {
    note(res.error || '시험을 시작하지 못했습니다.', true);
    paint();
    return;
  }
  state.fails = 0;
  await refresh();
}

async function save(event: Event): Promise<void> {
  event.preventDefault();
  const box = root();
  const form = part('form') as HTMLFormElement | null;
  if (!box || !form || state.busy) return;
  const body: Record<string, string | number> = { cap_usd: field(form, 'cap_usd').value.trim() };
  FIELDS.forEach(function (name) { body[name] = Number(field(form, name).value || (name === 'repeats' ? 1 : 0)); });
  state.busy = true;
  const res = await postJson(box.getAttribute('data-settings-url')!, body);
  state.busy = false;
  if (!res.ok) {
    note(res.error || '저장하지 못했습니다.', true);
    return;
  }
  if (document.activeElement && form.contains(document.activeElement)) (document.activeElement as HTMLElement).blur();
  await refresh();
  if (!(state.evals && state.evals.blocked)) note('시험 설정을 저장했습니다.');
}

/** 직원을 그린 알림 — 시험이 있는 직원이면 그리고, 아니면 안내 한 줄. */
function onDetail(event: Event): void {
  const detail = (event as CustomEvent<{ key?: string; data?: { evals?: EvalsData | null } } | null>).detail || {};
  state.key = detail.key || '';
  state.fails = 0;
  stopPoll();
  if (!root()) return;
  if ((state.key === 'cs' || state.key === 'ask') && detail.data && detail.data.evals) draw(detail.data.evals);
  else other();
}

/** 칸을 켠다. 화면마다 한 번만 부른다. */
export function startEvals(): void {
  const form = part('form');
  if (form) form.addEventListener('submit', save);
  const fixButton = part('fix-btn');
  if (fixButton) fixButton.addEventListener('click', fix);
  document.addEventListener('ds:agents-detail', onDetail);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') stopPoll();
    else schedulePoll();
  });
  window.addEventListener('pagehide', stopPoll);
}
