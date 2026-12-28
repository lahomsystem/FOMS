/** 도면팀 부탁 창의 모양. 요소만 만들고 이벤트는 달지 않는다. */

export const MEMO_ID = 'erp-as-drawing-req-memo';

export interface Parts {
  pop: HTMLDivElement;
  memo: HTMLTextAreaElement;
  input: HTMLInputElement;
  bar: HTMLDivElement;
  preview: HTMLDivElement;
  status: HTMLDivElement;
  send: HTMLButtonElement;
}

function el<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, cls?: string, text?: string): HTMLElementTagNameMap[Tag] {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text) node.textContent = text;
  return node;
}

function actButton(cls: string, text: string, act: string): HTMLButtonElement {
  const button = el('button', cls, text);
  button.type = 'button';
  button.dataset.act = act;
  return button;
}

/** 창 틀과 위쪽 안내 글. */
function frame(orderId: string, received: string): HTMLDivElement {
  const pop = el('div', 'erp-as-avail-pop erp-as-drawing-req-pop');
  pop.dataset.forOrder = orderId;
  pop.setAttribute('role', 'dialog');
  pop.setAttribute('aria-label', '도면팀에 정확한 도면 부탁');
  pop.appendChild(el('div', 'erp-as-drawing-req-pop__title', '도면팀에 정확한 도면 부탁'));
  pop.appendChild(el('div', 'erp-as-drawing-req-pop__hint',
    received ? 'AS 접수 ' + received + '에 묶어요.' : '지금 열린 AS 접수에 묶어요.'));
  pop.appendChild(el('div', 'erp-as-drawing-req-pop__hint', '받는 사람: 도면 담당 (없으면 도면팀 전체)'));
  return pop;
}

function memoField(text: string): [HTMLLabelElement, HTMLTextAreaElement] {
  const label = el('label', 'erp-as-drawing-req-pop__label', '무엇을 그려야 하나요 (비우면 AS 내용)');
  label.htmlFor = MEMO_ID;
  const memo = el('textarea', 'erp-pro-input erp-as-drawing-req-pop__memo');
  memo.id = MEMO_ID;
  memo.rows = 5;
  memo.maxLength = 2000;
  memo.placeholder = '예: 오른쪽 문짝 1짝, 원래 크기 그대로\n줄을 바꿔 여러 줄로 써도 돼요';
  memo.value = text;
  return [label, memo];
}

/** 파일 고르기 줄. 단추 모양은 기록 추가 칸의 [파일]과 같다. */
function fileBar(): [HTMLDivElement, HTMLInputElement] {
  const bar = el('div', 'erp-as-drawing-req-pop__bar');
  const pick = actButton('btn btn-sm btn-outline-secondary', ' 사진 · 동영상', 'pick');
  const clip = el('i', 'fas fa-paperclip');
  clip.setAttribute('aria-hidden', 'true');
  pick.prepend(clip);
  const input = el('input');
  input.type = 'file';
  input.accept = 'image/*,video/*';
  input.multiple = true;
  input.hidden = true;
  input.setAttribute('data-foms-no-capture', '');
  bar.append(pick, el('span', 'erp-as-drawing-req-pop__hint', '캡처는 Ctrl+V · 파일은 끌어다 놓기'), input);
  return [bar, input];
}

function footer(): [HTMLDivElement, HTMLButtonElement] {
  const foot = el('div', 'erp-as-drawing-req-pop__foot');
  const actions = el('div', 'erp-as-avail-pop__actions');
  const send = actButton('erp-pro-btn erp-pro-btn--primary', '부탁하기', 'send');
  actions.append(actButton('erp-pro-btn erp-pro-btn--ghost', '닫기', 'close'), send);
  foot.append(el('span', 'erp-as-drawing-req-pop__hint', 'Ctrl+Enter 로도 보내요'), actions);
  return [foot, send];
}

export function buildWindow(orderId: string, received: string, text: string): Parts {
  const pop = frame(orderId, received);
  const [label, memo] = memoField(text);
  const [bar, input] = fileBar();
  const preview = el('div', 'erp-as-drawing-req-pop__preview as-attach-order');
  preview.hidden = true;
  const status = el('div', 'erp-as-drawing-req-pop__status');
  status.hidden = true;
  status.setAttribute('role', 'status');
  const [foot, send] = footer();
  pop.append(label, memo, bar, preview, status, foot);
  return { pop, memo, input, bar, preview, status, send };
}
