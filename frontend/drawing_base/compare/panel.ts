/**
 * 도면 전달 창에서 지금 도면과 새 도면을 크게 견주며, 어느 도면을 바꾸는지와 어느 제품인지 고르는 칸.
 *
 * 고른 것은 보낼 때 전달 창 스크립트가 `outcome.ts` 로 가져간다. 고름이 바뀌면 문서에 `CHANGED` 를 알린다.
 */
import { setHtml } from '../../shell/html';
import { preview, type SendPlan } from '../fix/send';
import { type Board, Choices, type Placed } from './choices';
import { NEW } from './files';
import { config, inModal, items, mode, olds, root, sendings, setMode, transferModal, uncheckSheet } from './form';
import { panelHtml } from './view';
import { closeZoom, openZoom, startZoom } from './zoom';

export const CHANGED = 'foms:transfer-compare';

/** 고르는 동안 서버를 거듭 부르지 않게 기다리는 시간. */
const PREVIEW_WAIT = 200;

const SEE_FIRST = '아직 확인하지 않은 도면이 있습니다. 두 도면을 견줘 봐 주세요.';
const ITEM_FIRST = '어느 제품 도면인지 골라 주세요.';

type Plan = Awaited<ReturnType<typeof preview>>;

const choices = new Choices();
let at = 0;
let timer = 0;
/** 서버가 미리 셈한 결과. 아직 모르면 null 이다. */
let plan: Plan = null;
/** 마지막으로 그린 모양. 같으면 다시 그리지 않아 그림이 깜박이지 않는다. */
let drawn = '';
/** 도면을 골라 전달 모드가 따라 바뀌는 중이다. 이때는 고른 것을 비우지 않는다. */
let isFollowing = false;

/** 비교 칸이 있는 창인지. '기존 유지' 는 새 도면이 없어 쉰다. */
export const active = (): boolean => root() !== null && mode() !== 'KEEP';

export const board = (): Board => choices.board(mode(), olds(), active() ? sendings() : [], items().length > 1);

/** 이번에 보내는 시트 때문에 저절로 빠지는 도면. 전체 교체에서는 모두 빠지므로 그 가운데 골라 이어받을 수 있다. */
function goneKeys({ mode: how, olds: now }: Board): Set<string> {
  const numbers = how === 'REPLACE_ALL' ? [] : plan?.changed?.removed ?? [];
  return new Set(now.filter(({ number }) => numbers.includes(number)).map(({ key }) => key));
}

/** 미리 보기를 부를 때 보내는 것. 전달할 때 보내는 값과 같은 규칙이다. */
export function sendPlan(): SendPlan {
  const { rows } = board();
  const how = mode() || 'APPEND';
  return {
    sheets: rows.flatMap(({ sheetId }) => sheetId ?? []),
    sheetPicks: rows.flatMap(({ sheetId, to, isFixed }) => (sheetId && to && !isFixed ? [`${sheetId}:${to}`] : [])),
    picks: rows.filter(({ fileIndex }) => fileIndex !== undefined).map(({ to }) => to ?? ''),
    mode: how,
    retransfer: config().drawing_status === 'RETURNED' || how === 'REPLACE' || how === 'REPLACE_ALL',
  };
}

/** 서버가 미리 셈한 결과. 확인하지 않은 도면이 남았으면 추천일 뿐이라 내놓지 않는다. */
export const latestPlan = (): Plan => (board().rows.every(({ isDone }) => isDone) ? plan : null);

function tell(text: string): void {
  const line = inModal('[data-dc-msg]');
  if (line) line.textContent = text;
}

function draw(): void {
  const place = root();
  if (!place) return;
  const now = board();
  at = Math.min(at, Math.max(0, now.rows.length - 1));
  const content = panelHtml({ board: now, at, gone: goneKeys(now) });
  place.hidden = !now.rows.length;
  if (content.text === drawn && place.childElementCount) return;
  drawn = content.text;
  setHtml(place, content);
}

async function askServer(): Promise<void> {
  const { rows } = board();
  const asked = JSON.stringify(sendPlan());
  const answer = rows.length && mode() ? await preview(config().order_id ?? 0, sendPlan()) : null;
  // 기다리는 사이 고른 것이 바뀌었으면 그 물음의 답이 따로 온다.
  if (asked !== JSON.stringify(sendPlan())) return;
  plan = answer;
  draw();
  if (answer?.error && board().rows.every(({ isDone }) => isDone)) tell(answer.error);
  document.dispatchEvent(new Event(CHANGED));
}

/** 다시 그리고, 바뀐 결과를 서버에 다시 묻는다. */
function refresh(): void {
  draw();
  document.dispatchEvent(new Event(CHANGED));
  window.clearTimeout(timer);
  timer = window.setTimeout(() => void askServer(), PREVIEW_WAIT);
}

function followMode(to: string): void {
  const how = mode();
  isFollowing = true;
  if (to !== NEW && (how === '' || how === 'APPEND')) setMode('REPLACE');
  if (to === NEW && how === '') setMode('APPEND');
  isFollowing = false;
}

