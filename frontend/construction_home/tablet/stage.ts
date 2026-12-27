/** 태블릿 작업 화면의 큰 도면과 장 단추. */

import { ask } from '../../shell/hub';

const PANEL = '.foms-cwork-viewer__panel';
const VIEW_URL = 'data-foms-erp-attachment-view-url';
const ACTIVE = 'data-cwork-active-idx';

export const STAGE = '[data-cwork-stage-img]';
export const SHEET_CHIP = '.foms-cwork-sheet-chip[data-cwork-sheet-idx]';

/** 그 집의 숨긴 갤러리에 든 도면. */
const sheetImages = (panel: HTMLElement): HTMLElement[] => Array.from(panel.querySelectorAll<HTMLElement>(`.foms-cwork-drawings [${VIEW_URL}]`));

/** 지금 보이는 장을 공용 사진 창에서 연다. 창을 여는 일은 숨긴 갤러리에 묶여 있어 그 그림을 대신 누른다. */
export function openViewer(stage: HTMLElement): void {
  const panel = stage.closest<HTMLElement>(PANEL);
  if (!panel) return;
  const images = sheetImages(panel);
  const image = images[parseInt(stage.getAttribute(ACTIVE) || '0', 10)] ?? images[0];
  image?.click();
}

/** 숨긴 갤러리의 그림은 작은 목록 그림이라 흐리다. 큰 도면에는 원본을 건다. */
function showOnStage(stage: HTMLElement, image: HTMLElement, index: number): void {
  const source = image.getAttribute(VIEW_URL) || image.getAttribute('src');
  if (source) stage.setAttribute('src', source);
  stage.setAttribute(ACTIVE, String(index));
  stage.setAttribute('alt', image.getAttribute('data-foms-erp-attachment-label') || '도면');
}

/** 누른 장을 큰 도면 자리에 보인다. */
export function switchSheet(chip: HTMLElement): void {
  const panel = chip.closest<HTMLElement>(PANEL);
  if (!panel) return;
  for (const each of panel.querySelectorAll('.foms-cwork-sheet-chip')) each.classList.toggle('is-active', each === chip);
  const index = parseInt(chip.getAttribute('data-cwork-sheet-idx') ?? '', 10);
  const image = sheetImages(panel)[index];
  const stage = panel.querySelector<HTMLElement>(STAGE);
  if (image && stage) showOnStage(stage, image, index);
}

/** 숨긴 갤러리를 누르면 공용 사진 창이 열리게 묶는다. 이미 묶인 갤러리는 건너뛴다. */
export function mountGalleries(): void {
  ask<(root: ParentNode) => void>('fomsMountErpAttachmentPreviewGalleries')?.(document);
}
