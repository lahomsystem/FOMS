/** 엑셀과 명세서 그림 시험이 함께 쓰는 내려받기 흉내. 주소를 만들고 누르고 거둔 차례를 적는다. */

import { onTestFinished, vi } from 'vitest';

export type Log = unknown[][];

/** 장마다 쉬는 시간과 주소를 거두기까지 기다리는 시간. 적기만 하고 바로 넘긴다. */
const WAITS = [400, 4000];
const realTimeout = window.setTimeout.bind(window);

/** 적을 곳을 준다. 옛것과 새것을 따로 적게 열 때마다 새로 부른다. */
export function watchDownloads(): Log {
  const log: Log = [];
  let count = 0;
  const spies = [
    vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => {
      count += 1;
      log.push(['주소를 만듦', (file as Blob).type, (file as Blob).size]);
      return `blob:${count}`;
    }),
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { log.push(['주소를 거둠', url]); }),
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function click(this: HTMLAnchorElement) {
      log.push(['내려받음', this.download, this.getAttribute('href'), this.isConnected]);
    }),
    vi.spyOn(window, 'setTimeout').mockImplementation(((run: () => void, ms?: number) => {
      if (ms === undefined || !WAITS.includes(ms)) return realTimeout(run, ms);
      log.push(['기다림', ms]);
      return realTimeout(run, 0);
    }) as typeof window.setTimeout),
  ];
  const holder = window as { fomsShowToast?: unknown };
  holder.fomsShowToast = (...values: unknown[]) => { log.push(['알림', ...values]); };
  onTestFinished(() => {
    for (const spy of spies) spy.mockRestore();
    delete holder.fomsShowToast;
  });
  return log;
}
