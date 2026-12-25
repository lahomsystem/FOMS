/**
 * 완료 확인 창의 사진 미리보기. 누르면 크게 보고, 오른쪽 위 × 를 누르면 지운다.
 * 창을 다시 열면 이미 올린 사진도 다시 그린다. 그래야 앞서 올린 사진도 보고 지울 수 있다.
 */

import { getWhole } from '../../shell/api';
import { send } from '../../shell/send';
import type { SendResult } from '../../shell/send';
import { openBigPhotos } from '../../shell/shared-scripts';

export interface ThumbView {
  video: boolean;
  /** 미리보기 주소. */
  src: string;
  /** 크게 볼 때의 주소. 비우면 `src` 를 쓴다. */
  full: string;
  name: string;
  /** 첨부 번호. 비우면 아직 올리는 중이다. */
  attId: string;
}

type AttachmentId = number | string;

/** 완료 증빙에 적힌 사진 번호. */
interface Evidence {
  before?: AttachmentId[] | null;
  after?: AttachmentId[] | null;
}

interface Attachment {
  id: AttachmentId;
  file_type?: string;
  filename?: string;
  view_url?: string;
  small_url?: string;
  thumbnail_view_url?: string;
}

interface AttachmentList {
  success?: boolean;
  attachments?: Attachment[];
}

const VIDEO_RE = /\.(mp4|mov|avi|mkv|webm|m4v|3gp)$/i;

let applyEvidence: ((sheet: HTMLElement, evidence: unknown) => void) | null = null;

/** 사진을 지운 뒤 남은 증빙을 받아 창을 고칠 함수를 맡긴다. */
export function initThumbs(onEvidence: (sheet: HTMLElement, evidence: unknown) => void): void {
  applyEvidence = onEvidence;
}

function kindLabel(kind: string): string {
  return kind === 'after' ? '시공 후' : '시공 전';
}

function videoOf(kind: string): HTMLVideoElement {
  const video = document.createElement('video');
  video.className = 'foms-cgate-thumb';
  video.muted = true;
  video.setAttribute('playsinline', '');
  video.preload = 'metadata';
  video.setAttribute('aria-label', `${kindLabel(kind)} 동영상`);
  return video;
}

function photoOf(kind: string): HTMLImageElement {
  const photo = document.createElement('img');
  photo.className = 'foms-cgate-thumb';
  photo.alt = `${kindLabel(kind)} 사진`;
  return photo;
}

function removeButton(kind: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'foms-cgate-tile__x';
  button.setAttribute('data-foms-cgate-remove', '');
  button.setAttribute('aria-label', `${kindLabel(kind)} 사진 지우기`);
  button.textContent = '×';
  return button;
}

/** 미리보기 한 칸을 끝에 붙인다. 아직 올리는 중이면 지울 번호가 없으므로 × 를 감춘다. */
export function addThumb(thumbs: HTMLElement, kind: string, view: ThumbView): HTMLElement {
  const tile = document.createElement('span');
  tile.className = 'foms-cgate-tile';
  const media = view.video ? videoOf(kind) : photoOf(kind);
  if (view.src) media.src = view.src;
  tile.setAttribute('data-foms-cgate-full', view.full || view.src);
  tile.setAttribute('data-foms-cgate-name', view.name || (view.video ? 'video.mp4' : '사진'));
  if (view.video) tile.setAttribute('data-foms-cgate-video', '1');
  tile.append(media, removeButton(kind));
  if (view.attId) tile.setAttribute('data-att-id', view.attId);
  else tile.classList.add('is-uploading');
  thumbs.appendChild(tile);
  return tile;
}

/** 다 올라갔다. 이제 지울 수 있다. */
export function finishThumb(tile: HTMLElement, attId: string): void {
  tile.setAttribute('data-att-id', attId);
  tile.classList.remove('is-uploading');
}

function viewOf(attachment: Attachment, attId: AttachmentId): ThumbView {
  const { file_type: type, filename = '', view_url: full = '', small_url: small, thumbnail_view_url: thumbnail } = attachment;
  const video = type === 'video' || VIDEO_RE.test(filename || '');
  return { video, src: video ? full : small || thumbnail || full, full, name: filename, attId: String(attId) };
}

/** 증빙에 적힌 사진 가운데 아직 그리지 않은 것만 그린다. */
function drawMissing(thumbs: HTMLElement, kind: string, ids: readonly AttachmentId[], found: ReadonlyMap<string, Attachment>): void {
  for (const id of ids) {
    const attachment = found.get(String(id));
    if (attachment && !thumbs.querySelector(`[data-att-id="${id}"]`)) addThumb(thumbs, kind, viewOf(attachment, id));
  }
}

