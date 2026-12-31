/**
 * 생산으로 넘어간 주문의 도면을 고쳐 보내는 전달 창.
 *
 * 창에서 고른 것이 바뀔 때마다 서버가 셈한 '바뀐 도면' 을 다시 보여 주고, 메모를 꼭 적게 한다.
 * 창에 '바뀐 도면' 줄이 있을 때만 움직인다. 바꿀 도면은 비교 칸(drawing_base)이 고른다.
 * 보내는 단추는 작업실 상세가 맡고 여기 있는 함수를 부른다.
 */
import { ask } from '../../shell/hub';

/** 미리 보고, 묻고, 보내는 함수들(drawing_base). */
type Send = NonNullable<Window['FomsFixSend']>;
type SendPlan = NonNullable<Parameters<Send['preview']>[1]>;

/** 지금 도면과 새 도면을 견주는 칸(drawing_base). */
interface Compare {
  sendPlan(): SendPlan;
  latestPlan(): Awaited<ReturnType<Send['preview']>>;
}

const COMPARE_CHANGED = 'foms:transfer-compare';

const sender = (): Send | null => ask<Send>('FomsFixSend');
const compare = (): Compare | null => ask<Compare>('FomsTransferCompare');

const transferModal = (): HTMLElement | null => document.getElementById('dwTransferModal');

function inModal(selector: string): HTMLElement | null {
  return transferModal()?.querySelector<HTMLElement>(selector) ?? null;
}

/** '바뀐 도면' 줄. 생산 · 시공 단계에서만 그려져 있다. */
const changedLine = (): HTMLElement | null => inModal('[data-dfx-changed]');

export function active(): boolean {
  return Boolean(changedLine() && sender() && compare());
}

function orderId(): number {
  const config = JSON.parse(document.getElementById('erp-drawing-workbench-config')?.textContent || '{}') as { order_id: number };
  return config.order_id;
}

function markNote(isMissing: boolean): void {
  const error = inModal('[data-dfx-note-error]');
  if (error) error.hidden = !isMissing;
  document.getElementById('dw-transfer-note')?.classList.toggle('dfx-note-invalid', isMissing);
}

/** 보내기 전에 메모를 본다. 막을 까닭이 있으면 그 글을, 없으면 빈 글을 준다. */
export function check(note?: string | null): string {
  if (String(note || '').trim()) return '';
  markNote(true);
  return sender()?.NOTE_MSG ?? '';
}

const paragraphs = (...texts: (string | undefined)[]): string => texts.filter(Boolean).join('\n\n');

/** 바뀌지 않고 남는 도면이 있을 때 묻는다. 그 안내인 `extra` 를 묻는 글의 맨 아래에 더한다. */
async function confirmLeftover(sending: Send, plan: SendPlan, oldText: string, extra: string): ReturnType<Send['gate']> {
  const { HOTFIX_TEXT, noAck } = sending;
  const seen = await sending.preview(orderId(), plan);
  if (!seen) return { ok: window.confirm(oldText), ack: noAck() };
  if (seen.error) return { ok: true, ack: noAck() };
  const warnings = seen.warnings ?? [];
  if (!warnings.length) return { ok: window.confirm(paragraphs(seen.changed_line, HOTFIX_TEXT, extra)), ack: noAck() };
  const ok = await sending.ask(warnings, paragraphs(HOTFIX_TEXT, extra), transferModal());
  return { ok, ack: ok ? sending.ackOf(warnings) : noAck() };
}

/** 보내기 전에 한 번 묻는다. 미리 보기를 받지 못하면 `oldText` 로 묻는다. */
export async function confirmSend(oldText: string, extra?: string): ReturnType<Send['gate']> {
  const sending = sender();
  const plan = compare()?.sendPlan();
  if (!sending || !plan) throw new Error('도면을 보내는 스크립트가 아직 실리지 않았습니다.');
  if (extra) return confirmLeftover(sending, plan, oldText, extra);
  return sending.gate(orderId(), plan, (seen) => paragraphs(seen.changed_line, sending.HOTFIX_TEXT), transferModal(), oldText);
}

export function sendTransfer(url: string, payload: Record<string, unknown>): ReturnType<Send['post']> | undefined {
  return sender()?.post(url, payload, transferModal());
}

function showChanged(): void {
  if (active()) sender()?.setChanged(changedLine(), compare()?.latestPlan());
}

function onInput({ target }: Event): void {
  if (target instanceof HTMLTextAreaElement && target.id === 'dw-transfer-note' && target.value.trim()) markNote(false);
}

export function startTransferFix(): void {
  document.addEventListener(COMPARE_CHANGED, showChanged);
  document.addEventListener('input', onInput);
}
