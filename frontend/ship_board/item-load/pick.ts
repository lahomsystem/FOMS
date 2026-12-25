/** 제품마다 상차지를 고른다. */
import { listenOnDocument, pressFirst } from '../lib/listen';
import type { Loads } from './buttons';
import { ALL_BUTTON, BOTH, BOTH_BUTTON, PICK, all, groupOf, isOn, isStaged, orderOf, placeOf, refOf, refsOf, valsOf } from './buttons';
import { fixRefs } from './repaint';
import { post } from './save';
import { onSave, stage } from './staged';

/** PC 와 태블릿에서는 누르면 바로 저장하고, 휴대폰 세부 창에서는 모아 둔다. */
function choose(button: Element, loads: Loads): void {
  if (isStaged(button)) stage(button, loads);
  else void post(orderOf(button), button, loads);
}

/** 이미 그 한 곳이면 아무 일도 하지 않는다. 두 곳에 싣던 제품이면 누른 한 곳으로 바꾼다. */
function onPick(button: Element): void {
  if (isOn(button) && all(`${PICK}[aria-pressed="false"]`, groupOf(button)).length) return;
  choose(button, { [refOf(button)]: placeOf(button) });
}

/** 그 주문의 제품을 모두 한 곳에서 싣는다. 바로 저장할 때는 이미 그곳인 제품을 빼고 보낸다. */
function onAll(button: Element): void {
  const now = isStaged(button) ? {} : valsOf(document, orderOf(button));
  const refs = refsOf(button).filter((ref) => now[ref] !== placeOf(button));
  if (refs.length) choose(button, Object.fromEntries(refs.map((ref) => [ref, placeOf(button)])));
}

/** 두 곳에서 나눠 싣기를 켜고 끈다. 끄면 그 제품을 만든 공장 한 곳으로 돌아간다. */
function onBoth(button: Element): void {
  const madeAt = button.getAttribute('data-load-made') === '2' ? 2 : 1;
  choose(button, { [refOf(button)]: isOn(button) ? madeAt : BOTH });
}

const PRESSES = {
  [PICK]: onPick,
  [ALL_BUTTON]: onAll,
  '[data-load-save]': (button: Element) => { void onSave(button); },
  [BOTH_BUTTON]: onBoth,
};

export function startItemLoad(root: HTMLElement): void {
  listenOnDocument(root, {
    'foms:ship-refs-changed': ({ detail: { orderId, refs } }) => fixRefs(orderId, refs),
    click: ({ target }) => {
      if (target instanceof Element) pressFirst(target, PRESSES);
    },
  });
}
