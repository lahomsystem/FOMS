/**
 * 도면 확정 창의 ①제품 ②최종 생산 도면.
 *
 * 서버 값은 창 안 [data-ok-scope] 의 JSON 뿐이다. 제품을 [취소]하면 그 제품에만 묶인 도면은 체크가 꺼지고 잠긴다(서버도 같은 규칙으로 거부한다).
 * 파일 이름과 제품 이름은 사람이 적은 글이라 textContent 로만 그린다.
 */
import { offer } from '../../shell/hub';
import { attr, q, readJson, setDisabled, startOnce, targetOf } from './dom';

type Choice = 'make' | 'cancel';

interface Item {
  uid: string;
  name: string;
  spec?: string;
  cancellable?: boolean;
}

interface Drawing {
  key: string;
  no: number;
  filename: string;
  item_uids: string[];
  item_names: string[];
  small_url?: string;
  view_url: string;
}

interface ScopeData {
  items: Item[];
  drawings: Drawing[];
  reasons: { value: string; label: string }[];
}

/** 창에서 고른 것. 제품은 uid 로, 도면은 key 로 찾는다. */
interface Picked {
  data: ScopeData;
  status: Record<string, Choice>;
  reason: Record<string, string>;
  note: Record<string, string>;
  final: Record<string, boolean>;
}

interface Cancel {
  uid: string;
  reason: string | undefined;
  note: string | null;
}

export type Collected = { error: string } | { body: { final_drawing_keys: string[]; cancel_items: Cancel[] } };

declare global {
  interface Window {
    fomsDrawingOkScope?: { reset: (root: Element) => void; collect: (root: Element) => Collected | null };
  }
}

const MODAL = '#dwCustomerOkModal';
let state: Picked | null = null;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

const box = (root: Element): Element | null => q(root, '[data-ok-scope]');
const isCancelled = (picked: Picked, uid: string): boolean => picked.status[uid] === 'cancel';
const noteOf = (picked: Picked, uid: string): string => String(picked.note[uid] || '').trim();

/** 도면에 묶인 제품이 모두 취소됐는지 본다. */
function onlyCancelled(picked: Picked, drawing: Drawing): boolean {
  return drawing.item_uids.length > 0 && drawing.item_uids.every((uid) => isCancelled(picked, uid));
}

function lacksReason(picked: Picked, uid: string): boolean {
  if (!isCancelled(picked, uid)) return false;
  const reason = picked.reason[uid];
  return !reason || (reason === 'other' && !noteOf(picked, uid));
}

/** 확정을 막는 까닭. 막을 것이 없으면 빈 글이다. */
function errorOf(picked: Picked, makeCount: number, finalCount: number): string {
  if (!makeCount) return '생산할 제품이 없어요. 전부 취소라면 주문 취소로 처리해 주세요.';
  if (picked.data.drawings.length && !finalCount) return '공장으로 갈 도면을 하나 이상 골라 주세요.';
  if (picked.data.items.some(({ uid }) => lacksReason(picked, uid))) return '취소 사유를 골라 주세요. 기타는 메모도 적어 주세요.';
  return '';
}

function summary(picked: Picked): { text: string; error: string; warn: boolean } {
  const { items, drawings } = picked.data;
  const make = items.filter(({ uid }) => !isCancelled(picked, uid)).length;
  const cancel = items.length - make;
  const finals = drawings.filter(({ key }) => picked.final[key]).length;
  const error = errorOf(picked, make, finals);
  let text = `생산 ${make}개 · 최종 생산 도면 ${finals}장`;
  if (error) text += ` — ${error}`;
  else if (cancel) text += ` · 취소 ${cancel}개 → 견적·금액은 주문 화면에서 따로 고쳐 주세요.`;
  return { text, error, warn: Boolean(error || cancel) };
}

