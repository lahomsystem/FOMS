/** PC 표에서 화살표를 누르면 그 주문의 제품 정보를 줄 아래로 펼치고, 다시 누르면 접는다. */

/** 사진은 처음 펼칠 때 받는다. */
function loadPhotos(detail: HTMLElement): void {
  detail.querySelectorAll<HTMLImageElement>('img.lazy-detail-img[data-src]').forEach((photo) => {
    photo.src = photo.dataset.src ?? '';
    photo.removeAttribute('data-src');
  });
}

function toggle(arrow: HTMLElement): void {
  const detail = document.getElementById(`detail-${arrow.dataset.orderId}`);
  if (!detail) return;
  const willOpen = arrow.getAttribute('aria-expanded') !== 'true';
  detail.setAttribute('aria-hidden', String(!willOpen));
  arrow.setAttribute('aria-expanded', String(willOpen));
  arrow.classList.toggle('is-open', willOpen);
  if (willOpen) loadPhotos(detail);
}

export function bindArrows(root: HTMLElement): void {
  root.querySelectorAll<HTMLElement>('.history-chevron').forEach((arrow) => {
    arrow.addEventListener('click', (event) => {
      event.preventDefault();
      event.stopPropagation();
      toggle(arrow);
    });
  });
}
