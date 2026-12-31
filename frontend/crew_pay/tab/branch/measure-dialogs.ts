/** 실측비 고치기 창과 실측 더하기 창. */

import { openDialog } from '../dialog';
import { add, make } from '../dom';
import { dateInput, field, plainNumberInput } from '../fields';
import { dayRange } from '../panel/small-table';
import type { Tab } from '../state';
import type { Person } from '../types';
import { shortDay, won } from '../words';
import { send, undo } from './save';
import type { Measure } from './types';
import { reasonField, valueFields } from './value-fields';

const MOVED_HINT = '실측일이 바뀐 집은 새 실측일 줄에서 따로 셉니다. 여기서 저장하면 이 날짜로도 드리니, 한 번만 다녀왔으면 [이 줄 지우기]를 눌러 주세요.';

function autoText({ branch }: Person, { auto_amount: amount, auto_km: km, added }: Measure): string {
  if (amount !== null && amount !== undefined) return `${Number(km).toFixed(1)}km, ${won(amount)}원`;
  if (added) return '실측 목록에 없어 직접 더한 집입니다';
  return branch?.origin_state === 'ok' ? '거리를 재지 못해 비어 있습니다' : '거점 주소가 없어 비어 있습니다';
}

/** 자동으로 되돌릴 것이 없어, 고친 기록을 없애면 줄이 사라진다. */
const isOnlyTyped = ({ added, status }: Measure): boolean => !!added || status === 'moved';

function undoText(measure: Measure): string {
  if (!measure.entry_id) return '';
  return isOnlyTyped(measure) ? '이 줄 지우기' : '자동으로 되돌리기';
}

/** 고친 줄이면 자동으로 되돌리는 단추를, 더한 줄이면 지우는 단추를 함께 둔다. */
export function openMeasure(tab: Tab, person: Person, measure: Measure): void {
  const { day, order_id: order, customer_name: name, address, status, entry_id: entryId, record } = measure;
  const values = valueFields(person, measure);
  const why = reasonField('예) 지사와 통화해 확인함', record?.reason);
  openDialog(tab, {
    title: '실측비 고치기',
    context: [{ bold: `#${order} ${name || ''}`, text: ` · ${shortDay(day)} 실측` }, address || ''],
    okText: '저장',
    altText: undoText(measure),
    check: why.check,
    build: (body) => {
      add(body, add(make('p', 's-ip-hint'), '자동 계산: ', make('b', '', autoText(person, measure))),
        status === 'moved' && make('p', 's-ip-hint', MOVED_HINT), ...values.nodes, why.node);
    },
    onOk: () => send(tab, '/measures', {
      work_date: day, order_id: order, worker_name: person.worker, reason: why.text(),
      added: isOnlyTyped(measure), replaces: entryId || null, ...values.read(),
    }, '실측비를 고쳤습니다.'),
    onAlt: () => undo(tab, entryId, isOnlyTyped(measure) ? '줄을 지웠습니다.' : '자동으로 계산한 금액으로 되돌렸습니다.'),
  });
}

/** 날짜와 주문 번호를 읽는다. 이미 목록에 있는 집이면 그 줄을 고치게 막는다. */
function houseIn({ branch }: Person, day: string, orderText: string): { day: string; order: number } {
  const digits = orderText.replace(/[\s#]/g, '');
  if (!day) throw new Error('실측한 날을 골라 주세요.');
  if (!/^\d+$/.test(digits)) throw new Error('주문 번호를 숫자로 적어 주세요.');
  const order = Number(digits);
  if (branch?.measures?.some((measure) => measure.order_id === order && measure.day === day)) {
    throw new Error('이미 실측 목록에 있는 집입니다. 그 줄의 금액을 눌러 고쳐 주세요.');
  }
  return { day, order };
}

/** 담당자 칸이 다르게 적힌 집처럼 목록에 저절로 나오지 않은 집을 넣는다. */
export function openMeasureAdd(tab: Tab, person: Person): void {
  const dayInput = dateInput('');
  const orderInput = plainNumberInput('', '주문 번호');
  const range = dayRange(tab.state.month);
  if (range) {
    dayInput.min = range.first;
    dayInput.max = range.last;
  }
  orderInput.maxLength = 10;
  const values = valueFields(person, {});
  const why = reasonField('예) 주문 담당자가 본사로 되어 있음');
  openDialog(tab, {
    title: '실측 더하기',
    context: [{ bold: person.worker, text: ' · 목록에 없는 실측을 넣습니다' }],
    okText: '더하기',
    check: why.check,
    build: (body) => { add(body, field('실측한 날', dayInput), field('주문 번호', orderInput), ...values.nodes, why.node); },
    onOk: () => {
      const { day, order } = houseIn(person, dayInput.value, orderInput.value);
      return send(tab, '/measures', {
        work_date: day, order_id: order, worker_name: person.worker, reason: why.text(), added: true, ...values.read(),
      }, '실측을 더했습니다.');
    },
  });
}
