/** 추천 창과 지도 창을 화면이 바뀌어도 남는 자리로 옮긴다. */
import { shared } from './shared';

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
  shared.moved.add(fresh);
}

export function moveModalsOut(): void {
  const main = document.getElementById('main-content');
  if (!main) return;
  moveOut(main, RECOMMEND, true);
  moveOut(main, MAP, false);
}

/**
 * 다른 화면으로 갔으면 옮겨 둔 창을 치운다. 남겨 두면 스위치를 옛 코드로 돌린 뒤 이 탭으로 돌아왔을 때
 * 이름이 같은 창이 둘이 되어, 옛 코드가 채우지 않은 빈 창이 열린다. 하나라도 열려 있으면 둘 다 남긴다.
 * 열린 추천 창의 [지도] 단추가 지도 창을 연다.
 */
export function dropMovedModals(): void {
  if (document.querySelector('.erp-dashboard-shipment')) return;
  const { moved } = shared;
  if ([...moved].some((modal) => modal.classList.contains('show'))) return;
  for (const modal of moved) modal.remove();
  moved.clear();
}

export function recommendModal(): HTMLElement | null {
  return document.getElementById(RECOMMEND);
}

export function mapModal(): HTMLElement | null {
  return document.getElementById(MAP);
}
