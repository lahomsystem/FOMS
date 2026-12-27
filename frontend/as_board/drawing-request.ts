/**
 * AS 화면 'AS도면' 칸의 [도면팀 부탁]. 여러 줄 글과 사진 · 동영상(단추 · 붙여 넣기 · 끌어다 놓기)을 받는 작은 창을 연다.
 * 창은 body 에 붙어 화면을 갈아 끼워도 남고, 닫아도 적던 글과 파일은 주문마다 남는다.
 */
import { oldScriptRan } from '../shell/hub';
import { pageZoom } from '../shell/zoom';
import { feedback, sendRequest, type Sending, type SendWindow } from './drawing-request-send';
import { buildWindow, MEMO_ID, type Parts } from './drawing-request-window';
import { kept } from './kept';
import { closestOf, listen } from './listen';
import { fileOrderMaker, type FileOrder } from './outside';

/** 옛 스크립트가 켜지며 적는 표시. 이것이 있으면 부탁 단추는 옛 스크립트가 맡는다. */
const OLD_MARK = '__fomsAsDrawingRequestWired';
const BUTTON = '[data-as-drawing-request]';
const EXTENSIONS: Record<string, string> = { 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/gif': 'gif' };

interface Draft {
  text: string;
  files: File[];
}

/** 화면을 옮겨도 이어지는 것. */
interface State {
  drafts: Map<string, Draft>;
  pop: HTMLDivElement | null;
  order: FileOrder | null;
  busy: boolean;
  /** 열 때 문서에 단 것을 뗀다. */
  unhook: () => void;
}

const state = kept<State>('fomsAsDrawingRequestState',
  () => ({ drafts: new Map(), pop: null, order: null, busy: false, unhook: () => undefined }));

const orderIdOf = (button: HTMLElement): string => button.closest('[data-order-id]')?.getAttribute('data-order-id') || '';

const pickedFiles = (): File[] => (state.order ? state.order.getFiles() : []);

/** 보내는 중인 창은 닫지 않는다. `keepDraft` 면 적던 것을 그 주문 몫으로 남긴다. */
function closePop(keepDraft = true): void {
  const { pop } = state;
  if (!pop || state.busy) return;
  if (keepDraft) {
    const memo = pop.querySelector<HTMLTextAreaElement>('#' + MEMO_ID);
    state.drafts.set(pop.dataset.forOrder ?? '', { text: memo ? memo.value : '', files: pickedFiles() });
  }
  pop.remove();
  state.pop = null;
  state.order = null;
  state.unhook();
}

/** 창 밖을 누르면 닫는다. 부탁 단추는 `onButtonClick` 이 맡는다. 옛 스크립트가 켜졌으면 단추를 눌러도 닫는다. */
function closeOnOutside(e: MouseEvent): void {
  if (closestOf(e, BUTTON) && !oldScriptRan(OLD_MARK)) return;
  if (state.pop && !state.pop.contains(e.target as Node)) closePop();
}

function closeOnEscape(e: KeyboardEvent): void {
  if (e.key === 'Escape') closePop();
}

/** 창이 떠 있는 동안만 듣는다. 화면을 떠나도 창이 남으면 닫을 수 있어야 한다. */
function hookDocument(): void {
  document.addEventListener('click', closeOnOutside);
  document.addEventListener('keydown', closeOnEscape);
  state.unhook = () => {
    document.removeEventListener('click', closeOnOutside);
    document.removeEventListener('keydown', closeOnEscape);
  };
}

function shotOf(item: DataTransferItem, stamp: string, count: number): File | null {
  const raw = item.getAsFile();
  if (!raw) return null;
  const type = raw.type || item.type || 'image/png';
  const name = 'capture-' + stamp + (count ? '-' + (count + 1) : '') + '.' + (EXTENSIONS[type] || 'png');
  try {
    return new File([raw], name, { type, lastModified: Date.now() });
  } catch {
    return raw;
  }
}

/** 붙여 넣은 것에서 그림만 고른다. 이름 짓는 법은 기록 추가 칸과 같다. */
function clipboardImages(e: ClipboardEvent): File[] {
  const items = e.clipboardData?.items;
  const shots: File[] = [];
  if (!items) return shots;
  const stamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
  for (let i = 0; i < items.length; i += 1) {
    const item = items[i];
    if (!item || item.kind !== 'file' || String(item.type || '').indexOf('image/') !== 0) continue;
    const shot = shotOf(item, stamp, shots.length);
    if (shot) shots.push(shot);
  }
  return shots;
}

function addFiles(list: FileList | File[] | null | undefined): void {
  const all = Array.from(list || []);
  const media = all.filter((file) => /^(image|video)\//.test(String(file.type || '')));
  if (media.length < all.length) feedback('사진과 동영상만 담을 수 있어요.', true);
  if (state.order && media.length) state.order.addFiles(media);
}

const isFileDrag = (e: DragEvent): boolean => Array.from(e.dataTransfer?.types || []).indexOf('Files') >= 0;

/** 단추 바로 아래에 놓는다. 화면을 키우면 재는 값은 키운 뒤의 크기, 적는 값은 키우기 전 크기라 배율로 나눈다. */
function position(button: HTMLElement): void {
  const { pop } = state;
  if (!pop) return;
  const rect = button.getBoundingClientRect();
  const uiZoom = pageZoom();
  const popW = (pop.offsetWidth || 400) * uiZoom;
  const popH = (pop.offsetHeight || 320) * uiZoom;
  // 칸이 표 오른쪽에 있어 단추 오른쪽 끝에 맞춰 왼쪽으로 연다. 아래 자리가 모자라면 단추 위로 연다.
  const left = Math.max(8, Math.min(window.scrollX + rect.right - popW, window.scrollX + window.innerWidth - popW - 8));
  const below = rect.bottom + 4 + popH <= window.innerHeight || rect.top - 4 - popH < 0;
  const top = below ? window.scrollY + rect.bottom + 4 : window.scrollY + rect.top - 4 - popH;
  pop.style.top = (top / uiZoom) + 'px';
  pop.style.left = (left / uiZoom) + 'px';
}

function wireDrop(pop: HTMLElement): void {
  pop.addEventListener('dragover', (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    if (e.dataTransfer) e.dataTransfer.dropEffect = 'copy';
    pop.classList.add('is-drop-over');
  });
  pop.addEventListener('dragleave', () => { state.pop?.classList.remove('is-drop-over'); });
  pop.addEventListener('drop', (e) => {
    if (!isFileDrag(e)) return;
    e.preventDefault();
    pop.classList.remove('is-drop-over');
    addFiles(e.dataTransfer?.files);
  });
}

const sendWindow: SendWindow = {
  files: pickedFiles,
  setBusy: (busy) => { state.busy = busy; },
  close: closePop,
  forget: (orderId) => { state.drafts.delete(orderId); },
};

/** 창 안의 일은 창에 단다. 화면을 떠나도 창이 남으면 그대로 눌린다. */
function wire({ pop, memo, input, send, status }: Parts, button: HTMLButtonElement, orderId: string): void {
  const sending: Sending = { button, orderId, memo, send, status };
  input.addEventListener('change', () => { addFiles(input.files); input.value = ''; });
  memo.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) { e.preventDefault(); send.click(); }
  });
  pop.addEventListener('paste', (e) => {
    const shots = clipboardImages(e);
    if (!shots.length) return; // 글 붙여 넣기는 그대로 둔다.
    e.preventDefault();
    addFiles(shots);
  });
  wireDrop(pop);
  pop.addEventListener('click', (e) => {
    const act = closestOf<HTMLButtonElement>(e, '[data-act]');
    if (!act || act.disabled || state.busy) return;
    if (act.dataset.act === 'pick') { input.click(); return; }
    if (act.dataset.act === 'close') { closePop(); button.focus(); return; }
    void sendRequest(sending, sendWindow);
  });
}

