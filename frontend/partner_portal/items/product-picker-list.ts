/** 제품 고르기 창의 세 칸(대분류 · 중분류 · 제품)과 찾은 결과를 그린다. */
import { el } from '../statement/dom';

/** 단가표의 제품 이름. 대분류 안에 중분류가 있고 그 안에 제품이 있다. */
export type ProductTree = { label: string; groups: { label: string; items: string[] }[] }[];

export interface Picker {
  root: HTMLElement;
  /** 대분류 · 중분류 · 제품 칸. */
  cols: [HTMLElement, HTMLElement, HTMLElement];
  search: HTMLInputElement;
  backBtn: HTMLButtonElement;
  tree: ProductTree;
  current: string;
  /** 고른 대분류의 번호. 목록에 없는 제품을 적는 중이면 -1 이다. */
  big: number;
  mid: number;
  /** 휴대폰에서 몇 번째 칸까지 들어갔는지. */
  level: number;
  /** 목록에 없는 제품의 이름으로 적던 글. */
  customText: string;
  allowCustom: boolean;
  pick: (name: string) => void;
}

interface ItemLook { on?: boolean; custom?: boolean; click: () => void }

const CUSTOM_HINT = '사진 꼭 첨부해 주세요! 없으면 안 하셔도 됩니다.';

/** 띄어쓰기와 대소문자가 달라도 찾도록 맞춘다. */
function norm(text: string): string { return text.toLowerCase().replace(/\s+/g, ''); }

export function narrow(): boolean { return window.matchMedia('(max-width: 600px)').matches; }

function button(list: HTMLElement, text: string, sub: string | null, opts: ItemLook): void {
  const b = list.appendChild(el('button', 'ppp-item' + (opts.on ? ' is-on' : '') + (opts.custom ? ' ppp-item--custom' : '')));
  b.type = 'button';
  b.appendChild(el('span', 'ppp-item__name', text));
  if (sub) b.appendChild(el('span', 'ppp-item__sub', sub));
  b.addEventListener('click', opts.click);
}

function drawCustom(picker: Picker, col: HTMLElement): void {
  const box = col.appendChild(el('div', 'ppp-custom'));
  box.appendChild(el('p', 'ppp-custom__title', '목록에 없는 제품 — 제품 이름을 적어 주세요.'));
  const input = box.appendChild(el('input', 'form-control'));
  input.type = 'text';
  input.maxLength = 100;
  input.placeholder = '예: 드레스룸 ㄷ자';
  input.setAttribute('aria-label', '목록에 없는 제품 이름');
  input.value = picker.customText;
  box.appendChild(el('p', 'ppp-custom__hint', CUSTOM_HINT));
  box.appendChild(el('p', 'ppp-custom__note', '금액은 명세서를 낼 때 저희가 넣습니다.'));
  const ok = box.appendChild(el('button', 'btn btn-primary btn-sm', '이 이름으로 넣기'));
  ok.type = 'button';
  ok.disabled = !input.value.trim();
  input.addEventListener('input', () => { picker.customText = input.value; ok.disabled = !input.value.trim(); });
  input.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' && input.value.trim()) { ev.preventDefault(); picker.pick(input.value.trim()); } });
  ok.addEventListener('click', () => picker.pick(input.value.trim()));
  if (!narrow()) input.focus();
}

/** 대분류 · 중분류 · 제품 이름을 이어 붙인 글에서 찾는다. */
function found(tree: ProductTree, q: string): { name: string; place: string }[] {
  return tree.flatMap((big) => big.groups.flatMap((mid) => mid.items
    .filter((name) => norm(big.label + mid.label + name).includes(q))
    .map((name) => ({ name, place: big.label + ' › ' + mid.label }))));
}

function drawSearch(picker: Picker, list: HTMLElement, q: string): void {
  const products = found(picker.tree, q);
  products.forEach(({ name, place }) => button(list, name, place, { on: name === picker.current, click: () => picker.pick(name) }));
  if (products.length) return;
  if (!picker.allowCustom) { list.appendChild(el('p', 'ppp-custom__note ppp-empty', '찾는 제품이 없습니다.')); return; }
  button(list, '찾는 제품이 없으면 "목록에 없는 제품"', null, { custom: true, click: () => {
    picker.customText = picker.search.value.trim();
    picker.search.value = '';
    picker.big = -1;
    draw(picker);
  } });
}

function drawBig(picker: Picker, list: HTMLElement): void {
  const goTo = (big: number): void => { picker.big = big; picker.level = 2; draw(picker); };
  picker.tree.forEach((big, i) => {
    button(list, big.label, null, { on: i === picker.big, click: () => { picker.mid = 0; goTo(i); } });
  });
  if (picker.allowCustom) button(list, '목록에 없는 제품', '이름 직접 적기', { on: picker.big < 0, custom: true, click: () => goTo(-1) });
}

function drawMidAndProducts(picker: Picker): void {
  const [, middle, products] = picker.cols;
  const groups = picker.tree[picker.big]?.groups ?? [];
  groups.forEach((mid, i) => {
    button(middle, mid.label, mid.items.length + '개', { on: i === picker.mid, click: () => { picker.mid = i; picker.level = 3; draw(picker); } });
  });
  groups[picker.mid]?.items.forEach((name) => {
    button(products, name, null, { on: name === picker.current, click: () => picker.pick(name) });
  });
}

/** 휴대폰은 이 값을 보고 칸 하나만 보인다. */
function levelName(picker: Picker, q: string): string {
  if (q) return 'search';
  if (picker.big < 0 && picker.level > 1) return 'custom';
  return String(picker.level);
}

export function draw(picker: Picker): void {
  const { cols, root, backBtn } = picker;
  cols.forEach((c) => { c.textContent = ''; });
  const q = norm(picker.search.value);
  root.setAttribute('data-level', levelName(picker, q));
  backBtn.hidden = !narrow() || q !== '' || picker.level < 2;
  if (q) { drawSearch(picker, cols[2], q); return; }
  drawBig(picker, cols[0]);
  if (picker.big < 0) drawCustom(picker, cols[1]);
  else drawMidAndProducts(picker);
}
