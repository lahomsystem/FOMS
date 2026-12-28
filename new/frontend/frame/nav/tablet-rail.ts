/**
 * 태블릿 왼쪽 메뉴 줄의 강조를 지금 주소에 맞춘다.
 * 메뉴 줄은 #main-content 밖에 있어 셸이 화면을 갈아 끼워도 다시 그려지지 않는다. 그래서 화면이 바뀔 때마다
 * 서버(foms.services.foms_split_view.resolve_tablet_rail_active_id)와 같이 가장 길게 맞는 앞 경로를 골라 다시 칠한다.
 */

type Page = Window & { __FOMS_TABLET_RAIL_NAV_BOUND?: boolean };

const page = window as unknown as Page;

const rail = document.querySelector('.foms-tablet-rail');

// 위 메뉴 묶음. 키가 낮은 화면이나 화면 크기를 110% 이상으로 키운 화면에서는 이 안에서만 굴린다.
const menu = rail && rail.querySelector<HTMLElement>('.foms-tablet-rail__menu');
// 메뉴 줄이 보이는지(폰 · PC 에서는 안 보인다)는 처음 한 번과 묶음 크기가 바뀔 때만 잰다. 화면을 바꿀 때마다 재면
// 막 들어온 새 화면을 통째로 다시 배치시켜 느려진다. 안 보이면 화면이 바뀌어도 굴리지 않는다.
let menuShown = false;

function onMenuResize(): void {
  menuShown = menu!.clientHeight > 0;
  revealActive();
}

/**
 * 강조 칸(.is-active)이 위 메뉴 묶음 밖에 숨어 있으면 그 칸이 막 다 보일 만큼만 묶음을 굴린다. 이미 다 보이면 건드리지
 * 않고, 문서나 메뉴 줄 전체는 굴리지 않는다. 잰 크기(rect)는 화면 크기 배율이 곱해진 값이라 배율 전 크기(offsetHeight)로
 * 나눠 굴림 값으로 바꾼다.
 */
function revealActive(): void {
  if (!menu || menu.scrollHeight <= menu.clientHeight) {
    return;
  }
  const item = menu.querySelector('.foms-tablet-rail__item.is-active');
  const box = menu.getBoundingClientRect();
  if (!item || !box.height || !menu.offsetHeight) {
    return;
  }
  const scale = box.height / menu.offsetHeight;
  const at = item.getBoundingClientRect();
  if (at.top < box.top - 0.5 || at.bottom - at.top > box.height) {
    menu.scrollTop = Math.floor(menu.scrollTop + (at.top - box.top) / scale);
  } else if (at.bottom > box.bottom + 0.5) {
    menu.scrollTop = Math.ceil(menu.scrollTop + (at.bottom - box.bottom) / scale);
  }
}

/** 맨 끝의 / 를 뗀다. 맨 위 "/" 는 그대로 둔다. */
function normalizePath(path: string): string {
  if (!path) {
    return '';
  }
  return path.length > 1 ? path.replace(/\/+$/, '') : path;
}

/** 경로 칸 단위로 앞이 같은지 본다. "/erp/ashley" 는 "/erp/as" 에 맞지 않는다. */
function isSegmentPrefix(current: string, base: string): boolean {
  return current === base || current.indexOf(base + '/') === 0;
}

function longestMatch(items: NodeListOf<HTMLAnchorElement>, current: string): Element | null {
  let best: Element | null = null;
  let bestLen = -1;
  for (let i = 0; i < items.length; i += 1) {
    // data-foms-rail-match 는 서버 판정과 같은 앞 경로다. 링크가 첫 화면을 가리켜도 그 아래 화면에서 강조된다.
    const base = normalizePath(items[i]!.getAttribute('data-foms-rail-match') || items[i]!.pathname || '');
    if (base && isSegmentPrefix(current, base) && base.length > bestLen) {
      bestLen = base.length;
      best = items[i]!;
    }
  }
  return best;
}

function syncActive(): void {
  const current = normalizePath(window.location.pathname);
  const items = rail!.querySelectorAll<HTMLAnchorElement>('.foms-tablet-rail__item');
  const best = longestMatch(items, current);
  for (let i = 0; i < items.length; i += 1) {
    const item = items[i]!;
    if (item === best) {
      item.classList.add('is-active');
      item.setAttribute('aria-current', 'page');
    } else {
      item.classList.remove('is-active');
      item.removeAttribute('aria-current');
    }
  }
  if (menuShown) {
    revealActive();
  }
}

function watchRail(): void {
  menuShown = !!menu && menu.clientHeight > 0;
  document.addEventListener('foms:erp-shell-fragment-swapped', syncActive);
  window.addEventListener('popstate', syncActive);
  // 처음 그릴 때(서버가 강조한 칸)와 묶음 높이가 바뀔 때(칸이 늘거나 화면 크기 · 방향이 바뀜) 다시 본다.
  revealActive();
  if (menu && window.ResizeObserver) {
    new window.ResizeObserver(onMenuResize).observe(menu);
  }
}

// 메뉴 줄이 없는 화면에는 나중에도 생기지 않으므로 아무것도 듣지 않는다.
if (!page.__FOMS_TABLET_RAIL_NAV_BOUND && rail) {
  page.__FOMS_TABLET_RAIL_NAV_BOUND = true;
  watchRail();
}

export {};
