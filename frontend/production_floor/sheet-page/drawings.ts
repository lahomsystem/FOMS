/** 작업 시트의 도면을 넘기고, 누르면 크게 연다. */

import type { Stop } from '../../shell/screen';
import { openBigPhotos } from '../../shell/shared-scripts';
import { listen } from '../common/while-shown';
import { attr } from '../lib/dom';
import { T } from '../lib/words';
import type { Sheet } from './sheet';

/** 서버가 글을 정해 준 도면은 그 글을, 아니면 몇째 장인지를 적는다. 품목 이름을 뒤에 붙인다. */
function captionOf(thumb: HTMLElement, at: number, count: number): string {
  const title = attr(thumb, 'data-foms-sheet-dwg-title');
  const place = attr(thumb, 'data-foms-sheet-dwg-cap')
    || T('도면 {i} / {n}', { i: parseInt(attr(thumb, 'data-foms-sheet-dwg-no'), 10) || at + 1, n: count });
  return title ? `${place} · ${title}` : place;
}

/** 분할시공 주문은 설명 줄 옆에 그 도면의 시공일('1/6 시공')을 적는다. 어느 제품의 도면인지 모르면 적지 않는다. */
function showRound({ round }: Sheet, thumb: HTMLElement): void {
  if (!round) return;
  const words = attr(thumb, 'data-foms-sheet-dwg-round-words');
  round.textContent = words;
  round.hidden = !words;
  round.classList.toggle('is-done', thumb.querySelector('.spl-t.is-done') !== null);
}

/** 끝에서 더 넘기면 처음으로 돌아간다. */
export function showDrawing(sheet: Sheet, wanted: number): void {
  const { thumbs, picture, caption } = sheet;
  const count = thumbs.length;
  const at = ((wanted % count) + count) % count;
  const thumb = thumbs[at];
  if (!thumb || !picture) return;
  sheet.shown = at;
  picture.src = attr(thumb, 'data-foms-erp-attachment-view-url');
  picture.alt = attr(thumb, 'data-foms-erp-attachment-label');
  thumbs.forEach((other) => other.classList.toggle('is-on', other === thumb));
  if (caption) caption.textContent = captionOf(thumb, at, count);
  showRound(sheet, thumb);
}

export function openDrawing({ thumbs, shown }: Sheet): void {
  if (!thumbs.length) return;
  openBigPhotos(thumbs.map((thumb) => ({
    view_url: attr(thumb, 'data-foms-erp-attachment-view-url'),
    download_url: attr(thumb, 'data-foms-erp-attachment-download-url'),
    filename: attr(thumb, 'data-foms-erp-attachment-label') || T('도면'),
  })), shown);
}

/** 글을 적는 칸에서는 화살표가 글자 사이를 옮겨 다닌다. */
const isTyping = (target: EventTarget | null): boolean => target instanceof Element && target.matches('input, textarea, select');

/** 자판을 붙인 태블릿과 PC 에서는 좌우 화살표로도 넘긴다. */
export function turnWithArrows(sheet: Sheet): Stop[] {
  if (!sheet.thumbs.length || !sheet.picture) return [];
  return [listen(document, 'keydown', ({ key, target }: KeyboardEvent) => {
    if (!sheet.page.isConnected || isTyping(target)) return;
    if (key === 'ArrowLeft') showDrawing(sheet, sheet.shown - 1);
    if (key === 'ArrowRight') showDrawing(sheet, sheet.shown + 1);
  })];
}
