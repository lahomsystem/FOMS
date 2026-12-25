/** 도면 보기 창(blueprint-viewer-global.js). 도면이 없거나 받지 못했다는 안내는 그 창이 스스로 띄운다. */

type WithViewer = Window & {
  openBlueprintViewer?: (orderId: number | string) => void;
  downloadBlueprint?: () => void;
};

export function openBlueprint(orderId: number | string): void {
  const viewer = window as WithViewer;
  if (typeof viewer.openBlueprintViewer === 'function') viewer.openBlueprintViewer(orderId);
  else window.alert('도면 뷰어를 불러올 수 없습니다.');
}

/** 지금 창에 열려 있는 도면을 내려받는다. */
export function downloadBlueprint(): void {
  (window as WithViewer).downloadBlueprint?.();
}