function choiceButton(item: Item, choice: Choice, text: string, isOn: boolean): HTMLButtonElement {
  const button = el('button', `is-${choice}`, text);
  button.type = 'button';
  button.setAttribute('aria-pressed', String(isOn));
  button.setAttribute('data-ok-set', choice);
  button.setAttribute('data-uid', item.uid);
  if (choice === 'cancel' && !item.cancellable) button.disabled = true;
  return button;
}

function noteInput(picked: Picked, item: Item): HTMLInputElement {
  const note = el('input', 'form-control form-control-sm dw-ok-reason__note');
  note.type = 'text';
  note.maxLength = 200;
  note.id = `dw-ok-cancel-note-${item.uid}`;
  note.placeholder = '취소 이유를 적어 주세요';
  note.setAttribute('aria-label', `${item.name} 취소 메모`);
  note.setAttribute('data-ok-note', item.uid);
  note.value = picked.note[item.uid] || '';
  return note;
}

function reasonRow(picked: Picked, item: Item): HTMLElement {
  const reasons = el('div', 'dw-ok-reason');
  picked.data.reasons.forEach(({ value, label }) => {
    const chip = el('button', 'dw-ok-reason__chip', label);
    chip.type = 'button';
    chip.setAttribute('aria-pressed', String(picked.reason[item.uid] === value));
    chip.setAttribute('data-ok-reason', value);
    chip.setAttribute('data-uid', item.uid);
    reasons.appendChild(chip);
  });
  if (picked.reason[item.uid] === 'other') reasons.appendChild(noteInput(picked, item));
  return reasons;
}

function itemRow(picked: Picked, item: Item): HTMLElement {
  const cancelled = isCancelled(picked, item.uid);
  const row = el('div', `dw-ok-item${cancelled ? ' is-cancel' : ''}`);
  const head = el('div', 'dw-ok-item__row');
  const text = el('div');
  text.appendChild(el('div', 'dw-ok-item__name', item.name));
  if (item.spec) text.appendChild(el('div', 'dw-ok-item__spec', item.spec));
  const choices = el('div', 'dw-ok-seg');
  choices.setAttribute('role', 'group');
  choices.setAttribute('aria-label', `${item.name} 생산 여부`);
  choices.append(choiceButton(item, 'make', '생산', !cancelled), choiceButton(item, 'cancel', '취소', cancelled));
  head.append(text, choices);
  row.appendChild(head);
  if (cancelled) row.appendChild(reasonRow(picked, item));
  return row;
}

/** 칸은 56px 이라 작은 그림을 싣는다. 작은 그림이 없으면 원본을 싣는다. */
function thumb(drawing: Drawing): HTMLImageElement {
  const image = el('img', 'dw-ok-dw__thumb');
  image.src = drawing.small_url || drawing.view_url;
  image.alt = `${drawing.no}번 도면`;
  image.loading = 'lazy';
  return image;
}

function stateChip(isFinal: boolean, isLocked: boolean): HTMLElement {
  const text = isFinal ? '최종 생산' : '제외';
  return el('span', `dw-ok-dw__chip ${isFinal ? 'is-final' : 'is-off'}`, isLocked ? '취소 제품 — 자동 제외' : text);
}

function drawingRow(picked: Picked, drawing: Drawing): HTMLElement {
  const isLocked = onlyCancelled(picked, drawing);
  const isFinal = Boolean(picked.final[drawing.key]);
  const label = el('label', `dw-ok-dw ${isFinal ? 'is-final' : 'is-off'}`);
  const checkbox = el('input');
  checkbox.type = 'checkbox';
  checkbox.id = `dw-ok-final-${drawing.no}`;
  checkbox.checked = isFinal;
  checkbox.disabled = isLocked;
  checkbox.setAttribute('data-ok-final', drawing.key);
  const body = el('span', 'dw-ok-dw__body');
  const chips = el('span', 'dw-ok-dw__chips');
  chips.append(el('span', 'dw-ok-dw__chip', `${drawing.no}번`), stateChip(isFinal, isLocked));
  body.append(
    chips,
    el('span', 'dw-ok-dw__name', drawing.filename),
    el('span', 'dw-ok-dw__meta', drawing.item_names.length ? drawing.item_names.join(' · ') : '제품 연결 없음'),
  );
  label.append(checkbox, thumb(drawing), body);
  return label;
}

