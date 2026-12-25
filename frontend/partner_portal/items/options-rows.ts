/** 품목의 옵션 칸을 그린다. 고른 옵션마다 수와 위치를, 커스텀은 적은 글을 한 줄씩 보인다. */
import { el } from '../statement/dom';
import { setStatus } from '../upload/send';
import { pickOptions } from './options-pick';
import { SPECIAL, chosenOf, isSpecial, unitOf } from './options-state';
import type { Chosen, CustomLine, OptionLine } from './options-state';

function button(className: string | null, text: string | undefined, label: string | null, onClick: () => void): HTMLButtonElement {
  const node = el('button', className, text);
  node.type = 'button';
  if (label) node.setAttribute('aria-label', label);
  node.addEventListener('click', onClick);
  return node;
}

function deleteButton(what: string, onClick: () => void): HTMLButtonElement {
  return button('pp-optline__del', '✕', `${what} 지우기`, onClick);
}

interface TextBox { value: string | undefined; maxLength: number; placeholder: string; label: string }

function textInput({ value, maxLength, placeholder, label }: TextBox, onInput: (text: string) => void): HTMLInputElement {
  const input = el('input', 'pp-optline__memo');
  input.value = value || '';
  input.maxLength = maxLength;
  input.placeholder = placeholder;
  input.setAttribute('aria-label', label);
  input.addEventListener('input', () => onInput(input.value));
  return input;
}

/** 줄 하나를 지운다. 남은 줄이 없으면 아직 고르지 않은 칸으로 돌아간다. */
function removeLine(chosen: Chosen, from: 'lines' | 'customs', index: number): void {
  chosen[from].splice(index, 1);
  if (!chosen.lines.length && !chosen.customs.length) chosen.state = null;
}

function quantity(line: OptionLine, redraw: () => void): HTMLElement {
  const step = (by: number) => () => {
    line.qty = String(Math.min(999, Math.max(1, (parseFloat(line.qty) || 1) + by)));
    redraw();
  };
  const node = el('span', 'pp-optline__qty');
  node.append(
    button(null, '−', `${line.name} 수 줄이기`, step(-1)),
    el('b', null, line.qty),
    button(null, '+', `${line.name} 수 늘리기`, step(1)),
  );
  return node;
}

function lineRow(line: OptionLine, redraw: () => void, onDelete: () => void): HTMLElement {
  const row = el('div', 'pp-optline');
  const place = { value: line.memo, maxLength: 60, placeholder: '위치(선택)', label: `${line.name} 위치` };
  row.append(
    el('span', 'pp-optline__name', line.name),
    quantity(line, redraw),
    el('span', 'pp-optline__unit', unitOf(line.name)),
    textInput(place, (text) => { line.memo = text; }),
    deleteButton(line.name, onDelete),
  );
  return row;
}

function customRow(custom: CustomLine, onDelete: () => void): HTMLElement {
  const row = el('div', 'pp-optline pp-optline--custom');
  const content = { value: custom.text, maxLength: 200, placeholder: '무엇을 어떻게 할지 적어 주세요', label: '커스텀 내용' };
  row.append(
    el('span', 'pp-optline__name', '커스텀'),
    textInput(content, (text) => { custom.text = text; }),
    deleteButton('커스텀', onDelete),
  );
  return row;
}

function specialRow(name: string, onDelete: () => void): HTMLElement {
  const row = el('div', 'pp-optline pp-optline--special');
  row.append(el('span', 'pp-optline__name', name), button('pp-optline__del ms-auto', '✕', '고른 것 지우기', onDelete));
  return row;
}

function emptyButton(onClick: () => void): HTMLElement {
  const node = button('pp-optempty', undefined, '옵션 고르기', onClick);
  node.append(el('span', null, '옵션 고르기 — 없으면 "옵션 없음"'), el('span', null, '▾'));
  return node;
}

function rowsOf(field: Element, chosen: Chosen): HTMLElement[] {
  const redraw = (): void => drawOptions(field);
  const pick = (): void => pickOptions(field, () => { clearError(field); redraw(); });
  const remove = (from: 'lines' | 'customs', index: number) => () => { removeLine(chosen, from, index); redraw(); };
  const { state, lines, customs } = chosen;
  if (isSpecial(state)) return [specialRow(SPECIAL[state], () => { chosen.state = null; redraw(); })];
  if (!lines.length && !customs.length) return [emptyButton(pick)];
  return [
    ...lines.map((line, i) => lineRow(line, redraw, remove('lines', i))),
    ...customs.map((custom, i) => customRow(custom, remove('customs', i))),
    button('pp-optmore', '+ 옵션 더 고르기', null, pick),
  ];
}

/** 빈 칸이라고 알렸던 품목을 고쳤으면 빨간 테두리와 안내 글을 지운다. */
function clearError(field: Element): void {
  const box = field.querySelector('.pp-optbox');
  if (!box?.classList.contains('is-error')) return;
  setStatus('');
  box.classList.remove('is-error');
}

export function drawOptions(field: Element): void {
  const chosen = chosenOf(field);
  const box = el('div', field.querySelector('.pp-optbox.is-error') ? 'pp-optbox is-error' : 'pp-optbox');
  box.append(...rowsOf(field, chosen));
  field.querySelectorAll('.pp-optbox').forEach((old) => { old.remove(); });
  field.append(box);
}
