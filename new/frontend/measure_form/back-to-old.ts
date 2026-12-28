/**
 * 구역 스위치를 새 코드에서 옛 코드로 되돌린 뒤의 열린 탭을 맡는다. 옛 코드를 지우면 이 파일도 함께 지운다.
 *
 * 옛 양식의 스크립트는 화면 틀에만 실린다. 셸은 본문만 갈아 끼우므로, 새 코드로 연 탭에 옛 양식이 들어오면
 * 아무도 그 양식을 움직이지 않는다. 그때 화면을 한 번 새로 읽어 옛 스크립트를 싣는다.
 */
const SWAPPED = 'foms:erp-shell-fragment-swapped';
const FORM = '.foms-tablet-measure-split';
const NEW_SCRIPT = 'script[src*="dist/measure-form."]';

/** 이 화면을 떠난 뒤 처음 다시 열리는 실측 화면이 옛 양식이면 `reload` 를 부른다. 새 양식이면 그 양식이 다시 지켜본다. */
export function reloadIfOldFormReturns(leaving: AbortSignal, reload: () => void = () => window.location.reload()): void {
  const check = (): void => {
    if (!leaving.aborted || !document.querySelector(FORM)) return;
    document.removeEventListener(SWAPPED, check);
    if (!document.querySelector(NEW_SCRIPT)) reload();
  };
  document.addEventListener(SWAPPED, check);
}
