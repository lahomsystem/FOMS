/** 내역 창과 표 머리를 화면 위쪽에 붙어 있는 줄 바로 밑에 맞춘다. */

import type { Tab } from '../state';

/** 위쪽에 붙는 줄로 볼 가장 낮은 자리. 이보다 아래에서 시작하는 줄은 표 머리를 가리지 않는다. */
const LOWEST_BAR_TOP = 240;

const zoomOf = (node: HTMLElement): number => parseFloat(window.getComputedStyle(node).zoom) || 1;

/** 지금 화면에 보이는, 스크롤해도 붙어 있는 머리줄과 메뉴 줄의 자리. */
function stuckBars(): DOMRect[] {
  return Array.from(document.querySelectorAll('header, .navbar, nav'))
    .filter((bar) => ['fixed', 'sticky'].includes(window.getComputedStyle(bar).position))
    .map((bar) => bar.getBoundingClientRect())
    .filter(({ height, bottom }) => height > 0 && bottom > 0);
}

const lowestBottom = (bars: readonly DOMRect[]): number => Math.max(0, ...bars.map(({ bottom }) => bottom));

/** 창도 화면 배율을 함께 타므로, 화면에서 잰 자리를 배율로 나누어 적는다. */
export function placeTop({ root }: Tab): void {
  const zoom = zoomOf(document.documentElement) * zoomOf(document.body);
  const bars = stuckBars();
  const write = (name: string, bottom: number) => root.style.setProperty(name, `${Math.round(bottom / zoom)}px`);
  write('--s-ip-top', lowestBottom(bars.filter(({ top }) => top <= 1)));
  write('--s-ip-stick', lowestBottom(bars.filter(({ top }) => top <= LOWEST_BAR_TOP)));
}

/** 줄은 스크롤하면 붙고 떨어지므로 스크롤과 창 크기가 바뀔 때마다 다시 맞춘다. 한 프레임에 한 번만 한다. */
export function keepPlace(tab: Tab): void {
  let queued = false;
  const placeSoon = () => {
    if (queued) return;
    queued = true;
    window.requestAnimationFrame(() => {
      queued = false;
      placeTop(tab);
    });
  };
  window.addEventListener('scroll', placeSoon, { passive: true });
  window.addEventListener('resize', placeSoon);
  tab.stops.push(() => {
    window.removeEventListener('scroll', placeSoon);
    window.removeEventListener('resize', placeSoon);
  });
}
