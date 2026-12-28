/** 도면 보기 창 열기와 내려받기. */

import { afterEach, expect, it, vi } from 'vitest';
import { downloadBlueprint, openBlueprint } from '../../../../frontend/shell/bridges/blueprint';

afterEach(() => { vi.unstubAllGlobals(); });

it('주문 번호로 창을 열고, 열린 도면을 내려받는다', () => {
  const [open, download] = [vi.fn(), vi.fn()];
  vi.stubGlobal('openBlueprintViewer', open);
  vi.stubGlobal('downloadBlueprint', download);

  openBlueprint(7);
  downloadBlueprint();

  expect(open.mock.calls).toEqual([[7]]);
  expect(download.mock.calls).toEqual([[]]);
});

it('창 스크립트가 아직 없으면 열 때만 안내한다', () => {
  const alert = vi.fn();
  vi.stubGlobal('alert', alert);

  openBlueprint(7);
  downloadBlueprint();

  expect(alert.mock.calls).toEqual([['도면 뷰어를 불러올 수 없습니다.']]);
});
