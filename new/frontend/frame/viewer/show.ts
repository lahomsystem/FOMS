/** 지금 차례의 사진이나 영상을 보여 주고, 앞뒤로 넘긴다. */
import { markPlace, placeArrows } from './arrows';
import { isVideo, type ViewerFile } from './files';
import { draw, followFinger } from './pan-zoom';
import { dropFarImages, loadNeighbors, showImage } from './pool';
import { gesture, parts, resetScale, shown } from './state';

export function stopVideo(): void {
  const { video } = parts();
  video.pause();
  video.src = '';
}

function showFile(file: ViewerFile): void {
  const { image, video } = parts();
  if (isVideo(file)) {
    image.style.display = 'none';
    video.style.display = 'block';
    video.src = file.url;
    return;
  }
  video.style.display = 'none';
  stopVideo();
  showImage();
}

function linkDownload({ downloadUrl }: ViewerFile): void {
  const { download } = parts();
  if (downloadUrl) download.href = downloadUrl;
  else download.removeAttribute('href');
  download.style.display = downloadUrl ? 'flex' : 'none';
}

export function show(): void {
  const file = shown.files[shown.index];
  if (!file) return;
  resetScale();
  Object.assign(gesture, { dragging: false, swiping: false, panning: false, pinching: false });
  showFile(file);
  followFinger(false);
  draw();
  loadNeighbors();
  dropFarImages();
  markPlace();
  linkDownload(file);
  requestAnimationFrame(placeArrows);
}

function turn(step: 1 | -1): void {
  if (!shown.files[shown.index + step]) return;
  shown.index += step;
  show();
}

export const showPrevious = (): void => turn(-1);
export const showNext = (): void => turn(1);
