/** 도면에 펜으로 쓰는 화면. 크게 보기에서 [기록 쓰기]를 누르면 원본 위에 쓰고 저장한다. */
import { ask, offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { zoom } from '../lib/links';
import type { Pen, Shown } from '../lib/pen-links';
import { createInk } from './ink';
import { statLine } from './live';
import { startMag } from './mag';
import { part, say, showBar, syncBar } from './pen-bar';
import { markCards } from './pen-card';
import { startLog } from './pen-log';
import { NO_ANSWER, type Sent, TOO_LARGE, type Unanswered, WAIT_MS, isReplaced, isTooLarge, loadNote, saveNote, whyFailed } from './pen-send';
import { openNew } from './pen-swap';
import { startTouch } from './touch';
import type { Choices, Ink } from './types';

type Page = Parameters<Pen['start']>[0];

/** 지금 쓰는 도면 한 장. */
interface Writing extends Page {
  ink: Ink;
  /** 저장된 기록을 받아 얹었다. 그 전에는 쓰지 못한다. */
  ready: boolean;
  /** 저장하는 중이다. */
  busy: boolean;
  version: number;
  /** 바로 앞 저장이 답을 받지 못했으면 그것. */
  unanswered: Unanswered | null;
  /** 그림이 오지 않는지 그만 지켜본다. */
  stopWait: () => void;
}

const SAVED = "저장했어요. 주문 첨부 '생산'에도 들어갔어요.";
const CLEARED = '생산 기록을 지웠어요. 원본 도면만 남아요.';
const TO_OLD = '도면이 바뀌어서 이전 기록으로 저장했어요.';
const REPLACED = '도면이 바뀌었어요. 새 도면을 불러올게요.';
const NO_PICTURE = '그림을 불러오지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const ERASING = '닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.';

/** 화면이 갈려도 이 묶음은 남으므로, 쓰기를 마치면 꼭 비운다. */
let current: Writing | null = null;
/** 누르기를 이미 듣고 있는 크게 보기 창. */
const heard = new WeakSet<HTMLElement>();

function sync(): void {
  if (current) syncBar(current.viewer, current.ink, current);
}

/** 쓰기를 닫는다. `show` 는 이어서 보일 그림이고, null 이면 보던 것을 그대로 보인다. */
function leave(show: Shown | null): void {
  if (!current) return;
  const { ink, viewer, done, stopWait } = current;
  current = null;
  stopWait();
  ink.destroy();
  showBar(viewer, 'view');
  zoom()?.reset();
  done(show);
  const opener = part(viewer, '[data-pp-pen-open]');
  if (opener && !opener.hidden) opener.focus();
}

/** 쓴 것이 있으면 버릴지 먼저 묻는다. */
function cancel(): void {
  if (!current || current.busy) return;
  const { ink, viewer } = current;
  ink.commitText();
  if (!ink.dirty()) {
    leave(null);
    return;
  }
  showBar(viewer, 'ask');
  part(viewer, '[data-pp-pen="keep"]')?.focus();
}

/** 쓰던 도면이 바뀌었으면 쓰기를 닫고 새 도면을 연다. */
function moveToNew({ card, viewer }: Writing, text: string): void {
  leave(null);
  openNew(card, viewer, text);
}

/** 저장하는 사이 먼저 떠난 옛 화면 요청의 답이 방금 쓴 기록을 덮지 않게 알린다. */
function tellSaved({ card }: Writing, cleared: boolean): void {
  const detail = { action: cleared ? 'note-delete' : 'note-save', key: attr(card, 'data-key') };
  document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail }));
}

function finishSave(mine: Writing, cleared: boolean, sent: Sent): void {
  if (current !== mine) return;
  mine.busy = false;
  const { ok, data } = sent;
  const note = cleared ? null : data?.data?.note ?? null;
  if (ok && data?.success === true && (cleared || note)) {
    const toOld = data.data?.replaced === true;
    if (!toOld) markCards(mine.card, note);
    tellSaved(mine, cleared);
    if (toOld) return moveToNew(mine, TO_OLD);
    leave(cleared ? 'orig' : 'note');
    return say(mine.viewer, cleared ? CLEARED : SAVED);
  }
  // 이전 기록은 지우지 않는다.
  if (cleared && isReplaced(sent)) return moveToNew(mine, REPLACED);
  // 쓴 것은 그대로 두어 다시 저장할 수 있게 한다.
  mine.ink.enable(true);
  sync();
  say(mine.viewer, whyFailed(sent), true);
}

