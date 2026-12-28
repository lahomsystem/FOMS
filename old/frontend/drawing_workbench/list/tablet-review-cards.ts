/** 태블릿 작업실의 카드와 관리 시트에서 볼 도면을 읽고, 다음에 볼 카드를 고른다. */
import { gallery } from './tablet-gallery-screen';

/** 서버가 카드에 적어 둔 도면 한 장. */
export interface DrawingFile {
  key?: string;
  storage_key?: string;
  view_url?: string;
  download_url?: string;
  filename?: string;
}

export const MARKER = '[data-foms-drawing-viewer]';
export const FILES_NAME = 'data-foms-drawing-files';
const FILES = `[${FILES_NAME}]`;
const STATUS_NAME = 'data-foms-drawing-status';

export function statusOf(card: Element): string | null {
  return card.getAttribute(STATUS_NAME);
}

/** 카드의 도면들. 글자가 깨져 읽지 못하면 없는 것으로 본다. */
export function filesOf(thumb: Element): DrawingFile[] {
  try {
    const files = JSON.parse(thumb.getAttribute(FILES_NAME) || '[]') as unknown;
    return Array.isArray(files) ? files as DrawingFile[] : [];
  } catch (error) {
    console.warn('[foms-drawing-review] 도면 파일 목록 파싱 실패 — 뷰어 생략', error);
    return [];
  }
}

/** 관리 시트에서 누른 그림과 나란히 있는 그림들, 그리고 누른 것이 몇째인지. */
export function stripOf(image: Element): { files: DrawingFile[]; index: number } {
  const strip = image.closest('.foms-drawing-sheet__strip');
  const images = strip ? Array.from(strip.querySelectorAll(`${MARKER}[data-view-url]`)) : [image];
  const viewable = images.filter((each) => each.getAttribute('data-view-url'));
  const files = viewable.map((each) => {
    const url = each.getAttribute('data-view-url')!;
    return { view_url: url, download_url: url, filename: each.getAttribute('data-filename') || '도면' };
  });
  return { files, index: Math.max(viewable.indexOf(image), 0) };
}

/** 이 목록에서 고객컨펌을 기다리는 카드. 볼 그림이 없는 카드는 열 수 없으므로 뺀다. */
export function waitingCards(): Element[] {
  const cards = gallery()?.querySelectorAll(`[${STATUS_NAME}="TRANSFERRED"][data-order-id]`) ?? [];
  return Array.from(cards).filter((card) => card.querySelector(FILES));
}

/** 이 카드 다음에 볼 카드. 뒤에 없으면 앞에서 찾는다. 카드를 빼거나 상태를 바꾸기 전에 불러야 차례가 맞는다. */
export function nextWaiting(card: Element): Element | null {
  const others = waitingCards().filter((each) => each !== card);
  const isAfter = (each: Element): boolean => Boolean(card.compareDocumentPosition(each) & Node.DOCUMENT_POSITION_FOLLOWING);
  return others.find(isAfter) ?? others[0] ?? null;
}

export function thumbOf(card: Element): Element {
  return card.querySelector(FILES)!;
}

/** 돌려보낸 카드는 목록에 남아 도면팀이 할 일이 된다. */
export function markReturned(card: Element): void {
  card.setAttribute(STATUS_NAME, 'RETURNED');
  const top = card.querySelector('.foms-drawing-gallery-card__top');
  if (!top || top.querySelector('.foms-drawing-gallery-chip.is-urgent')) return;
  const chip = document.createElement('span');
  chip.className = 'foms-drawing-gallery-chip is-urgent';
  chip.textContent = '수정 요청';
  top.prepend(chip);
}
