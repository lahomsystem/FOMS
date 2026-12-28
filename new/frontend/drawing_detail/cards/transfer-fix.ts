/**
 * 생산으로 넘어간 주문의 도면을 고쳐 보내는 전달 창.
 *
 * 창에서 고른 것이 바뀔 때마다 서버가 셈한 '바뀐 도면' 을 다시 보여 주고, 올린 파일마다 바꿀 도면을 고르게 한다.
 * 창에 '바뀐 도면' 줄이 있을 때만 움직인다. 보내는 단추는 작업실 상세가 맡고 여기 있는 함수를 부른다.
 */
import { ask } from '../../shell/hub';
import {
  changedLine, chosenFiles, chosenSheets, chosenTargets, config, currentDrawings, inModal, markNote, modeBox, showTargets, transferModal,
  uncheckSheet, type PicksMaker,
} from './transfer-fix-form';

/** 미리 보고, 묻고, 보내는 함수들(drawing_base). */
type Send = NonNullable<Window['FomsFixSend']>;
type SendPlan = NonNullable<Parameters<Send['preview']>[1]>;
type Picks = ReturnType<PicksMaker['create']>;
type Uploaded = ReturnType<Picks['attach']>;

/** 고르는 동안 서버를 거듭 부르지 않게 기다리는 시간. */
const PREVIEW_WAIT = 200;

let picks: Picks | null = null;
/** 고른 것이 어느 주문의 것인지. 다른 주문으로 옮기면 비운다. */
let pickOrder: number | null | undefined = null;
let timer = 0;
/** 함께 보내는 시트가 바꾸거나 빼는 도면. 서버가 미리 셈해 준 것이고, 고르기 단추를 끄는 데 쓴다. */
let sheetTaken: string[] = [];

const sender = (): Send | null => ask<Send>('FomsFixSend');
const picksMaker = (): PicksMaker | null => ask<PicksMaker>('FomsFixPicks');

export function active(): boolean {
  return Boolean(changedLine() && sender() && picksMaker());
}

/** 전달 대기 시트를 이번 전달에서 뺀다. 그 시트가 바꾸려던 도면은 다음 미리 보기를 기다리지 않고 바로 고를 수 있게 한다. */
function releaseSheet(sheetId: string | null | undefined, key: string): void {
  sheetTaken = sheetTaken.filter((taken) => taken !== key);
  uncheckSheet(sheetId);
}

function makePicks(): Picks | null {
  return picksMaker()?.create({
    rows: () => inModal('[data-dfx-picks] [data-dfx-pick-rows]'),
    wrap: () => inModal('[data-dfx-picks]'),
    files: chosenFiles,
    mode: () => modeBox()?.value ?? '',
    currents: currentDrawings,
    blockedSheets: chosenSheets,
    blockedKeys: () => sheetTaken,
    releaseSheet,
    onChange: refresh,
  }) ?? null;
}

function currentPicks(): Picks | null {
  picks ??= makePicks();
  const { order_id: orderId } = config();
  if (picks && pickOrder !== orderId) {
    picks.reset();
    pickOrder = orderId;
  }
  return picks;
}

/** 올린 파일마다 고른 도면. 아직 고르지 않은 파일은 빈 글이다. */
export function picked(): string[] {
  return currentPicks()?.list() ?? [];
}

/** 지금 창에서 고른 것. 보내는 단추가 서버에 보낼 값과 같은 규칙으로 모은다. */
function sendPlan(): SendPlan {
  const mode = (modeBox()?.value || 'APPEND').toUpperCase();
  return {
    sheets: chosenSheets(),
    picks: picked(),
    mode,
    targets: mode === 'REPLACE' ? chosenTargets() : [],
    retransfer: config().drawing_status === 'RETURNED' || mode === 'REPLACE' || mode === 'REPLACE_ALL',
  };
}

async function showPreview(): Promise<void> {
  const plan = await sender()?.preview(config().order_id as number, sendPlan()) ?? null;
  sender()?.setChanged(changedLine(), plan);
  // 미리 보기를 받지 못했으면 바꿀 도면을 고를 수 있게 보여 둔다.
  showTargets(plan?.targets_needed !== false);
  const before = picked().join('|');
  sheetTaken = plan?.sheet_taken ?? [];
  currentPicks()?.render();
  // 이제 고를 수 없는 도면이 지워졌으면 '바뀐 도면' 도 달라진다.
  if (picked().join('|') !== before) refresh();
}

