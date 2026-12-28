/**
 * 앞뒤 사진을 미리 받아 두었다가 넘기는 순간 바꿔 끼운다.
 * 파일 주소는 부를 때마다 새 주소로 넘어가 브라우저가 받아 둔 것을 다시 쓰지 못하므로, 그림 요소를 통째로 들고 있는다.
 */
import { isVideo } from './files';
import { placeArrows } from './arrows';
import { listenOnImage } from './pan-zoom';
import { IMAGE_ID, parts, shown } from './state';

const KEPT_AWAY = 4;

/** 몇 번째 파일의 그림인지로 찾는다. */
const images = new Map<number, HTMLImageElement>();

function clearLook(image: HTMLImageElement): void {
  image.style.display = 'none';
  image.style.transform = '';
  image.style.transition = '';
}

/** 받아 둔 그림을 모두 버리고 처음 그림으로 돌아간다. */
export function emptyPool(): void {
  images.forEach((image) => image.remove());
  images.clear();
  const { firstImage } = parts();
  parts().image = firstImage;
  firstImage.id = IMAGE_ID;
  clearLook(firstImage);
  firstImage.removeAttribute('src');
}

function load(index: number, src: string, alt: string): HTMLImageElement {
  const image = document.createElement('img');
  image.draggable = false;
  image.decoding = 'async';
  image.style.display = 'none';
  image.alt = alt;
  image.addEventListener('load', placeArrows);
  listenOnImage(image);
  image.src = src;
  parts().stage.insertBefore(image, parts().video);
  images.set(index, image);
  return image;
}

/** 다른 화면이 `#global-viewer-image` 로 찾으므로 id 를 새 그림에 넘긴다. */
export function showImage(): void {
  const file = shown.files[shown.index];
  if (!file) return;
  const all = parts();
  const image = images.get(shown.index) ?? load(shown.index, file.url, file.filename);
  if (all.image !== image) {
    all.image.removeAttribute('id');
    clearLook(all.image);
    image.id = IMAGE_ID;
    all.image = image;
  }
  image.style.display = 'block';
}

export function loadNeighbors(): void {
  [1, -1, 2, -2].forEach((offset) => {
    const index = shown.index + offset;
    const file = shown.files[index];
    if (file && !isVideo(file) && !images.has(index)) load(index, file.url, file.filename);
  });
}

/** 사진이 많을 때 메모리가 불어나지 않게 멀리 있는 그림은 버린다. */
export function dropFarImages(): void {
  images.forEach((image, index) => {
    if (Math.abs(index - shown.index) <= KEPT_AWAY) return;
    image.remove();
    images.delete(index);
  });
}
