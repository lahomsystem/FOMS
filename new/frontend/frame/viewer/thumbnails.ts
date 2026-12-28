/** 작은 그림의 주소가 비었거나 서명이 붙은 주소면 앱 주소로 바꾼다. */
import { isSignedAddress, viewAddress } from './addresses';

export function keepThumbnailsLasting(container?: unknown): void {
  const root = container instanceof Element ? container : document;
  root.querySelectorAll<HTMLImageElement>('img[data-storage-key]').forEach((image) => {
    const key = image.getAttribute('data-storage-key');
    if (!key) return;
    const src = image.getAttribute('src') ?? '';
    if (!src || isSignedAddress(src)) image.src = image.getAttribute('data-foms-erp-attachment-view-url') || viewAddress(key);
  });
}
