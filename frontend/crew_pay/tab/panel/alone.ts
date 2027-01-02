/** 고른 문의의 기사님이 그 달 표에 없을 때 표 위에 보이는 답 상자. 빠진 날을 물었거나 설정에서 이름을 바꾼 기사님이다. */

import { add, make } from '../dom';
import { personOf } from '../state';
import type { Tab } from '../state';
import type { Inquiry, Person } from '../types';
import { askedInquiry, monthText } from '../waiting';
import { inquiryBox } from './inquiry-box';

const nothing = (): void => undefined;

function isAlone(tab: Tab, { month, worker_key: workerKey }: Inquiry): boolean {
  const { state } = tab;
  return !!state.data && state.mode === 'month' && state.status === 'all' && state.month === month && !personOf(tab, workerKey);
}

function aloneBox(tab: Tab, inquiry: Inquiry): HTMLElement {
  const { id, month, worker_key: workerKey, worker_name: worker } = inquiry;
  const box = make('section', 's-ipw-alone');
  box.setAttribute('data-alone', String(id));
  // 답하면 문의 목록을 다시 받으면서 이 상자도 걷히므로 따로 그릴 것이 없다.
  return add(box, make('p', 's-ipw-why', `${worker} 기사님은 ${monthText(month)} 시공 내역이 없어 여기에서 답합니다.`),
    inquiryBox(tab, { worker, worker_key: workerKey } as Person, inquiry, nothing));
}

/** 표나 문의를 받을 때마다 부른다. 같은 문의면 적던 글을 지키려고 그대로 둔다. */
export function askWithoutPanel(tab: Tab): void {
  const { boxes, root, state } = tab;
  const old = root.querySelector('.s-ipw-alone');
  const asked = askedInquiry(tab);
  const inquiry = asked && isAlone(tab, asked) ? asked : undefined;
  if (inquiry && old?.getAttribute('data-alone') === String(inquiry.id)) return;
  old?.remove();
  if (!inquiry) return;
  const box = aloneBox(tab, inquiry);
  boxes.message.after(box);
  if (state.askSeen) return;
  state.askSeen = true;
  box.scrollIntoView({ block: 'center' });
}
