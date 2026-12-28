/** 확정한 옵션 고치기. 묶음의 표를 잠시 감추고 그 자리에 고치는 칸을 연다. */
import { button, el } from '../lib/dom';
import { openOptions, specPicker, type CatalogGroup } from '../lib/option-pick';
import { drawChosen, hasBlankCustom, toSend, type Chosen } from '../lib/option-rows';
import { call } from '../lib/request';
import { accept, status, type Page } from './page';
import type { Statement } from './types';

type Confirmed = {
  state: string; customs?: { text: string }[];
  lines?: { key: string; name: string; qty: number | string; memo?: string; unit?: string }[];
};
type Item = { uid: string; no: number; title: string; current?: Confirmed; partner?: Confirmed };
type View = { items?: Item[]; catalog?: CatalogGroup[] };
type Editor = { page: Page; card: HTMLElement; view: View; item: Item; edit: Chosen; box: HTMLElement; list: HTMLElement; reason: HTMLInputElement };

const NONE = '옵션 없음';

export async function openEditor(page: Page, card: HTMLElement, uid: string): Promise<void> {
  if (card.querySelector('.foms-pse__optfix')) return;
  const version = page.stmt.version;
  const res = await call<View>(optionsUrl(page));
  if (!res.ok) {
    status(page, res.error);
    return;
  }
  const item = (res.data.items || []).find(function (it) { return it.uid === uid; });
  if (!item) {
    status(page, '이 제품의 확정 옵션을 찾지 못했습니다. 화면을 새로 고쳐 주세요.');
    return;
  }
  mount({ page, card, view: res.data, item, edit: copyOf(item.current), box: el('div', 'foms-pse__optfix'),
    list: el('div', 'pp-optbox'), reason: reasonInput() }, version);
}

function optionsUrl(page: Page): string { return page.api + '/' + page.id + '/options'; }

/** 저장하기 전까지는 받은 값을 건드리지 않게 베껴서 고친다. */
function copyOf(cur?: Confirmed): Chosen {
  return { state: cur?.state || '', customs: (cur?.customs || []).map(function (c) { return { text: c.text }; }),
    lines: (cur?.lines || []).map(function (l) { return { key: l.key, name: l.name, qty: String(l.qty), memo: l.memo || '', unit: l.unit }; }) };
}

function reasonInput(): HTMLInputElement {
  const reason = el('input', 'foms-pse__input foms-pse__reason');
  reason.maxLength = 200;
  reason.placeholder = '바꾼 이유 (협력사에게 보임)';
  reason.setAttribute('aria-label', '옵션을 바꾼 이유');
  return reason;
}

function summary(opt?: Confirmed): string {
  if (!opt) return '';
  if (opt.state === 'none') return NONE;
  const parts = (opt.lines || []).map(function (l) { return l.name + ' ' + l.qty + (l.unit || '개'); });
  (opt.customs || []).forEach(function (c) { parts.push('커스텀: ' + c.text); });
  return parts.join(' · ');
}

/** `version` 은 칸을 열 때 보던 판이다. 그사이 명세서가 바뀌었으면 서버가 막는다. */
function mount(editor: Editor, version: number): void {
  const { page, card, box } = editor;
  const table = card.querySelector('table');
  if (table) table.hidden = true;
  box.appendChild(el('div', 'small text-muted', '협력사가 처음 고른 것: ' + (summary(editor.item.partner) || '없음')));
  box.appendChild(editor.list);
  box.appendChild(editor.reason);
  const actions = box.appendChild(el('div', 'foms-pse__optfix-actions'));
  const save = actions.appendChild(button('foms-ps__btn foms-ps__btn--primary', '옵션 저장 · 다시 계산'));
  const cancel = actions.appendChild(button('foms-ps__btn', '그만두기'));
  cancel.addEventListener('click', function () {
    box.remove();
    if (table) table.hidden = false;
    status(page, '');
  });
  save.addEventListener('click', function () { saveOptions(editor, version, save); });
  card.appendChild(box);
  drawEditor(editor);
}

function drawEditor(editor: Editor): void {
  editor.list.textContent = '';
  drawChosen(editor.list, editor.edit, { none: NONE }, function () { drawEditor(editor); }, function () { pick(editor); });
}

function pick(editor: Editor): void {
  const picker = specPicker();
  if (!picker) {
    status(editor.page, '고르기 창을 불러오지 못했습니다. 화면을 새로 고쳐 주세요.');
    return;
  }
  openOptions(picker, editor.edit, { no: editor.item.no, product: editor.item.title, catalog: editor.view.catalog,
    specialLabel: '없을 때', special: [{ kind: 'none', label: NONE, meta: '' }] }, function () { drawEditor(editor); });
}

function problem(edit: Chosen): string {
  if (!edit.state) return '옵션을 골라 주세요. 없으면 "옵션 없음"을 고르면 됩니다.';
  return hasBlankCustom(edit) ? '커스텀 내용을 적어 주세요.' : '';
}

async function saveOptions(editor: Editor, version: number, save: HTMLButtonElement): Promise<void> {
  const { page, item, edit } = editor;
  const wrong = problem(edit);
  if (wrong) {
    status(page, wrong);
    return;
  }
  save.disabled = true;
  const { state, ...chosen } = toSend(edit);
  const res = await call<Statement>(optionsUrl(page), { version, items: { [item.uid]: { state, reason: editor.reason.value.trim(), ...chosen } } });
  save.disabled = false;
  if (!res.ok) {
    status(page, res.error);
    return;
  }
  status(page, '옵션을 고치고 다시 계산했습니다.');
  accept(page, res.data); // 풀린 값 안내가 있으면 이 글을 덮어쓴다
}
