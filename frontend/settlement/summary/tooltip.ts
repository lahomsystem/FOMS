/** 차트 위에 뜨는 풍선말. 화면 하나에 상자 하나를 돌려 쓴다. */

import { find, make, uiZoom, withStyle } from '../lib/dom';

export interface TipRow {
  value: string;
  label?: string;
  color?: string;
}

export interface Tooltip {
  /** 화면 좌표 옆에 띄운다. 화면 밖으로 나가면 반대쪽으로 뒤집는다. */
  show: (x: number, y: number, title: string, rows: readonly TipRow[]) => void;
  hide: () => void;
}

const EDGE = 8;

function tipLine(row: TipRow): HTMLElement {
  const line = make('div', 's-tt-row');
  if (row.color) line.append(withStyle(make('i', 's-tt-key'), { '--s-key-color': row.color }));
  line.append(make('span', 's-tt-val', row.value));
  if (row.label) line.append(make('span', 's-tt-lbl', row.label));
  return line;
}

function place(box: HTMLElement, x: number, y: number): void {
  const { width, height } = box.getBoundingClientRect();
  const left = x + 14 + width > window.innerWidth - EDGE ? x - width - 12 : x + 14;
  const top = y + 16 + height > window.innerHeight - EDGE ? y - height - 12 : y + 16;
  withStyle(box, {
    '--s-tt-x': `${Math.max(4, left) / uiZoom()}px`,
    '--s-tt-y': `${Math.max(4, top) / uiZoom()}px`,
  });
}

export function createTooltip(root: HTMLElement): Tooltip {
  const box = find(root, '#foms-settle-tooltip');
  return {
    show(x, y, title, rows) {
      if (!box) return;
      box.replaceChildren(make('div', 's-tt-title', title), ...rows.map(tipLine));
      box.classList.add('s-on');
      place(box, x, y);
    },
    hide() {
      box?.classList.remove('s-on');
    },
  };
}
