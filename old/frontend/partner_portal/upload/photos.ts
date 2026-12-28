/**
 * 사진 칸. 단추로 고르고, 붙여넣고, 끌어다 놓은 파일을 칸에 넣고 빼고 옮긴다.
 * 공통 실측 사진은 제품에 붙였다 뗄 수 있다. 초안 도면은 서버가 제품에 받지 않아 옮기지 않는다.
 */
import type { CommonJob } from './send';
import { cards, fillLinks, pickedIn, render, zoneOf } from './photo-tiles';

const MAX_FILES = 50;
const MB = 1024 * 1024;

interface Limit { what: string; mb: number }
/** 서버가 받는 크기. 동영상은 한 번에 보낼 수 있는 크기까지다. */
const VIDEO: Limit = { what: '동영상', mb: 50 };
const OTHER: Limit = { what: '사진 · 파일', mb: 20 };

/** 칸에 넣지 못한 파일의 수. */
interface Skipped { full: number; type: number; big: Map<Limit, number> }

/** 칸에 고른 파일 목록. 제품 카드에 사진 칸이 없으면 비어 있다. */
export function filesOf(zone: Element | null): File[] {
  return zone ? [...pickedIn(zone)] : [];
}

/** 제품에 딸리지 않은 파일. 공통 실측 사진이 먼저, 초안 도면이 나중이다. */
export function commonJobs(): CommonJob[] {
  return [
    ...filesOf(zoneOf(document, 'common')).map((file): CommonJob => [file, 'photo']),
    ...filesOf(zoneOf(document, 'draft')).map((file): CommonJob => [file, 'draft']),
  ];
}

/** 끌어다 놓거나 붙여넣은 파일은 브라우저가 형식을 가려 주지 않아 칸에 적힌 형식과 직접 견준다. */
function accepts(zone: HTMLElement, file: File): boolean {
  const rules = zone.querySelector<HTMLInputElement>('[data-pp-photo-input]')!.accept.split(',').map((rule) => rule.trim().toLowerCase());
  const type = file.type.toLowerCase();
  const name = file.name.toLowerCase();
  return rules.some((rule) => (rule.endsWith('/*') ? type.startsWith(rule.slice(0, -1)) : rule.startsWith('.') && name.endsWith(rule)));
}

function note(zone: HTMLElement, { full, type, big }: Skipped): void {
  const lines: string[] = [];
  if (full) lines.push(`${full}개는 한 칸 ${MAX_FILES}개를 넘어 넣지 못했습니다`);
  big.forEach((count, { what, mb }) => lines.push(`${what} ${count}개는 ${mb}MB를 넘어 넣지 못했습니다`));
  if (type) lines.push(`${type}개는 올릴 수 없는 형식입니다`);
  const box = zone.querySelector<HTMLElement>('[data-pp-photo-note]')!;
  box.textContent = lines.join(' · ');
  box.hidden = !lines.length;
}

function add(zone: HTMLElement, files: Iterable<File>): void {
  const list = pickedIn(zone);
  const skipped: Skipped = { full: 0, type: 0, big: new Map() };
  for (const file of files) {
    const limit = file.type.startsWith('video/') ? VIDEO : OTHER;
    if (!accepts(zone, file)) skipped.type += 1;
    else if (file.size > limit.mb * MB) skipped.big.set(limit, (skipped.big.get(limit) ?? 0) + 1);
    else if (list.length >= MAX_FILES) skipped.full += 1;
    else list.push(file);
  }
  render(zone);
  note(zone, skipped);
}

function move(from: HTMLElement, to: HTMLElement | null, index: number): void {
  if (!to) return;
  pickedIn(to).push(...pickedIn(from).splice(index, 1));
  render(from);
  render(to);
}

/** 넓은 화면은 제품을 하나씩만 보여 준다. 지금 보이는 제품의 사진 칸을 찾는다. */
function shownItemZone(): HTMLElement | null {
  if (!window.matchMedia('(min-width: 768px)').matches) return null;
  const shown = cards().filter((card) => !card.classList.contains('erp-item-row--md-hidden'));
  return shown.length === 1 ? zoneOf(shown[0], 'item') : null;
}

/** 붙여넣은 사진을 받을 칸. 커서가 있는 칸, 그 제품 카드, 보이는 제품, 공통 실측 사진 차례로 찾는다. */
function pasteTarget(target: EventTarget | null): HTMLElement | null {
  const at = target instanceof Element ? target : null;
  const zone = at?.closest<HTMLElement>('[data-pp-photo-zone]');
  if (zone) return zone;
  const card = at?.closest('.pp-item');
  return card ? zoneOf(card, 'item') : shownItemZone() ?? zoneOf(document, 'common');
}

