/** 생산 첫 화면의 재시공 카드. 단추는 어디까지 했는지 적을 뿐이고 출고를 막지 않는다. */

import { reasonText } from '../../shell/api';
import { bodyOf, newKey, post, remakeUrl } from '../lib/server';
import { T } from './words';

type Step = 'start' | 'done';

const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const REFUSED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';

/** 저장하고 직원에게 보일 까닭을 돌려준다. 저장됐으면 null 이다. */
async function saveStep(card: Element, step: Step): Promise<string | null> {
  try {
    const url = remakeUrl(card.getAttribute('data-order-id') ?? '', '/make');
    const body = await bodyOf(await post(url, { 'Idempotency-Key': newKey('remake') }, { step }));
    return body?.success ? null : T(reasonText(body?.error) || REFUSED);
  } catch {
    return T(OFFLINE);
  }
}

function buttonsOf(card: Element, step?: Step): HTMLButtonElement[] {
  return Array.from(card.querySelectorAll<HTMLButtonElement>(step ? `[data-foms-remake-step="${step}"]` : '[data-foms-remake-step]'));
}

const isWaiting = (card: Element): boolean => card.getAttribute('data-status') === 'TO_FACTORY';

function markMaking(card: Element): void {
  card.setAttribute('data-status', 'MAKING');
  const [start] = buttonsOf(card, 'start');
  if (start) start.textContent = T('제작 중');
}

/** 도면이 막 넘어온 장이면 제작 시작부터 저장한다. */
async function saveUpTo(card: Element, step: Step): Promise<string | null> {
  if (isWaiting(card)) {
    const refused = await saveStep(card, 'start');
    if (refused !== null) return refused;
    markMaking(card);
  }
  return step === 'done' ? saveStep(card, 'done') : null;
}

function startCards(root: HTMLElement, box: HTMLElement): void {
  const statusBox = root.querySelector('[data-foms-home-status]');
  let timer = 0;

  function setStatus(text: string, bad: boolean): void {
    if (!statusBox) return;
    window.clearTimeout(timer);
    statusBox.textContent = text;
    statusBox.classList.toggle('is-bad', bad);
    timer = window.setTimeout(() => {
      // 그새 다른 글이 적혔으면 그대로 둔다.
      if (statusBox.textContent !== text) return;
      statusBox.textContent = '';
      statusBox.classList.remove('is-bad');
    }, bad ? 10000 : 4000);
  }

  function dropCard(card: Element): void {
    card.remove();
    const left = box.querySelectorAll('[data-foms-remake-card]').length;
    const chip = root.querySelector<HTMLElement>('.fph-rm-chip');
    box.hidden = left === 0;
    if (!chip) return;
    if (left) chip.textContent = T('재시공 {n}', { n: left });
    else chip.hidden = true;
  }

  async function act(card: Element, step: Step): Promise<void> {
    const buttons = buttonsOf(card);
    buttons.forEach((button) => { button.disabled = true; });
    card.classList.add('is-busy');
    const refused = await saveUpTo(card, step);
    card.classList.remove('is-busy');
    if (refused === null && step === 'done') {
      dropCard(card);
      setStatus(T('제작 완료 — 출고로 넘겼어요'), false);
      return;
    }
    buttonsOf(card, 'done').forEach((button) => { button.disabled = false; });
    buttonsOf(card, 'start').forEach((button) => { button.disabled = !isWaiting(card); });
    setStatus(refused ?? T('제작을 시작했어요'), refused !== null);
  }

  box.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLButtonElement>('[data-foms-remake-step]');
    const card = button?.closest('[data-foms-remake-card]');
    if (button && card && !button.disabled) void act(card, button.getAttribute('data-foms-remake-step') as Step);
  });
}

const root = document.querySelector<HTMLElement>('[data-foms-prod-home]');
const box = root?.querySelector<HTMLElement>('[data-foms-remake]');
// 옛 스크립트도 같은 표시를 쓴다. 둘이 함께 실려도 한쪽만 묶인다.
if (root && box && box.getAttribute('data-foms-remake-bound') !== '1') {
  box.setAttribute('data-foms-remake-bound', '1');
  startCards(root, box);
}
