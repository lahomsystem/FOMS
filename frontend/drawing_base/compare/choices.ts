/** 보내는 도면마다 어느 지금 도면을 바꾸는지와 어느 제품인지를 정한다. 화면은 만지지 않는다. */
import { NEW } from './files';
import type { Mode, Old, Sending } from './form';

/** 직원이 정한 것. 정하지 않은 칸은 비어 있다. */
interface Choice {
  /** 바꿀 도면의 key 나 `NEW`. 다른 도면이 가져가서 다시 골라야 하면 null 이다. */
  to?: string | null;
  refs?: string[];
}

/** 자리가 정해진 도면. */
export interface Placed extends Sending {
  to: string | null;
  /** 파일 이름의 번호를 보고 추천한 짝이라 크게 보고 확인해야 한다. */
  isGuess: boolean;
  /** 같은 마법사 시트의 새 판이라 늘 그 자리로 간다. */
  isFixed: boolean;
  /** 제품을 직원이 직접 골랐거나, 이어받을 제품이 없어 골라야 한다. */
  isAsking: boolean;
  isDone: boolean;
}

export interface Board {
  mode: Mode;
  olds: Old[];
  rows: Placed[];
  hasItems: boolean;
}

/** 보낸 뒤의 도면 한 장. */
export interface After {
  kind: 'new' | 'out' | 'stay';
  word: '바뀜' | '빠짐' | '그대로' | '새로 더함';
  number?: number;
  name: string;
  picture: Old | Placed;
}

/**
 * 그 도면의 자리가 이미 정해진 까닭. `file` 만 고를 수 없다.
 *
 * `sheet` 는 고르면 그 대기 시트를 뺀다. `gone` 은 마법사에서 지운 시트처럼 보내면 저절로 빠지는 도면이라, 고르면 그 자리를 이어받는다.
 */
export type Taken = 'file' | 'sheet' | 'gone';

/** 파일 이름 끝의 번호. `홍길동2.jpg` 는 2 다. */
const lastNumber = (name: string): number => Number(/(\d+)\D*$/.exec(name.replace(/\.[^.]*$/, ''))?.[1] ?? 0);

/**
 * 직원이 아무것도 정하지 않았을 때의 자리. 지금 도면도 보내는 도면도 한 장일 때만 정하고, 전체 교체에서는 파일 이름의 번호로 추천한다.
 *
 * `isOnly` 는 이 주문의 도면이 한 장뿐인지다. 다른 도면을 대기 시트가 바꿔 한 장만 남은 것은 확실하지 않다.
 */
function usualPlaces(mode: Mode, olds: Old[], free: Sending[], isOnly: boolean): Map<string, { to: string | null; isGuess: boolean }> {
  const places = new Map<string, { to: string | null; isGuess: boolean }>();
  const [only] = olds;
  const used = new Set<string>();
  free.forEach(({ id, name }) => {
    if (!only || mode === 'APPEND') return void places.set(id, { to: NEW, isGuess: false });
    if (mode && isOnly && free.length === 1) return void places.set(id, { to: only.key, isGuess: false });
    const like = mode === 'REPLACE_ALL' ? olds.find(({ number, key }) => number === lastNumber(name) && !used.has(key)) : undefined;
    if (like) used.add(like.key);
    places.set(id, { to: like?.key ?? null, isGuess: Boolean(like) });
  });
  return places;
}

export class Choices {
  private readonly made = new Map<string, Choice>();

  clear(): void {
    this.made.clear();
  }

  private change(id: string, choice: Choice): void {
    this.made.set(id, { ...this.made.get(id), ...choice });
  }

  /** 전달 모드를 바꾸면 자리는 처음부터 다시 정한다. 고른 제품은 남긴다. */
  forgetPlaces(): void {
    this.made.forEach(({ refs }, id) => this.made.set(id, { refs }));
  }

