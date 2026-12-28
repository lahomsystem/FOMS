/** 도면과 실측 사진을 크게 연다. */
import { openBigPhotos } from '../../shell/shared-scripts';
import { all } from './page';

const IMAGE = /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/i;

export const isImageName = (name: string): boolean => IMAGE.test(name);

/** 묶음 이름이 같은 그림끼리 넘겨 볼 수 있게 연다. */
export function openGroup(groupKey: string | undefined, index: number): void {
  const pictures = all('[data-group-key][data-view-url]')
    .filter(({ dataset }) => (dataset.groupKey ?? '') === String(groupKey) && dataset.viewUrl)
    .map(({ dataset }) => ({
      view_url: dataset.viewUrl ?? '',
      download_url: dataset.downloadUrl ?? '',
      filename: dataset.filename || '이미지',
      key: dataset.key ?? '',
    }));
  if (pictures.length) openBigPhotos(pictures, index || 0);
}

/** 수정 요청 창의 도면 가운데 그림인 것을 모두 연다. `focusKey` 도면이 먼저 보인다. */
export function openRevisionDrawings(focusKey: string): void {
  const pictures = all('#dw-revision-target-cards .drawing-target-card')
    .map(({ dataset }) => ({ view_url: dataset.viewUrl ?? '', filename: dataset.filename || '도면', key: dataset.key ?? '' }))
    .filter(({ view_url: url, filename }) => url && isImageName(filename))
    .map(({ view_url: url, filename, key }) => ({ view_url: url, download_url: url, filename, key }));
  // 같은 도면이 두 번 있으면 뒤의 것을 연다.
  const index = pictures.map(({ key }) => key).lastIndexOf(focusKey);
  if (pictures.length) openBigPhotos(pictures, Math.max(index, 0));
}
