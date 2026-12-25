/** 확인 창 안에서 할 일이나 사람을 고르는 단추. */

import { button } from '../lib/dom';
import { cfg } from '../lib/home';
import type { Choice, ModalPlan, Seat } from '../lib/links';
import { lockRun, part, parts } from './modal-box';

const BUTTON = 'foms-prod-change-modal__btn pp-mbtn';

function choiceButton([action, text, tone, uid, next]: Choice): HTMLButtonElement {
  const node = button('', text);
  node.className = `${BUTTON} pp-mgo pp-mgo--${tone}`;
  node.setAttribute(next ? 'data-pp-next' : 'data-pp-modal-run', '');
  node.setAttribute('data-pp-choice', action);
  if (uid != null) node.setAttribute('data-pp-target', String(uid));
  return node;
}

function seatButton({ uid, text, line }: Seat): HTMLButtonElement {
  const node = button('', text);
  node.className = `${BUTTON} pp-mwho`;
  node.setAttribute('data-pp-who', String(uid));
  node.setAttribute('data-pp-line', line);
  node.setAttribute('aria-pressed', 'false');
  return node;
}

/** 사람을 고르는 창이면 사람만 그린다. 둘 다 없으면 칸을 숨긴다. */
export function drawChoices({ choices = [], who }: Pick<ModalPlan, 'choices' | 'who'>): void {
  const holder = part('[data-pp-modal-choices]');
  const buttons = who ? who.map(seatButton) : choices.map(choiceButton);
  const shape = buttons.length === 4 ? ' pp-mchoices--two' : '';
  holder.textContent = '';
  holder.className = `pp-mchoices${who ? ' pp-mchoices--who' : shape}`;
  holder.setAttribute('aria-label', who ? '누구와 바꿀지' : '고르기');
  holder.append(...buttons);
  holder.hidden = !buttons.length;
}

/** 고른 사람만 켜고, 바뀔 모습을 그 사람의 것으로 바꾼 뒤 실행 단추를 연다. */
export function pickPerson(picked: Element): void {
  for (const node of parts('[data-pp-who]')) {
    node.classList.toggle('is-on', node === picked);
    node.setAttribute('aria-pressed', String(node === picked));
  }
  const line = part('.foms-prod-change-modal__alert-label') as HTMLElement | null;
  if (line) {
    line.textContent = picked.getAttribute('data-pp-line') || '';
    (line.parentNode as HTMLElement).hidden = !line.textContent;
  }
  lockRun(false);
}

/** 반장의 시작 창에만 있는 [이미 끝난 작업이면 바로 완료]. */
const directButton = (): HTMLButtonElement | null => part<HTMLButtonElement>('[data-pp-direct]');

/** 창의 글이 바뀔 때마다 부른다. [제작 완료도 같이]는 여기서 늘 닫고, 검수 마지막 장이면 그 부품이 다시 연다. */
export function showDirect(shown: boolean): void {
  const direct = directButton();
  const finish = part('[data-pp-finish]') as HTMLElement | null;
  if (direct) direct.hidden = !shown;
  if (finish) finish.hidden = true;
}

/** 저장하는 길이 하나가 되도록, 보이지 않는 [완료] 고르기 단추를 잠깐 넣어 대신 누른다. */
function finishDirectly(direct: HTMLButtonElement): void {
  if (direct.disabled) return;
  const stand = choiceButton(['check', `${cfg.label ?? ''} 완료`, '']);
  stand.className = 'pp-mproxy';
  stand.hidden = true;
  (direct.parentNode as HTMLElement).append(stand);
  stand.click();
  stand.remove();
}

export function listenDirect(): void {
  const direct = directButton();
  direct?.addEventListener('click', () => finishDirectly(direct));
}
