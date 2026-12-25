/** 품목마다 나눈 시공자 단추를 그린다. 서버가 처음 그린 모양과 같다. */
import type { Html } from '../../shell/html';
import { NOTHING, html, setHtml } from '../../shell/html';
import type { Item, Person, WrittenItem } from './items';
import { btns, indexOf, sameSet } from './items';

/** 이름으로 이름판의 사람을 찾는다. */
export type FindPerson = (name: string) => Pick<Person, 'color_index' | 'sep'>;

const KIND: Record<string, string> = { partner: '협력사 시공', outsource: '외주 시공' };

/** 단추에는 두 명까지만 적고, 더 있으면 `외 n` 을 붙인다. */
const SHOWN = 2;

function nameTag(name: string, more: string, { color_index: color, sep }: ReturnType<FindPerson>): Html {
  const kind = KIND[sep ?? ''];
  const badge = kind ? html`<span class="ship-sep-kb" data-sep-kind="${sep}">${kind}</span>` : NOTHING;
  return html`<span class="foms-tablet-shipgrid__who" data-ship-color="${color}"><span class="ship-iw__n">${name}${more}</span>${badge}</span>`;
}

function namesOf(who: readonly string[], person: FindPerson): Html {
  const more = who.length > SHOWN ? ` 외 ${who.length - SHOWN}` : '';
  const tags = who.slice(0, SHOWN).map((name, k) => nameTag(name, k === SHOWN - 1 ? more : '', person(name)));
  return html`<span class="ship-iw__blob">${tags}</span>`;
}

function inner({ who }: Item, sameAsAbove: boolean, person: FindPerson, onTablet: boolean): Html {
  const same = sameAsAbove
    ? html`<span class="ship-iw__same">${onTablet ? '위와 같음 · 이 품목만 바꾸기' : '이 품목만 바꾸기'}</span>`
    : NOTHING;
  if (who.length) return html`${namesOf(who, person)}${same}`;
  return sameAsAbove ? same : html`<span class="foms-tablet-shipgrid__add">＋ 시공자</span>`;
}

export function paintBtn(button: HTMLElement, items: readonly Item[], person: FindPerson, onTablet: boolean): void {
  const k = indexOf(button);
  const item = items[k];
  if (!item) return;
  const { name, who } = item;
  const isSame = (other: Item | undefined): boolean => other !== undefined && sameSet(who, other.who);
  button.setAttribute('data-workers', JSON.stringify(who));
  button.classList.toggle('is-cont', isSame(items[k - 1]));
  button.classList.toggle('is-run', isSame(items[k + 1]));
  button.classList.toggle('is-empty', !who.length);
  button.setAttribute('aria-label', `${name} 시공자${who.length ? ` — 지금 ${who.join(', ')}` : ' — 비어 있음'}`);
  setHtml(button, inner(item, isSame(items[k - 1]), person, onTablet));
}

/** 같은 주문의 시공자 칸을 모두 고친다. PC 표와 태블릿 표가 한 문서에 함께 있다. */
export function paint(orderId: string, items: readonly Item[], person: FindPerson): void {
  const written = JSON.stringify(items.map(({ ref, name, units, who }): WrittenItem => [ref, name, units, who]));
  for (const cell of document.querySelectorAll(`[data-items][data-order-id="${orderId}"]`)) {
    cell.setAttribute('data-items', written);
    const onTablet = Boolean(cell.closest('.foms-tablet-shipgrid-wrap'));
    for (const button of btns(cell)) paintBtn(button, items, person, onTablet);
  }
}
