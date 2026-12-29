/** 도면 작은 그림을 누르면 그 주문의 도면을 화면 가득 넘겨 본다. */

function shown(link: HTMLAnchorElement): { view_url: string; download_url: string; filename: string } {
  const url = link.getAttribute('href') ?? '';
  return { view_url: url, download_url: url, filename: link.dataset.title || '도면' };
}

/** 뷰어가 없으면 아무것도 하지 않는다. 그러면 링크가 새 창에서 열린다. */
export function openDrawing(event: MouseEvent): void {
  const link = (event.target as Element).closest<HTMLAnchorElement>('[data-ip-draw]');
  const viewer = window.GlobalImageViewer;
  if (!link || typeof viewer?.open !== 'function') return;
  event.preventDefault();
  const links = [...(link.closest('[data-ip-draws]')?.querySelectorAll<HTMLAnchorElement>('[data-ip-draw]') ?? [])];
  viewer.open(links.map(shown), links.indexOf(link));
}
