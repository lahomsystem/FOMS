/** 이 탭의 저장소에 남긴 화면 조각과 그 목록. */

const SEED_PREFIX = 'foms_shell_seed:';
const SEED_INDEX_KEY = 'foms_shell_seed_index';

/** 저장된 꼴이다. k 는 열쇠, n 은 HTML 글자 수, e 는 ETag. */
export interface SeedRow {
  k: string;
  n: number;
  e: string;
}

/** s 는 남긴 직원, k 는 조각 목록. */
export interface SeedIndex {
  s: string;
  k: SeedRow[];
}

/** 처음 쓸 때 한 번 읽는다. */
let seedIndex: SeedIndex | null = null;
let seedWarned = false;

function seedSubject(): string {
  return document.getElementById('foms-sw-config')?.getAttribute('data-foms-subject') ?? '';
}

/** 저장소를 쓸 수 없는 브라우저면 null. 조각을 남기지 않을 뿐 나머지는 그대로 돈다. */
export function seedStore(): Storage | null {
  try {
    return window.sessionStorage;
  } catch (error) {
    if (!seedWarned) console.warn('[erp-shell] sessionStorage 사용 불가 — 조각 재검증 씨앗 없이 동작:', error);
    seedWarned = true;
    return null;
  }
}

export function wipeSeeds(store: Storage, rows: readonly { k: string }[]): void {
  rows.forEach((row) => removeSeed(store, row.k));
  store.removeItem(SEED_INDEX_KEY);
}

/** 다른 직원이 남긴 것은 지우고 null 을 돌려준다. */
function readIndex(store: Storage, subject: string): SeedIndex | null {
  const index = JSON.parse(store.getItem(SEED_INDEX_KEY) || 'null') as SeedIndex | null;
  if (!index || index.s === subject) return index;
  wipeSeeds(store, index.k || []);
  return null;
}

function readIndexOrDrop(store: Storage, subject: string): SeedIndex | null {
  try {
    return readIndex(store, subject);
  } catch (error) {
    console.warn('[erp-shell] 조각 씨앗 목록 읽기 실패 — 버린다:', error);
  }
  try {
    store.removeItem(SEED_INDEX_KEY);
  } catch (error) {
    console.warn('[erp-shell] 조각 씨앗 목록 지우기 실패:', error);
  }
  return null;
}

/** 남긴 조각의 목록. 로그인하지 않았거나 저장소를 쓸 수 없으면 null 이다. */
export function loadSeedIndex(): SeedIndex | null {
  if (seedIndex) return seedIndex;
  const subject = seedSubject();
  const store = subject ? seedStore() : null;
  if (!store) return null;
  const index = readIndexOrDrop(store, subject);
  seedIndex = index && Array.isArray(index.k) ? index : { s: subject, k: [] };
  return seedIndex;
}

export function saveIndex(store: Storage, index: SeedIndex): void {
  store.setItem(SEED_INDEX_KEY, JSON.stringify(index));
}

export function writeSeed(store: Storage, key: string, html: string, etag: string): void {
  store.setItem(SEED_PREFIX + key, JSON.stringify({ e: etag, h: html }));
}

export function removeSeed(store: Storage, key: string): void {
  store.removeItem(SEED_PREFIX + key);
}

/** 바뀌었는지 서버에 물어볼 때만 쓴다. 옛 내용일 수 있으므로 화면에 바로 그리지 않는다. */
export function readSeed(key: string): { html: string; etag: string } | null {
  if (!loadSeedIndex()?.k.some((row) => row.k === key)) return null;
  try {
    const seed = JSON.parse(seedStore()?.getItem(SEED_PREFIX + key) || 'null') as { h?: unknown; e?: string } | null;
    return seed && typeof seed.h === 'string' && seed.e ? { html: seed.h, etag: seed.e } : null;
  } catch (error) {
    console.warn('[erp-shell] 조각 씨앗 읽기 실패:', key, error);
    return null;
  }
}
