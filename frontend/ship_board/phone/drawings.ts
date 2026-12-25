/** [도면 n장]을 누르면 그때 도면 미리보기를 받아 펼친다. */
import { setHtml } from '../../shell/html';
import { fetchPart } from './drawer';

declare global {
  interface Window {
    /** 미리보기를 큰 그림 보기에 묶는 공용 스크립트. */
    fomsMountErpAttachmentPreviewGalleries?: (box: Element) => void;
  }
}

export function toggleDrawings(button: HTMLElement): void {
  const box = button.closest('.ship-ph-sheet')?.querySelector<HTMLElement>('[data-ship-ph-drawings-box]');
  if (!box) return;
  const opens = button.getAttribute('aria-expanded') !== 'true';
  button.setAttribute('aria-expanded', String(opens));
  box.hidden = !opens;
  if (opens && box.dataset.loaded !== '1') void loadDrawings(button, box);
}

async function loadDrawings(button: HTMLElement, box: HTMLElement): Promise<void> {
  box.textContent = '도면을 불러오는 중이에요…';
  try {
    setHtml(box, await fetchPart(String(button.dataset.shipPhDrawings)));
    box.dataset.loaded = '1';
    if (typeof window.fomsMountErpAttachmentPreviewGalleries === 'function') window.fomsMountErpAttachmentPreviewGalleries(box);
  } catch (error) {
    console.error('휴대폰 출고 도면을 불러오지 못했습니다.', error);
    box.textContent = '도면을 못 불러왔어요. 다시 눌러 보세요.';
    button.setAttribute('aria-expanded', 'false');
  }
}
