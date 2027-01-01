/** 목록 창과 함께 쓰는 창에 공장마다 나눈 칸을 넣고, 받은 값으로 그리고, 저장한다. */
import { forgetFocus, keepFocus } from '../lib/focus';
import { getSheetInstance, q, sheetEl } from '../list/parts';
import { addForm, departedLine, group } from './draw';
import { actions, disarm } from './load';
import { attr, el, facText } from './nodes';
import { call, state } from './requests';
import type { FactoryChange, FactoryData, FactoryGroup } from './requests';

export type AddFields = HTMLFormControlsCollection & {
  label: HTMLInputElement;
  qty: HTMLInputElement;
  /** 체크할 수 있는 공장이 둘일 때만 있다. */
  factory?: HTMLSelectElement;
};

interface AddDraft {
  label: string;
  qty: string;
  factory: string | null;
}

/** 공장마다 나눈 칸. 없으면 창 맨 앞에 만든다. */
function rootOf(sh: Element): HTMLElement | null {
  const body = q(sh, '.offcanvas-body');
  if (!body) return null;
  const found = q(body, '.foms-pf');
  return found || body.insertBefore(el('div', 'foms-pf'), body.firstChild);
}

/** 이 칸을 걷어 목록 창으로 돌려준다. */
export function leave(): void {
  const sh = sheetEl();
  disarm();
  if (sh) {
    sh.classList.remove('is-pf');
    q(sh, '.foms-pf')?.remove();
  }
  state.id = null;
  state.trigger = null;
  state.data = null;
}

function showError(message: string): void {
  const sh = sheetEl();
  const box = sh && q(sh, '[data-pf-error]');
  if (!box) return;
  box.textContent = message;
  box.hidden = !message;
}

function addFields(): AddFields | null {
  const sh = sheetEl();
  const form = sh && q<HTMLFormElement>(sh, '[data-pf-add]');
  return form ? form.elements as AddFields : null;
}

function readDraft(): AddDraft | null {
  const fields = addFields();
  return fields && { label: fields.label.value, qty: fields.qty.value, factory: fields.factory ? fields.factory.value : null };
}

function restoreDraft(draft: AddDraft | null): void {
  const fields = addFields();
  if (!fields || !draft) return;
  fields.label.value = draft.label;
  fields.qty.value = draft.qty;
  if (draft.factory && fields.factory) fields.factory.value = draft.factory;
}

function countText(d: FactoryData, ownOnly: boolean): string {
  const groups = (d.groups || []).filter((g) => !ownOnly || g.can_check);
  if (groups.length <= 1 && !ownOnly) return d.checked_count + '/' + d.total;
  return groups.map((g) => g.label + ' ' + g.checked + '/' + g.total).join(' · ');
}

/** 창을 연 단추의 글을 고친다. 생산 작업 시트의 단추(data-pf-own)는 자리가 좁아 내가 체크하는 공장만 적는다. */
function badge(): void {
  const { data, trigger } = state;
  const label = trigger && q(trigger, '[data-pf-label]');
  if (!trigger || !label || !data) return;
  if (data.departed_at) {
    label.textContent = '출발 보고됨';
    label.classList.add('foms-packing-departed-label');
    return;
  }
  facText(label, '패킹 ' + countText(data, trigger.hasAttribute('data-pf-own')));
}

function errorBox(): HTMLDivElement {
  return attr(el('div', 'alert alert-danger foms-pf__err'), 'role', 'alert');
}

function groupOf(d: FactoryData, g: FactoryGroup): HTMLElement {
  return group(g, (d.items || []).filter((it) => it.factory === g.factory));
}

