/** 비교 칸에서 고른 것을 전달할 때 보내는 값으로 바꾼다. */
import { NEW } from './files';
import { board } from './panel';

const LOST = '올리지 못한 도면이 있습니다. 그 파일을 빼고 다시 올려 주세요.';

interface Uploaded {
  key: string;
  filename?: string;
}

/** 올린 파일마다 고른 도면의 key 나 `NEW`. 아직 고르지 않은 파일은 빈 글이다. */
export function picked(): string[] {
  return board().rows.filter(({ fileIndex }) => fileIndex !== undefined).map(({ to }) => to ?? '');
}

/** 바뀌는 지금 도면의 key. */
export function targets(): string[] {
  return board().rows.flatMap(({ to }) => (to && to !== NEW ? [to] : []));
}

/** 올라간 파일이 고른 파일 가운데 몇 번째였는지. 실패한 파일이 빠졌으면 이름으로 찾고, 이름이 같은 파일이 여럿이라 모르면 -1 이다. */
function places(created: Uploaded[], originals: File[]): number[] {
  if (created.length === originals.length) return created.map((_file, index) => index);
  const names = originals.map(({ name }) => name);
  return created.map(({ filename = '' }) => (names.indexOf(filename) === names.lastIndexOf(filename) ? names.indexOf(filename) : -1));
}

/** 올린 파일에 바꿀 도면(`replace_of`)을 적는다. 빠진 파일이 있어 어느 것이 올라갔는지 모르면, 엉뚱한 도면을 바꾸지 않게 멈춘다. */
export function attach<T extends Uploaded>(created: T[], originals: ArrayLike<File>): (T & { replace_of?: string })[] {
  const picks = picked();
  const at = places(created, Array.from(originals));
  const files = created.map((file, index) => ({ ...file, replace_of: picks[at[index] ?? -1] ?? '' }));
  if (files.some(({ replace_of: pick }) => !pick)) throw new Error(LOST);
  return files;
}

/** 전달 대기 시트마다 바꿀 도면. 같은 시트의 옛 도면이 있으면 서버가 저절로 그 자리에 놓으므로 싣지 않는다. */
export function sheetTargets(): Record<string, string> | undefined {
  const pairs = board().rows.flatMap(({ sheetId, to, isFixed }) => (sheetId && to && !isFixed ? [[sheetId, to] as const] : []));
  return pairs.length ? Object.fromEntries(pairs) : undefined;
}

/** 도면마다 제품. 대기 시트는 그사이 다시 저장되면 key 가 바뀌므로 시트 번호로 적는다. 제품을 묻지 않는 주문이면 undefined 라 보내는 글에 실리지 않는다. */
export function links(created: Uploaded[], originals: ArrayLike<File>): Record<string, string[]> | undefined {
  const { rows, hasItems } = board();
  if (!hasItems) return undefined;
  const files = rows.filter(({ fileIndex }) => fileIndex !== undefined);
  const at = places(created, Array.from(originals));
  return Object.fromEntries([
    ...rows.flatMap(({ sheetId, refs }) => (sheetId ? [[sheetId, refs] as const] : [])),
    ...created.map(({ key }, index) => [key, files[at[index] ?? -1]?.refs ?? []] as const),
  ]);
}
