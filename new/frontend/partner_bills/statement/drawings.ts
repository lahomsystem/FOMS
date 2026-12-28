/** 확정 도면. 고른 도면에 묶인 제품만 오른쪽에 보이게 한다. */
import { el, part } from '../lib/dom';
import { drawGroups } from './groups';
import type { Page } from './page';
import type { Drawing, Statement } from './types';
import { linked } from './scope';

export function drawDrawings(page: Page): void {
  const list = page.stmt.drawings || [];
  const big = part(page.root, '[data-pse-dbig]');
  const strip = part(page.root, '[data-pse-drawings]');
  if (page.bigAt >= list.length) page.bigAt = 0;
  if (page.pick >= list.length) page.pick = list.length ? 0 : -1;
  big.textContent = '';
  strip.textContent = '';
  part(page.root, '[data-pse-dcount]').textContent = list.length > 1 ? (page.bigAt + 1) + ' / ' + list.length : '';
  const shown = list[page.bigAt];
  if (!shown) {
    big.appendChild(el('p', 'small text-muted mb-0', '도면 파일이 없습니다.'));
    return;
  }
  big.appendChild(bigPicture(shown));
  if (list.length < 2 && page.stmt.groups.length < 2) return;
  strip.appendChild(thumb(page, -1));
  list.forEach(function (d, i) { strip.appendChild(thumb(page, i, d)); });
}

function bigPicture(d: Drawing): HTMLElement {
  const a = el('a', 'foms-pse__dbig');
  a.href = d.url;
  a.target = '_blank';
  a.rel = 'noopener';
  if (d.is_image) {
    const img = a.appendChild(el('img'));
    img.src = d.url;
    img.alt = d.name;
  }
  a.appendChild(el('span', 'small text-muted', d.name + ' · 누르면 원본'));
  return a;
}

/** 띠의 한 칸. 도면을 주지 않으면 '전체' 칸이다. */
function thumb(page: Page, i: number, d?: Drawing): HTMLElement {
  const b = el('button', 'foms-pse__dthumb' + (i === page.pick ? ' is-on' : ''));
  b.type = 'button';
  b.setAttribute('aria-pressed', String(i === page.pick));
  b.appendChild(thumbFace(d));
  b.appendChild(el('span', null, thumbText(page.stmt, d)));
  b.title = d ? d.name : '모든 제품 보기';
  b.addEventListener('click', function () {
    page.pick = i;
    if (d) page.bigAt = i;
    drawDrawings(page);
    drawGroups(page);
  });
  return b;
}

function thumbFace(d?: Drawing): HTMLElement {
  if (!d || !d.is_image) return el('b', null, d ? '파일' : '전체');
  const img = el('img');
  img.src = d.thumb_url || d.url; // 칸이 작아 작은 그림이면 된다
  img.alt = '';
  img.loading = 'lazy';
  return img;
}

function thumbText(stmt: Statement, d?: Drawing): string {
  if (!d) return '제품 ' + stmt.groups.length + '개';
  return [d.no + '번'].concat(linked(stmt, d).map(function (g) { return g.title; })).join(' · ');
}
