/**
 * 제품 고르기 창을 열고 닫는다. 대분류 › 중분류 › 제품을 차례로 고르거나 찾고, 목록에 없으면 이름을 직접 적는다.
 * 협력사가 보는 창이라 이름만 다루고 금액은 보이지 않는다.
 */
import { el } from '../statement/dom';
import { draw, narrow } from './product-picker-list';
import type { Picker, ProductTree } from './product-picker-list';

export interface PickerOptions {
  tree: ProductTree;
  current?: string | null;
  onPick: (name: string) => void;
  title?: string;
  /** 단가표에 있는 제품만 골라야 하면 끈다. */
  allowCustom?: boolean;
}

type Parts = Pick<Picker, 'root' | 'cols' | 'search' | 'backBtn'>;
type Place = Pick<Picker, 'big' | 'mid' | 'level' | 'customText'>;

/** 열려 있는 창을 닫는 일. 창은 한 번에 하나만 뜬다. */
let closeOpened: (() => void) | null = null;

function close(): void { closeOpened?.(); }

/** 지금 이름이 목록 어디에 있는지 — [대분류, 중분류] 번호, 없으면 null. */
function locate(tree: ProductTree, name: string): [number, number] | null {
  for (const [b, big] of tree.entries()) {
    const m = big.groups.findIndex((mid) => mid.items.includes(name));
    if (m >= 0) return [b, m];
  }
  return null;
}

/** 창을 열 때 펼쳐 둘 자리. 목록에 없는 이름이 적혀 있으면 직접 적는 칸부터 보인다. */
function startAt(at: [number, number] | null, current: string, onlyCustom: boolean): Place {
  if (at) return { big: at[0], mid: at[1], level: 3, customText: '' };
  if (current) return { big: -1, mid: 0, level: 2, customText: current };
  return { big: onlyCustom ? -1 : 0, mid: 0, level: 1, customText: '' };
}

function buildHead(title: string): { head: HTMLElement; backBtn: HTMLButtonElement } {
  const head = el('div', 'ppp__head');
  const backBtn = head.appendChild(el('button', 'ppp__back', '‹ 뒤로'));
  backBtn.type = 'button';
  head.appendChild(el('h2', 'ppp__title', title));
  const x = head.appendChild(el('button', 'ppp__close', '×'));
  x.type = 'button';
  x.setAttribute('aria-label', '닫기');
  x.addEventListener('click', close);
  return { head, backBtn };
}

function build(title: string): Parts {
  const root = el('div', 'ppp');
  root.appendChild(el('div', 'ppp__backdrop')).addEventListener('click', close);
  const panel = root.appendChild(el('div', 'ppp__panel'));
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');
  panel.setAttribute('aria-label', title);
  const { head, backBtn } = buildHead(title);
  panel.appendChild(head);
  const search = panel.appendChild(el('input', 'form-control ppp__search'));
  search.type = 'search';
  search.placeholder = '제품 찾기 — 예: 아라, 냉장고, 파우더';
  search.setAttribute('aria-label', '제품 찾기');
  const grid = panel.appendChild(el('div', 'ppp__cols'));
  const column = (n: number): HTMLElement => {
    const c = grid.appendChild(el('div', 'ppp__col'));
    c.setAttribute('data-col', String(n));
    return c;
  };
  return { root, cols: [column(1), column(2), column(3)], search, backBtn };
}

function goBack(picker: Picker): void {
  picker.level = Math.max(1, picker.level - 1);
  if (picker.level === 1 && picker.big < 0) picker.big = 0;
  draw(picker);
}

/** 창을 문서에 붙이고, 닫을 때 되돌릴 것을 정해 둔다. */
function show(root: HTMLElement): void {
  const focusBack = document.activeElement as HTMLElement | null;
  const onKey = (ev: KeyboardEvent): void => { if (ev.key === 'Escape') close(); };
  closeOpened = () => {
    closeOpened = null;
    root.remove();
    document.removeEventListener('keydown', onKey);
    document.documentElement.classList.remove('ppp-open');
    focusBack?.focus();
  };
  document.addEventListener('keydown', onKey);
  document.documentElement.classList.add('ppp-open');
  document.body.appendChild(root);
}

export function openProductPicker({ tree, current, onPick, title, allowCustom = true }: PickerOptions): void {
  close();
  const name = (current ?? '').trim();
  const at = name ? locate(tree, name) : null;
  const kept = at || allowCustom ? name : '';
  const picker: Picker = {
    ...build(title || '제품 선택'), ...startAt(at, kept, !tree.length && allowCustom), tree, current: kept, allowCustom,
    pick: (picked) => { close(); onPick(picked); },
  };
  picker.search.addEventListener('input', () => draw(picker));
  picker.backBtn.addEventListener('click', () => goBack(picker));
  show(picker.root);
  draw(picker);
  if (!narrow() && picker.big >= 0) picker.search.focus();
}