function save(): void {
  const mine = current;
  if (!mine || mine.busy || !mine.ready) return;
  const { ink, viewer, card, version, unanswered } = mine;
  ink.commitText();
  if (!ink.dirty()) {
    sync();
    return;
  }
  const objects = ink.objects();
  if (isTooLarge(objects)) {
    say(viewer, TOO_LARGE, true);
    return;
  }
  mine.busy = true;
  ink.enable(false);
  say(viewer, '');
  sync();
  void saveNote({ card, version, objects, unanswered }, ink).then((saved) => {
    mine.unanswered = saved.unanswered;
    mine.version = saved.version ?? mine.version;
    finishSave(mine, !objects.length, saved.sent);
  });
}

const PICKS: [name: keyof Choices, attribute: string][] = [
  ['tool', 'data-pp-tool'], ['eraser', 'data-pp-eraser'], ['color', 'data-pp-color'], ['wmode', 'data-pp-wmode']];

/** 도구 · 색 · 크기 단추면 고르고 true 를 준다. */
function pick({ ink, viewer, busy }: Writing, target: Element): boolean {
  const button = busy ? null : target.closest(PICKS.map(([, attribute]) => `[${attribute}]`).join(', '));
  if (!button) return false;
  for (const [name, attribute] of PICKS) if (button.hasAttribute(attribute)) ink.set(name, attr(button, attribute));
  if (attr(button, 'data-pp-tool') === 'erase') say(viewer, ERASING);
  return true;
}

const ACTS: Record<string, (writing: Writing) => void> = {
  undo: ({ ink }) => ink.undo(),
  redo: ({ ink }) => ink.redo(),
  save,
  cancel,
  keep: ({ viewer }) => showBar(viewer, 'edit'),
  drop: () => leave(null),
  fit: () => zoom()?.reset(),
};

function onClick(viewer: HTMLElement, { target }: Event): void {
  if (current?.viewer !== viewer || !(target instanceof Element)) return;
  if (!pick(current, target)) {
    const button = target.closest<HTMLButtonElement>('[data-pp-pen]');
    if (!button || button.disabled) return;
    ACTS[attr(button, 'data-pp-pen')]?.(current);
  }
  sync();
}

function onSlide(viewer: HTMLElement, { target }: Event): void {
  if (current?.viewer !== viewer || current.busy || !(target instanceof HTMLInputElement) || !target.hasAttribute('data-pp-width-range')) return;
  current.ink.set('width', Number(target.value));
  sync();
}

function onTextKey(event: KeyboardEvent): void {
  if (!current || (event.key !== 'Enter' && event.key !== 'Escape')) return;
  event.preventDefault();
  if (event.key === 'Enter') {
    current.ink.commitText();
    return;
  }
  // 크게 보기까지 닫히지 않게 한다.
  event.stopPropagation();
  current.ink.dropText();
}

/** 크게 보기 창마다 한 번만 듣는다. */
function listen(viewer: HTMLElement, stage: HTMLElement): void {
  if (heard.has(viewer)) return;
  heard.add(viewer);
  viewer.addEventListener('click', (event) => onClick(viewer, event));
  viewer.addEventListener('input', (event) => onSlide(viewer, event));
  const field = part<HTMLInputElement>(viewer, '[data-pp-ptext]');
  field?.addEventListener('keydown', onTextKey);
  field?.addEventListener('blur', () => current?.ink.commitText());
  // 손가락이나 휠로 키운 배율을 보인다.
  stage.addEventListener('wheel', sync);
  stage.addEventListener('touchend', sync);
}

/** 쓸 준비가 되기 전에 막히면 쓰기를 닫는다. */
function giveUp(mine: Writing, text: string): void {
  if (current !== mine || mine.ready) return;
  leave(null);
  say(mine.viewer, text, true);
}

/** 그림이 오지 않으면 도구가 잠긴 채 남으므로 지켜본다. 그만 지켜보는 함수를 돌려준다. */
function watchPicture(img: HTMLImageElement, failed: (text: string) => void): () => void {
  const broken = (): void => failed(NO_PICTURE);
  const late = window.setTimeout(() => failed(NO_ANSWER), WAIT_MS);
  img.addEventListener('error', broken);
  return () => {
    window.clearTimeout(late);
    img.removeEventListener('error', broken);
  };
}