function place(now: Board, row: Placed, to: string): void {
  const sheet = now.rows.find((other) => other.isFixed && other.to === to && other.id !== row.id);
  choices.place(now, row, to);
  if (sheet?.sheetId) uncheckSheet(sheet.sheetId);
  at = Math.max(0, board().rows.findIndex(({ id }) => id === row.id));
  followMode(to);
}

/** 확인하지 않은 다음 줄로 옮긴다. */
function goNext(): void {
  const next = board().rows.findIndex(({ isDone }) => !isDone);
  if (next < 0) return;
  at = next;
  root()?.scrollIntoView({ block: 'start' });
}

function zoom({ olds: now }: Board, row: Placed): void {
  const host = transferModal();
  const old = now.find(({ key }) => key === row.to);
  if (!host) return;
  openZoom(
    host,
    old?.isPicture ? { title: `지금 도면 ${old.number}번 · ${old.name}`, src: old.big } : null,
    row.isPicture ? { title: `새 도면 · ${row.name}`, src: row.big } : null,
  );
}

const ACTIONS: Record<string, (now: Board, row: Placed, value: string) => void> = {
  at: (_now, _row, value) => { at = Number(value); },
  zoom,
  see: (now, row) => { choices.see(now, row); goNext(); },
  to: place,
  item: (_now, row, value) => choices.toggleItem(row, value),
};

/** 올리는 칸 아래에 큰 그림이 있으므로, 파일을 고르면 견줄 자리로 내려 준다. */
function showCompare(): void {
  if (board().rows.some(({ fileIndex }) => fileIndex !== undefined)) root()?.scrollIntoView({ block: 'start' });
}

/** 다시 그려도 키보드로 고르던 자리를 잃지 않게 같은 단추에 초점을 되돌린다. */
function keepFocus(name: string, value: string): void {
  const same = [...root()?.querySelectorAll<HTMLElement>(`[data-dc="${name}"]`) ?? []].find(({ dataset }) => (dataset.value ?? '') === value);
  same?.focus({ preventScroll: true });
}

/** 파일을 빼는 단추와 대기 시트를 한꺼번에 고르는 단추는 change 를 내지 않는다. 그 단추가 할 일을 마친 뒤에 다시 그린다. */
function onQuietChange({ target }: Event): void {
  if (target instanceof Element && target.closest('#dw-transfer-preview [data-file-index], #dw-pending-select-toggle')) window.setTimeout(refresh, 0);
}

function onClick({ target }: Event): void {
  if (!(target instanceof Element)) return;
  const button = target.closest<HTMLElement>('[data-dc-root] [data-dc]');
  if (!button) return;
  const { dc: name = '', value = '' } = button.dataset;
  const now = board();
  const row = now.rows[at];
  if (!row) return;
  ACTIONS[name]?.(now, row, value);
  if (name === 'zoom') return;
  tell('');
  refresh();
  keepFocus(name, value);
}

function onChange({ target }: Event): void {
  if (!(target instanceof HTMLElement) || !root()) return;
  if (target.id === 'dw-transfer-mode') {
    if (!isFollowing) choices.forgetPlaces();
  } else if (target.id !== 'dw-transfer-files' && !target.classList.contains('dw-pending-checkbox')) {
    return;
  }
  tell('');
  refresh();
  if (target.id === 'dw-transfer-files') showCompare();
}

/** 작은 그림을 아직 만들지 못한 도면은 원본을 대신 보인다. */
function onImageError({ target }: Event): void {
  if (!(target instanceof HTMLImageElement) || !target.closest('[data-dc-root]')) return;
  const { full } = target.dataset;
  if (!full) return;
  delete target.dataset.full;
  target.src = full;
}

function onOpen({ target }: Event): void {
  if (!(target instanceof Element) || target.id !== 'dwTransferModal') return;
  choices.clear();
  at = 0;
  plan = null;
  drawn = '';
  tell('');
  // 전달 모드와 대기 도면이 첫 모습으로 돌아간 뒤에 그린다.
  window.setTimeout(refresh, 0);
}

/** 보내기 전에 본다. 확인하지 않은 도면이 있으면 그 줄을 보이고 까닭을 적은 뒤 false 를 준다. */
export function check(): boolean {
  const { rows } = board();
  const missing = rows.findIndex(({ isDone }) => !isDone);
  if (missing < 0) return true;
  const row = rows[missing];
  at = missing;
  draw();
  tell(row?.to && !row.isGuess ? ITEM_FIRST : SEE_FIRST);
  root()?.scrollIntoView({ block: 'nearest' });
  return false;
}

export function startCompare(): void {
  startZoom();
  // 파일을 빼는 단추는 누르면 화면에서 먼저 사라지므로 그 전에 듣는다.
  document.addEventListener('click', onQuietChange, true);
  document.addEventListener('click', onClick);
  document.addEventListener('change', onChange);
  document.addEventListener('error', onImageError, true);
  document.addEventListener('show.bs.modal', onOpen);
  document.addEventListener('hide.bs.modal', closeZoom);
}
