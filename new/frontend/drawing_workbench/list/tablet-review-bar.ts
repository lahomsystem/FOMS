/**
 * 큰 그림 창에 붙이는 주문 줄과 판정 막대.
 *
 * 큰 그림 창은 닫힐 때 `data-viewer-extra` 가 붙은 것을 모두 지운다. 닫지 않고 다음 도면으로 넘어갈 때는 여기서 지운다.
 */
import { html, type Html, setHtml } from '../../shell/html';
import { statusOf, waitingCards } from './tablet-review-cards';

const REASONS = ['치수 확인', '재실측 필요', '마감/색상 확인', '설치 간섭'];

/** 마지막으로 붙인 막대. 큰 그림 창이 닫혀 떨어져 나간 뒤에도 새로 붙일 때까지 이것을 가리킨다. */
let bar: HTMLElement | null = null;

function makeExtra(className: string, content: Html): HTMLElement {
  const made = document.createElement('div');
  made.className = className;
  made.setAttribute('data-viewer-extra', '');
  setHtml(made, content);
  return made;
}

export function removeExtras(): void {
  document.querySelectorAll('[data-viewer-extra]').forEach((extra) => { extra.remove(); });
  bar = null;
}

/** 누구의 주문이고 언제 시공하는지 보이는 줄. */
export function makeOrderLine(card: Element): HTMLElement {
  const [customer, id, dday, install] = ['data-foms-customer', 'data-order-id', 'data-foms-dday', 'data-foms-install']
    .map((name) => card.getAttribute(name));
  const items = [customer, id && `#${id}`, dday, install].filter(Boolean)
    .map((text) => html`<span class="foms-viewer-context__item">${text}</span>`);
  const isChanged = card.getAttribute('data-foms-order-change');
  return makeExtra('foms-viewer-context', html`${items}${isChanged ? html`<span class="foms-viewer-context__warn">⚠ 주문변경 미확인</span>` : null}`);
}

function counterText(card: Element): string {
  const cards = waitingCards();
  const index = cards.indexOf(card);
  return `이 목록 확정 대기 ${index >= 0 ? `${index + 1} / ${cards.length}` : `${cards.length}건`}`;
}

function button(act: string, label: string, extraClass = ''): Html {
  return html`<button type="button" class="foms-viewer-actions__btn${extraClass}" data-act="${act}">${label}</button>`;
}

function barHtml(card: Element, canConfirm: boolean, canReturn: boolean): Html {
  const chips = REASONS.map((reason) => html`<button type="button" class="foms-viewer-actions__chip" data-chip="${reason}">${reason}</button>`);
  return html`
    <div class="foms-viewer-actions__row">
      <span class="foms-viewer-actions__counter">${counterText(card)}</span>
      ${canConfirm ? button('confirm', '고객컨펌 완료', ' is-primary') : null}
      ${canReturn ? button('revise', '수정 요청') : null}
      ${button('skip', '다음 ▸')}
    </div>
    <div class="foms-viewer-actions__panel" hidden>
      <div class="foms-viewer-actions__chips">${chips}</div>
      <textarea class="foms-viewer-actions__note" rows="2" placeholder="수정 요청 사유(칩을 눌러 채우거나 직접 입력)"></textarea>
      <div class="foms-viewer-actions__row">${button('send', '보내기', ' is-primary')}${button('cancel', '취소')}</div>
    </div>
    <p class="foms-viewer-actions__status" role="status"></p>`;
}

/** 판정 막대. 이 사람이 판정할 수 없는 도면이면 보기만 하므로 없다. 진짜 권한은 서버가 다시 본다. */
export function makeBar(card: Element, onPress: (e: Event) => void): HTMLElement | null {
  const status = statusOf(card);
  const canConfirm = Boolean(card.getAttribute('data-foms-can-confirm')) && status === 'TRANSFERRED';
  const canReturn = Boolean(card.getAttribute('data-foms-can-revise')) && (status === 'TRANSFERRED' || status === 'CONFIRMED');
  if (!canConfirm && !canReturn) return null;
  bar = makeExtra('foms-viewer-actions', barHtml(card, canConfirm, canReturn));
  bar.addEventListener('click', onPress);
  return bar;
}

function partOf<T extends HTMLElement>(name: string): T | null {
  return bar?.querySelector<T>(`.foms-viewer-actions__${name}`) ?? null;
}

/** 막대에 적고 토스트로도 알린다. 큰 그림 창이 화면을 덮어 토스트만으로는 놓치기 쉽다. */
export function notify(message: string): void {
  const line = partOf('status');
  if (line) line.textContent = message;
  window.fomsShowToast?.(message);
}

/** 보내는 동안 막대의 단추를 모두 잠근다. */
export function lockBar(isLocked: boolean): void {
  bar?.querySelectorAll('button').forEach((each) => { each.disabled = isLocked; });
}

/** 돌려보내는 까닭을 적는 칸을 열거나 닫는다. 닫아도 적은 글은 남긴다. */
export function showPanel(isShown: boolean): void {
  partOf('panel')!.hidden = !isShown;
  partOf('row')!.hidden = isShown;
}

export function noteText(): string {
  return partOf<HTMLTextAreaElement>('note')!.value.trim();
}

/** 누른 까닭을 적던 글 뒤에 잇는다. 이미 적혀 있으면 그대로 둔다. */
export function addReason(reason: string): void {
  const written = noteText();
  if (written.includes(reason)) return;
  const note = partOf<HTMLTextAreaElement>('note')!;
  note.value = written ? `${written}, ${reason}` : reason;
  note.focus();
}
