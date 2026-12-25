/** AI 상담 초안을 보고 손님께 보내는 화면. 보내기 · 버리기 · AI 다시 쓰기를 맡는다. 화면을 여는 것만으로는 아무것도 보내지 않는다. */
import { startScreen } from '../../shell/start';
import { lockButtons, unlockButtons } from '../busy';
import { startDetail } from './edit_detail';
import { call, data, growWithText, message, root, showList, wait } from './screen';
import type { Result, Warning } from './screen';

/** 서버가 알려 준 초안의 지금 상태. `code` 로 갈래를 나누고, `message` 는 화면에 그대로 보인다. */
interface Outcome {
  code?: string;
  message?: string;
  /** 경고를 본 그 글에만 맞는 확인표. */
  confirm?: string;
  warnings?: Warning[];
  problems?: Warning[];
  memo_id?: string;
  rewrite_state?: string;
}

interface SendOptions {
  token?: string;
  mode?: string;
  confirm?: string | null;
  shownMs?: number;
  text?: string;
  reason?: string;
}

interface SendBody {
  token: string;
  mode: string;
  confirm: string | null;
  shown_ms: number;
  text?: string;
  edit_reason?: string | null;
}

/** [보내기] 본문 — 고친 글이 비면 error. 고친 까닭은 고르지 않아도 된다(빈 값은 null — 서버가 None 으로 둔다). */
export function sendBody(opts: SendOptions): { body: SendBody; error: string } {
  const body: SendBody = { token: opts.token || '', mode: 'as_is', confirm: opts.confirm || null,
    shown_ms: Math.max(0, Math.round(opts.shownMs || 0)) };
  if (opts.mode !== 'edit') return { body: body, error: '' };
  body.mode = 'edited';
  body.text = opts.text || '';
  body.edit_reason = opts.reason || null;
  return { body: body, error: body.text.trim() ? '' : '보낼 글이 비었어요.' };
}

const shownAt = Date.now();
let busy = false;
let confirmStamp: string | null = null; // '확인 후 보내기' 확인표 — 경고를 본 그 글에만 맞는다(글을 고치면 버린다)
let finished = false;
const RECONCILE_EVERY_MS = 4000;
const RECONCILE_TRIES = 20;
const STATUS_EVERY_MS = 3000;
const STATUS_TRIES = 40;
/** 이 초안으로는 더 보낼 수 없는 갈래. */
const NO_LONGER_OPEN = ['new_message', 'already', 'not_open', 'discarded'];

function setBusy(on: boolean): void {
  busy = on;
  if (on) lockButtons(root);
  else if (!finished) unlockButtons(root);
}

function finish(): void {
  finished = true;
  root.querySelectorAll<HTMLButtonElement | HTMLTextAreaElement | HTMLInputElement | HTMLSelectElement>('button, textarea, input, select').forEach(function (el) {
    if (!el.closest('[data-cs-detail]')) el.disabled = true;  // 자세한 이유 · 사진 칸은 보낸 뒤에도 쓴다
  });
}

function sentNow(): void {  // 보냄이 굳은 뒤 edit_save.ts 가 이유 · 사진을 따로 올린다(보내기를 막지 않는다)
  root.dispatchEvent(new CustomEvent('cs-send:sent'));
}

async function reconcileLoop(): Promise<void> {
  for (let i = 0; i < RECONCILE_TRIES; i += 1) {
    await wait(RECONCILE_EVERY_MS);
    const res = await call<Outcome>(data('reconcile-url'), { token: data('token') });
    const code = res.data && res.data.code;
    if (code === 'sent') { message('success', res.data!.message); finish(); sentNow(); return; }
    if (code === 'failed') { message('danger', res.data!.message); finished = false; setBusy(false); return; }
    if (code && code !== 'checking') { message('warning', res.data!.message || res.error); finish(); return; }
    if (!res.data && res.error) { message('warning', res.error); }
  }
  message('warning', '아직 확인이 안 됐어요. 데스크에서 손님께 갔는지 보고 이 화면을 다시 열어 주세요.');
}

/** 경고가 있는 글이다. 무엇이 걸리는지 보여 주고, 한 번 더 눌러야 보낸다. */
function askConfirm(d: Outcome): void {
  confirmStamp = d.confirm || null;
  showList(d.warnings);
  message('warning', d.message);
  const go = root.querySelector('[data-cs-send-go]');
  if (go) go.textContent = '확인 후 보내기';
}

