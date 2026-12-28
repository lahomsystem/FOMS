/** 사진을 한 장씩 넘겨 보는 창. 묶음마다 처음 열 때 하나씩 만든다. */
import { html, setHtml } from '../../shell/html';
import { enableSwipe, enableZoom } from './lightbox-gestures';
import { newView, resetTransform, rotate } from './lightbox-view';

const OPEN_CLASS = 'foms-lightbox-open';

/** 움직임을 줄이라고 해 둔 기기에서는 밀어서 넘기지 않는다. */
const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const INSIDE = html`
  <button type="button" class="foms-lightbox__close" aria-label="닫기">&times;</button>
  <button type="button" class="foms-lightbox__nav foms-lightbox__nav--prev" aria-label="이전">&lsaquo;</button>
  <button type="button" class="foms-lightbox__nav foms-lightbox__nav--next" aria-label="다음">&rsaquo;</button>
  <div class="foms-lightbox__stage"><img class="foms-lightbox__img" alt="" draggable="false"></div>
  <div class="foms-lightbox__toolbar">
    <button type="button" class="foms-lightbox__btn" data-action="rotate" aria-label="회전">↻</button>
    <a class="foms-lightbox__btn" data-action="download" download aria-label="다운로드">↓</a>
  </div>`;

export interface PhotoWindow {
  show(address: string): void;
  downloadFrom(address: string): void;
}

export function makeWindow(turn: (step: 1 | -1) => void): PhotoWindow {
  const shell = document.createElement('div');
  shell.className = 'foms-lightbox';
  shell.hidden = true;
  setHtml(shell, INSIDE);
  document.body.appendChild(shell);

  const part = <T extends HTMLElement>(selector: string): T => shell.querySelector<T>(selector)!;
  const img = part<HTMLImageElement>('.foms-lightbox__img');
  const download = part<HTMLAnchorElement>('[data-action="download"]');
  const view = newView(part('.foms-lightbox__stage'), img);

  const close = (): void => {
    shell.hidden = true;
    document.documentElement.classList.remove(OPEN_CLASS);
  };
  const keys: Record<string, () => void> = { Escape: close, ArrowLeft: () => turn(-1), ArrowRight: () => turn(1) };

  part('.foms-lightbox__close').addEventListener('click', close);
  part('.foms-lightbox__nav--prev').addEventListener('click', () => turn(-1));
  part('.foms-lightbox__nav--next').addEventListener('click', () => turn(1));
  part('[data-action="rotate"]').addEventListener('click', () => rotate(view));
  shell.addEventListener('click', (event) => { if (event.target === shell) close(); });
  enableZoom(view, () => Boolean(shell.hidden));
  if (!REDUCED) enableSwipe(view, turn);
  document.addEventListener('keydown', ({ key }) => { if (!shell.hidden) keys[key]?.(); });

  return {
    show(address) {
      img.src = address;
      download.href = address;
      resetTransform(view);
      shell.hidden = false;
      document.documentElement.classList.add(OPEN_CLASS);
    },
    downloadFrom(address) { download.href = address; },
  };
}
