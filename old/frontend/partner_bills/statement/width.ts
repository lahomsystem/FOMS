/** 가로 고치기. 자로 세는 줄에 배지와 자 아이콘을 붙이고, 펼친 줄 아래에는 고치는 칸을 단다. */
import { el } from '../lib/dom';
import { icon } from './icon';
import { won, type Page } from './page';
import type { Line } from './types';
import { widthPanel } from './width-panel';

/** 펼친 줄. 다시 그려도 열린 채로 둔다. */
const open = new Set<string>();

/** 펼친 줄이면 아래에 붙일 줄을 돌려준다. */
export function decorate(page: Page, line: Line, specTd: HTMLElement, qtyTd: HTMLElement): HTMLElement | null {
  const minus = Number(line.width_minus || 0);
  if (minus) {
    const badge = specTd.appendChild(el('span', 'foms-pse__badge', '가로 −' + won(minus)));
    if (line.width_reason) badge.title = line.width_reason;
  }
  if (page.stmt.status !== 'DRAFT' || !canAdjust(line)) return null;
  qtyTd.appendChild(icon('ruler', '가로 고치기', function () {
    if (!open.delete(line.ref)) open.add(line.ref);
    page.draw();
  }, !!minus));
  return open.has(line.ref) ? widthPanel(page, line, drawingWidth(line)) : null;
}

function canAdjust(line: Line): boolean {
  return line.unit === '자' && line.source !== 'custom' && (line.width != null || /^가로 /.test(line.basis || ''));
}

/** 도면 가로. 폭 칸이 없던 때의 줄은 근거 글 맨 앞 "가로 3,420 ÷ 300" 에서 읽는다(서버와 같은 규칙). */
function drawingWidth(line: Line): number | null {
  if (line.width != null) return Number(line.width);
  const m = /^가로 ([\d,]+)/.exec(line.basis || '');
  return m && m[1] ? Number(m[1].replace(/,/g, '')) : null;
}
