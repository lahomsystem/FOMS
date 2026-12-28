/** 차트 위에 뜨는 말풍선. 화면 하나에 상자 하나를 돌려 쓴다. */

import { fill, find, make, withStyle } from '../lib/dom';
import { besidePointer } from '../lib/pointer';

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

function tipLine(row: TipRow): HTMLElement {
  const line = make('div', 's-tt-row');
  if (row.color) line.append(withStyle(make('i', 's-tt-key'), { '--s-key-color': row.color }));
  line.append(make('span', 's-tt-val', row.value));
  if (row.label) line.append(make('span', 's-tt-lbl', row.label));
  return line;
}

export function createTooltip(root: HTMLElement): Tooltip {
  const box = find(root, '#foms-settle-tooltip');
  return {
    show(x, y, title, rows) {
      if (!box) return;
      fill(box, make('div', 's-tt-title', title), ...rows.map(tipLine));
      box.classList.add('s-on');
      const { left, top } = besidePointer(box, x, y);
      withStyle(box, { '--s-tt-x': left, '--s-tt-y': top });
    },
    hide() {
      box?.classList.remove('s-on');
    },
  };
}
