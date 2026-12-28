/** 공지의 시작 파일. 문서마다 한 번만 돈다. */
import { startGallery } from './gallery';
import { startGalleryZoom } from './gallery_zoom';
import { bindList } from './list';
import { loadPopup } from './popup';

startGalleryZoom();
startGallery();

document.addEventListener('DOMContentLoaded', function () {
  const list = document.querySelector('[data-foms-notice-list]');
  if (list) bindList(list);
  const root = document.querySelector<HTMLElement>('[data-foms-notice-popup]');
  // 협력사 화면에는 그 화면의 공지 창이 따로 있다.
  if (root && !document.querySelector('[data-pp-notice]')) void loadPopup(root);
});
