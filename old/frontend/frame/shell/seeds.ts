/**
 * 받아 둔 화면 조각을 이 탭의 저장소에 남긴다. 주문 상세를 열었다가 돌아오면 문서가 새로 열려 기억이 비는데,
 * 남긴 조각의 ETag 로 물으면 서버가 바뀌지 않은 화면을 다시 보내지 않아도 된다.
 */
import { whenIdle } from './idle';
import { newestRows } from './rows';
import { loadSeedIndex, removeSeed, saveIndex, seedStore, wipeSeeds, writeSeed, type SeedIndex, type SeedRow } from './seed-store';
import { backgroundWaitMs } from './traffic';

export { loadSeedIndex, readSeed } from './seed-store';

const SEED_MAX_ENTRY_CHARS = 400 * 1000;
const SEED_MAX_TOTAL_CHARS = 1500 * 1000;
const SEED_MAX_ENTRIES = 10;
const SEED_PERSIST_DELAY_MS = 1000;
/** 쓸 줄이 남았을 때 다음 줄까지 쉬는 시간. */
const SEED_PERSIST_MORE_MS = 200;
/** 한가한 시간이 이보다 많이 남았으면 쉬지 않고 한 줄 더 쓴다. */
const SEED_IDLE_MIN_MS = 10;

interface WantedSeed extends SeedRow {
  html: string;
}

let scheduled = false;

/** 새로 저장할 목록. */
class NextSeeds {
  readonly rows: SeedRow[] = [];
  private total = 0;

  add({ k, n, e }: SeedRow): void {
    this.rows.push({ k, n, e });
    this.total += n;
  }

  has(key: string): boolean {
    return this.rows.some((row) => row.k === key);
  }

  hasRoomFor(row: SeedRow): boolean {
    return this.rows.length < SEED_MAX_ENTRIES && this.total + row.n <= SEED_MAX_TOTAL_CHARS;
  }
}

/** 남기고 싶은 조각. 나중에 받은 것부터 한도까지 고른다. */
function wantedSeeds(): WantedSeed[] {
  const wanted: WantedSeed[] = [];
  let total = 0;
  for (const [key, { html, etag }] of newestRows()) {
    if (wanted.length >= SEED_MAX_ENTRIES) break;
    if (!etag || html.length > SEED_MAX_ENTRY_CHARS || total + html.length > SEED_MAX_TOTAL_CHARS) continue;
    wanted.push({ k: key, n: html.length, e: etag, html });
    total += html.length;
  }
  return wanted;
}

/** 바뀐 조각을 하나만 쓴다. 못 쓴 것은 예전에 남긴 조각을 그대로 둔다. */
function writeOne(store: Storage, wanted: WantedSeed[], before: SeedRow[], next: NextSeeds): { written: boolean; more: boolean } {
  const saved = new Map(before.map((row) => [row.k, row]));
  let written = false;
  let more = false;
  for (const row of wanted) {
    const old = saved.get(row.k);
    if (old?.e === row.e) {
      next.add(old);
    } else if (written) {
      more = true;
      if (old) next.add(old);
    } else {
      writeSeed(store, row.k, row.html, row.e);
      written = true;
      next.add(row);
    }
  }
  return { written, more };
}

/** 예전에 남긴 조각은 자리가 있으면 두고 없으면 지운다. */
function keepOlder(store: Storage, before: SeedRow[], next: NextSeeds): void {
  for (const row of before) {
    if (next.has(row.k)) continue;
    if (next.hasRoomFor(row)) next.add(row);
    else removeSeed(store, row.k);
  }
}

const isSameList = (a: SeedRow[], b: SeedRow[]): boolean =>
  a.length === b.length && a.every((row, i) => row.k === b[i]!.k && row.e === b[i]!.e);

function giveUp(store: Storage, index: SeedIndex, touched: { k: string }[], error: unknown): void {
  console.warn('[erp-shell] 조각 씨앗 저장 실패 — 씨앗을 모두 지운다:', error);
  try {
    wipeSeeds(store, touched.concat(index.k));
  } catch (wipeError) {
    console.warn('[erp-shell] 조각 씨앗 지우기 실패:', wipeError);
  }
  index.k = [];
}

/** 한 줄이 커서 한 번에 하나만 쓴다. 쓸 줄이 남았으면 true. */
function persistOneSeed(): boolean {
  const index = loadSeedIndex();
  const store = index && seedStore();
  if (!store) return false;
  const wanted = wantedSeeds();
  const next = new NextSeeds();
  try {
    const { written, more } = writeOne(store, wanted, index.k, next);
    keepOlder(store, index.k, next);
    const changed = written || !isSameList(next.rows, index.k);
    index.k = next.rows;
    if (changed) saveIndex(store, index);
    return more;
  } catch (error) {
    // 저장소가 꽉 찼을 때다. 쓰다 만 조각이 남지 않게 모두 지운다.
    giveUp(store, index, [...next.rows, ...wanted], error);
    return false;
  }
}

function runWhenQuiet(deadline?: IdleDeadline): void {
  const wait = backgroundWaitMs();
  if (wait > 0) {
    whenIdle(runWhenQuiet, wait);
    return;
  }
  scheduled = false;
  let more = persistOneSeed();
  while (more && deadline && deadline.timeRemaining() > SEED_IDLE_MIN_MS) more = persistOneSeed();
  if (more) scheduleSeedPersist(SEED_PERSIST_MORE_MS);
}

/** 화면을 떠날 때 쓰면 다음 화면이 그만큼 늦어지므로, 받은 뒤 한가할 때 쓴다. */
export function scheduleSeedPersist(delayMs = SEED_PERSIST_DELAY_MS): void {
  if (scheduled) return;
  scheduled = true;
  whenIdle(runWhenQuiet, delayMs);
}