async function drawSaved(sheet: HTMLElement, orderId: string, wanted: Record<'after' | 'before', AttachmentId[]>): Promise<void> {
  const answer = await getWhole<AttachmentList>(`/api/orders/${encodeURIComponent(orderId)}/attachments?category=construction`, () => '');
  // 그사이 다른 주문으로 창이 바뀌었으면 그리지 않는다.
  if (!answer.success || sheet.getAttribute('data-order-id') !== orderId) return;
  const found = new Map((answer.attachments ?? []).map((attachment) => [String(attachment.id), attachment]));
  for (const kind of ['after', 'before'] as const) {
    const thumbs = sheet.querySelector<HTMLElement>(`[data-foms-cgate-thumbs="${kind}"]`);
    if (thumbs) drawMissing(thumbs, kind, wanted[kind], found);
  }
}

/** 창을 열 때 이미 올린 사진을 다시 그린다. 못 받아도 장수는 이미 보이므로 알리지 않는다. */
export function seedThumbs(sheet: HTMLElement, orderId: string, evidence: unknown): void {
  const { before, after } = (evidence ?? {}) as Evidence;
  const wanted = { before: before || [], after: after || [] };
  if (!wanted.before.length && !wanted.after.length) return;
  drawSaved(sheet, orderId, wanted).catch(() => undefined);
}

/** 크게 보는 창은 이름 끝을 보고 동영상을 가리므로, 이름에 확장자가 없는 동영상에는 붙여 준다. */
function bigPhotoOf(tile: Element): { view_url: string; filename: string } {
  const name = tile.getAttribute('data-foms-cgate-name') || '사진';
  const needsSuffix = tile.hasAttribute('data-foms-cgate-video') && !VIDEO_RE.test(name);
  return { view_url: tile.getAttribute('data-foms-cgate-full') ?? '', filename: needsSuffix ? `${name}.mp4` : name };
}

/** 같은 칸의 사진을 넘겨 볼 수 있게 모두 넘긴다. */
function preview(tile: HTMLElement): void {
  const tiles = Array.from(tile.parentElement?.querySelectorAll('.foms-cgate-tile') ?? []);
  openBigPhotos(tiles.map(bigPhotoOf), tiles.indexOf(tile));
}

/** 지우지 못한 까닭. 공용 저장 스크립트가 실리지 않은 채 끊겼을 때의 글은 `send` 의 글보다 짧다. */
function failureText({ kind, message }: SendResult<object>): string {
  const isDirect = !(window as Window & { fomsMutationFetch?: unknown }).fomsMutationFetch;
  if (kind === 'network' && isDirect) return '네트워크 오류가 발생했습니다.';
  return message || '사진을 지우지 못했습니다. 다시 눌러 주세요.';
}

/** 증빙에서 먼저 빼고 첨부를 지운다. 남이 올린 사진은 첨부를 지울 권한이 없어 증빙에서만 빠지므로 둘째 답은 보지 않는다. */
async function removeThumb(sheet: HTMLElement, tile: HTMLElement): Promise<void> {
  const orderId = sheet.getAttribute('data-order-id');
  const attId = tile.getAttribute('data-att-id');
  const kind = tile.parentElement?.getAttribute('data-foms-cgate-thumbs');
  if (!orderId || !attId || !kind || tile.classList.contains('is-removing')) return;
  tile.classList.add('is-removing');
  const base = `/api/orders/${encodeURIComponent(orderId)}`;
  const result = await send<{ data?: unknown }>(`${base}/construction/evidence`, {
    method: 'DELETE',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ kind, attachment_id: Number(attId) }),
  });
  if (!result.ok) {
    tile.classList.remove('is-removing');
    window.alert(failureText(result));
    return;
  }
  tile.remove();
  applyEvidence?.(sheet, result.data.data || {});
  void send(`${base}/attachments/${encodeURIComponent(attId)}`, { method: 'DELETE', credentials: 'same-origin' });
}

/** 미리보기를 누르는 것을 화면 뿌리에서 듣는다. */
export function bindThumbs(root: HTMLElement): void {
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const tile = target.closest<HTMLElement>('.foms-cgate-tile');
    const sheet = tile?.closest<HTMLElement>('[data-foms-cgate-sheet]');
    if (!tile || !sheet) return;
    event.preventDefault();
    if (target.closest('[data-foms-cgate-remove]')) void removeThumb(sheet, tile);
    else preview(tile);
  });
}
