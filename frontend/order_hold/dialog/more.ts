/** '언제 다시 확인할까요?' 창. */
import { html } from '../../shell/html';
import { shortDay } from '../lib/words';
import { aboutOrder, allow, checkDay, memo, picks, readCheckDay, readPicks, valueOf } from './fields';
import type { Sheet } from './sheet';

export const moreSheet: Sheet = {
  title: () => '언제 다시 확인할까요?',
  about: aboutOrder,
  body: (order) => html`${picks('멈출 제품', order.items, (item) => item.held)}${checkDay(order.check_date)}${memo(order.hold?.memo ?? '')}`,
  foot: () => html`<button type="button" class="hd-go" data-press="ok">더 기다리기</button>`,
  check(box, order) {
    const day = readCheckDay(box);
    allow(box, day !== '' && (order.items.length < 2 || readPicks(box, order.items).length > 0));
  },
  read(box, order) {
    const day = readCheckDay(box);
    const items = order.items.length > 1 ? { items: readPicks(box, order.items).map((item) => item.ref) } : {};
    return { body: { check_date: day, memo: valueOf(box, 'hd-memo'), ...items }, words: `${shortDay(day)}까지 더 기다립니다.` };
  },
};
