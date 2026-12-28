/** 옆에 뜨는 세부 창 하나를 만들고, 채우고, 닫는다. */
import { html, setHtml } from '../../shell/html';

interface State {
  /** 세부 창을 연 줄. 닫혀 있으면 `null` 이다. */
  row: HTMLElement | null;
  /** 몇 번째로 불렀는지. 늦게 온 앞의 답을 버릴 때 쓴다. */
  turn: number;
}

export const opened: State = { row: null, turn: 0 };

export function make<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, className: string, text: string): HTMLElementTagNameMap[Tag] {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

/** 창은 문서 끝에 붙어 화면이 바뀌어도 남는다. 앞 화면이 만든 것이 있으면 그것을 쓴다. */
export function drawer(): HTMLElement | null {
  return document.querySelector<HTMLElement>('.foms-pc-ship-drawer');
}

function ensureDrawer(): HTMLElement {
  const there = drawer();
  if (there) return there;
  const made = document.createElement('aside');
  made.className = 'foms-pc-ship-drawer';
  made.setAttribute('aria-label', '출고 세부');
  made.hidden = true;
  setHtml(made, html`
    <div class="foms-pc-ship-drawer__head">
      <span class="foms-pc-ship-drawer__title">출고 세부</span>
      <a class="foms-pc-ship-drawer__open" hidden>주문 열기</a>
      <button class="foms-pc-ship-drawer__close" type="button" data-pc-ship-close>닫기</button>
    </div>
    <div class="foms-pc-ship-drawer__body"></div>`);
  document.body.append(made);
  return made;
}

function part<Found extends HTMLElement>(selector: string): Found {
  const found = ensureDrawer().querySelector<Found>(selector);
  if (!found) throw new Error(`세부 창에 없습니다: ${selector}`);
  return found;
}

export const drawerBody = (): HTMLElement => part('.foms-pc-ship-drawer__body');

/** 창에 안내만 보인다. `onRetry` 를 주면 [다시 시도] 단추도 단다. */
export function say(text: string, onRetry?: () => void): void {
  const body = drawerBody();
  body.textContent = '';
  body.append(make('p', 'foms-pc-ship-drawer__msg', text));
  if (!onRetry) return;
  const retry = make('button', 'foms-pc-ship-drawer__retry', '다시 시도');
  retry.type = 'button';
  retry.addEventListener('click', onRetry);
  body.append(retry);
}

/** 창 머리의 [주문 열기]를 줄에 있는 주문 주소로 잇는다. */
function linkOrder(row: HTMLElement): void {
  const link = part<HTMLAnchorElement>('.foms-pc-ship-drawer__open');
  const source = row.querySelector('td:first-child a[title="주문 상세"]') ?? row.querySelector('a[title="주문 상세"]');
  const href = source?.getAttribute('href');
  if (href) link.href = href;
  else link.removeAttribute('href');
  link.hidden = !href;
}

/** 줄에 표시를 하고 빈 창을 보인다. */
export function showDrawer(row: HTMLElement): void {
  const shown = ensureDrawer();
  opened.row?.classList.remove('is-sheet-open');
  opened.row = row;
  row.classList.add('is-sheet-open');
  linkOrder(row);
  shown.hidden = false;
}

export function closeDrawer(): void {
  opened.turn += 1;
  opened.row?.classList.remove('is-sheet-open');
  opened.row = null;
  const shown = drawer();
  if (!shown) return;
  shown.hidden = true;
  drawerBody().textContent = '';
}
