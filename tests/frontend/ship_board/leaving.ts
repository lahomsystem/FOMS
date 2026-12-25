/** 화면을 떠나고 돌아오는 일. 셸은 본문을 새 글로 바꾼 뒤 알린다. */

function swapped(root: HTMLElement, markup: string): void {
  root.remove();
  document.body.insertAdjacentHTML('afterbegin', markup);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped', { detail: {} }));
}

/** 다른 탭으로 간다. 본문 밖에 남은 창과 서랍은 계속 눌려야 한다. */
export const goElsewhere = (root: HTMLElement): void => swapped(root, '<p id="elsewhere">다른 화면</p>');

/** 새 출고 화면이 들어온다. 앞 화면의 듣기가 남으면 한 번 누를 때 두 번 저장한다. */
export function comeBack(): void {
  const left = document.getElementById('elsewhere');
  if (!left) throw new Error('먼저 다른 화면으로 가야 합니다.');
  swapped(left, '<div class="erp-dashboard-shipment" id="next"></div>');
}
