/** AS 접수 앞 확인 창. 시공 완료 처리가 안 된 주문이면 접수 전에 시공이 끝났는지 묻는다. */
import { ask, offer } from '../shell/hub';

/** 주문 화면 · 시공 탭 · 폰 다시 접수의 옛 스크립트도 이 이름으로 부른다. */
const NAME = 'FomsAsFinishAsk';

const LINES = ['이 주문은 아직 시공 완료 처리가 안 됐습니다.', '시공 완료로 처리할까요?'];

export type FinishAnswer = 'yes' | 'no' | 'cancel';

export interface FinishAsk {
  ask(orderId: number | string, host?: HTMLElement | null): Promise<FinishAnswer>;
  resultNote(answer: FinishAnswer, data?: { main_flow_closed?: boolean } | null): string;
}

function node<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, cls: string, text?: string): HTMLElementTagNameMap[Tag] {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text) el.textContent = text;
  return el;
}

/** 물을 주문인가. 못 읽으면 묻지 않고 지금처럼 AS 만 접수한다. */
async function needed(orderId: number | string): Promise<boolean> {
  try {
    const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/finish-ask', {
      credentials: 'same-origin', headers: { Accept: 'application/json' },
    });
    const data = await res.json();
    return !!(data && data.success === true && data.data && data.data.ask === true);
  } catch (err) {
    console.warn('[as-finish-ask]', err);
    return false;
  }
}

function answerButton(extra: string, text: string): HTMLButtonElement {
  const button = node('button', 'foms-as-finish__btn' + extra, text);
  button.type = 'button';
  return button;
}

/** 창의 글과 두 단추를 만든다. */
function fill(dialog: HTMLElement): { yes: HTMLButtonElement; no: HTMLButtonElement } {
  const text = node('div', 'foms-as-finish__text');
  text.id = 'foms-as-finish-text';
  LINES.forEach((line) => text.appendChild(node('p', '', line)));
  dialog.setAttribute('aria-labelledby', text.id);
  const foot = node('div', 'foms-as-finish__foot');
  const yes = answerButton(' foms-as-finish__btn--yes', '네, 시공 끝났어요');
  const no = answerButton('', '아니요, 아직이에요');
  foot.appendChild(yes);
  foot.appendChild(no);
  dialog.appendChild(text);
  dialog.appendChild(foot);
  return { yes, no };
}

function show(host?: HTMLElement | null): Promise<FinishAnswer> {
  const dialog = node('dialog', 'foms-as-finish');
  if (typeof dialog.showModal !== 'function') {
    return Promise.resolve(window.confirm(LINES.join('\n')) ? 'yes' : 'no');
  }
  const { yes, no } = fill(dialog);
  (host || document.body).appendChild(dialog);
  return new Promise((resolve) => {
    // Esc · 뒤로 가기로 닫으면 접수도 멈춘다.
    let answer: FinishAnswer = 'cancel';
    yes.addEventListener('click', () => { answer = 'yes'; dialog.close(); });
    no.addEventListener('click', () => { answer = 'no'; dialog.close(); });
    // 바깥 부트스트랩 창까지 Esc 로 닫히지 않게 한다.
    dialog.addEventListener('keydown', (e) => { if (e.key === 'Escape') e.stopPropagation(); });
    dialog.addEventListener('close', () => {
      dialog.remove();
      resolve(answer);
    });
    dialog.showModal();
    yes.focus();
  });
}

/** `host` 는 열려 있는 부트스트랩 창이다. 물을 주문이 아니면 'no' 다. */
async function askFinish(orderId: number | string, host?: HTMLElement | null): Promise<FinishAnswer> {
  return (await needed(orderId)) ? show(host) : 'no';
}

/** 접수 결과 알림에 붙일 글. [네]가 아니었으면 빈 글. */
function resultNote(answer: FinishAnswer, data?: { main_flow_closed?: boolean } | null): string {
  if (answer !== 'yes') return '';
  return data && data.main_flow_closed === true
    ? ' · 시공 완료로 처리했습니다'
    : ' · 시공 완료 처리는 못 했습니다. 주문 상태를 확인해 주세요';
}

/** 옛 스크립트나 앞서 켠 화면이 이미 내놓았으면 그대로 둔다. */
export function offerFinishAsk(): void {
  if (ask(NAME) !== null) return;
  offer<FinishAsk>(NAME, { ask: askFinish, resultNote }, { forOldScripts: true });
}