/** 파일 칸을 붙이고 남겨 둔 파일을 다시 담는다. 붙일 도구가 없으면 글만 보낸다. */
function mountFiles({ preview, bar }: Parts, button: HTMLElement, files: File[]): void {
  const maker = fileOrderMaker();
  state.order = maker ? maker.mount(preview, { onChange: () => position(button) }) : null;
  if (!state.order) bar.hidden = true;
  if (state.order && files.length) state.order.addFiles(files);
}

function openPop(button: HTMLButtonElement): void {
  closePop();
  if (state.pop) return; // 올리는 중인 창은 닫지 않는다.
  const orderId = orderIdOf(button);
  const draft = state.drafts.get(orderId) || { text: '', files: [] };
  const parts = buildWindow(orderId, button.getAttribute('data-as-received') || '', draft.text);
  state.pop = parts.pop;
  document.body.appendChild(parts.pop);
  mountFiles(parts, button, draft.files);
  position(button);
  parts.memo.focus();
  hookDocument();
  wire(parts, button, orderId);
}

/** 단추를 누르면 창을 열고, 같은 주문의 단추를 또 누르면 닫는다. */
function onButtonClick(e: MouseEvent): void {
  const button = closestOf<HTMLButtonElement>(e, BUTTON);
  if (!button || oldScriptRan(OLD_MARK)) return;
  e.preventDefault();
  e.stopPropagation();
  if (state.pop && state.pop.dataset.forOrder === orderIdOf(button)) closePop();
  else openPop(button);
}

export function listenDrawingRequest(): void {
  listen(document, 'click', onButtonClick);
}
