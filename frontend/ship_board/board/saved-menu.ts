/** 저장된 값을 골라 넣는 작은 목록. 누른 단추 바로 아래에 뜬다. */
import { html, setHtml } from '../../shell/html';
import { choicesOf, countOnScreen } from './choices';
import type { SavedKind } from './saved-values';

const MENU_ID = 'shipment-saved-dropdown';

/** 목록을 연 누름이 끝난 뒤부터 바깥 누름을 듣는다. */
const LISTEN_AFTER = 10;
/** 고를 값이 없다는 글은 저절로 사라진다. */
const EMPTY_STAYS = 2500;

/** 목록을 연 단추. */
const openedBy = new WeakMap<Element, Element>();

/** 이 단추가 연 목록이 지금 떠 있는지 본다. */
export function isMenuOpenFor(button: Element): boolean {
  const menu = document.getElementById(MENU_ID);
  return menu !== null && openedBy.get(menu) === button;
}

function makeMenu(button: Element, size: string): HTMLElement {
  document.getElementById(MENU_ID)?.remove();
  const { left, bottom } = button.getBoundingClientRect();
  const menu = document.createElement('div');
  menu.id = MENU_ID;
  menu.className = 'dropdown-menu show shipment-saved-dropdown';
  menu.style.cssText = `position:fixed;left:${left}px;top:${bottom + 2}px;z-index:1050;${size}`;
  openedBy.set(menu, button);
  return menu;
}

/**
 * 목록을 띄우고, 바깥을 누르면 닫는다. 닫는 함수를 돌려준다.
 * click 으로 들으면 목록을 연 누름의 click 이 바로 닫아 버려서 mousedown 으로 듣는다.
 */
function show(menu: HTMLElement): () => void {
  document.body.append(menu);
  const close = (): void => {
    menu.remove();
    document.removeEventListener('mousedown', onPress);
  };
  const onPress = ({ target }: MouseEvent): void => {
    if (!(target instanceof Node && menu.contains(target))) close();
  };
  setTimeout(() => document.addEventListener('mousedown', onPress), LISTEN_AFTER);
  return close;
}

function showEmpty(button: Element): void {
  const menu = makeMenu(button, 'min-width:160px;');
  menu.innerHTML = '<span class="dropdown-item text-muted">저장된 값이 없습니다.</span>';
  setTimeout(show(menu), EMPTY_STAYS);
}

/** 시공자는 오늘 몇 번 적혔는지도 이름 옆에 보인다. */
function menuItem(value: string, count: number): HTMLAnchorElement {
  const item = document.createElement('a');
  item.className = 'dropdown-item';
  item.href = '#';
  if (count) setHtml(item, html`${value} <span class="text-primary">${count}</span>`);
  else item.textContent = value;
  return item;
}

/** 고르면 `choose` 에 그 값을 준다. */
export function openSavedMenu(button: Element, kind: SavedKind, choose: (value: string) => void): void {
  const values = choicesOf(kind);
  if (!values.length) {
    showEmpty(button);
    return;
  }
  const count = countOnScreen(kind);
  const menu = makeMenu(button, 'max-height:200px;overflow:auto;min-width:120px;');
  for (const value of values.filter(Boolean)) {
    const item = menuItem(value, count(value));
    item.addEventListener('click', (event) => {
      event.preventDefault();
      choose(value);
      menu.remove();
    });
    menu.append(item);
  }
  show(menu);
}
