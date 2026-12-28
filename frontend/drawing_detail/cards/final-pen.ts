/**
 * 확정 도면을 펜으로 확인하고 저장하는 화면.
 *
 * 장을 바꿀 때는 묻지 않고, 저장하지 않은 기록을 장마다 들고 있다가 돌아오면 다시 얹는다. 저장하면 남은 장을 이어서 열고,
 * 다 저장했으면 화면을 다시 읽어 [생산으로 넘기기]가 켜진 모습을 보인다. PDF 장은 펜으로 저장하지 못한다.
 * 생산 · 시공 단계(`data-pen-fix`)에서는 누른 단추가 가리킨 한 장만 열고, 저장하면 메모를 받아 바로 공장에 보낸다.
 */
import { drawSheets, q, say, showBar, sync, type Pen } from './final-pen-bar';
import { loadScripts, loadStyles, penInk } from './final-pen-engines';
import { askFactory, forgetDraft, SENT, type FactoryNote, type Warning } from './final-pen-fix';
import { penZoom, startZoom } from './final-pen-gestures';
import { markSaved, noteToSend, readNote, readSheets, sheetsFor, type Sheet, type SheetList, type SheetNote } from './final-pen-note';
import { sendPicture, type SavedData, type SaveResult } from './final-pen-send';
import { refusalText, TEXT } from './final-pen-words';

const IS_OPEN = 'dw-fp-open';

/** 지금 열려 있는 펜 화면. */
let pen: Pen | null = null;

/** 누름을 이미 듣고 있는 펜 화면. */
const listening = new WeakSet<Element>();

export const isEditing = (viewer?: Element): boolean => Boolean(pen?.ink) && (!viewer || pen?.viewer === viewer);
export const isInking = (): boolean => pen?.ink?.inking() ?? false;

const isFixing = ({ host }: Pen): boolean => host.hasAttribute('data-pen-fix');

const redraw = (): void => { if (pen) sync(pen); };

/** 지금 장에 쓴 것을 들고 있는다. 전에 쓴 기록만 있고 손대지 않은 장은 들고 있지 않는다. */
function stash({ ink, isReady, sheets, index, drafts }: Pen): void {
  if (!ink || !isReady) return;
  ink.commitText();
  const strokes = ink.objects();
  const wasSavedByPen = sheets[index]?.pen;
  if (wasSavedByPen && !drafts.has(index) && !ink.dirty()) return;
  // 전에 쓴 것을 다 지운 것도 고친 것이다.
  if (strokes.length || wasSavedByPen) drafts.set(index, strokes);
  else drafts.delete(index);
}

/** 들고 있던 기록이나 전에 저장한 기록을 얹고, 다 얹은 뒤에 쓰게 한다. */
async function mountNote(mine: Pen, sheet: Sheet): Promise<void> {
  const { ink, index } = mine;
  const isStill = (): boolean => pen === mine && mine.ink === ink;
  const note = await readNote(mine.orderId, sheet);
  if (!ink || !isStill()) return;
  if (!note) {
    say(mine, TEXT.noteFail, true);
    return;
  }
  const isMounted = await ink.mount(mine.drafts.get(index) ?? note.objects, note);
  if (!isMounted || !isStill()) return;
  mine.isReady = true;
  ink.enable(sheet.is_image);
  sync(mine);
}

function openSheet(mine: Pen, index: number): void {
  const sheet = mine.sheets[index];
  const engine = penInk();
  if (!sheet || !engine) return;
  mine.ink?.destroy();
  mine.index = index;
  mine.isReady = false;
  mine.seenKey = sheet.key;
  drawSheets(mine);
  showBar(mine, 'edit');
  penZoom()?.reset();
  say(mine, sheet.is_image ? '' : TEXT.pdf, !sheet.is_image);
  const picture = sheet.base_url || sheet.url;
  if (mine.img.getAttribute('src') !== picture) mine.img.src = picture;
  mine.ink = engine.create({
    stage: q(mine.viewer, '[data-pp-v-zoom]'),
    img: mine.img,
    text: q(mine.viewer, '[data-pp-ptext]'),
    onChange: redraw,
    onLimit: () => { if (pen) say(pen, TEXT.tooLarge, true); },
  });
  sync(mine);
  void mountNote(mine, sheet);
}

