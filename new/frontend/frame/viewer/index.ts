/** 사진 크게 보기 창을 내놓는다. 화면들은 모두 `GlobalImageViewer` 라는 이름으로 부른다. */
import { offer } from '../../shell/hub';
import { placeArrows } from './arrows';
import type { GivenFile } from './files';
import { close, open } from './open';
import { listenForMouse, listenOnImage } from './pan-zoom';
import { showNext, showPrevious } from './show';
import { findParts, isOpen, shown } from './state';
import { keepThumbnailsLasting } from './thumbnails';
import { listenForTouch } from './touch';

function onKey(event: KeyboardEvent): void {
  if (!isOpen()) return;
  if (event.key === 'Escape') close();
  if (event.key === 'ArrowLeft') showPrevious();
  if (event.key === 'ArrowRight') showNext();
}

function init(): void {
  const parts = findParts();
  if (!parts) return;
  const { root, stage, image } = parts;
  parts.close.addEventListener('click', close);
  parts.backdrop.addEventListener('click', close);
  parts.prev.addEventListener('click', showPrevious);
  parts.next.addEventListener('click', showNext);
  root.addEventListener('mousemove', () => root.classList.add('nav-visible'));
  root.addEventListener('mouseleave', () => root.classList.remove('nav-visible'));
  stage.addEventListener('click', (event) => {
    if (event.target === stage) close();
  });
  image.addEventListener('load', placeArrows);
  listenOnImage(image);
  listenForMouse();
  listenForTouch();
  document.addEventListener('keydown', onKey);
  window.addEventListener('resize', () => {
    if (isOpen()) requestAnimationFrame(placeArrows);
  });
}

const viewer = {
  init,
  open(files: ArrayLike<GivenFile> | null | undefined, startIndex?: number): void {
    init();
    open(files, startIndex);
  },
  close,
  getIndex: (): number => shown.index,
};

/** 휴대폰과 터치 태블릿에서는 사진을 모두 이 창으로 본다. */
const opensOnThisDevice = (): boolean => window.matchMedia('(max-width: 991.98px), (pointer: coarse)').matches;

offer('GlobalImageViewer', viewer, { forOldScripts: true });
offer('fomsIsMobileImageViewer', opensOnThisDevice, { forOldScripts: true });
offer('erpReplaceThumbnailsWithPresigned', keepThumbnailsLasting, { forOldScripts: true });

document.addEventListener('DOMContentLoaded', () => {
  init();
  keepThumbnailsLasting(document);
});
