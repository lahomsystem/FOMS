/** 품목마다 고른 옵션을 기억하고, 저장할 모양으로 읽어 낸다. 고를 수 있는 옵션은 서버가 화면에 실어 준 것뿐이고 금액은 들어 있지 않다. */

/** 단가표의 옵션 한 줄. `only` 가 있으면 그 제품에서만 고를 수 있다. */
interface CatalogItem { key: string; name: string; unit?: string; only?: string[] }
export interface CatalogGroup { label: string; items?: CatalogItem[] }

/** 고른 옵션 한 줄. `memo` 는 달 위치다. */
export interface OptionLine { key: string; name: string; qty: string; memo?: string }
export interface CustomLine { text?: string }
export interface Chosen { state: 'none' | 'later' | 'chosen' | null; lines: OptionLine[]; customs: CustomLine[] }
type Saved = Pick<Chosen, 'state'> & Partial<Chosen>;

export const SPECIAL = { none: '옵션 없음', later: '상담 후 정함' };

/** 옵션을 고르는 화면이 아니면 null 이다. */
let catalog: CatalogGroup[] | null = null;
let saved: Record<string, Saved> = {};
let units = new Map<string, string>();
const chosenIn = new WeakMap<Element, Chosen>();

function readJson<T>(attr: string, fallback: T): T {
  const node = document.querySelector(`[${attr}]`);
  try {
    return JSON.parse(node?.getAttribute(attr) || 'null') || fallback;
  } catch {
    return fallback;
  }
}

/** 화면에 실린 단가표 옵션과 전에 저장한 옵션을 읽는다. 단가표가 없으면 거짓이다. */
export function loadOptions(): boolean {
  const groups = readJson<CatalogGroup[] | null>('data-pp-option-catalog', null);
  catalog = Array.isArray(groups) ? groups : null;
  saved = readJson('data-pp-item-options', {});
  units = new Map(catalogGroups().flatMap((group) => (group.items ?? []).map((item) => [item.name, item.unit || '개'])));
  return catalog !== null;
}

export function catalogGroups(): CatalogGroup[] { return catalog ?? []; }

export function unitOf(name: string): string { return units.get(name) ?? '개'; }

function startFrom(old: Saved | null | undefined): Chosen {
  if (!old) return { state: null, lines: [], customs: [] };
  return {
    state: old.state,
    lines: (old.lines ?? []).map((line) => ({ ...line })),
    customs: (old.customs ?? []).map(({ text }) => ({ text: text || '' })),
  };
}

/** 이 칸에서 고른 것. 처음 부를 때 저장해 둔 것에서 시작하고, 그러면 글로만 적어 두었던 옛 옵션 안내는 치운다. */
export function chosenOf(field: Element): Chosen {
  const known = chosenIn.get(field);
  if (known) return known;
  const card = field.closest('.pp-item');
  const uid = card?.getAttribute('data-pp-uid');
  const old = uid ? saved[uid] : null;
  const chosen = startFrom(old);
  chosenIn.set(field, chosen);
  if (old) card?.querySelector('[data-pp-opt-legacy]')?.remove();
  return chosen;
}

/** 품목 카드에 적힌 제품 이름. */
export function productIn(card: Element | null): string {
  return card?.querySelector<HTMLInputElement>('[data-k="product_name"]')?.value.trim() ?? '';
}

export function isSpecial(state: Chosen['state']): state is 'none' | 'later' {
  return state === 'none' || state === 'later';
}

/** 저장할 모양으로 읽는다. 옵션을 고르는 칸이 없는 카드면 null 이다. */
export function readOptions(card: Element): Chosen | null {
  const field = catalog && card.querySelector('[data-pp-optfield]');
  if (!field) return null;
  const { state, lines, customs } = chosenOf(field);
  return {
    state,
    lines: lines.map(({ key, name, qty, memo }) => ({ key, name, qty, memo: (memo || '').trim() })),
    customs: customs.map(({ text }) => ({ text: (text || '').trim() })),
  };
}

/** 제품은 골랐는데 옵션을 고르지 않았거나, 커스텀 내용을 비워 둔 카드. */
export function isMissing(card: Element): boolean {
  const field = card.querySelector('[data-pp-optfield]');
  if (!field || !productIn(card)) return false;
  const { state, lines, customs } = chosenOf(field);
  if (isSpecial(state)) return false;
  return customs.some(({ text }) => !(text || '').trim()) || !(lines.length || customs.length);
}
