/** PC 도면 목록 창을 시작한다. 첫 화면과 작업 시트가 함께 쓴다. */

import { startOnce } from '../lib/start';
import { startSheetParts } from '../sheet/parts';
import { root } from './sheet-page';
import { startPcSheet } from './sheet';

/** `startMore` 는 창이 열리자마자 온 답에도 단추를 그리도록 기다리지 않고 이어서 시작한다. */
export function startPcWindow(startMore: () => void = () => undefined): void {
  startOnce(root, 'pc-sheet', '__FOMS_PC_SHEET', () => {
    // 작업 시트 화면은 제 묶음에서 이미 시작했다.
    if (root.hasAttribute('data-foms-prod-home')) startSheetParts();
    startPcSheet();
    startMore();
  });
}
