/** 고른 기간의 앞쪽을 아직 받아오지 않았다고 알리는 띠. 많이 부르는 일이라 저절로 받지 않고 단추를 둔다. */

import { fill, make } from '../lib/dom';
import { daysBetween } from '../shell/period';
import { hideWithClass } from './parts';
import type { Query } from './query';
import { addDays, UNKNOWN } from './text';

/** 하루치를 받는 데 걸리는 시간. */
const MINUTES_PER_DAY = 0.025;

/** 고른 첫날부터 오늘까지 모두 다시 받으므로 그 날수로 셈한다. */
export function backfillMinutes(from: string, today: string): number {
  return Math.max(1, Math.round(Math.max(0, daysBetween(from, today) - 1) * MINUTES_PER_DAY));
}

/** 받아 둔 첫날. 고른 기간이 그 안에 들면 빈 글자다. */
function uncoveredUntil({ data, from }: Query): string {
  const start = data?.sync.coverage_from;
  return start && !data.sync.never && from < start ? start : '';
}

export class BackfillBanner {
  private readonly line = make('div', 's-ch-backfill');

  constructor(private readonly bar: HTMLElement, private readonly query: Query) {}

  draw(receiving: boolean): void {
    if (!this.line.isConnected) this.bar.append(this.line);
    const start = uncoveredUntil(this.query);
    hideWithClass(this.line, !receiving && !start);
    if (receiving) {
      fill(this.line, make('span', 's-ch-backfill-text',
        '받아오는 중입니다… 워커가 창을 나눠 순서대로 받아옵니다. 반영되면 화면을 다시 읽습니다.'));
    } else {
      fill(this.line, ...(start ? this.offer(start) : []));
    }
  }

  private offer(start: string): HTMLElement[] {
    const { from, today, data } = this.query;
    const button = make('button', 's-ch-btn', '이 구간 받아오기');
    button.type = 'button';
    button.setAttribute('data-settlement-ch-backfill-btn', '');
    button.setAttribute('data-from', from);
    const text = `이 구간 앞쪽 ${from} ~ ${addDays(start, -1)} 은 아직 받아오지 않았습니다`
      + `(적재 구간 ${start} ~ ${data?.sync.coverage_to || UNKNOWN}).`
      + ` 받아오면 약 ${backfillMinutes(from, today)}분 걸립니다.`;
    return [make('span', 's-ch-backfill-text', text), button];
  }
}