const isLeft = ({ saved, is_image: isImage }: Sheet): boolean => !saved && isImage;
const firstLeft = (sheets: Sheet[]): number => Math.max(0, sheets.findIndex(isLeft));

function close(): void {
  if (!pen) return;
  const { ink, host, opener } = pen;
  ink?.destroy();
  pen = null;
  penZoom()?.reset();
  host.hidden = true;
  document.documentElement.classList.remove(IS_OPEN);
  opener.focus();
}

/** 저장하지 않은 장이 있으면 버릴지 묻고, 없으면 바로 닫는다. */
export function cancel(): void {
  if (!pen || pen.isSaving) return;
  stash(pen);
  if (!pen.drafts.size) {
    close();
    return;
  }
  showBar(pen, 'ask');
  q(pen.viewer, '[data-pp-pen="keep"]')?.focus();
}

function pickSheet(mine: Pen, index: number): void {
  if (mine.isSaving || index === mine.index || !mine.sheets[index]) return;
  stash(mine);
  openSheet(mine, index);
}

function onSaved(mine: Pen, data: SavedData, sent: SheetNote): void {
  const sheet = mine.sheets[mine.index];
  if (!sheet) return;
  mine.drafts.delete(mine.index);
  markSaved(sheet, sent, data.current_key);
  if (!mine.sheets.some(isLeft) || data.handover?.ready) {
    say(mine, isFixing(mine) ? SENT : TEXT.allDone, true);
    window.location.reload();
    return;
  }
  openSheet(mine, firstLeft(mine.sheets));
  say(mine, TEXT.saved);
}

/** 저장한 결과를 보인다. 그사이 펜 화면을 닫았으면 아무것도 하지 않는다. */
function showResult(mine: Pen, { ok, status, data }: SaveResult, sent: SheetNote): void {
  if (pen !== mine) return;
  mine.isSaving = false;
  if (ok && data.success === true) {
    onSaved(mine, data.data ?? {}, sent);
    return;
  }
  mine.ink?.enable(true);
  sync(mine);
  if (isFixing(mine) && data.data?.warnings) {
    void sendToFactory(mine, data.data.warnings);
    return;
  }
  say(mine, status === 0 ? TEXT.offline : refusalText(data), true);
}

/** 메모를 받고, 보내겠다고 하면 저장한다. `asked` 는 서버가 되물은 것이다. */
async function sendToFactory(mine: Pen, asked?: Warning[]): Promise<void> {
  const extra = await askFactory(mine.orderId, mine.sheets[mine.index]?.key ?? '', asked);
  if (extra && pen === mine) await save(mine, extra);
}

async function save(mine: Pen, extra?: FactoryNote): Promise<void> {
  const { ink } = mine;
  const sheet = mine.sheets[mine.index];
  if (mine.isSaving || !mine.isReady || !ink || !sheet) return;
  if (!sheet.is_image) {
    say(mine, TEXT.pdf, true);
    return;
  }
  if (isFixing(mine) && !extra) {
    await sendToFactory(mine);
    return;
  }
  ink.commitText();
  mine.isSaving = true;
  ink.enable(false);
  say(mine, '');
  sync(mine);
  const sent = { ...noteToSend(sheet, mine.seenKey, ink), ...extra };
  const picture = await ink.toPng().catch(() => null);
  showResult(mine, await sendPicture(mine.orderId, picture, sent), sent);
}

/** 도구 · 색 · 지우개 크기 · 화이트 모양을 고른다. */
function choose(mine: Pen, choice: Element): void {
  ['tool', 'eraser', 'color', 'wmode'].forEach((name) => {
    if (choice.hasAttribute(`data-pp-${name}`)) mine.ink?.set(name, choice.getAttribute(`data-pp-${name}`));
  });
  if (choice.getAttribute('data-pp-tool') === 'erase') say(mine, TEXT.erase);
  sync(mine);
}

const ACTIONS: Record<string, ((mine: Pen) => void) | undefined> = {
  undo: ({ ink }) => ink?.undo(),
  redo: ({ ink }) => ink?.redo(),
  save: (mine) => { void save(mine); },
  cancel,
  fit: () => penZoom()?.reset(),
  keep: (mine) => showBar(mine, 'edit'),
  drop: close,
};

