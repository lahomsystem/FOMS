/** 요약 탭에 한 줄로 보이는 네이버 정산. 요약 탭의 숫자와 기준 날짜가 달라 따로 적는다. */

import { withQuery } from '../lib/api';
import { fill, find, make } from '../lib/dom';
import { formatCount } from '../lib/money';
import { koreanToday } from '../lib/today';
import { getData } from './api';
import type { StripAnswer } from './model';
import { hideWithClass } from './parts';
import { defaultRange } from './query';
import { agoText, isNegative, shortWonText } from './text';

function stripItem(name: string, value: string, negative = false): HTMLElement {
  return make('span', 's-ch-strip-item', [
    make('span', 's-ch-strip-lbl', name),
    make('span', negative ? 's-ch-strip-val s-ch-neg' : 's-ch-strip-val', value),
  ]);
}

/** 한 번도 동기화하지 않았으면 0원으로 읽히지 않게 숫자를 적지 않는다. */
function stripBody({ strip = {}, sync }: StripAnswer): HTMLElement[] {
  if (sync.never) return [make('span', 's-ch-strip-msg', '아직 한 번도 동기화되지 않았습니다')];
  const { settled_amount: settled, expected_amount: expected, exception_count: exceptions } = strip;
  const items = [
    stripItem('정산 완료', shortWonText(settled), isNegative(settled)),
    stripItem('정산 예정', shortWonText(expected), isNegative(expected)),
    stripItem('예외', `${formatCount(exceptions)}건`),
  ];
  const ago = sync.stale ? agoText(sync.last_ok_at || sync.last_run_at) : '';
  return ago ? [...items, make('span', 's-ch-strip-badge', `(${ago} 기준)`)] : items;
}

function openButton(shell: ParentNode, tab: string): HTMLElement {
  const button = make('button', 's-ch-strip-open', '네이버 정산 열기 →');
  button.type = 'button';
  // 탭 단추를 대신 눌러, 탭을 여는 길을 하나로 둔다.
  button.addEventListener('click', () => find(shell, `[data-settlement-tab="${tab}"]`)?.click());
  return button;
}

/** 요약 탭의 띠를 채운다. 없어도 요약 탭의 숫자는 맞으므로 실패하면 감춘 채로 둔다. */
export async function fillStrip(shell: ParentNode, channelRoot: HTMLElement): Promise<void> {
  const host = find(shell, '[data-settlement-ch-strip]');
  if (!host) return;
  host.classList.add('s-ch-strip');
  const url = withQuery(channelRoot.getAttribute('data-settlement-ch-api') ?? '', {
    view: 'strip', channel: channelRoot.getAttribute('data-settlement-ch-channel') ?? 'NAVER',
    ...defaultRange(koreanToday()),
  });
  const answer = await getData<StripAnswer>(url).catch(() => null);
  if (!answer?.strip || !host.isConnected) return;
  const channel = answer.channel === 'NAVER' ? '네이버' : answer.channel ?? '';
  fill(host,
    make('span', 's-ch-strip-lead', '▸'),
    make('span', 's-ch-strip-axis', `${answer.basis_label || '정산 예정일 기준'} · ${channel}`),
    ...stripBody(answer), openButton(shell, answer.strip.tab_key || 'channel'),
  );
  hideWithClass(host, false);
}
