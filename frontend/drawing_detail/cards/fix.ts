/** 작업실 상세 '공장 진행' 칸의 [수정 시작] · [수정 취소]. 누르면 한 번 묻고, 저장되면 화면을 새로 읽는다. */
import { reasonText } from '../../shell/api';
import { html, setHtml } from '../../shell/html';
import { askServer } from './server';

type Act = 'start' | 'stop';

const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const WORDS = {
  start: { title: '수정 시작', cancel: '취소', go: '수정 시작', goClass: 'dfx-btn--go' },
  stop: { title: '수정 취소', cancel: '닫기', go: '수정 취소', goClass: 'dwp-btn--stop' },
};

let isBusy = false;

function buildDialog(act: Act, question: string): HTMLDialogElement {
  const { title, cancel, go, goClass } = WORDS[act];
  const dialog = document.createElement('dialog');
  dialog.className = 'dfx-dialog dwp-dialog';
  dialog.setAttribute('aria-label', title);
  setHtml(dialog, html`<div class="dfx-dialog__head">${title}</div>
    <div class="dfx-dialog__body"><p class="dwp-dialog__text">${question}</p></div>
    <div class="dfx-dialog__foot"><button class="dfx-btn dfx-btn--cancel" type="button">${cancel}</button>
      <button class="dfx-btn ${goClass}" type="button">${go}</button></div>`);
  return dialog;
}

/** 한 번 묻는다. <dialog> 를 모르는 브라우저에서는 브라우저 확인 창으로 묻는다. */
function askFirst(act: Act, question: string): Promise<boolean> {
  const dialog = buildDialog(act, question);
  if (typeof dialog.showModal !== 'function') return Promise.resolve(window.confirm(question));
  const [cancel, go] = dialog.querySelectorAll('button');
  document.body.append(dialog);
  return new Promise((resolve) => {
    let isGoing = false;
    cancel?.addEventListener('click', () => dialog.close());
    go?.addEventListener('click', () => { isGoing = true; dialog.close(); });
    dialog.addEventListener('close', () => {
      dialog.remove();
      resolve(isGoing);
    });
    dialog.showModal();
    go?.focus();
  });
}

/** 저장한다. 되면 빈 글을, 안 되면 까닭을 준다. */
async function save(orderId: string, act: Act, target: object): Promise<string> {
  const { body } = await askServer(`/api/orders/${encodeURIComponent(orderId)}/drawing/fix/${act}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ targets: [target] }),
  });
  return body?.success === true ? '' : reasonText(body?.error) || FAIL;
}

function showError(panel: Element, text: string): void {
  const line = panel.querySelector<HTMLElement>('[data-dwp-error]');
  if (!line) return;
  line.textContent = text;
  line.hidden = !text;
}

async function press(panel: Element, button: HTMLButtonElement): Promise<void> {
  const { dwpAct, sheetId, key = '', confirm = '' } = button.dataset;
  const act = dwpAct === 'stop' ? 'stop' : 'start';
  showError(panel, '');
  if (!await askFirst(act, confirm)) return;
  isBusy = true;
  button.disabled = true;
  const refused = await save(panel.getAttribute('data-order-id') ?? '', act, sheetId ? { sheet_id: sheetId } : { key });
  if (!refused) {
    window.location.reload();
    return;
  }
  isBusy = false;
  button.disabled = false;
  showError(panel, refused);
}

export function startDrawingFix(): void {
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('[data-dwp] [data-dwp-act]') : null;
    const panel = button?.closest('[data-dwp]');
    if (!button || !panel || isBusy) return;
    event.preventDefault();
    void press(panel, button);
  });
}
