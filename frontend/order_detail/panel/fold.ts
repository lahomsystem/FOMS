/** 목록에서 주문을 펼치면 상세를 채우고 제목이 보이는 자리로 옮긴다. */

type PageWithDetail = { loadOrderDetail(orderId: number): unknown };

const FOLD_ID = 'order-detail-collapse-';

/** 위쪽 메뉴에 제목이 가리지 않게 맞춘다. */
function scrollToTitle(fold: HTMLElement): void {
  const nav = document.querySelector<HTMLElement>('nav.navbar');
  const navHeight = nav ? nav.offsetHeight : 56;
  const title = fold.querySelector('.erp-order-detail-title') || fold;
  const top = window.scrollY + title.getBoundingClientRect().top - navHeight - 8;
  window.scrollTo({ top: Math.max(0, top), behavior: 'auto' });
}

export function wireDetailFolds(): void {
  document.querySelectorAll<HTMLElement>(`.collapse[id^="${FOLD_ID}"]`).forEach((fold) => {
    // 다 펼쳐지기를 기다리지 않고 펼치기 시작할 때 채운다.
    fold.addEventListener('show.bs.collapse', () => {
      // 지도 화면이 이 이름을 제 것으로 바꿔 두기도 하므로 펼칠 때마다 창에 걸린 것을 부른다.
      (window as unknown as PageWithDetail).loadOrderDetail(parseInt(fold.id.replace(FOLD_ID, ''), 10));
    });
    fold.addEventListener('shown.bs.collapse', () => {
      scrollToTitle(fold);
      // 그사이 상세가 채워져 자리가 밀리므로 한 번 더 맞춘다.
      setTimeout(() => scrollToTitle(fold), 120);
    });
  });
}
