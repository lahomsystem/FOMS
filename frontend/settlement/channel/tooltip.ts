/** 네이버 정산 탭의 말풍선. 요약 탭의 것은 감춘 탭 안에서 뜨므로 이 탭의 상자를 따로 둔다. */

import { fill, make, withStyle } from '../lib/dom';
import { besidePointer } from '../lib/pointer';

export interface TipLine {
  value: string;
  label?: string;
  color?: string;
  negative?: boolean;
}

function lineOf({ value, label, color, negative }: TipLine): HTMLElement {
  const line = make('div', 's-ch-tip-row');
  if (color) line.append(withStyle(make('i', 's-ch-tip-key'), { '--s-ch-key-color': color }));
  line.append(make('span', negative ? 's-ch-tip-val s-ch-neg' : 's-ch-tip-val', value));
  if (label) line.append(make('span', 's-ch-tip-lbl', label));
  return line;
}

export class Tip {
  private box: HTMLElement | null = null;

  constructor(private readonly root: HTMLElement) {}

  /** 화면 좌표 옆에 띄운다. 창 밖으로 나가면 반대쪽으로 넘긴다. */
  show(x: number, y: number, title: string, lines: readonly TipLine[]): void {
    const box = this.ownBox();
    fill(box, make('div', 's-ch-tip-title', title), ...lines.map(lineOf));
    box.classList.add('s-ch-on');
    const { left, top } = besidePointer(box, x, y);
    withStyle(box, { '--s-ch-tip-x': left, '--s-ch-tip-y': top });
  }

  hide(): void {
    this.box?.classList.remove('s-ch-on');
  }

  private ownBox(): HTMLElement {
    if (!this.box) {
      this.box = make('div', 's-ch-tip');
      this.box.setAttribute('aria-hidden', 'true');
      this.root.append(this.box);
    }
    return this.box;
  }
}
