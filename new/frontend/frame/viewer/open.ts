/** 창 열기와 닫기. */
import { type GivenFile, readFiles } from './files';
import { emptyPool } from './pool';
import { show, stopVideo } from './show';
import { hasViewer, parts, shown } from './state';

export function open(given: ArrayLike<GivenFile> | null | undefined, startIndex = 0): void {
  if (!given?.length) return;
  shown.files = readFiles(given);
  if (shown.files.length === 0) {
    window.alert('표시할 이미지가 없습니다.');
    return;
  }
  shown.index = Math.max(0, Math.min(shown.files.length - 1, startIndex));
  emptyPool();
  const { root } = parts();
  root.style.display = 'flex';
  root.classList.add('d-flex');
  root.setAttribute('aria-hidden', 'false');
  document.body.style.overflow = 'hidden';
  show();
}

export function close(): void {
  if (!hasViewer()) return;
  const { root, counter } = parts();
  root.style.display = 'none';
  root.classList.remove('d-flex');
  root.setAttribute('aria-hidden', 'true');
  document.body.style.overflow = '';
  shown.files = [];
  // 다른 화면이 창에 덧붙인 글과 단추가 다음 사진에 남지 않게 한다.
  document.querySelectorAll('#global-viewer-completion-extra, [data-viewer-extra]').forEach((extra) => extra.remove());
  stopVideo();
  emptyPool();
  counter.textContent = '';
}
