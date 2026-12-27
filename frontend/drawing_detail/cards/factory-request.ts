/** 작업실 상세 요청사항 칸의 공장 요청. [반영 완료] · [완료 해제] · [요청 반려]를 저장하고, 되면 화면을 새로 읽는다. */
import { reasonText } from '../../shell/api';
import { html, setHtml } from '../../shell/html';
import { askServer } from './server';

/** 요청 하나에 할 일을 서버에 부탁한다. 되면 빈 글을, 안 되면 까닭을 준다. */
type Send = (act: 'check' | 'reject', body: object) => Promise<string>;

const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const NOTE_REQUIRED = '반려 사유를 적어 주세요.';

let isBusy = false;

/** 어느 주문의 어느 요청인지 누른 때의 값으로 붙잡아 둔다. 창을 띄운 채 화면이 바뀌어도 그 요청으로 간다. */
function sendFor(orderId: string, requestId: string): Send {
  return async (act, body) => {
    const url = `/api/orders/${encodeURIComponent(orderId)}/drawing/fix/requests/${encodeURIComponent(requestId)}/${act}`;
    const answer = await askServer(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    });
    return answer.body?.success === true ? '' : reasonText(answer.body?.error) || FAIL;
  };
}

function writeError(line: HTMLElement | null, text: string): void {
  if (!line) return;
  line.textContent = text;
  line.hidden = !text;
}

function buildDialog(question: string): HTMLDialogElement {
  const dialog = document.createElement('dialog');
  dialog.className = 'dfx-dialog dwp-dialog dfr-dialog';
  dialog.setAttribute('aria-label', '요청 반려');
  setHtml(dialog, html`<div class="dfx-dialog__head">요청 반려</div>
    <div class="dfx-dialog__body"><p class="dwp-dialog__text" id="dfr-reject-text">${question}</p>
      <textarea class="dfr-note-input" rows="3" aria-labelledby="dfr-reject-text"></textarea>
      <p class="dfx-error dfr-dialog-error" role="alert" hidden></p></div>
    <div class="dfx-dialog__foot"><button class="dfx-btn dfx-btn--cancel" type="button">취소</button>
      <button class="dfx-btn dwp-btn--stop" type="button">요청 반려</button></div>`);
  return dialog;
}

/** 사유를 묻고 반려한다. 저장하지 못하면 창을 그대로 두고 그 안에 까닭을 적는다. */
function askReject(question: string, send: Send): void {
  const dialog = buildDialog(question);
  const note = dialog.querySelector('textarea') as HTMLTextAreaElement;
  const error = dialog.querySelector<HTMLElement>('[role="alert"]');
  const [cancel, go] = Array.from(dialog.querySelectorAll('button')) as [HTMLButtonElement, HTMLButtonElement];
  async function reject(): Promise<void> {
    const reason = note.value.trim();
    writeError(error, reason ? '' : NOTE_REQUIRED);
    if (!reason) {
      note.focus();
      return;
    }
    go.disabled = true;
    cancel.disabled = true;
    const refused = await send('reject', { note: reason });
    if (!refused) {
      window.location.reload();
      return;
    }
    go.disabled = false;
    cancel.disabled = false;
    writeError(error, refused);
  }
  note.addEventListener('input', () => { if (note.value.trim()) writeError(error, ''); });
  cancel.addEventListener('click', () => dialog.close());
  go.addEventListener('click', () => { void reject(); });
  dialog.addEventListener('close', () => dialog.remove());
  document.body.append(dialog);
  if (typeof dialog.showModal === 'function') dialog.showModal();
  else dialog.setAttribute('open', '');
  note.focus();
}

async function check(panel: Element, button: HTMLButtonElement, send: Send): Promise<void> {
  isBusy = true;
  button.disabled = true;
  const refused = await send('check', { checked: button.getAttribute('data-next-checked') === 'true' });
  if (!refused) {
    window.location.reload();
    return;
  }
  isBusy = false;
  button.disabled = false;
  writeError(panel.querySelector('[data-dfr-error]'), refused);
}

export function startFactoryRequest(): void {
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('[data-dfr-act]') : null;
    const panel = button?.closest('[data-dfr]');
    if (!button || !panel || isBusy) return;
    event.preventDefault();
    const requestId = button.closest('[data-dfr-row]')?.getAttribute('data-request-id') ?? '';
    const send = sendFor(panel.getAttribute('data-order-id') ?? '', requestId);
    writeError(panel.querySelector('[data-dfr-error]'), '');
    if (button.getAttribute('data-dfr-act') === 'reject') askReject(button.getAttribute('data-confirm') ?? '', send);
    else void check(panel, button, send);
  });
}
