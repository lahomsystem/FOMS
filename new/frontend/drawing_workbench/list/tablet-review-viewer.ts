/** 큰 그림 창에 도면을 띄우고, 지금 보고 있는 도면을 알아낸다. */
import { ask } from '../../shell/hub';
import { removeExtras } from './tablet-review-bar';
import { type DrawingFile, stripOf } from './tablet-review-cards';

interface BigViewer {
  open?: (files: DrawingFile[], index: number) => void;
  getIndex?: () => number;
  close(): void;
}

let shownFiles: DrawingFile[] = [];

function bigViewer(): BigViewer | null {
  return ask<BigViewer>('GlobalImageViewer');
}

function openViewer(files: DrawingFile[], index: number): void {
  const viewer = bigViewer();
  if (typeof viewer?.open !== 'function') console.warn('[foms-drawing-review] GlobalImageViewer 미로드 — 도면 뷰어 열기 중단');
  else if (files.length) viewer.open(files, index);
}

export function showFiles(files: DrawingFile[], index = 0): void {
  openViewer(files, index);
  removeExtras();
  shownFiles = files;
}

/** 관리 시트의 그림을 띄운다. 아직 보내지 않은 도면이라 보기만 한다. */
export function showStrip(image: Element): void {
  const { files, index } = stripOf(image);
  showFiles(files, index);
}

/** 지금 보고 있는 도면의 열쇠. 넘겨 보다가 판정하면 처음 연 도면이 아니라 보고 있는 도면에 적혀야 한다. */
export function shownKey(): string | null {
  const file = shownFiles[bigViewer()?.getIndex?.() ?? 0];
  return file?.key || file?.storage_key || null;
}

export function closeViewer(): void {
  bigViewer()?.close();
}
