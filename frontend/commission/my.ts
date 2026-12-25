/** 내 수수료 화면의 시작 파일. 줄을 펼치면 보이는 도면 그림을 누르면 공통 사진 창으로 크게 연다. */

import { isBigPhotoOpen, openBigPhotos } from '../shell/shared-scripts';
import { startScreen } from '../shell/start';

const DRAWING = '[data-foms-mc-drawing]';

function photoOf(link: HTMLElement) {
  return {
    view_url: link.dataset.viewUrl || link.getAttribute('href') || '',
    download_url: link.dataset.downloadUrl ?? '',
    filename: link.dataset.filename || '도면',
    key: link.dataset.key ?? '',
  };
}

/** 같은 줄의 도면을 함께 넘겨 옆으로 밀면 다음 장이 나온다. 사진 창이 없으면 링크 그대로 새 탭에서 열린다. */
function openDrawing(event: MouseEvent): void {
  const link = (event.target as Element).closest<HTMLElement>(DRAWING);
  const group = link?.closest('[data-foms-mc-drawings]');
  if (!link || !group) return;
  const links = Array.from(group.querySelectorAll<HTMLElement>(DRAWING));
  const photos = links.map(photoOf).filter((photo) => photo.view_url);
  if (!photos.length) return;
  openBigPhotos(photos, links.indexOf(link));
  if (isBigPhotoOpen()) event.preventDefault();
}

startScreen('.foms-mc', 'js/sales_commission/my-commission-drawings.js', (root) => root.addEventListener('click', openDrawing));
