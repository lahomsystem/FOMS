/** 사진 크게 보기 창의 화면 요소와 지금 값. 창은 문서에 하나뿐이다. */
import type { ViewerFile } from './files';

export interface Parts {
  root: HTMLElement;
  backdrop: HTMLElement;
  close: HTMLElement;
  download: HTMLAnchorElement;
  prev: HTMLElement;
  next: HTMLElement;
  stage: HTMLElement;
  video: HTMLVideoElement;
  counter: HTMLElement;
  /** 처음부터 화면에 있던 그림. 창을 닫으면 `image` 는 이것으로 돌아온다. */
  firstImage: HTMLImageElement;
  /** 지금 보이는 그림. `#global-viewer-image` 라는 id 도 이 그림을 따라다닌다. */
  image: HTMLImageElement;
}

export const IMAGE_ID = 'global-viewer-image';

/** 화면 요소. 창이 없는 화면이면 `root` 를 찾지 못해 비어 있다. */
let found: Parts | null = null;

export const shown = {
  files: [] as ViewerFile[],
  index: 0,
  scale: 1,
  /** 가운데에서 옮긴 거리. 눈에 보이는 px 이다. */
  x: 0,
  y: 0,
};

/** 지금 하고 있는 손짓. */
export const gesture = {
  /** 마우스로 끌기 */
  dragging: false,
  /** 한 손가락으로 밀어 넘기기 */
  swiping: false,
  /** 키운 사진을 한 손가락으로 옮기기 */
  panning: false,
  /** 두 손가락으로 키우기 */
  pinching: false,
};

export function resetScale(): void {
  Object.assign(shown, { scale: 1, x: 0, y: 0 });
}

const part = <T extends HTMLElement>(name: string): T => document.getElementById(`global-viewer-${name}`) as T;

/** 화면 요소를 찾아 둔다. 처음 찾았을 때만 돌려주므로 두 번 불려도 단추에 두 번 묶이지 않는다. */
export function findParts(): Parts | null {
  const root = document.getElementById('global-image-viewer');
  if (found || !root) return null;
  const image = part<HTMLImageElement>('image');
  found = {
    root, image, firstImage: image, backdrop: part('backdrop'), close: part('close'), download: part('download'), prev: part('prev'), next: part('next'),
    stage: part('stage'), video: part('video'), counter: part('counter'),
  };
  return found;
}

export const hasViewer = (): boolean => found !== null;

export function parts(): Parts {
  if (!found) throw new Error('이 화면에는 사진 크게 보기 창이 없습니다.');
  return found;
}

/** 한 번도 열지 않은 창에는 display 가 적혀 있지 않다. */
export function isOpen(): boolean {
  const display = found?.root.style.display ?? '';
  return display !== '' && display !== 'none';
}
