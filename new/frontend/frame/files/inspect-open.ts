/**
 * 검수 사진을 누르면 크게 본다(보기만). 출고 · 시공 화면이 함께 쓴다.
 * `[data-insp-photos]`(사진 목록) 안의 `[data-insp-at]`(몇 번째)를 누른다. 문서에 걸어 두어 늦게 받은 창에도 통한다.
 */
import { ask } from '../../shell/hub';
import { once } from '../pieces/once';

interface Viewer {
  open(options: { photos: unknown; at: number; opener: Element }): void;
}

function readPhotos(box: Element): unknown {
  try {
    return JSON.parse(box.getAttribute('data-insp-photos') || '[]');
  } catch {
    return [];
  }
}

function openPressed(event: Event): void {
  const target = event.target as Element;
  const button = target.closest && target.closest('[data-insp-at]');
  const box = button && button.closest('[data-insp-photos]');
  const viewer = ask<Viewer>('FomsInspectViewer');
  if (!button || !box || !viewer) return;
  viewer.open({ photos: readPhotos(box), at: Number(button.getAttribute('data-insp-at')) || 0, opener: button });
}

once('__FOMS_INSPECT_OPEN_BOUND', () => document.addEventListener('click', openPressed));
