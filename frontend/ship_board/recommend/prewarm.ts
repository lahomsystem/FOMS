/** 추천을 미리 계산해 두라고 서버에 부탁한다. */
import { shared } from './shared';
import { askFor, inChunks, targetOrderIds } from './targets';

/** 넓은 화면에 마우스를 쓰는 PC 인지 본다. 휴대폰에서는 추천 창을 거의 열지 않아 미리 부탁하지 않는다. */
function isWideMousePc(): boolean {
  if (!window.matchMedia) return false;
  return !window.matchMedia('(pointer: coarse)').matches && window.matchMedia('(min-width: 992px)').matches;
}

/** 저장소를 못 쓰는 브라우저에서는 아직 안 한 것으로 본다. */
function isDone(key: string): boolean {
  try {
    return sessionStorage.getItem(key) === '1';
  } catch {
    // 한 번 더 부탁할 뿐이다.
    return false;
  }
}

function markDone(key: string): void {
  try {
    sessionStorage.setItem(key, '1');
  } catch (error) {
    console.warn('미리 계산한 것을 적어 두지 못했습니다.', error);
  }
}

async function warm(key: string, ids: number[]): Promise<void> {
  for (const chunk of inChunks(ids)) {
    await askFor('/prewarm', chunk).catch((error: unknown) => console.warn('추천을 미리 계산하지 못했습니다.', error));
  }
  shared().warming.delete(key);
  markDone(key);
}

/** 같은 화면의 같은 주문은 한 탭에서 한 번만, 브라우저가 한가할 때 부탁한다. */
export function warmUpSoon(): void {
  if (!isWideMousePc()) return;
  const ids = targetOrderIds();
  if (!ids.length) return;
  const key = `shipment-asrec-prewarm:${window.location.pathname}${window.location.search}:${ids.join(',')}`;
  const { warming } = shared();
  if (isDone(key) || warming.has(key)) return;
  warming.add(key);
  const run = (): void => void warm(key, ids);
  if (typeof window.requestIdleCallback === 'function') window.requestIdleCallback(run, { timeout: 8000 });
  else window.setTimeout(run, 1600);
}