function zoneAt(target: Element): HTMLElement | null {
  return target.closest<HTMLElement>('[data-pp-photo-zone]');
}

/** 누른 단추에 적힌 파일 차례. 그 단추가 아니면 null 이다. */
function indexAt(target: Element, attribute: string): number | null {
  const value = target.closest(`[${attribute}]`)?.getAttribute(attribute);
  return value ? Number(value) : null;
}

/** 안드로이드에서는 기기 갤러리를 여는 칸을 쓴다. 초안 도면 칸에는 그 칸이 없다. */
function openPicker(zone: HTMLElement): void {
  const album = /Android/i.test(navigator.userAgent) ? zone.querySelector<HTMLInputElement>('[data-pp-photo-album]') : null;
  (album ?? zone.querySelector<HTMLInputElement>('[data-pp-photo-input]')!).click();
}

function onClick(event: MouseEvent): void {
  const target = event.target as Element;
  const zone = zoneAt(target);
  if (!zone) return;
  const removed = indexAt(target, 'data-pp-photo-remove');
  const unlinked = indexAt(target, 'data-pp-photo-unlink');
  if (target.closest('[data-pp-photo-pick]')) openPicker(zone);
  else if (target.closest('[data-pp-photo-shoot]')) zone.querySelector<HTMLInputElement>('[data-pp-photo-camera]')!.click();
  else if (removed !== null) {
    pickedIn(zone).splice(removed, 1);
    render(zone);
  } else if (unlinked !== null) move(zone, zoneOf(document, 'common'), unlinked);
}

/** 제품 카드를 빼면 그 카드에 고른 사진을 공통 실측 사진으로 돌린다. 하나 남은 카드는 빠지지 않으므로 그대로 둔다. */
function keepPhotos(event: MouseEvent): void {
  const zone = zoneOf((event.target as Element).closest('[data-pp-remove-item]')?.closest('.pp-item'), 'item');
  const common = zoneOf(document, 'common');
  if (!zone || !common || !pickedIn(zone).length || cards().length <= 1) return;
  pickedIn(common).push(...pickedIn(zone).splice(0));
  render(common);
}

function onChange(event: Event): void {
  const target = event.target as Element;
  const zone = zoneAt(target);
  if (!zone) return;
  if (target.matches('[data-pp-photo-input], [data-pp-photo-album], [data-pp-photo-camera]')) {
    const input = target as HTMLInputElement;
    add(zone, input.files ?? []);
    input.value = ''; // 같은 파일을 다시 골라도 change 가 일어나게
  } else if (target.matches('[data-pp-photo-link]')) {
    const { value } = target as HTMLSelectElement;
    if (value !== '') move(zone, zoneOf(cards()[Number(value)], 'item'), indexAt(target, 'data-pp-photo-link')!);
  }
}

function onPaste(event: ClipboardEvent): void {
  const files = event.clipboardData?.files;
  if (!files?.length) return;
  const zone = pasteTarget(event.target);
  if (!zone) return;
  event.preventDefault();
  add(zone, files);
}

/** 칸 밖에 떨어뜨린 파일은 브라우저가 열어 버려 쓰던 주문이 사라진다. 그래서 화면 어디서든 막는다. */
function onDrag(event: DragEvent): void {
  if (!event.dataTransfer?.types.includes('Files')) return;
  event.preventDefault();
  const zone = zoneAt(event.target as Element);
  const isDrop = event.type === 'drop';
  document.querySelectorAll('.pp-drop--over').forEach((lit) => {
    if (lit !== zone || isDrop) lit.classList.remove('pp-drop--over');
  });
  if (isDrop && zone) add(zone, event.dataTransfer.files);
  else zone?.classList.add('pp-drop--over');
}

function onFocus({ target }: FocusEvent): void {
  if (target instanceof HTMLSelectElement && target.matches('[data-pp-photo-link]')) fillLinks(target);
}

/** 화면마다 한 번만 부른다. 제품 카드는 나중에도 생기므로 문서에서 한꺼번에 듣는다. */
export function bindPhotos(): void {
  document.addEventListener('click', onClick);
  document.addEventListener('click', keepPhotos, true); // 카드가 지워지기 전에 사진을 꺼낸다
  document.addEventListener('change', onChange);
  document.addEventListener('paste', onPaste);
  document.addEventListener('dragover', onDrag);
  document.addEventListener('drop', onDrag);
  document.addEventListener('focusin', onFocus);
}