/** 저장된 기록을 받아 얹고 쓰기를 켠다. 받지 못하면 쓰기를 닫는다. */
async function fill(mine: Writing): Promise<void> {
  const got = await loadNote(mine.card);
  if (current !== mine) return;
  if ('failed' in got) {
    if (got.replaced) moveToNew(mine, REPLACED);
    else giveUp(mine, got.failed);
    return;
  }
  const { note } = got;
  mine.version = Number(note?.version) || 0;
  const mounted = await mine.ink.mount(note?.objects ?? [], note);
  if (current !== mine || !mounted) return;
  mine.ready = true;
  mine.stopWait();
  mine.ink.enable(true);
  sync();
}

/** 기록을 합친 그림이 아니라 원본 위에 쓴다. */
function showOriginal({ viewer, img, card }: Page): void {
  const title = part(viewer, '[data-pp-pen-title]');
  if (title) title.textContent = `도면 ${attr(card, 'data-no')}/${attr(card, 'data-of')} · 생산 기록`;
  const original = attr(card, 'data-big-url') || attr(card, 'data-view-url');
  if (img.getAttribute('src') !== original) img.src = original;
  zoom()?.reset();
}

function start(page: Page): boolean {
  const { viewer, img } = page;
  const stage = part(viewer, '[data-pp-v-zoom]');
  // 쓰던 창이 화면과 함께 갈렸으면 남은 판을 치운다. 그냥 두면 새 창에서 쓰기가 열리지 않는다.
  if (current && current.viewer !== viewer) {
    current.stopWait();
    current.ink.destroy();
    current = null;
  }
  if (current || !stage || !part(viewer, '[data-pp-pedit]')) return false;
  listen(viewer, stage);
  say(viewer, '');
  // 받지 못해 숨은 그림은 크게 보기가 다시 그려야 새로 받는다.
  if (img.hidden) page.done(null);
  showBar(viewer, 'edit');
  showOriginal(page);
  const ink = createInk({
    stage, img, text: part<HTMLInputElement>(viewer, '[data-pp-ptext]'), onChange: sync, onLimit: () => say(viewer, TOO_LARGE, true),
  });
  const mine: Writing = {
    ...page, ink, ready: false, busy: false, version: 0, unanswered: null, stopWait: watchPicture(img, (text) => giveUp(mine, text)),
  };
  current = mine;
  sync();
  part(viewer, '[data-pp-pen="cancel"]')?.focus();
  void fill(mine);
  return true;
}

/** 저장하지 않은 것이 있는지. 알림이나 뒤로 가기가 화면을 옮기기 전에 묻는다. */
function isUnsaved(): boolean {
  if (!current || !document.contains(current.viewer)) return false;
  const field = part<HTMLInputElement>(current.viewer, '[data-pp-ptext]');
  return current.ink.dirty() || !!(field && !field.hidden && field.value);
}

/** 이 묶음이 문서에 붙었는지 적어 두는 이름. `FomsPen` 은 도면 '최종 확인' 화면도 걸어 두므로 그것으로는 알 수 없다. */
const STARTED = 'FomsPenStarted';

/** 문서에 한 번만 돈다. 화면이 갈려도 남아 다음 화면의 크게 보기에서 다시 쓴다. */
export function startPen(): void {
  if (ask(STARTED)) return;
  offer(STARTED, true);
  // 진단 띠가 처음 뜰 때부터 이 줄을 보이므로 먼저 내놓는다.
  offer('FomsPenStat', { line: statLine });
  startTouch();
  startMag();
  window.addEventListener('resize', () => current?.ink.fit()); // perf-ok: 위 표시로 탭마다 한 번만 묶는다
  startLog();
  const shared = window as { fomsUnsaved?: Record<string, () => unknown> };
  (shared.fomsUnsaved ??= {}).pen = isUnsaved;
  offer<Pen>('FomsPen', {
    start, cancel,
    editing: (viewer) => current !== null && (!viewer || current.viewer === viewer),
    inking: () => current?.ink.inking() ?? false,
  });
}
