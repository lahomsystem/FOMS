/** 옛 셸과 새 셸을 통째로 싣고 같은 일을 시켜, 요청과 새로 읽기가 같은 때에 같은 차례로 나오는지 본다. */
import { vi } from 'vitest';
import oldText from '../../../static/js/runtime/erp-shell.js?raw';
import { page, put, sameLog, type Player, type Script } from './runtime_player';

const pair = {
  old: () => { new Function(oldText)(); },
  now: () => import('../../../frontend/frame/shell/main'),
};

/** 서버가 답하기까지 걸리는 시간. */
export const server = { ms: 0 };

export function useShellClock(): void {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval', 'Date', 'performance', 'requestAnimationFrame'] });
  server.ms = 0;
}

function answer(address: string): unknown {
  const headers = new Headers({ 'X-FOMS-ERP-FRAGMENT': '1' });
  return { status: 200, ok: true, url: address, headers, text: () => Promise.resolve(page.__reply ?? '<p>받은 화면</p>') };
}

function fakeServer(player: Player): void {
  put(window, 'fetch', () => (address: string, init: RequestInit) => {
    player.note('요청', address.replace(window.location.origin, ''), init.headers, Object.keys(init).sort());
    return new Promise((resolve) => { window.setTimeout(() => resolve(answer(address)), server.ms); });
  });
}

/** `before` 는 셸을 싣기 전에 문서를 차린다. 새것이 적은 것을 돌려준다. */
export function sameShellDay(script: Script, before: Script = () => {}, address = '/erp/as'): Promise<unknown[][]> {
  return sameLog(pair, async (player) => {
    window.history.replaceState(null, '', address);
    document.body.innerHTML = '<main id="main-content">처음</main>';
    delete page.__reply;
    fakeServer(player);
    await before(player);
  }, script);
}

/** 간 요청의 [초, 주소]. */
export const requests = (log: unknown[][]): unknown[] =>
  log.filter((line) => line[1] === '요청').map((line) => [Math.round(line[0] as number), String(line[2]).split('?')[0]]);
