/**
 * 한 사람이 같은 주문을 이어서 저장할 때 제 저장끼리 부딪쳐 거절되지 않게 한다.
 * 서버는 저장할 때마다 주문의 판 번호를 하나씩 올리고, 화면이 옛 번호를 보내면 409 로 거절한다.
 */
import { shell } from '../../shell/bridges/shell';

/** 저장한 뒤 서버가 돌려준 판 번호. */
export interface SavedVersion {
  version?: number | null;
  /** 이 저장 바로 앞의 판 번호. */
  base_version?: number | null;
}

interface Line {
  /** 마지막 저장이 끝나는 때. */
  tail: Promise<void> | null;
  /** 아직 끝나지 않은 시공자 저장의 수. */
  workers: number;
}

const PAGE = '/erp/shipment';
const lines = new Map<string, Line>();

/** 셸이 5분 동안 기억하는 출고 화면을 버린다. 안 버리면 다른 날에 다녀왔을 때 저장하기 전의 값과 번호가 나온다. */
export function forgetScreens(): void {
  const erpShell = shell();
  if (typeof erpShell?.invalidateFragmentCache !== 'function') return;
  const links = [...document.querySelectorAll<HTMLAnchorElement>('.erp-dashboard-shipment a[href]')];
  const days = links.filter(({ pathname }) => pathname === PAGE).map(({ href }) => href);
  for (const url of [window.location.href, PAGE, ...days]) erpShell.invalidateFragmentCache(url);
}

/**
 * 같은 주문의 앞 저장이 끝난 뒤에 보낸다. 판 번호는 `send` 안에서 읽어야 앞 저장이 올린 번호가 실린다.
 *
 * 앞 시공자 저장이 끝나기 전에 고른 시공자(`isWorkers`)는 화면의 이름이 아직 옛것이었다. 새 번호로 보내면 방금 넣은 이름을 지우니,
 * `send` 에 참을 넘겨 고를 때의 번호로 보내게 한다. 그러면 409 로 막히고 화면을 다시 받는다.
 */
export function saveInLine<Answer>(orderId: string, send: (isEarly: boolean) => Promise<Answer>, isWorkers = false): Promise<Answer> {
  forgetScreens();
  const line = lines.get(orderId) ?? { tail: null, workers: 0 };
  lines.set(orderId, line);
  const before = line.tail;
  const isEarly = isWorkers && line.workers > 0;
  const sent = before ? before.then(() => send(isEarly)) : send(isEarly);
  if (isWorkers) line.workers += 1;
  const tail = Promise.allSettled([before, sent]).then(() => {
    if (isWorkers) line.workers -= 1;
    if (line.tail === tail) lines.delete(orderId);
  });
  line.tail = tail;
  return sent;
}

/** 이름판을 여는 칸이거나 그런 칸을 감싼 줄. */
const holdsNames = (element: Element): boolean =>
  element.matches('[data-ship-worker-cell], [data-items]') || element.querySelector('[data-ship-worker-cell]') !== null;

/**
 * 판 번호 없이 보낸 저장의 답으로 화면의 번호를 올린다. 화면의 번호가 저장 바로 앞 번호와 다르면 그사이 남이 저장한 것이니 그대로 두어,
 * 다음 저장이 409 로 막히게 한다. 시공자를 보낸 저장이면 이름이 아직 옛것인 칸도 그대로 두고, 다른 저장이 올리지 못하게 표시한다.
 */
export function raiseVersion(orderId: string, { version, base_version }: SavedVersion = {}, isWorkers = false): void {
  forgetScreens();
  if (version == null || base_version == null) return;
  for (const element of document.querySelectorAll(`[data-order-id="${orderId}"][data-version="${base_version}"]`)) {
    if (isWorkers && holdsNames(element)) element.setAttribute('data-names-old', '');
    else element.setAttribute('data-version', String(version));
  }
}
