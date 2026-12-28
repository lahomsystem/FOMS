/** 떠 있는 단추. 다른 창이나 자판이 열려 있으면 가리지 않게 숨는다. */
import { html, NOTHING, setHtml } from '../../shell/html';
import { currentBoard, watchBoard } from '../lib/board';
import { makeMovable } from './drag';

/** 다른 창이 열려 있을 때 html 과 body 에 붙는 이름. */
const OTHERS_OPEN = 'html.foms-overlay-open, html.foms-meas-sheet-open, body.foms-tower-sheet-open, body.foms-reason-sheet-open';

function isBusy(): boolean {
  const keyboard = parseFloat(document.documentElement.style.getPropertyValue('--foms-keyboard-h'));
  return keyboard > 0 || document.querySelector(OTHERS_OPEN) !== null;
}

function draw(button: HTMLElement): void {
  const { counts } = currentBoard();
  const badge = counts ? html`<b${counts.late > 0 ? html` class="is-late"` : NOTHING}>${counts.todo}</b>` : NOTHING;
  setHtml(button, html`✅ 내 할 일 ${badge}`);
}

/** 단추를 붙인다. 돌려준 함수로 이 화면에서 보여도 되는지를 알린다. */
export function addButton(root: HTMLElement, onPress: () => void): { element: HTMLElement; allow(isAllowed: boolean): void } {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = 'mytask-fab';
  element.hidden = true;
  draw(element);
  root.append(element);

  let isAllowed = false;
  const look = () => {
    element.hidden = !isAllowed || isBusy();
  };
  const observer = new MutationObserver(look);
  [document.documentElement, document.body].forEach((node) => {
    observer.observe(node, { attributes: true, attributeFilter: ['class', 'style'] });
  });
  element.addEventListener('click', onPress);
  makeMovable(element, root.dataset.userId ?? '');
  watchBoard(() => draw(element));
  return {
    element,
    allow(next) {
      isAllowed = next;
      look();
    },
  };
}
