/** 마법사 안에서 생긴 일을 다른 조각에 알리기. */
import type { CoreEvent } from '../v2/types';

/** 일에 딸려 가는 것. 일마다 쓰는 칸이 다르다. */
interface CoreNews extends CoreEvent {
  /** 발주 리스트 칸을 켰는지. */
  on?: boolean;
  /** 한꺼번에 넣은 그림들이 놓인 시트. */
  sheetId?: string | null;
}
export type CoreHandler = (data?: CoreNews) => void;

export const coreHandlers: Record<string, CoreHandler[]> = {}; // 일 이름마다 들을 함수들. `core.on` 이 넣는다

/**
 * 생긴 일을 들으려는 조각에 알린다. 한 조각이 넘어져도 나머지는 듣는다.
 *
 * - `ready` 창구가 열렸다 · `loaded` 도면을 다 불러와 그렸다
 * - `sheet` 탭을 다시 그렸다 · `render` 도면에 놓인 것을 다시 그렸다 · `change` 사람이 고쳤다
 * - `added` 그림을 놓았다(붙여넣기와 복제도) · `removed` 고른 것을 지웠다 · `moved` 끌기 · 크기 바꾸기 · 돌리기를 마쳤다
 * - `trimmed` 그림의 여백을 잘랐다 · `labels` 그림 종류가 바뀌었다 · `orderbox` 발주 리스트 칸을 켜거나 껐다
 * - `pending` 저장하거나 전달해 전달 대기함을 다시 읽었다
 * - `batch` 함께 올린 그림을 다 놓았다 · `export` 시트를 그림으로 찍기 바로 앞이다 · `arrange` [자동 배치]를 눌렀다
 */
export function emitCore(name: string, data?: CoreNews): void {
  const list = coreHandlers[name];
  if (!list) { return; }
  list.slice().forEach(function (fn) {
    try { fn(data); } catch (e) { console.warn('[dws] core ' + name, e); }
  });
}
