/** 휴대폰에서 누른 줄의 세부 창을 연다. 날짜 고르기와 출고 정보 고치기도 여기서 켠다. */
import { listenOnDocument, pressFirst } from '../lib/listen';
import '../tablet/swap-events';
import { listenForDrag } from './drag';
import { Drawer, phoneOf } from './drawer';
import { toggleDrawings } from './drawings';
import { startEditor } from './edit';
import { pressKey } from './keys';
import { reloadWhenClosed } from './saved';

declare global {
  interface DocumentEventMap {
    'hidden.bs.offcanvas': Event;
  }
}

/** 고른 날 왼쪽에 앞날이 조금 보이게 남기는 폭. */
const BEFORE_CHIP_PX = 48;

function showSelectedChip(): void {
  const chips = document.querySelector<HTMLElement>('[data-ship-ph] [data-ship-ph-chips]');
  const selected = chips?.querySelector<HTMLElement>('.is-sel');
  if (chips && selected) chips.scrollLeft = Math.max(0, selected.offsetLeft - chips.offsetLeft - BEFORE_CHIP_PX);
}

/** [다른 날]에서 날짜를 고르면 바로 그날로 간다. */
function goToDay(target: EventTarget | null): void {
  const input = target instanceof Element ? target.closest<HTMLInputElement>('[data-ship-ph-other-date]') : null;
  if (!input?.form || !input.value) return;
  if (typeof input.form.requestSubmit === 'function') input.form.requestSubmit();
  else submitByButton(input.form);
}

/** requestSubmit 이 없는 사파리 14·15 에서는 보이지 않는 단추를 눌러 보낸다. */
function submitByButton(form: HTMLFormElement): void {
  const button = document.createElement('button');
  button.type = 'submit';
  button.hidden = true;
  form.append(button);
  button.click();
  button.remove();
}

function press(event: MouseEvent, drawer: Drawer): void {
  const { target } = event;
  const phone = target instanceof Element ? phoneOf(target) : null;
  if (!phone) return;
  const isPressed = pressFirst(target as Element, {
    '[data-ship-ph-row]': (row) => drawer.open(phone, row),
    '[data-ship-ph-close]': () => drawer.close(phone),
    '[data-ship-ph-drawings]': toggleDrawings,
  });
  if (isPressed) event.preventDefault();
}

export function startPhoneSheet(root: HTMLElement): void {
  const drawer = new Drawer();
  startEditor(root, drawer);
  const stopDrag = listenForDrag((phone) => drawer.close(phone));
  listenOnDocument(root, {
    click: (event) => press(event, drawer),
    change: ({ target }) => goToDay(target),
    keydown: (event) => pressKey(event, drawer),
    'foms:ship-phone-edit-saved': (event) => {
      event.preventDefault();
      reloadWhenClosed(drawer);
    },
    'hidden.bs.offcanvas': ({ target }) => {
      if (target instanceof Element && target.matches('[data-foms-packing-sheet]')) void drawer.freshen();
    },
    'foms:erp-shell-fragment-swapped': () => {
      drawer.reset();
      showSelectedChip();
    },
  }, [stopDrag, () => drawer.reset()]);
  showSelectedChip();
}