function paintSummary(root: Element, picked: Picked): void {
  const { text, error, warn } = summary(picked);
  const line = q(box(root), '[data-ok-sum]');
  if (line) {
    line.textContent = text;
    line.classList.toggle('is-warn', warn);
  }
  setDisabled(q<HTMLButtonElement>(root, '[data-ok-submit]'), Boolean(error));
}

function refill(place: Element | null, rows: Element[]): void {
  if (!place) return;
  place.textContent = '';
  place.append(...rows);
}

function render(root: Element, picked: Picked): void {
  refill(q(box(root), '[data-ok-items]'), picked.data.items.map((item) => itemRow(picked, item)));
  refill(q(box(root), '[data-ok-drawings]'), picked.data.drawings.map((drawing) => drawingRow(picked, drawing)));
  paintSummary(root, picked);
}

function reset(root: Element): void {
  state = null;
  const data = readJson<ScopeData>(attr(box(root), 'data-ok-scope'));
  if (!data || !Array.isArray(data.items) || !Array.isArray(data.drawings)) return;
  const final = Object.fromEntries(data.drawings.map(({ key }) => [key, true]));
  state = { data: data as ScopeData, status: {}, reason: {}, note: {}, final };
  render(root, state);
}

/** 확정 요청에 실을 값. 고를 거리가 없는 창이면 null 이다. */
function collect(root: Element): Collected | null {
  const picked = state;
  if (!picked || !box(root)) return null;
  const { error } = summary(picked);
  if (error) return { error };
  const cancels = picked.data.items.filter(({ uid }) => uid && isCancelled(picked, uid))
    .map(({ uid }) => ({ uid, reason: picked.reason[uid], note: noteOf(picked, uid) || null }));
  const finals = picked.data.drawings.map(({ key }) => key).filter((key) => picked.final[key]);
  return { body: { final_drawing_keys: finals, cancel_items: cancels } };
}

function choose(picked: Picked, uid: string, choice: Choice): void {
  picked.status[uid] = choice;
  picked.data.drawings.filter((drawing) => drawing.item_uids.includes(uid)).forEach((drawing) => {
    picked.final[drawing.key] = choice === 'make' || !onlyCancelled(picked, drawing);
  });
}

function onClick(event: Event): void {
  const button = targetOf(event)?.closest('[data-ok-set],[data-ok-reason]');
  const root = button?.closest(MODAL);
  if (!button || !root || !state) return;
  const uid = attr(button, 'data-uid');
  if (button.hasAttribute('data-ok-set')) choose(state, uid, attr(button, 'data-ok-set') as Choice);
  else state.reason[uid] = attr(button, 'data-ok-reason');
  render(root, state);
}

function onChange(event: Event): void {
  const checkbox = targetOf(event) as HTMLInputElement | null;
  const root = checkbox?.closest(MODAL);
  if (!checkbox || !root || !state || !checkbox.hasAttribute('data-ok-final')) return;
  state.final[attr(checkbox, 'data-ok-final')] = checkbox.checked;
  render(root, state);
}

/** 적는 동안에는 줄을 다시 그리지 않는다. 다시 그리면 글칸에서 커서가 빠진다. */
function onInput(event: Event): void {
  const note = targetOf(event) as HTMLInputElement | null;
  const root = note?.closest(MODAL);
  if (!note || !root || !state || !note.hasAttribute('data-ok-note')) return;
  state.note[attr(note, 'data-ok-note')] = note.value;
  paintSummary(root, state);
}

export function startOkScope(): void {
  startOnce('__FOMS_DRAWING_OK_SCOPE_BOUND', () => {
    document.addEventListener('click', onClick);
    document.addEventListener('change', onChange);
    document.addEventListener('input', onInput);
    offer('fomsDrawingOkScope', { reset, collect }, { forOldScripts: true });
  });
}
