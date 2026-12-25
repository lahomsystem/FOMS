/**
 * 팀 기본 메뉴 화면. 고르는 대로 개수를 고쳐 쓰고, 처음 값으로 되돌린다.
 *
 * 저장은 팀 상자마다 따로 있는 양식이 한다. 처음 값으로 되돌려도 저장을 누르기 전에는 서버에 아무것도 보내지 않는다.
 */

/** 화면 하나에 동작을 단다. */
export function startTeamMenus(root: HTMLElement): void {
  root.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.matches('[data-team-menu-item]')) {
      afterPick(boxOf(event.target));
    }
  });
  root.addEventListener('click', (event) => {
    const button =
      event.target instanceof Element ? event.target.closest('[data-team-menu-first]') : null;
    const box = button && boxOf(button);
    if (!box) return;
    pickFirst(box);
    afterPick(box);
  });
  tidyAddress(root);
}

function boxOf(element: Element): HTMLElement | null {
  return element.closest<HTMLElement>('[data-team-menu-box]');
}

function itemsOf(box: HTMLElement): HTMLInputElement[] {
  return [...box.querySelectorAll<HTMLInputElement>('[data-team-menu-item]')];
}

/** 시공팀이 열 수 없는 줄은 막혀 있으니 건드리지 않는다. */
function pickFirst(box: HTMLElement): void {
  const first = readFirstIds(box);
  for (const item of itemsOf(box)) {
    if (!item.disabled) item.checked = first.includes(item.value);
  }
}

function readFirstIds(box: HTMLElement): unknown[] {
  try {
    const ids: unknown = JSON.parse(box.dataset.firstIds ?? '');
    return Array.isArray(ids) ? ids : [];
  } catch (error) {
    console.error('팀 메뉴의 처음 값을 읽지 못했습니다', error);
    return [];
  }
}

/** 고른 개수를 다시 쓰고, 앞서 저장했을 때의 안내를 지운다. */
function afterPick(box: HTMLElement | null): void {
  if (!box) return;
  const picked = itemsOf(box).filter((item) => item.checked).length;
  const count = box.querySelector('[data-team-menu-count]');
  if (count) count.textContent = `${box.dataset.total}개 중 ${picked}개 보임`;
  const alert = box.querySelector('[data-team-menu-alert]');
  if (alert) alert.textContent = '';
}

/** 저장한 뒤의 주소를 화면 주소로 바꾼다. 새로 고쳐도 안내가 또 뜨거나 다시 보낼지 묻지 않는다. */
function tidyAddress(root: HTMLElement): void {
  const page = root.dataset.pageUrl;
  if (!page || (location.pathname === page && !location.search)) return;
  history.replaceState(null, '', page + location.hash);
}
