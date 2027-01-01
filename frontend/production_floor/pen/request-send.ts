/** 도면팀에 수정 요청을 보낸다. */

import { root } from '../lib/home';
import { board } from '../lib/links';
import { penOwners } from '../lib/pen-links';
import { OFFLINE } from '../lib/write';
import { type Block, blockCards, removeSent } from './request-cards';
import { SLOW, type Reply, post } from './request-wait';
import { type PartRequestDraft, close, opened, part, setBusy, showError } from './request-window';

interface Sent {
  keys?: string[];
  block?: Block;
  request?: { numbers?: number[] };
}

const WAIT_MS = 20_000;

function newKey(): string {
  // randomUUID 는 크롬 92 · 사파리 15.4 부터 있다.
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `rq-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}

/** 내 펜 기록은 크게 보기 위쪽의 [도면팀에 수정 요청]으로 열었을 때만 함께 간다. */
function bodyOf(request: PartRequestDraft) {
  const { opts, picked, photos } = request;
  return {
    targets: opts.filter(({ no }) => picked[no]).map(({ sheet_id, key }) => (sheet_id ? { sheet_id } : { key })),
    note: part<HTMLTextAreaElement>('note').value.trim(),
    photos: photos.filter(({ key }) => key).map(({ key, filename }) => ({ key, filename })),
    ...penOwners()?.penNote(request),
  };
}

function deliver({ orderId, sentBody, key }: PartRequestDraft): Promise<Reply<Sent>> {
  return post<Sent>(`/api/orders/${encodeURIComponent(String(orderId))}/production/drawing-request`, {
    body: sentBody,
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': key },
  }, WAIT_MS);
}

/** 열려 있는 크게 보기도 다시 그려 단추를 맞춘다. */
function showSent(orderId: string | null, { keys = [], block, request }: Sent): void {
  close();
  if (block) blockCards(orderId, keys, block);
  removeSent(orderId, request?.numbers ?? []);
  board()?.onCardUpdated();
  const status = root.querySelector('[data-foms-home-status]');
  if (!status) return;
  status.textContent = '도면팀에 수정 요청을 보냈어요.';
  status.classList.remove('is-bad');
}

async function save(request: PartRequestDraft): Promise<void> {
  try {
    const { answer, slow } = await deliver(request);
    if (opened !== request) return;
    setBusy(request, false);
    if (answer?.success === true) showSent(request.orderId, answer.data ?? {});
    else showError(answer?.error || answer?.message || (slow ? SLOW : OFFLINE));
  } catch (error) {
    console.warn('[drawing-request] send', error);
    if (opened !== request) return;
    setBusy(request, false);
    showError(OFFLINE);
  }
}

export function send(request: PartRequestDraft): void {
  if (request.busy || request.uploading > 0) return;
  const body = bodyOf(request);
  if (!body.targets.length) {
    showError('수정할 도면을 골라 주세요.');
    return;
  }
  if (!body.note) {
    showError('사유를 적어 주세요.');
    part('note').focus();
    return;
  }
  const text = JSON.stringify(body);
  // 같은 내용을 다시 보내면 같은 열쇠를 쓴다. 그래야 두 번 닿아도 요청이 한 건이다.
  if (text !== request.sentBody) {
    request.key = newKey();
    request.sentBody = text;
  }
  showError('');
  setBusy(request, true);
  void save(request);
}