function onHostClick(event: Event): void {
  const { target } = event;
  if (!pen || pen.host !== event.currentTarget || !(target instanceof Element)) return;
  const sheet = target.closest('[data-dw-fp-sheet]');
  if (sheet) {
    pickSheet(pen, Number(sheet.getAttribute('data-dw-fp-sheet')));
    return;
  }
  if (!pen.ink) return;
  const choice = target.closest('[data-pp-tool], [data-pp-color], [data-pp-eraser], [data-pp-wmode]');
  if (choice && !pen.isSaving) {
    choose(pen, choice);
    return;
  }
  const button = target.closest<HTMLButtonElement>('[data-pp-pen]');
  if (!button || button.disabled) return;
  ACTIONS[button.getAttribute('data-pp-pen') ?? '']?.(pen);
  redraw();
}

function onWidth({ target }: Event): void {
  if (!pen?.ink || pen.isSaving || !(target instanceof HTMLInputElement) || !target.hasAttribute('data-pp-width-range')) return;
  pen.ink.set('width', Number(target.value));
  sync(pen);
}

/** 그림 위의 글 칸. Enter 는 글을 얹고 Esc 는 글만 버린다. */
function onTextKey(event: KeyboardEvent): void {
  if (!pen?.ink || !['Enter', 'Escape'].includes(event.key)) return;
  event.preventDefault();
  if (event.key === 'Enter') {
    pen.ink.commitText();
    return;
  }
  event.stopPropagation();
  pen.ink.dropText();
}

function listen(host: HTMLElement): void {
  if (listening.has(host)) return;
  listening.add(host);
  host.addEventListener('click', onHostClick);
  host.addEventListener('input', onWidth);
  const text = q<HTMLInputElement>(host, '[data-pp-ptext]');
  text?.addEventListener('keydown', onTextKey);
  text?.addEventListener('blur', () => pen?.ink?.commitText());
}

function openPen(host: HTMLElement, opener: HTMLButtonElement, orderId: string, sheets: Sheet[]): void {
  const viewer = q(host, '[data-pp-viewer]');
  const img = q<HTMLImageElement>(host, '[data-pp-v-img]');
  if (!viewer || !img) return;
  pen = { host, viewer, img, opener, orderId, sheets, index: 0, ink: null, isSaving: false, isReady: false, seenKey: '', drafts: new Map() };
  forgetDraft();
  listen(host);
  host.hidden = false;
  document.documentElement.classList.add(IS_OPEN);
  penZoom()?.attach(viewer);
  openSheet(pen, firstLeft(sheets));
  q(viewer, '[data-pp-pen="cancel"]')?.focus();
}

/** 펜 스크립트와 도면 목록을 함께 받는다. 하나라도 받지 못했으면 null 이다. */
async function loadAll(host: HTMLElement, orderId: string): Promise<SheetList | null> {
  try {
    const [sheets] = await Promise.all([readSheets(orderId), loadScripts(host).then(startZoom)]);
    return sheets;
  } catch {
    return null;
  }
}

/** 단추가 있는 주문의 펜 화면을 연다. 이미 연 펜 화면이 있으면 아무 일도 하지 않는다. */
export async function start(opener: HTMLButtonElement): Promise<void> {
  const orderId = opener.getAttribute('data-order-id') ?? '';
  const host = document.querySelector<HTMLElement>(`[data-dw-final-pen][data-order-id="${orderId}"]`);
  if (pen || !host || opener.disabled) return;
  opener.disabled = true;
  loadStyles(host);
  const list = await loadAll(host, orderId);
  opener.disabled = false;
  if (opener.dataset.penKey && list?.blocked) {
    window.alert(list.blocked);
    return;
  }
  const sheets = list && sheetsFor(opener, list.sheets);
  if (sheets?.length && penInk()) openPen(host, opener, orderId, sheets);
  else window.alert(TEXT.loadFail);
}

export function startFinalPen(): void {
  document.addEventListener('click', (event) => {
    const opener = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('[data-handover-pen]') : null;
    if (!opener) return;
    event.preventDefault();
    void start(opener);
  });
  window.addEventListener('resize', () => pen?.ink?.fit());
  document.addEventListener('keydown', ({ key, target }) => {
    if (key === 'Escape' && !document.querySelector('dialog[open]') && !(target instanceof Element && target.hasAttribute('data-pp-ptext'))) cancel();
  });
}
