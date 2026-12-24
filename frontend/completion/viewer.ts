/** 사진 크게 보기 창: 열고 닫기, 사진 넘기기, 원본으로 바꿔 끼우기. */
import { setHtml } from '../shell/html';
import { pickPhotos } from './lib/photo-upload';
import { closeBigPhoto, isBigPhotoOpen, openBigPhotos } from '../shell/shared-scripts';
import type { PhotoKind, ViewerOrder } from './lib/types';
import { clearKeepMark, leaveViewerStep, pushViewerStep, repushViewerStep, takeOwnBack } from './lib/viewer-history';
import { shotsOf, viewerPanel, type Shot, type ViewerContent } from './lib/viewer-panel';

/** 중간 크기 그림은 긴 변이 640px 이다. 이보다 크면 서버가 원본을 대신 보낸 것이다. */
const LARGEST_MID = 700;

interface Viewer extends ViewerContent {
  box: HTMLElement;
  /** 다 받은 원본. 주소를 다시 넣으면 원본을 또 받으므로 그림 자체를 갖고 있다가 끼운다. */
  originals: Map<string, HTMLImageElement>;
  /** 미리 받아 둔 앞뒤 사진의 중간 크기. */
  preloaded: Map<string, HTMLImageElement>;
}

let viewer: Viewer | null = null;

export function openViewer(order: ViewerOrder | null, kind: PhotoKind, index: number): void {
  if (!order) return;
  removeBox();
  const shots = shotsOf(order, kind);
  const lastIndex = Math.max(shots.length - 1, 0);
  viewer = {
    order, kind, shots, box: addBox(), index: Math.min(Math.max(index || 0, 0), lastIndex),
    originals: new Map(), preloaded: new Map(),
  };
  paint(viewer);
  pushViewerStep();
  document.addEventListener('keydown', onKey, true);
  viewer.box.addEventListener('click', onClick);
}

function addBox(): HTMLElement {
  const box = document.createElement('div');
  box.className = 'foms-cmp foms-cmp-viewer';
  box.setAttribute('role', 'dialog');
  box.setAttribute('aria-modal', 'true');
  box.setAttribute('aria-label', '사진 크게 보기');
  box.innerHTML = '<div class="foms-cmp-viewer__panel"></div>';
  document.body.appendChild(box);
  return box;
}

/** 브라우저 기록은 건드리지 않는다. 창을 연 채 다른 집을 열면 그 기록을 그대로 다시 쓴다. */
function removeBox(): void {
  if (!viewer) return;
  viewer.box.remove();
  document.removeEventListener('keydown', onKey, true);
  viewer = null;
}

export function closeViewer(closedByBack = false): void {
  if (!viewer) return;
  removeBox();
  leaveViewerStep(closedByBack);
}

/** 큰 사진이 위에 떠 있으면 그것만 닫고, 다음 뒤로 가기가 이 창을 닫게 한다. */
export function onBrowserBack(): void {
  if (takeOwnBack()) {
    clearKeepMark();
  } else if (viewer && isBigPhotoOpen()) {
    closeBigPhoto();
    repushViewerStep();
  } else if (viewer) {
    closeViewer(true);
    clearKeepMark();
  }
}

function onKey(event: KeyboardEvent): void {
  if (!viewer || isBigPhotoOpen()) return;
  if (event.key === 'Escape') closeViewer();
  else if (event.key === 'ArrowLeft') step(viewer, -1);
  else if (event.key === 'ArrowRight') step(viewer, 1);
}

function onClick(event: MouseEvent): void {
  if (!viewer) return;
  const target = event.target as Element;
  if (target === viewer.box || target.closest('[data-viewer-close]')) {
    closeViewer();
    return;
  }
  const stepButton = target.closest('[data-viewer-step]');
  if (stepButton) {
    step(viewer, Number(stepButton.getAttribute('data-viewer-step')));
    return;
  }
  const chip = target.closest('[data-viewer-go]');
  if (chip) {
    viewer.index = Number(chip.getAttribute('data-viewer-go'));
    paint(viewer);
    return;
  }
  if (target.closest('[data-viewer-upload]')) pickPhotos(viewer.order, closeViewer);
  if (target.closest('.foms-cmp-viewer__frame img')) {
    const photos = viewer.shots.map(({ url, filename, key }) => ({ view_url: url, filename, key }));
    openBigPhotos(photos, viewer.index);
  }
}

function step(shown: Viewer, delta: number): void {
  const count = shown.shots.length;
  if (count < 2) return;
  shown.index = (shown.index + delta + count) % count;
  paint(shown);
}

function paint(shown: Viewer): void {
  const panel = shown.box.querySelector('.foms-cmp-viewer__panel');
  if (!panel) return;
  setHtml(panel, viewerPanel(shown));
  const shot = shown.shots[shown.index];
  if (shot) showOriginal(shown, shot);
  if (shown.shots.length > 1) preloadNeighbors(shown);
  shown.box.querySelector('.foms-cmp-viewer__chip.is-active')?.scrollIntoView({ block: 'nearest', inline: 'center' });
}

function frameImage(shown: Viewer): HTMLImageElement | null {
  return shown.box.querySelector<HTMLImageElement>('.foms-cmp-viewer__frame img');
}

/** 이미 받은 원본은 바로 끼우고, 아니면 중간 크기가 뜬 뒤에 원본을 받는다. */
function showOriginal(shown: Viewer, shot: Shot): void {
  const image = frameImage(shown);
  if (!image || !shot.url) return;
  const original = shown.originals.get(shot.url);
  if (original) {
    image.replaceWith(original);
  } else if (shot.mid) {
    image.addEventListener('load', () => onMidLoaded(shown, shot, image), { once: true });
  }
}

function onMidLoaded(shown: Viewer, shot: Shot, image: HTMLImageElement): void {
  const isOriginal = Math.max(image.naturalWidth, image.naturalHeight) > LARGEST_MID;
  if (isOriginal && shot.url) shown.originals.set(shot.url, image);
  else loadOriginal(shown, shot);
}

/** 뒤에서 원본을 받아, 그 사진을 아직 보고 있으면 조용히 바꿔 끼운다. */
function loadOriginal(shown: Viewer, { url, filename }: Shot): void {
  if (!url || viewer !== shown || shown.originals.has(url)) return;
  const original = new Image();
  original.alt = filename || '';
  original.setAttribute('data-full', url);
  original.onload = () => {
    if (viewer !== shown) return;
    shown.originals.set(url, original);
    const image = frameImage(shown);
    if (image !== original && image?.getAttribute('data-full') === url) image.replaceWith(original);
  };
  original.src = url;
}

/** 넘기자마자 보이게 앞뒤 사진은 중간 크기를 미리 받는다. */
function preloadNeighbors({ shots, index, preloaded }: Viewer): void {
  for (const delta of [-1, 1]) {
    const shot = shots[(index + delta + shots.length) % shots.length];
    if (!shot?.mid || shot.isVideo || preloaded.has(shot.mid)) continue;
    const image = new Image();
    image.src = shot.mid;
    preloaded.set(shot.mid, image);
  }
}
