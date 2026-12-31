/** 운영비용 바꾸기 창. 이 달만 바꾸거나, 이 달이나 다음 달부터 계속 바꾼다. */

import { openDialog } from '../dialog';
import { add } from '../dom';
import { checkedIn, field, numberInput } from '../fields';
import type { Tab } from '../state';
import type { Person } from '../types';
import { monthLabel, won } from '../words';
import { send, undo } from './save';
import { choices, moneyIn, reasonField } from './value-fields';

function nextMonth(month: string): string {
  const year = Number(month.slice(0, 4));
  const next = Number(month.slice(5, 7)) + 1;
  return next > 12 ? `${year + 1}-01` : `${year}-${String(next).padStart(2, '0')}`;
}

const yearMonth = (month: string): string => `${month.slice(0, 4)}년 ${Number(month.slice(5, 7))}월`;

export function openMonthly(tab: Tab, { worker, branch }: Person): void {
  const { month } = tab.state;
  const { amount = null, entry_id: entryId } = branch?.monthly ?? {};
  const label = monthLabel(month);
  const next = yearMonth(nextMonth(month));
  const amountInput = numberInput(amount, '원');
  const when = choices([['this', `${label} 한 달만`], ['from_this', `${label}부터 계속`], ['from_next', `다음 달(${next})부터 계속`]], 'this');
  const why = reasonField('예) 새해부터 운영비용을 올리기로 함');
  openDialog(tab, {
    title: '운영비용 바꾸기',
    context: [{ bold: worker, text: ` · 지금 ${label} 금액 ${amount === null ? '없음' : `${won(amount)}원`}` }],
    okText: '저장',
    altText: entryId ? '정한 금액으로 되돌리기' : '',
    check: why.check,
    build: (body) => { add(body, field('새 금액', amountInput, '원'), field('언제 바꿀까요?', when), why.node); },
    onOk: () => {
      const scope = checkedIn(when);
      return send(tab, '/monthly', {
        month, worker_name: worker, amount: moneyIn(amountInput, '운영비용'), scope, reason: why.text(), replaces: entryId || null,
      }, scope === 'from_next' ? `${next}부터 새 금액을 씁니다. ${label}은 그대로입니다.` : '운영비용을 바꿨습니다. 마감한 달은 그대로입니다.');
    },
    onAlt: () => undo(tab, entryId, '정한 금액으로 되돌렸습니다.'),
  });
}
