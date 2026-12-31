/** 도면에 펜으로 쓰는 화면. 크게 보기에서 [기록 쓰기]를 누르면 원본 위에 쓰고 저장한다. */
import { ask, offer } from '../../shell/hub';
import { attr } from '../lib/dom';
import { zoom } from '../lib/links';
import type { Pen, Shown } from '../lib/pen-links';
import { OFFLINE } from '../lib/write';
import { createInk } from './ink';
import { statLine } from './live';
import { startMag } from './mag';
import { part, say, showBar, syncBar } from './pen-bar';
import { markCards } from './pen-card';
import { startLog } from './pen-log';
import { type Sent, TOO_LARGE, isTooLarge, loadNote, saveNote, whyFailed } from './pen-send';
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
}

const SAVED = "저장했어요. 주문 첨부 '생산'에도 들어갔어요.";
const CLEARED = '생산 기록을 지웠어요. 원본 도면만 남아요.';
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
  const { ink, viewer, done } = current;
  current = null;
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

function finishSave(mine: Writing, cleared: boolean, sent: Sent): void {
  if (current !== mine) return;
  mine.busy = false;
  const { ok, data } = sent;
  const note = cleared ? null : data?.data?.note ?? null;
  if (ok && data?.success === true && (cleared || note)) {
    markCards(mine.card, note);
    leave(cleared ? 'orig' : 'note');
    say(mine.viewer, cleared ? CLEARED : SAVED);
    return;
  }
  // 쓴 것은 그대로 두어 다시 저장할 수 있게 한다.
  mine.ink.enable(true);
  sync();
  say(mine.viewer, whyFailed(sent), true);
}

function save(): void {
  const mine = current;
  if (!mine || mine.busy || !mine.ready) return;
  const { ink, viewer, card, version } = mine;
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
  void saveNote({ card, version, objects }, ink).then((sent) => finishSave(mine, !objects.length, sent));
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

/** 저장된 기록을 받아 얹고 쓰기를 켠다. 받지 못하면 쓰기를 닫는다. */
async function fill(mine: Writing): Promise<void> {
  const got = await loadNote(mine.card);
  if (current !== mine) return;
  if (!got) {
    leave(null);
    say(mine.viewer, OFFLINE, true);
    return;
  }
  const { note } = got;
  mine.version = Number(note?.version) || 0;
  const mounted = await mine.ink.mount(note?.objects ?? [], note);
  if (current !== mine || !mounted) return;
  mine.ready = true;
  mine.ink.enable(true);
  sync();
}

/** 기록을 합친 그림이 아니라 원본 위에 쓴다. */
function showOriginal({ viewer, img, card }: Page): void {
  const title = part(viewer, '[data-pp-pen-title]');
  if (title) title.textContent = `도면 ${attr(card, 'data-no')}/${attr(card, 'data-of')} · 생산 기록`;
  const original = attr(card, 'data-view-url');
  if (img.getAttribute('src') !== original) img.src = original;
  zoom()?.reset();
}

function start(page: Page): boolean {
  const { viewer, img } = page;
  const stage = part(viewer, '[data-pp-v-zoom]');
  // 쓰던 창이 화면과 함께 갈렸으면 남은 판을 치운다. 그냥 두면 새 창에서 쓰기가 열리지 않는다.
  if (current && current.viewer !== viewer) {
    current.ink.destroy();
    current = null;
  }
  if (current || !stage || !part(viewer, '[data-pp-pedit]')) return false;
  listen(viewer, stage);
  say(viewer, '');
  showBar(viewer, 'edit');
  showOriginal(page);
  const ink = createInk({
    stage, img, text: part<HTMLInputElement>(viewer, '[data-pp-ptext]'), onChange: sync, onLimit: () => say(viewer, TOO_LARGE, true),
  });
  current = { ...page, ink, ready: false, busy: false, version: 0 };
  sync();
  part(viewer, '[data-pp-pen="cancel"]')?.focus();
  void fill(current);
  return true;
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
  offer<Pen>('FomsPen', {
    start, cancel,
    editing: (viewer) => current !== null && (!viewer || current.viewer === viewer),
    inking: () => current?.ink.inking() ?? false,
  });
}
