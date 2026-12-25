/** 추천 창과 지도 창을 화면이 바뀌어도 남는 자리로 옮긴다. */

const RECOMMEND = 'shipmentAsRecommendModal';
const MAP = 'scheduleMapModal';

/** 앞 화면에서 옮겨 둔 창. */
function keptOutside(main: HTMLElement, id: string): Element | undefined {
  return [...document.querySelectorAll(`#${id}`)].find((modal) => !main.contains(modal));
}

function moveOut(main: HTMLElement, id: string, keepOpen: boolean): void {
  const fresh = main.querySelector(`#${id}`);
  if (!fresh) return;
  const kept = keptOutside(main, id);
  if (keepOpen && kept?.classList.contains('show')) {
    // 넣고 나서 화면을 새로 받았다. 보고 있던 창을 빈 새 창으로 바꾸면 눈앞에서 사라진다.
    fresh.remove();
    return;
  }
  kept?.remove();
  document.body.appendChild(fresh);
}

export function moveModalsOut(): void {
  const main = document.getElementById('main-content');
  if (!main) return;
  moveOut(main, RECOMMEND, true);
  moveOut(main, MAP, false);
}

export function recommendModal(): HTMLElement | null {
  return document.getElementById(RECOMMEND);
}

export function mapModal(): HTMLElement | null {
  return document.getElementById(MAP);
}