/** '바뀐 도면' 줄을 다시 셈한다. 모드를 고르기 전에는 무엇이 바뀔지 모르므로 줄을 감춘다. */
export function refresh(): void {
  if (!active()) return;
  window.clearTimeout(timer);
  const mode = modeBox();
  if (mode && !mode.value) {
    sender()?.setChanged(changedLine(), null);
    return;
  }
  timer = window.setTimeout(() => void showPreview(), PREVIEW_WAIT);
}

/** 보내기 전에 메모와 바꿀 도면을 본다. 막을 까닭이 있으면 그 글을, 없으면 빈 글을 준다. */
export function check(note?: string | null): string {
  if (!String(note || '').trim()) {
    markNote(true);
    return sender()?.NOTE_MSG ?? '';
  }
  return currentPicks()?.missing() ? sender()?.PICK_MSG ?? '' : '';
}

const paragraphs = (...texts: (string | undefined)[]): string => texts.filter(Boolean).join('\n\n');

/** 바뀌지 않고 남는 도면이 있을 때 묻는다. 그 안내인 `extra` 를 묻는 글의 맨 아래에 더한다. */
async function confirmLeftover(sending: Send, oldText: string, extra: string): ReturnType<Send['gate']> {
  const { HOTFIX_TEXT, noAck } = sending;
  const plan = await sending.preview(config().order_id as number, sendPlan());
  if (!plan) return { ok: window.confirm(oldText), ack: noAck() };
  if (plan.error) return { ok: true, ack: noAck() };
  const warnings = plan.warnings ?? [];
  if (!warnings.length) return { ok: window.confirm(paragraphs(plan.changed_line, HOTFIX_TEXT, extra)), ack: noAck() };
  const ok = await sending.ask(warnings, paragraphs(HOTFIX_TEXT, extra), transferModal());
  return { ok, ack: ok ? sending.ackOf(warnings) : noAck() };
}

/** 보내기 전에 한 번 묻는다. 미리 보기를 받지 못하면 `oldText` 로 묻는다. */
export async function confirmSend(oldText: string, extra?: string): ReturnType<Send['gate']> {
  const sending = sender();
  if (!sending) throw new Error('도면을 보내는 스크립트가 아직 실리지 않았습니다.');
  if (extra) return confirmLeftover(sending, oldText, extra);
  return sending.gate(config().order_id as number, sendPlan(), (plan) => paragraphs(plan.changed_line, sending.HOTFIX_TEXT), transferModal(), oldText);
}

export function attachPicks(created: Uploaded, originals: ArrayLike<File>): Uploaded {
  return currentPicks()?.attach(created, originals) ?? created;
}

export function sendTransfer(url: string, payload: Record<string, unknown>): ReturnType<Send['post']> | undefined {
  return sender()?.post(url, payload, transferModal());
}

function redraw(): void {
  currentPicks()?.render();
  refresh();
}

function onChange({ target }: Event): void {
  if (!(target instanceof Element) || !active()) return;
  if (target.id === 'dw-transfer-mode') showTargets(false);
  else if (target.id !== 'dw-transfer-files' && !target.classList.contains('dw-pending-checkbox')) return;
  redraw();
}

function onClick({ target }: Event): void {
  if (!(target instanceof Element) || !active()) return;
  // 파일을 빼는 단추는 change 를 내지 않는다. 그 단추가 파일을 뺀 뒤에 그린다.
  if (target.closest('#dw-transfer-preview [data-file-index]')) window.setTimeout(redraw, 0);
  else if (target.closest('#dw-transfer-target-cards .drawing-target-card')) refresh();
}

function onInput({ target }: Event): void {
  if (target instanceof HTMLTextAreaElement && target.id === 'dw-transfer-note' && target.value.trim()) markNote(false);
}

function onOpen({ target }: Event): void {
  if (!(target instanceof Element) || target.id !== 'dwTransferModal' || !active()) return;
  currentPicks()?.reset();
  showTargets(false);
  redraw();
}

export function startTransferFix(): void {
  document.addEventListener('change', onChange);
  document.addEventListener('click', onClick, true);
  document.addEventListener('input', onInput);
  document.addEventListener('show.bs.modal', onOpen);
}
