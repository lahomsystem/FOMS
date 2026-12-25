/** 휴대폰 세부 창에서는 고른 것을 모아 두었다가 [저장]을 누를 때 보낸다. */
import type { Loads } from './buttons';
import { ALL_BUTTON, PICK, all, boxOf, paintItem, placeOf, placesOf, refOf, turn, valsOf } from './buttons';
import { isSaving, post, toast } from './save';

/** 저장된 값을 적어 두는 자리. 처음 바꾸기 전에 적고, 저장하면 지운다. */
const SAVED = 'data-load-orig';

const PLACES_TEXT: Record<string, string> = { '1,2': '두 곳 들러요', '1': '1공장 한 곳', '2': '2공장 한 곳' };

function remember(box: ParentNode): void {
  const loads = valsOf(box);
  for (const button of all(PICK, box)) {
    const load = loads[refOf(button)];
    if (load && !button.hasAttribute(SAVED)) button.setAttribute(SAVED, String(load));
  }
}

/** 저장된 값과 달라진 제품만 모은다. */
function changedIn(box: ParentNode): Loads {
  const loads = valsOf(box);
  const changed: Loads = {};
  for (const button of all(`${PICK}[${SAVED}]`, box)) {
    const load = loads[refOf(button)];
    if (load && String(load) !== button.getAttribute(SAVED)) changed[refOf(button)] = load;
  }
  return changed;
}

function stagedSync(box: ParentNode): void {
  const places = placesOf(Object.values(valsOf(box)));
  const dirty = Object.keys(changedIn(box)).length > 0;
  for (const button of all(ALL_BUTTON, box)) turn(button, places.includes(placeOf(button)));
  for (const note of all('[data-load-note]', box)) note.hidden = !dirty;
  for (const sum of all('[data-load-sum]', box)) sum.textContent = PLACES_TEXT[places.join(',')] ?? '';
}

/** 저장하지 않고 칠해만 둔다. */
export function stage(button: Element, changes: Loads): void {
  const box = boxOf(button);
  remember(box);
  for (const [ref, load] of Object.entries(changes)) paintItem(box, ref, load);
  stagedSync(box);
}

function revert(box: ParentNode): void {
  for (const button of all(`${PICK}[${SAVED}]`, box)) paintItem(box, refOf(button), Number(button.getAttribute(SAVED)));
  stagedSync(box);
}

/** 세부 창의 [닫기]를 대신 눌러 창이 제 차례대로 닫히게 한다. */
function closeSheet(box: ParentNode): void {
  if (box instanceof Element) box.closest('.ship-ph-sheet')?.querySelector<HTMLElement>('[data-ship-ph-close]')?.click();
}

export async function onSave(button: Element): Promise<void> {
  const box = boxOf(button);
  const orderId = button.getAttribute('data-order-id') || (box instanceof Element && box.getAttribute('data-order-id'));
  const changes = changedIn(box);
  if (!orderId || isSaving(orderId)) return;
  if (Object.keys(changes).length) {
    if (!await post(orderId, button, changes)) {
      revert(box);
      return;
    }
    toast('상차지를 바꿨어요');
  }
  closeSheet(box);
}
