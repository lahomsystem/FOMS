/** 제품별 탭의 풍선 도움말. 상자 하나를 돌려 쓴다. */

import { make, uiZoom, withStyle } from '../lib/dom';

export interface TipRow { label: string; value: string; color?: string }
export interface TipContent { title: string; rows: readonly TipRow[] }
/** 풍선말을 붙일 수 있는 요소. HTML 요소와 SVG 도형이 모두 여기에 든다. */
type Hoverable = GlobalEventHandlers & Pick<Element, 'getBoundingClientRect'>;

export interface Tip {
  /** 마우스 옆에 띄운다. 화면 밖으로 나가면 반대쪽으로 뒤집는다. */
  show: (x: number, y: number, content: TipContent) => void;
  hide: () => void;
  /** 요소에 마우스를 올리거나 자판으로 글자 커서를 옮기면 뜨게 한다. */
  bind: (node: Hoverable, content: () => TipContent) => void;
}

function tipLine(row: TipRow): HTMLElement {
  const key = make('i', 's-tt-key');
  if (row.color) withStyle(key, { '--s-key-color': row.color });
  return make('div', 's-tt-row', [key, make('span', 's-tt-lbl', row.label), make('span', 's-tt-val', row.value)]);
}

function place(box: HTMLElement, x: number, y: number): void {
  // 마우스 좌표와 창 높이는 보이는 크기이고 나머지는 배율을 곱하기 전 크기라, 보이는 크기로 맞춰 셈한다.
  const zoom = uiZoom();
  const width = box.offsetWidth * zoom;
  const height = box.offsetHeight * zoom;
  const left = x + 14 + width > document.documentElement.clientWidth * zoom - 8
    ? Math.max(8, x - width - 14) : x + 14;
  const top = y + 14 + height > window.innerHeight - 8 ? Math.max(8, y - height - 14) : y + 14;
  withStyle(box, { '--s-tt-x': `${left / zoom}px`, '--s-tt-y': `${top / zoom}px` });
}

export function createTip(box: HTMLElement | null): Tip {
  const show: Tip['show'] = (x, y, content) => {
    if (!box) return;
    box.replaceChildren(make('div', 's-tt-title', content.title), ...content.rows.map(tipLine));
    box.classList.add('s-on');
    place(box, x, y);
  };
  const hide = (): void => {
    box?.classList.remove('s-on');
  };
  const bind: Tip['bind'] = (node, content) => {
    node.addEventListener('pointermove', (event) => show(event.clientX, event.clientY, content()));
    node.addEventListener('pointerleave', hide);
    node.addEventListener('focus', () => {
      const area = node.getBoundingClientRect();
      show(area.left + area.width / 2, area.top + area.height / 2, content());
    });
    node.addEventListener('blur', hide);
  };
  return { show, hide, bind };
}
