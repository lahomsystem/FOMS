/** 미리 보기 창 위에 공용 크게 보기 창을 띄우고, 닫히면 미리 보기 창을 원래대로 돌려놓는다. */
import type { GivenFile } from '../viewer/files';

export interface FullscreenRequest {
  files: (GivenFile | null | undefined)[];
  index?: number;
  modalEl?: Element | null;
  returnFocus?: HTMLElement | null;
}

/** 크게 보기 창이 떠 있는 동안만 있다. 부르면 듣던 것을 떼고 미리 보기 창을 되살린다. */
let endSession: (() => void) | null = null;

export const isFullscreenOpen = (): boolean => endSession !== null;

function isViewerOpen(root: HTMLElement): boolean {
  return root.style.display !== 'none' && root.getAttribute('aria-hidden') !== 'true';
}

/** 열 수 없는 파일을 뺀다. 앞에서 빠진 것이 있어도 누른 사진에서 시작하도록 번호를 다시 센다. */
function openable({ files, index }: FullscreenRequest): { files: GivenFile[]; index: number } {
  if (!Array.isArray(files)) return { files: [], index: 0 };
  const wanted = typeof index === 'number' && index >= 0 ? index : 0;
  const kept = files.flatMap((file, at) => (
    file && (file.view_url || file.url || file.download_url || file.key) ? [{ file, at }] : []
  ));
  return { files: kept.map(({ file }) => file), index: Math.max(0, kept.findIndex(({ at }) => at === wanted)) };
}

/** 크게 보기 창이 닫히며 푼 화면 잠금과 포커스를 미리 보기 창에 돌려준다. 이미 닫힌 창이면 화면이 잠긴 채 남으니 두고 간다. */
function giveBack({ modalEl, returnFocus }: FullscreenRequest): void {
  if (!modalEl || !document.contains(modalEl) || !modalEl.classList.contains('show')) return;
  document.body.style.overflow = 'hidden';
  if (returnFocus && document.contains(returnFocus)) returnFocus.focus({ preventScroll: true });
}

function startSession(root: HTMLElement, request: FullscreenRequest): void {
  const onKeydown = (event: KeyboardEvent): void => {
    if (event.key !== 'Escape' || !isViewerOpen(root)) return;
    // 뒤에 있는 미리 보기 창까지 함께 닫히지 않게 먼저 받아서 크게 보기 창만 닫는다.
    event.stopPropagation();
    const viewer = window.GlobalImageViewer;
    if (typeof viewer?.close !== 'function') return;
    viewer.close();
    endSession?.();
  };
  // 미리 보기 창이 크게 보기 창의 단추로 간 포커스를 되가져가지 못하게 한다.
  const onFocusin = (event: FocusEvent): void => {
    if (event.target && root.contains(event.target as Node)) event.stopPropagation();
  };
  // 크게 보기 창은 닫힌 것을 알려 주지 않아 속성이 바뀌는 것을 지켜본다.
  const observer = new MutationObserver(() => { if (!isViewerOpen(root)) endSession?.(); });

  document.addEventListener('keydown', onKeydown, true);
  document.addEventListener('focusin', onFocusin, true);
  observer.observe(root, { attributes: true, attributeFilter: ['style', 'aria-hidden'] });
  endSession = () => {
    endSession = null;
    document.removeEventListener('keydown', onKeydown, true);
    document.removeEventListener('focusin', onFocusin, true);
    observer.disconnect();
    giveBack(request);
  };
}

/** 크게 보기 창이 정말 떴을 때만 true. 아니면 부른 쪽이 제자리에서 확대한다. */
export function openAttachmentPreviewFullscreen(request: FullscreenRequest | null): boolean {
  const viewer = window.GlobalImageViewer;
  const root = document.getElementById('global-image-viewer');
  if (!request || typeof viewer?.open !== 'function' || !root) return false;
  const { files, index } = openable(request);
  if (!files.length) return false;
  endSession?.();
  const modalEl = request.modalEl || document.querySelector('.modal.show');
  try {
    viewer.open(files, index);
  } catch {
    return false;
  }
  if (!isViewerOpen(root)) return false;
  startSession(root, { ...request, modalEl });
  return true;
}
