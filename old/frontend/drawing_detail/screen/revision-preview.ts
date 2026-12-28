/** 수정 요청 창 위쪽에 고른 도면을 크게 보인다. */
import { ask } from '../../shell/hub';
import { startOnce } from '../cards/start-once';
import { byId } from './page';
import { isImageName, openRevisionDrawings } from './viewer';

const STAGE = 'dw-revision-drawing-preview-stage';
const CARD = '#dw-revision-target-cards .drawing-target-card';

function element<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text: string): HTMLElementTagNameMap[K] {
  const made = document.createElement(tag);
  made.className = className;
  made.textContent = text;
  return made;
}

/** 창이 닫혀 있는 동안에는 큰 그림을 받지 않는다. 화면이 열릴 때 미리 채워 두기 때문이다. */
function picture(url: string, name: string, key: string): HTMLImageElement {
  const image = document.createElement('img');
  image.loading = 'lazy';
  image.decoding = 'async';
  image.src = url;
  image.alt = name;
  if (key) image.dataset.storageKey = key;
  image.dataset.revisionPreviewFocus = key;
  image.title = '눌러서 크게 보기';
  return image;
}

function fileLink(url: string, name: string): HTMLElement {
  const wrap = element('div', 'text-center py-4', '');
  const icon = element('i', 'fas fa-file-alt fa-3x text-secondary mb-2', '');
  const link = element('a', 'btn btn-sm btn-outline-primary mt-2', '파일 열기');
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener';
  wrap.append(icon, element('div', 'small text-muted', name), link);
  return wrap;
}

export function previewCard(card: HTMLElement | null): void {
  const stage = byId(STAGE);
  if (!stage || !card) return;
  const { viewUrl = '', key = '' } = card.dataset;
  const name = card.dataset.filename || '도면';
  stage.textContent = '';
  if (!viewUrl) {
    stage.append(element('div', 'text-muted small py-4 text-center', '미리보기를 사용할 수 없습니다.'));
  } else if (isImageName(name)) {
    stage.append(picture(viewUrl, name, key));
    ask<(root: Element) => void>('erpReplaceThumbnailsWithPresigned')?.(stage);
  } else {
    stage.append(fileLink(viewUrl, name));
  }
}

/** 고른 도면 가운데 첫 장을 보인다. 고른 것이 없으면 첫 도면을 보인다. */
export function previewFirstCard(): void {
  previewCard(document.querySelector<HTMLElement>(`${CARD}.selected`) ?? document.querySelector<HTMLElement>(CARD));
}

/** 큰 그림을 누르면 공용 사진 창을 연다. 탭에서 처음 연 상세 화면에만 건다. 셸로 다른 주문에 옮겨 가면 눌러도 열리지 않는다. */
export function startRevisionPreview(): void {
  startOnce('__DW_REVISION_PREVIEW_EXPAND_BOUND', () => {
    byId(STAGE)?.addEventListener('click', ({ target }) => {
      const image = target instanceof Element ? target.closest<HTMLElement>('img[data-revision-preview-focus]') : null;
      if (image) openRevisionDrawings(image.dataset.revisionPreviewFocus ?? '');
    });
  });
  previewFirstCard();
}