  board(mode: Mode, olds: Old[], sendings: Sending[], hasItems: boolean): Board {
    const sameSheet = ({ sheetId }: Sending): Old | undefined => (sheetId ? olds.find((old) => old.sheetId === sheetId) : undefined);
    const fixedKeys = sendings.flatMap((row) => sameSheet(row)?.key ?? []);
    const free = sendings.filter((row) => !sameSheet(row));
    const usual = usualPlaces(mode, olds.filter(({ key }) => !fixedKeys.includes(key)), free, olds.length === 1);
    const rows = sendings.map((row) => {
      const fixed = sameSheet(row)?.key;
      const { to: mine, refs: chosen } = this.made.get(row.id) ?? {};
      const isMine = mine !== undefined && !fixedKeys.includes(String(mine));
      const { to, isGuess } = fixed ? { to: fixed, isGuess: false } : isMine ? { to: mine, isGuess: false } : usual.get(row.id) ?? { to: null, isGuess: false };
      const inherited = olds.find(({ key }) => key === to)?.refs ?? [];
      const known = inherited.length ? inherited : row.refs;
      const refs = chosen ?? known;
      return {
        ...row, to, isGuess, isFixed: Boolean(fixed), refs,
        isAsking: hasItems && to !== null && (Boolean(chosen) || !known.length),
        isDone: to !== null && !isGuess && (!hasItems || refs.length > 0),
      };
    });
    return { mode, olds, rows, hasItems };
  }

  /** 추천한 짝이 맞다고 했다. 같은 도면을 추천받은 다른 줄은 다시 고르게 한다. */
  see(board: Board, row: Placed): void {
    this.change(row.id, { to: row.to });
    this.takeFromOthers(board, row, row.to);
  }

  /** 바꿀 도면을 골랐다. 전달 모드가 따라 바뀌어도 다른 줄의 자리가 흔들리지 않게 지금 자리를 함께 굳힌다. */
  place(board: Board, row: Placed, to: string): void {
    board.rows.filter((other) => !other.isFixed && !other.isGuess).forEach((other) => this.change(other.id, { to: other.to }));
    this.made.set(row.id, { to });
    if (to !== NEW) this.takeFromOthers(board, row, to);
  }

  /** 한 도면은 한 장만 바꾼다. 지금 빼 둔 파일이 전에 고른 것도 풀어, 다시 넣었을 때 둘이 같은 도면을 바꾸지 않게 한다. */
  private takeFromOthers({ rows }: Board, row: Placed, to: string | null): void {
    const shown = rows.filter((other) => !other.isFixed && other.to === to).map(({ id }) => id);
    const kept = [...this.made].filter(([, choice]) => choice.to === to).map(([id]) => id);
    [...shown, ...kept].filter((id) => id !== row.id).forEach((id) => this.change(id, { to: null }));
  }

  /** 제품을 고르거나 푼다. 한 장에 제품이 둘이면 둘 다 고른다. */
  toggleItem(row: Placed, ref: string): void {
    this.change(row.id, { refs: row.refs.includes(ref) ? row.refs.filter((one) => one !== ref) : [...row.refs, ref] });
  }
}

/** 이 줄 말고 그 도면의 자리를 정한 것. 없으면 null 이다. */
export function takenBy({ rows }: Board, row: Placed, key: string, gone: ReadonlySet<string>): Taken | null {
  const other = rows.find((one) => one.id !== row.id && one.to === key && !one.isGuess);
  if (other) return other.isFixed && row.fileIndex !== undefined ? 'sheet' : 'file';
  return row.to !== key && gone.has(key) ? 'gone' : null;
}

/** 새로 더하는데 같은 제품의 도면이 이미 있다. 교체하려던 것을 잘못 골랐을 수 있다. */
export function sameItemOld({ mode, olds, rows }: Board, row: Placed): Old | undefined {
  if (row.to !== NEW || mode === 'REPLACE_ALL') return undefined;
  return olds.find(({ key, refs }) => refs.some((ref) => row.refs.includes(ref)) && !rows.some((other) => other.to === key));
}

/** 보내고 난 뒤의 도면 목록. */
export function afterSending({ mode, olds, rows }: Board, gone: ReadonlySet<string>, nameOf: (ref: string) => string): After[] {
  const kept = olds.map((old): After => {
    const { number, name, key } = old;
    const newer = rows.find(({ to }) => to === key);
    if (newer) return { kind: 'new', word: '바뀜', number, name, picture: newer };
    return mode === 'REPLACE_ALL' || gone.has(key)
      ? { kind: 'out', word: '빠짐', number, name, picture: old }
      : { kind: 'stay', word: '그대로', number, name, picture: old };
  });
  const added = rows.filter(({ to }) => to === NEW).map((row): After => (
    { kind: 'new', word: '새로 더함', name: row.refs.map(nameOf).filter(Boolean).join(', ') || row.name, picture: row }));
  return [...kept, ...added];
}
