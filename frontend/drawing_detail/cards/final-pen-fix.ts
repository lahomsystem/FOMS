/**
 * 생산 · 시공 단계에서 고친 도면을 펜 화면에서 바로 공장에 보내기 전에 묻는 창.
 *
 * 작업 중인 도면이면 빨간 줄을 보이고, 공장에 남길 메모를 꼭 받는다. 빨간 줄의 글은 서버가 전달할 때와 같은 셈으로 준다.
 * 그사이 공장 작업이 또 나아가 서버가 되물으면 그 글로 창을 다시 연다.
 */
import { html, setHtml } from '../../shell/html';
import { ask } from '../../shell/hub';

type Send = NonNullable<Window['FomsFixSend']>;
export type Warning = NonNullable<Parameters<Send['ask']>[0]>[number];

/** 저장할 때 그림과 함께 싣는 것. 직원이 알고도 보내겠다고 한 것을 서버가 다시 묻지 않게 한다. */
export interface FactoryNote {
  note: string;
  ack_worked: string[];
  ack_order_made: boolean;
}

export const SENT = '공장에 보냈습니다. 화면을 새로 읽습니다.';
const AFTER_SEND = '보내면 영업 확인 없이 바로 최종 도면이 되고, 생산팀에 알림이 갑니다. 되돌릴 수 없습니다.';

/** 지금 보내려는 것. 펜 화면을 새로 열면 처음부터 적는다. */
let draft: FactoryNote = { note: '', ack_worked: [], ack_order_made: false };
let isAsking = false;

export function forgetDraft(): void {
  draft = { note: '', ack_worked: [], ack_order_made: false };
}

function buildDialog(warnings: Warning[]): HTMLDialogElement {
  const dialog = document.createElement('dialog');
  dialog.className = 'dfx-dialog';
  dialog.setAttribute('aria-label', '고친 도면을 공장에 보낼까요?');
  setHtml(dialog, html`<div class="dfx-dialog__head">고친 도면을 공장에 보낼까요?</div>
    <div class="dfx-dialog__body">
      ${warnings.map(({ text, short, line }) => html`<div class="dfx-warn"><div class="dfx-warn__text">${short || text}</div>
        ${line && !short ? html`<div class="dfx-warn__line">${line}</div>` : ''}</div>`)}
      <label class="dfx-tablet-memo" for="dw-fp-fix-memo">공장에 남길 메모<span class="dfx-must">꼭 적기</span></label>
      <textarea class="dfx-tablet-note" id="dw-fp-fix-memo" placeholder="예: 우측 EP 깊이를 600으로 바꿨습니다"></textarea>
      <div class="dfx-error" role="alert" hidden>공장에 남길 메모를 적어 주세요.</div>
      <div class="dfx-dialog__note">${AFTER_SEND}</div>
    </div>
    <div class="dfx-dialog__foot"><button class="dfx-btn dfx-btn--cancel" type="button">계속 고치기</button>
      <button class="dfx-btn dfx-btn--go" type="button">보내기</button></div>`);
  return dialog;
}

/** <dialog> 를 모르는 브라우저에서는 같은 글을 브라우저 창으로 묻는다. */
function askPlainly(warnings: Warning[]): boolean {
  const words = [...warnings.map(({ text, short }) => short || text), AFTER_SEND, '공장에 남길 메모'];
  draft.note = (window.prompt(words.join('\n\n'), draft.note) ?? '').trim();
  return draft.note !== '';
}

/** 창을 띄운다. 메모를 적고 [보내기]를 눌렀으면 참이다. 적던 메모는 [계속 고치기] 뒤에도 남는다. */
function show(warnings: Warning[]): Promise<boolean> {
  const dialog = buildDialog(warnings);
  const memo = dialog.querySelector('textarea');
  const error = dialog.querySelector<HTMLElement>('.dfx-error');
  const [keep, go] = dialog.querySelectorAll('button');
  if (typeof dialog.showModal !== 'function' || !memo || !error) return Promise.resolve(askPlainly(warnings));
  memo.value = draft.note;
  document.body.append(dialog);
  return new Promise((resolve) => {
    let isGoing = false;
    keep?.addEventListener('click', () => dialog.close());
    go?.addEventListener('click', () => {
      isGoing = memo.value.trim() !== '';
      error.hidden = isGoing;
      if (isGoing) dialog.close();
      else memo.focus();
    });
    dialog.addEventListener('close', () => {
      draft.note = memo.value.trim();
      dialog.remove();
      resolve(isGoing);
    });
    dialog.showModal();
    memo.focus();
  });
}

/** 보내기 전에 묻는다. 그만두면 null 이다. 미리 보기를 받지 못했으면 빨간 줄 없이 묻고, 보낼 때 서버가 되묻는다. */
export async function askFactory(orderId: string, key: string, asked?: Warning[]): Promise<FactoryNote | null> {
  if (isAsking) return null;
  isAsking = true;
  const warnings = asked ?? (await ask<Send>('FomsFixSend')?.preview(orderId, { picks: [key] }))?.warnings ?? [];
  const isGoing = await show(warnings);
  isAsking = false;
  if (!isGoing) return null;
  const idents = warnings.flatMap(({ ident }) => (ident ? [ident] : []));
  draft.ack_worked = [...new Set([...draft.ack_worked, ...idents])];
  draft.ack_order_made ||= warnings.some((warning) => warning.order_made);
  return { ...draft };
}