function handleSend(res: Result<Outcome>): void {
  const d = res.data || {};
  const code = d.code;
  showList([]);
  if (code === 'sent') { message('success', d.message); finish(); sentNow(); return; }
  if (code === 'checking') { message('info', d.message); finish(); reconcileLoop(); return; }
  if (code === 'needs_confirm') { askConfirm(d); return; }
  if (code === 'blocked') { showList(d.problems); message('danger', d.message); return; }
  if (code && NO_LONGER_OPEN.includes(code)) { message('warning', d.message); finish(); return; }
  message('danger', d.message || res.error || '보내지 못했어요.');
}

async function onSend(): Promise<void> {
  if (busy || finished) return;
  const text = root.querySelector<HTMLTextAreaElement>('[data-cs-send-text]');
  const reason = root.querySelector<HTMLSelectElement>('[data-cs-send-reason]');
  const built = sendBody({ token: data('token'), mode: data('mode'), confirm: confirmStamp, shownMs: Date.now() - shownAt,
    text: text ? text.value : '', reason: reason ? reason.value : '' });
  if (built.error) { message('warning', built.error); return; }
  setBusy(true);
  message('info', '보내는 중이에요…');
  const res = await call<Outcome>(data('send-url'), built.body);
  setBusy(false);
  handleSend(res);
}

async function onDiscard(): Promise<void> {
  if (busy || finished) return;
  if (!window.confirm('이 초안을 버릴까요? 손님께는 아무것도 안 가요.')) return;
  setBusy(true);
  const res = await call<Outcome>(data('discard-url'), { token: data('token') });
  setBusy(false);
  const d = res.data || {};
  message(res.ok ? 'secondary' : 'warning', d.message || res.error || '버리지 못했어요.');
  if (res.ok || d.code === 'already') finish();
}

async function waitForRewrite(): Promise<void> {
  const before = data('memo-id');
  for (let i = 0; i < STATUS_TRIES; i += 1) {
    await wait(STATUS_EVERY_MS);
    const res = await call<Outcome>(data('status-url'), null);
    const d = res.data || {};
    if (res.ok && d.memo_id && d.memo_id !== before) { window.location.reload(); return; }
    if (res.ok && d.rewrite_state === 'failed') {
      message('warning', 'AI 가 다시 쓰지 못했어요. 직접 고쳐 보내 주세요.');
      setBusy(false);
      return;
    }
  }
  message('warning', '다시 쓰기가 늦어요. 직접 고쳐 보내거나 잠시 뒤 다시 열어 주세요.');
  setBusy(false);
}

async function onRewrite(): Promise<void> {
  if (busy || finished) return;
  const note = root.querySelector<HTMLTextAreaElement>('[data-cs-rewrite-note]');
  const text = note ? note.value.trim() : '';
  if (!text) { message('warning', '고칠 말을 적어 주세요.'); return; }
  setBusy(true);
  const res = await call<Outcome>(data('rewrite-url'), { token: data('token'), note: text });
  const d = res.data || {};
  if (d.code === 'rewrite_requested') {
    message('info', d.message);
    busy = true;
    waitForRewrite();
    return;
  }
  setBusy(false);
  message('warning', d.message || res.error || '요청하지 못했어요.');
}

function bind(selector: string, handler: () => void): void {
  const el = root.querySelector(selector);
  if (el) el.addEventListener('click', handler);
}

function resetConfirm(): void {
  if (!confirmStamp) return;
  confirmStamp = null;  // 글이 바뀌었다 — 새 글의 경고를 다시 본다
  showList([]);
  const go = root.querySelector('[data-cs-send-go]');
  if (go) go.textContent = '보내기';
}

startScreen('[data-cs-send]', '__FOMS_CS_SEND_BOUND', () => {
  growWithText();
  const box = root.querySelector('[data-cs-send-text]');
  if (box) box.addEventListener('input', resetConfirm);
  bind('[data-cs-send-go]', onSend);
  bind('[data-cs-discard]', onDiscard);
  bind('[data-cs-rewrite-go]', onRewrite);
  if (data('checking') === '1' && data('token')) reconcileLoop();
  startDetail();
});
