/** 템플릿이 `data-dw-act` 로 적어 둔 일을 듣는다. */

/** 표시한 요소와 함께 부른다. */
export type Acts = Readonly<Record<string, ((element: HTMLElement) => void) | undefined>>;

/**
 * 표시한 요소는 모두 이 셋 가운데 하나에 들어 있다.
 *
 * 문서에서 듣지 않는다. 문서에는 같은 누르기 뒤에 도는 다른 스크립트(고친 도면 보내기 · 공장 고르기)가 있어, 여기의 일이 먼저 끝나야 한다.
 */
const PLACES = '.dw-legacy-detail, #dwTransferModal, #dwRevisionModal';

function listen(place: Element, type: 'click' | 'change', acts: Acts): void {
  place.addEventListener(type, ({ target }) => {
    const element = target instanceof Element ? target.closest<HTMLElement>('[data-dw-act]') : null;
    // 창이 본문 안에 들어 있어도 한 번만 한다.
    if (element?.closest(PLACES) === place) acts[element.dataset.dwAct ?? '']?.(element);
  });
}

export function startActs(clicks: Acts, changes: Acts): void {
  document.querySelectorAll(PLACES).forEach((place) => {
    listen(place, 'click', clicks);
    listen(place, 'change', changes);
  });
}
