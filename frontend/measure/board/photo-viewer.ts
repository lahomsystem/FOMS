/** 펼친 줄의 실측 사진을 누르면 같은 제품의 사진들을 크게 보여 준다. */
import { openBigPhotos } from '../../shell/shared-scripts';

function openGroup(root: HTMLElement, pressed: HTMLElement): void {
  const photos = [...root.querySelectorAll<HTMLElement>('[data-group-key][data-view-url]')]
    .filter(({ dataset }) => dataset.groupKey === pressed.dataset.groupKey && dataset.viewUrl)
    .map(({ dataset }) => ({
      view_url: dataset.viewUrl ?? '',
      download_url: dataset.downloadUrl ?? '',
      filename: dataset.filename || '이미지',
      key: dataset.key ?? '',
    }));
  if (photos.length) openBigPhotos(photos, Number(pressed.dataset.index) || 0);
}

export function startPhotoViewer(root: HTMLElement): void {
  root.addEventListener('click', ({ target }) => {
    if (!(target instanceof Element)) return;
    const pressed = target.closest<HTMLElement>('[data-meas-photo]');
    if (pressed) openGroup(root, pressed);
  });
}
