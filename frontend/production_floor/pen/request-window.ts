/** [도면 수정 요청] 창을 여닫고 그린다. 지금 열린 요청도 여기서 들고 있다. */

import { blockBehind } from '../lib/behind';
import { attr, button, el, safeJsonParse } from '../lib/dom';
import { root } from '../lib/home';
import type { RequestSheet, RequestState } from '../lib/pen-links';

export interface Photo {
  /** 다 올린 뒤 서버가 준 열쇠. 올리는 중이면 빈 글이다. */
  key: string;
  filename: string;
  /** 고르자마자 보여 줄 그림. */
  url: string;
  /** 올리지 못했다. `big` 은 사진이 너무 큰 것, `slow` 는 답이 오지 않은 것이다. */
  bad?: 'big' | 'slow' | 'bad';
}

export interface PartRequestDraft extends RequestState {
  photos: Photo[];
  /** 아직 올리는 중인 사진 수. */
  uploading: number;
  busy: boolean;
  /** 마지막으로 보낸 본문과 그때 쓴 열쇠. */
  sentBody: string;
  key: string;
  /** 창이 열려 있는 동안 누르지 못하게 막아 둔 뒤 화면. */
  behind: HTMLElement[];
}

/** 화면에 요청 창이 없을 수 있다. 그때는 `startRequest` 가 아무것도 시작하지 않는다. */
export const box = root?.querySelector<HTMLElement>('[data-pp-rq]') as HTMLElement;

/** 창을 열 때마다 새 객체다. 답을 기다리는 사이 창을 닫거나 새로 열었는지 이것으로 견준다. */
export let opened: PartRequestDraft | null = null;

export const part = <E extends HTMLElement = HTMLElement>(name: string): E => box.querySelector(`[data-pp-rq-${name}]`) as E;

export function showError(text: string): void {
  const line = part('err');
  line.textContent = text;
  line.hidden = !text;
}

export function drawPicks({ opts, picked }: PartRequestDraft): void {
  const picks = part('picks');
  picks.textContent = '';
  for (const { no } of opts) {
    const on = !!picked[no];
    const node = button(`pp-rq__pick${on ? ' is-on' : ''}`, `도면 ${no}`);
    node.setAttribute('aria-pressed', String(on));
    node.setAttribute('data-pp-rq-no', String(no));
    picks.append(node);
  }
}

export function drawPhotos({ photos }: PartRequestDraft): void {
  const thumbs = part('thumbs');
  thumbs.textContent = '';
  for (const { key, filename, url } of photos) {
    const cell = el('span', `pp-rq__thumb${key ? '' : ' is-wait'}`);
    const image = el('img');
    image.src = url;
    image.alt = filename;
    cell.append(image, el('small', '', filename));
    thumbs.append(cell);
  }
}

export function setBusy(request: PartRequestDraft, busy: boolean): void {
  request.busy = busy;
  part<HTMLButtonElement>('send').disabled = busy || request.uploading > 0;
}

/** 고를 도면이 하나면 그 도면을, 여럿이면 보던 도면을 골라 둔다. */
function firstPick(opts: RequestSheet[], shown: number): Record<string, boolean> {
  const [only] = opts;
  if (only && opts.length === 1) return { [only.no]: true };
  return opts.some(({ no }) => no === shown) ? { [shown]: true } : {};
}

/** `mark` 는 요청할 수 있는 도면을 적어 둔 카드의 표시, `opener` 는 닫으면 초점이 돌아갈 단추다. */
export function open(mark: Element, opener: HTMLElement): void {
  const card = mark.closest('[data-pp-card], [data-pp-away]');
  if (!card) return;
  const opts = safeJsonParse<RequestSheet[]>(mark.getAttribute('data-pp-req-opts'), []);
  const request: PartRequestDraft = {
    orderId: card.getAttribute('data-order-id'), opts, picked: firstPick(opts, Number(attr(card, 'data-no'))), opener,
    photos: [], uploading: 0, busy: false, sentBody: '', key: '', behind: [],
  };
  opened = request;
  const customer = card.querySelector('.fph-dr__nm b');
  part('who').textContent = `${customer ? `${customer.textContent} ` : ''}#${request.orderId}`;
  part<HTMLTextAreaElement>('note').value = '';
  showError('');
  drawPicks(request);
  drawPhotos(request);
  setBusy(request, false);
  request.behind = blockBehind(box);
  box.hidden = false;
  box.classList.add('is-open');
  part('picks').querySelector('button')?.focus();
}

/** 보내는 중에는 닫지 않는다. */
export function close(): void {
  if (!opened || opened.busy) return;
  const { opener, behind } = opened;
  for (const node of behind) node.inert = false;
  opened = null;
  box.classList.remove('is-open');
  box.hidden = true;
  if (opener.isConnected && !opener.hidden) opener.focus();
}
