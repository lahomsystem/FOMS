/** 내역 표의 줄마다 흩어진 단추를 제품 칸 오른쪽 위 [⋯] 하나에 모은다. 단추가 하는 일은 만든 쪽이 정한 그대로다. */

import { add, make } from '../dom';
import type { Tab } from '../state';
import { textButton } from './small-table';

/** 날짜와 주문 다음 칸. 회계 확인 칸을 붙이기 전의 자리다. */
const ITEM_CELL = 2;
const BUTTONS = '.s-ipp-undo, .s-ipm-btns button';
const OPEN_MENU = '.s-ipp-menu.is-open';

class RowMenu {
  readonly box = make('span', 's-ipp-menu');
  private readonly more = textButton('s-ipp-more', '⋯', () => this.toggle());
  private readonly list = make('span', 's-ipp-menulist');

  constructor(buttons: readonly HTMLButtonElement[]) {
    this.more.title = '이 줄 고치기';
    this.more.setAttribute('aria-label', '이 줄 고치기');
    this.more.setAttribute('aria-expanded', 'false');
    this.list.hidden = true;
    for (const button of buttons) button.className = 's-ipp-menuitem';
    this.list.append(...buttons);
    this.list.addEventListener('click', () => shut(this.box));
    add(this.box, this.more, this.list);
  }

  private toggle(): void {
    if (this.box.classList.contains('is-open')) {
      shut(this.box);
      return;
    }
    this.box.classList.add('is-open');
    this.more.setAttribute('aria-expanded', 'true');
    this.list.hidden = false;
    // 창 아래로 넘치면 위로 연다.
    const body = this.box.closest('.s-ipp-panelbody');
    if (body && this.list.getBoundingClientRect().bottom > body.getBoundingClientRect().bottom) this.box.classList.add('is-up');
  }
}

function shut(box: Element): void {
  box.classList.remove('is-open', 'is-up');
  box.querySelector('.s-ipp-more')?.setAttribute('aria-expanded', 'false');
  const list = box.querySelector<HTMLElement>('.s-ipp-menulist');
  if (list) list.hidden = true;
}

/** 누른 자리의 메뉴만 남기고 닫는다. 닫은 것이 있으면 true 다. */
function shutOthers(tab: Tab, keep: Element | null): boolean {
  const open = [...tab.boxes.panel.querySelectorAll(OPEN_MENU)].filter((box) => box !== keep);
  open.forEach(shut);
  return open.length > 0;
}

/** 칸이 하나뿐인 줄(시공비에서 뺀 품목)의 단추는 그대로 둔다. */
export function gatherButtons(body: HTMLElement): void {
  for (const row of body.querySelectorAll('.s-ipp-row, .s-ipm-row')) {
    const buttons = [...row.querySelectorAll<HTMLButtonElement>(BUTTONS)];
    const cell = row.children[ITEM_CELL];
    if (!cell || !buttons.length) continue;
    cell.classList.add('s-ipp-hasmenu');
    cell.prepend(new RowMenu(buttons).box);
  }
}

/** 바깥을 누르거나 Esc 를 누르면 메뉴를 닫는다. Esc 가 내역 창까지 닫지 않게 먼저 받는다. */
export function listenToMenus(tab: Tab): void {
  const onClick = (event: MouseEvent) => { shutOthers(tab, (event.target as Element).closest('.s-ipp-menu')); };
  const onKey = (event: KeyboardEvent) => {
    if (event.key === 'Escape' && shutOthers(tab, null)) event.stopPropagation();
  };
  document.addEventListener('click', onClick);
  document.addEventListener('keydown', onKey, true);
  tab.stops.push(() => {
    document.removeEventListener('click', onClick);
    document.removeEventListener('keydown', onKey, true);
  });
}