function draw(sh: Element, root: HTMLElement): void {
  const d = state.data || {};
  disarm();
  root.textContent = '';
  const status = q(sh, '[data-foms-packing-departed]');
  if (status) departedLine(status, d);
  if (d.legacy_count) {
    root.appendChild(el('p', 'foms-pf__legacy', '2공장 도면이 생기기 전에 체크한 ' + d.legacy_count + '줄은 공장마다 다시 체크해 주세요.'));
  }
  const err = attr(attr(errorBox(), 'data-pf-error'), 'data-foms-no-autodismiss');
  err.hidden = true;
  root.appendChild(err);
  (d.groups || []).forEach((g) => root.appendChild(groupOf(d, g)));
  if ((d.can_check || []).length) root.appendChild(addForm(d));
  root.appendChild(actions(d));
}

/** `after` 는 초점을 되돌리기 전에 한다. 안내를 초점 뒤에 펴면 브라우저가 화면을 밀어 안내가 가려진다. */
function render(after?: () => void): void {
  const sh = sheetEl();
  const root = sh && rootOf(sh);
  if (!sh || !root) return;
  keepFocus(sh, () => {
    draw(sh, root);
    after?.();
  });
  badge();
}

function errorText(error: unknown): string {
  return String((error && (error as Error).message) || error);
}

/** 서버 값을 다시 읽는다. 그마저 안 되거나 그사이 다른 주문을 열었으면 지금 값을 그대로 둔다. */
async function reload(id: string | null): Promise<void> {
  if (id !== state.id) return;
  try {
    const fresh = await call();
    if (id === state.id && fresh.layout === 'factory') state.data = fresh;
  } catch {
    // 지금 값으로 그린다.
  }
}

/** 저장하고 다시 그린다. 못 하면 서버 값으로 다시 그려 묵은 화면에서 또 누르지 않게 하고, 적던 항목은 살려 둔다. 그사이 다른 주문을 열었으면 아무것도 그리지 않는다. */
export async function post(change: FactoryChange): Promise<void> {
  showError('');
  const id = state.id;
  try {
    const saved = await call(change);
    if (id !== state.id) return;
    state.data = saved;
    // 체크하는 사이 적던 항목은 남긴다.
    const typing = 'add' in change ? null : readDraft();
    render(() => restoreDraft(typing));
  } catch (error) {
    const draft = readDraft();
    await reload(id);
    if (id !== state.id) return;
    render(() => {
      restoreDraft(draft);
      showError(errorText(error));
    });
  }
}

/** 앞 주문의 글이 남아 보이지 않게 비우고 창을 띄운다. */
function showEmpty(sh: HTMLElement, root: HTMLElement): void {
  sh.classList.add('is-pf');
  const sub = q(sh, '[data-foms-packing-subtitle]');
  if (sub) sub.textContent = '주문 #' + state.id + ' · 공장마다 패킹 항목을 체크하세요.';
  const status = q(sh, '[data-foms-packing-departed]');
  if (status) {
    status.textContent = '';
    status.hidden = true;
  }
  root.textContent = '';
  root.appendChild(attr(el('p', 'foms-packing-loading', '불러오는 중...'), 'role', 'status'));
  getSheetInstance(sh)?.show();
}

/** 답을 기다리는 사이 다른 주문을 열었으면 앞 주문의 답은 버린다. */
async function load(root: HTMLElement): Promise<void> {
  const id = state.id;
  try {
    const data = await call();
    if (id !== state.id) return;
    if (data.layout !== 'factory') throw new Error('공장마다 상차하는 주문이 아니에요. 화면을 다시 열어 주세요.');
    state.data = data;
    render();
  } catch (error) {
    if (id !== state.id) return;
    const box = errorBox();
    box.textContent = errorText(error);
    root.textContent = '';
    root.appendChild(box);
  }
}

export function open(trigger: HTMLElement): void {
  const sh = sheetEl();
  const id = trigger.getAttribute('data-order-id');
  if (!sh || !id) return;
  disarm();
  forgetFocus();
  state.id = id;
  state.trigger = trigger;
  state.data = null;
  const root = rootOf(sh);
  if (!root) return;
  showEmpty(sh, root);
  void load(root);
}
