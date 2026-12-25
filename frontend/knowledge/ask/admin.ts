/**
 * 물어보기 화면 관리 칸(ADMIN 만 · 오른쪽 창 안) — [data-ds-ask-admin] 설정 · [data-ds-ask-gaps-box] 빈 지식 ·
 * 왼쪽 길잡이 '관리'(빈 지식 수 · 틀림 신고 수).
 *
 * 물어보기 화면이 GET /api/brain/chat/state 를 읽으면 'ds:ask-state' 사건으로 받는다(같은 값 — 다시 읽지 않는다). 칸은 서버
 * 설정 표대로 그리고, 바뀐 칸만 POST /api/brain/chat/settings {changes, version} 으로 보낸다. 글은 textContent 로만 넣는다.
 */

import type { Display } from '../lib/types';
import { clear, el, postJson, safeJsonParse, setStatus } from '../shell/dom';
import { gapRows, settingsChanges } from './answer-view';
import type { AdminField, AdminSettings, AdminState, SettingsSaved, WeekGaps } from './types';
import { gapCounts } from './view';

let admin: HTMLDetailsElement;
let display: Display;
let url = '';
let form: HTMLFormElement | null;
let grid: HTMLElement;
let status: Element | null;
let gaps: Element | null;
let gapsStatus: Element | null;
let side: Element | null;
let current: AdminSettings = { version: 0, fields: [] };

function inputFor(field: AdminField): HTMLElement {
  const id = 'ds-ask-set-' + field.name;
  if (field.kind === 'bool') {
    return el('input', { attrs: { id: id, type: 'checkbox', name: field.name, checked: field.value ? 'checked' : null } });
  }
  if (field.kind === 'choice') {
    const select = el('select', { cls: 'f-select', attrs: { id: id, name: field.name } });
    field.choices!.forEach(function (c) {
      select.appendChild(el('option', { text: c.label, attrs: { value: String(c.value),
                                                               selected: c.value === field.value ? 'selected' : null } }));
    });
    return select;
  }
  return el('input', { cls: 'f-input', attrs: {
    id: id, name: field.name, type: field.kind === 'int' ? 'number' : 'text', inputmode: 'decimal',
    min: field.low, max: field.high, value: field.value === null ? '' : String(field.value),
    placeholder: field.kind === 'money' ? '비워 두면 사용하지 않습니다' : null } });
}

function fieldNode(field: AdminField): HTMLElement {
  const label = field.label + (field.unit ? '(' + field.unit + ')' : '');
  let box: HTMLElement;
  if (field.kind === 'bool') {
    box = el('div', { cls: 'f-field', children: [el('label', { cls: 'f-check', children: [
      inputFor(field), document.createTextNode(label)] })] });
  } else {
    box = el('div', { cls: 'f-field', children: [
      el('label', { cls: 'f-label', text: label, attrs: { for: 'ds-ask-set-' + field.name } }), inputFor(field)] });
  }
  if (field.help) box.appendChild(el('span', { cls: 'f-help', text: field.help }));
  return box;
}

function renderFields(settings: AdminSettings): void {
  current = settings;
  clear(grid);
  settings.fields.forEach(function (field) { grid.appendChild(fieldNode(field)); });
}

function setCount(sel: string, n: number): void {
  const node = side && side.querySelector<HTMLElement>(sel);
  if (!node) return;
  node.textContent = String(n);
  node.hidden = !n;
}

function renderGaps(data: WeekGaps | null): void {
  if (!gaps) return;
  const list = gaps;
  clear(list);
  setStatus(gapsStatus, data ? data.week + ' 주간, 질문 ' + data.questions + '건'
                             : "아직 목록이 없습니다. '부족한 지식 모으기'를 켜면 한 주에 한 번 만듭니다.");
  gapRows(data, display).forEach(function (row) {
    list.appendChild(el('li', { cls: 'f-row-nw', children: [
      el('span', { cls: 'f-i i-issue f-i-warning', attrs: { 'aria-hidden': 'true' } }),
      el('span', { cls: 'f-small f-grow', text: row.text })] }));
  });
  const n = gapCounts(data);
  setCount('[data-ds-ask-gap-count]', n.gaps);
  setCount('[data-ds-ask-wrong-count]', n.wrong);
}

/** 칸 이름(영어) → 화면 이름. */
function labelOf(name: string): string {
  const hit = current.fields.filter(function (f) { return f.name === name; })[0];
  return hit ? hit.label : name;
}

function formValues(): Record<string, unknown> {
  const raw: Record<string, unknown> = {};
  current.fields.forEach(function (field) {
    const node = form!.querySelector<HTMLInputElement>('[name="' + field.name + '"]');
    if (node) raw[field.name] = field.kind === 'bool' ? node.checked : node.value;
  });
  return raw;
}

/** 바뀐 칸만 저장한다. */
async function save(event: Event): Promise<void> {
  event.preventDefault();
  const picked = settingsChanges(current.fields, formValues());
  if (picked.bad.length) {
    setStatus(status, '값이 올바르지 않은 항목: ' + picked.bad.map(labelOf).join(', '), 'error');
    return;
  }
  if (!Object.keys(picked.changes).length) {
    setStatus(status, '바뀐 항목이 없습니다.');
    return;
  }
  setStatus(status, '저장하는 중…');
  const res = await postJson<SettingsSaved>(url, { changes: picked.changes, version: current.version });
  if (!res.ok) {
    setStatus(status, res.error, 'error');
    return;
  }
  renderFields(res.data.settings);
  setStatus(status, '저장했습니다. 다음 질문부터 적용됩니다.' + (res.data.cap_ready ? '' : ' 하루 비용 한도가 비어 있어 아직 답하지 않습니다.'));
}

/** 관리 칸을 켠다. 관리 칸이 없는 화면에서는 아무것도 하지 않는다. */
export function startAskAdmin(root: HTMLElement): void {
  const found = document.querySelector<HTMLDetailsElement>('[data-ds-ask-admin]');  // 관리 칸은 오른쪽 창 안
  if (!found) return;
  admin = found;
  display = safeJsonParse<Display>(root.getAttribute('data-display'), {} as Display);
  url = String(root.getAttribute('data-settings-url'));
  form = admin.querySelector('[data-ds-ask-settings]');
  grid = admin.querySelector<HTMLElement>('[data-ds-ask-fields]')!;
  status = admin.querySelector('[data-ds-ask-settings-status]');
  const gapsBox = document.querySelector('[data-ds-ask-gaps-box]');
  gaps = gapsBox && gapsBox.querySelector('[data-ds-ask-gaps]');
  gapsStatus = gapsBox && gapsBox.querySelector('[data-ds-ask-gaps-status]');
  side = document.querySelector('[data-ds-ask-side]');

  root.addEventListener('ds:ask-state', function (event) {
    const state = (event as CustomEvent<AdminState>).detail;
    if (state.settings) renderFields(state.settings);
    renderGaps(state.gaps || null);
  });

  if (side) {
    side.addEventListener('click', function (event) {
      const link = (event.target as Element).closest('[data-ds-ask-admin-link]');
      if (link && link.getAttribute('data-ds-ask-admin-link') === 'settings') admin.open = true;
    });
  }
  if (window.location && window.location.hash === '#ds-ask-settings') admin.open = true;
  if (form) form.addEventListener('submit', save);
}

const root = document.querySelector<HTMLElement>('[data-ds-ask]');
if (root) startAskAdmin(root);
