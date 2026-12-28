/**
 * 공지 사진. 작은 사진 줄을 그리고, 누른 사진을 화면 가운데에 크게 띄운다.
 *
 * 서버가 그린 줄은 `data-images` 로, 스크립트가 그린 줄은 `render` 로 사진 목록을 받는다.
 * 공지 창은 document 에서 초점과 Esc 를 가둔다. 사진 창은 그 위에 뜨므로, 먼저 도는 window 에서 키와 초점을 받고 더 내려보내지 않는다.
 */
import type { attach, Zoomer } from './gallery_zoom';

export interface NoticePhoto {
  url: string;
  thumb_url?: string;
  name?: string;
}

interface Parts {
  stage: HTMLElement;
  img: HTMLImageElement;
  count: HTMLElement;
  name: HTMLElement;
  close: HTMLButtonElement;
  prev: HTMLButtonElement;
  next: HTMLButtonElement;
}

/** 옛 화면의 사진 줄과 새 화면의 사진 줄이 이 이름으로 사진 목록을 함께 쓴다. */
type PhotoBox = Element & { __fomsImages?: NoticePhoto[] };

type WithGallery = Window & {
  FomsNoticeGallery?: { render: typeof render; open: typeof open; close: typeof close; isOpen: typeof isOpen };
  FomsNoticeGalleryZoom?: { attach: typeof attach };
};

/** 사진 창보다 위에 뜨는 창. 열려 있으면 키와 초점을 그 창에 넘긴다. */
const HIGHER = '#foms-urgent-alert, .foms-drawing-alert:not([hidden])';
const NO_ZOOM = { reset: function () {} };
let shell: HTMLElement | null = null;
/** `build` 가 사진 창을 만들면서 채운다. */
const parts = {} as Parts;
let items: NoticePhoto[] = [];
let index = 0;
/** 사진 창을 닫으면 초점을 돌려줄 곳. */
let trigger: Element | null = null;
let zoomer: Pick<Zoomer, 'reset'> = NO_ZOOM;

function safeJsonParse(val: string | null, fb: unknown): unknown {
  try {
    const text = String(val || '').trim();
    return text ? JSON.parse(text) : fb;
  } catch (err) {
    return fb;
  }
}

/** 같은 사이트 주소만 쓴다. 자바스크립트 주소와 다른 사이트의 그림은 넣지 않는다. */
function sameSite(url: unknown): boolean {
  return typeof url === 'string' && /^\/(?!\/)/.test(url);
}

function clean(list: unknown): NoticePhoto[] {
  return (Array.isArray(list) ? list : []).filter(function (item) {
    return item && sameSite(item.url) && (!item.thumb_url || sameSite(item.thumb_url));
  });
}

function el<Tag extends keyof HTMLElementTagNameMap>(tag: Tag, className: string, attrs?: Record<string, string>): HTMLElementTagNameMap[Tag] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  Object.keys(attrs || {}).forEach(function (name) { node.setAttribute(name, attrs![name]!); });
  return node;
}

function icon(name: string): HTMLElement {
  return el('i', 'fas ' + name, { 'aria-hidden': 'true' });
}

/** 상자를 비우고 작은 사진 줄을 그린다. 사진이 없으면 상자를 숨긴다. */
export function render(box: HTMLElement | null, list: unknown): void {
  if (!box) return;
  const photos = clean(list);
  (box as PhotoBox).__fomsImages = photos;
  while (box.firstChild) box.removeChild(box.firstChild);
  photos.forEach(function (photo, i) {
    const button = el('button', 'foms-notice-thumb', {
      type: 'button', 'data-foms-notice-thumb': '', 'data-index': String(i),
      'aria-label': '사진 ' + (i + 1) + ' / ' + photos.length + ' 크게 보기',
    });
    const img = el('img', 'foms-notice-thumb__img', { alt: '', loading: 'lazy', decoding: 'async' });
    img.src = photo.thumb_url || photo.url;
    button.appendChild(img);
    box.appendChild(button);
  });
  box.hidden = !photos.length;
}

function photosOf(box: PhotoBox | null): NoticePhoto[] {
  if (!box) return [];
  if (!box.__fomsImages) box.__fomsImages = clean(safeJsonParse(box.getAttribute('data-images'), []));
  return box.__fomsImages;
}

/** 사진 창을 처음 열 때 한 번 만든다. 카드 없이 흐린 화면 위에 사진만 띄운다. */
function build(): void {
  if (shell) return;
  shell = el('div', 'foms-notice-gallery', {
    'data-foms-notice-gallery': '', role: 'dialog', 'aria-modal': 'true', 'aria-label': '사진 크게 보기',
  });
  shell.hidden = true;
  const backdrop = el('div', 'foms-notice-gallery__backdrop', { 'data-gallery-close': '' });
  parts.stage = el('div', 'foms-notice-gallery__stage');
  parts.img = el('img', 'foms-notice-gallery__img', { alt: '', draggable: 'false' });
  parts.stage.appendChild(parts.img);
  const top = el('div', 'foms-notice-gallery__top');
  parts.count = el('span', 'foms-notice-gallery__count', { 'aria-live': 'polite' });
  parts.name = el('span', 'foms-notice-gallery__name');
  top.appendChild(parts.count);
  top.appendChild(parts.name);
  parts.close = el('button', 'foms-notice-gallery__close', { type: 'button', 'aria-label': '닫기', 'data-gallery-close': '' });
  parts.close.appendChild(icon('fa-xmark'));
  parts.prev = el('button', 'foms-notice-gallery__nav foms-notice-gallery__nav--prev', { type: 'button', 'aria-label': '앞 사진' });
  parts.prev.appendChild(icon('fa-chevron-left'));
  parts.next = el('button', 'foms-notice-gallery__nav foms-notice-gallery__nav--next', { type: 'button', 'aria-label': '다음 사진' });
  parts.next.appendChild(icon('fa-chevron-right'));
  [backdrop, parts.stage, top, parts.close, parts.prev, parts.next].forEach(function (node) { shell!.appendChild(node); });
  document.body.appendChild(shell);

  shell.addEventListener('click', function (ev) {
    if ((ev.target as Element).closest('[data-gallery-close]')) close();
  });
  parts.prev.addEventListener('click', function () { show(index - 1); });
  parts.next.addEventListener('click', function () { show(index + 1); });
  // 옛 화면이 먼저 실어 둔 손짓이 있으면 그것을 쓰도록 window 에서 찾는다.
  const Zoom = (window as WithGallery).FomsNoticeGalleryZoom;
  zoomer = Zoom ? Zoom.attach({
    stage: parts.stage,
    img: parts.img,
    onSwipe: function (step) { show(index + step); },
    onOutside: close,
  }) : NO_ZOOM;
}

