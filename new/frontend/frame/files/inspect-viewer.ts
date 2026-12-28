/**
 * 검수 사진 크게 보기. 생산(태블릿) · 출고 · 시공(기사님 폰)이 함께 쓴다.
 * 옆으로 밀기 · ‹ › · 화살표 키로 넘기고 사진을 누르면 확대한다. Esc 는 이 창만 닫는다.
 */
import { ask, offer } from '../../shell/hub';
import { fillWindow, makeShown, type Actions, type Photo, type Shown } from './inspect-window';

interface Options {
  photos?: Photo[];
  at?: number;
  host?: Element | null;
  opener?: HTMLElement | null;
  onDelete?: ((index: number) => void) | null;
}

interface ProdLang {
  raw?(element: Element): unknown;
}

let now: Shown | null = null;

const within = (index: number, shown: Shown): number => Math.max(0, Math.min(shown.photos.length - 1, index));

function caption(photo: Photo): string {
  return photo.fresh ? '아직 저장하지 않은 사진' : ['검수 ' + (photo.by || ''), photo.at].filter(Boolean).join(' · ');
}

function put(shown: Shown): void {
  const photo = shown.photos[shown.i] as Photo;
  shown.title.textContent = photo.title || '';
  shown.sub.textContent = photo.sub || '';
  shown.count.textContent = `${shown.i + 1} / ${shown.photos.length}`;
  shown.by.textContent = caption(photo);
  shown.prev.disabled = shown.i === 0;
  shown.next.disabled = shown.i === shown.photos.length - 1;
}

function go(shown: Shown, index: number, behavior: string = 'smooth'): void {
  shown.i = within(index, shown);
  shown.roll.scrollTo({ left: shown.i * shown.roll.clientWidth, behavior: behavior as ScrollBehavior });
  put(shown);
}

function settle(): void {
  if (!now || !now.roll.clientWidth) return;
  now.i = within(Math.round(now.roll.scrollLeft / now.roll.clientWidth), now);
  put(now);
}

function keepFocusInside(event: KeyboardEvent, box: Element): void {
  const list = Array.from(box.querySelectorAll<HTMLElement>('button:not([disabled]), [tabindex="0"]'));
  const first = list[0] as HTMLElement;
  const last = list[list.length - 1] as HTMLElement;
  const at = document.activeElement;
  let to: HTMLElement | null = null;
  if (!box.contains(at)) to = first;
  else if (event.shiftKey && at === first) to = last;
  else if (!event.shiftKey && at === last) to = first;
  if (!to) return;
  event.preventDefault();
  to.focus();
}

function onKey(event: KeyboardEvent): void {
  if (!now || (now.box as HTMLElement & { inert?: boolean }).inert) return;
  const { key } = event;
  if (key === 'Escape' || key === 'ArrowLeft' || key === 'ArrowRight') {
    event.preventDefault();
    event.stopImmediatePropagation();
    if (key === 'Escape') close();
    else go(now, now.i + (key === 'ArrowLeft' ? -1 : 1));
    return;
  }
  if (key === 'Tab') keepFocusInside(event, now.box);
}

function onResize(): void {
  if (now) go(now, now.i, 'instant');
}

function close(keepFocus?: unknown): void {
  if (!now) return;
  const { box, opener } = now;
  box.remove();
  now = null;
  document.removeEventListener('keydown', onKey, true);
  window.removeEventListener('resize', onResize);
  if (keepFocus !== true && opener && document.contains(opener)) opener.focus();
}

function open(options?: Options): void {
  const photos = (options && options.photos) || [];
  if (!photos.length) return;
  close(true);
  const given = options as Options;
  const actions: Actions = {
    step: (by) => go(now as Shown, (now as Shown).i + by),
    index: () => (now as Shown).i,
    close, settle, onDelete: given.onDelete,
  };
  const shown = makeShown(photos, given.opener, actions);
  now = shown;
  // 영어 보기에서도 손님 이름은 그대로 둔다.
  const lang = ask<ProdLang>('FomsProdLang');
  if (lang && lang.raw) lang.raw(shown.title);
  const closer = fillWindow(shown, actions);
  (given.host || document.body).appendChild(shown.box);
  document.addEventListener('keydown', onKey, true);
  window.addEventListener('resize', onResize);
  go(shown, given.at || 0, 'instant');
  closer.focus();
}

const viewer = { open, close, box: (): HTMLDivElement | null => now && now.box };

// 화면 조각이 바뀌어 이 파일이 다시 돌아도 처음 것이 계속 일한다.
if (!ask('FomsInspectViewer')) offer('FomsInspectViewer', viewer, { forOldScripts: true });
