/** AI 가 세부 종류는 몰라도 칸은 짐작한 것을 양식의 `v2_ai` 에 적고 지운다. */
import type { Sheet, SheetObject } from '../core/types';
import type { V2Core } from './core-types';
import { formatGuess, moved, parseGuess, release } from './slots';
import type { CoreEvent, Family, Guess } from './types';

/** 그 그림이 든 시트. */
export function sheetWith(core: V2Core, id: string | undefined): Sheet | null {
  return core.state().sheets.find(function (sh) { return sh.objects.some(function (o) { return o.id === id; }); }) ?? null;
}

function writeGuess(sh: Sheet, map: Record<string, Guess>): void {
  const text = formatGuess(map, sh.objects);
  if (text) { sh.form.v2_ai = text; } else { delete sh.form.v2_ai; }
}

/** AI 가 세부 종류를 정하지 못한 그림인지. */
function isUnsure(o: SheetObject): boolean { return o.type === 'image' && o.part?.label === '미분류' && o.part.src === 'ai'; }

/** AI 가 짐작한 칸을 양식에 적어 둔다. 이름표는 미분류인데 칸의 확신은 충분할 때만 적고, 그 밖에는 적어 둔 것을 지운다. */
export function rememberGuess(core: V2Core, { id, fam, famConf = -1 }: CoreEvent): void {
  const sh = id ? sheetWith(core, id) : null, o = sh && sh.objects.find(function (x) { return x.id === id; });
  if (!id || !sh || !o) { return; }
  const map = parseGuess(sh.form.v2_ai), code = new Map<string | undefined, Family>([['front', 'f'], ['iso', 'i'], ['detail', 'd']]).get(fam);
  if (code && isUnsure(o) && famConf >= core.threshold()) { map[id] = { fam: code, conf: famConf }; }
  else if (!map[id]) { return; }
  else { delete map[id]; }
  writeGuess(sh, map);
}

/** 사람이 종류를 고른 그림의 칸 짐작을 지운다. `unpin` 이면 손으로 옮긴 고정도 풀어 다음 배치가 옮기게 한다. */
export function freeLabeled(core: V2Core, ids: string[], unpin: boolean): void {
  ids.forEach(function (id) {
    const sh = sheetWith(core, id), o = sh && sh.objects.find(function (x) { return x.id === id; });
    if (!sh || !o || o.type !== 'image') { return; }
    if (unpin && !o.locked && moved(o)) { release([o], [id]); }
    const map = parseGuess(sh.form.v2_ai);
    if (map[id]) { delete map[id]; writeGuess(sh, map); }
  });
}