/** 작은 사진을 먼저 보여 주고, 큰 사진을 다 받으면 바꾼다. */
function show(i: number): void {
  if (!items.length) return;
  index = Math.max(0, Math.min(i, items.length - 1));
  zoomer.reset();
  const photo = items[index]!;
  const full = photo.url;
  parts.img.classList.add('is-loading');
  parts.img.src = photo.thumb_url || full;
  parts.img.alt = photo.name || ('사진 ' + (index + 1));
  const loader = new Image();
  loader.onload = function () {
    if (items[index] === photo) { parts.img.src = full; parts.img.classList.remove('is-loading'); }
  };
  loader.onerror = function () { parts.img.classList.remove('is-loading'); };
  loader.src = full;
  parts.count.textContent = items.length > 1 ? (index + 1) + ' / ' + items.length : '';
  parts.name.textContent = photo.name || '';
  parts.prev.hidden = items.length < 2;
  parts.next.hidden = items.length < 2;
  parts.prev.disabled = index === 0;
  parts.next.disabled = index === items.length - 1;
}

function isOpen(): boolean { return !!(shell && !shell.hidden); }
function higherOpen(): boolean { return !!document.querySelector(HIGHER); }

function focusables(): HTMLButtonElement[] {
  return [parts.close, parts.prev, parts.next].filter(function (b) { return !b.hidden && !b.disabled; });
}

/** `start` 번째 사진부터 연다. 닫으면 초점을 `from` 으로 돌려준다. */
export function open(list: unknown, start?: number, from?: Element | null): void {
  const photos = clean(list);
  if (!photos.length) return;
  build();
  items = photos;
  trigger = from || document.activeElement;
  shell!.hidden = false;
  document.documentElement.classList.add('foms-notice-gallery-open');
  show(Number(start) || 0);
  parts.close.focus();
}

function close(): void {
  if (!isOpen()) return;
  shell!.hidden = true;
  zoomer.reset();
  document.documentElement.classList.remove('foms-notice-gallery-open');
  parts.img.removeAttribute('src');
  items = [];
  const back = trigger as HTMLElement | null;
  trigger = null;
  if (back && back.isConnected && typeof back.focus === 'function') back.focus();
}

/** 초점이 사진 창의 단추 사이에서만 돌게 한다. */
function moveFocus(isBackward: boolean): void {
  const list = focusables();
  const at = list.indexOf(document.activeElement as HTMLButtonElement);
  const next = isBackward ? (at <= 0 ? list.length - 1 : at - 1) : (at + 1) % list.length;
  if (list[next]) list[next].focus();
}

function onKeyDown(ev: KeyboardEvent): void {
  if (!isOpen() || higherOpen()) return;
  ev.stopPropagation(); // 아래에 있는 공지 창이 이 키를 받지 않게 한다
  if (ev.key === 'Escape' || ev.key === 'Esc') { ev.preventDefault(); close(); return; }
  if (ev.key === 'ArrowLeft') { ev.preventDefault(); show(index - 1); return; }
  if (ev.key === 'ArrowRight') { ev.preventDefault(); show(index + 1); return; }
  if (ev.key === 'Tab') { ev.preventDefault(); moveFocus(ev.shiftKey); }
}

function onFocusIn(ev: FocusEvent): void {
  if (!isOpen() || higherOpen()) return;
  ev.stopPropagation();
  if (!shell!.contains(ev.target as Node)) parts.close.focus();
}

function onThumbClick(ev: MouseEvent): void {
  const thumb = (ev.target as Element).closest && (ev.target as Element).closest('[data-foms-notice-thumb]');
  if (!thumb) return;
  const box = thumb.closest('[data-foms-notice-images]');
  ev.preventDefault();
  open(photosOf(box), Number(thumb.getAttribute('data-index')) || 0, thumb);
}

/** 옛 화면의 사진 창이 이미 돌고 있으면 아무것도 하지 않는다. 한 번 누른 사진이 두 번 열리지 않게 한다. */
export function startGallery(): void {
  const page = window as WithGallery;
  if (page.FomsNoticeGallery) return;
  window.addEventListener('keydown', onKeyDown, true); // perf-ok: 창이 이미 있으면 위에서 돌아간다
  window.addEventListener('focusin', onFocusIn, true); // perf-ok: 창이 이미 있으면 위에서 돌아간다
  document.addEventListener('click', onThumbClick); // perf-ok: 창이 이미 있으면 위에서 돌아간다
  page.FomsNoticeGallery = { render, open, close, isOpen };
}
