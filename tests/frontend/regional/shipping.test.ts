/** 상차 그림에 들어가는 줄과 표. 이름 · 전화 · 주소는 모두 지어낸 것이다. */

import { describe, expect, it } from 'vitest';
import { collectVisibleRows } from '../../../frontend/regional/shipping-rows';
import type { ShippingRow } from '../../../frontend/regional/shipping-rows';
import { buildExportTable } from '../../../frontend/regional/shipping-table';
import { need, textsOf } from '../support/screen';

interface Line {
  name?: string;
  badges?: string;
  address?: string;
  shipping?: string;
  scheduled?: string;
  attributes?: string;
}

const AS_BADGE = '<span class="regional-as-schedule-badge">AS</span>';
const FACTORY2_BADGE = '<span class="badge bg-warning">다른 공장</span>';

/** 화면의 상차 예정 표에 있는 한 줄. */
function line({ name = '시험손님', badges = '', address = '서울 어딘가 1', shipping = '', scheduled = '', attributes = '' }: Line): string {
  return `<tr class="construction-row" ${attributes}>
    <td><textarea class="regional-memo"> 문 앞에 </textarea></td>
    <td><div class="d-flex align-items-center"><div><div>${badges} ${name} <i></i></div><small> 010-0000-0000 </small></div></div></td>
    <td class="cell-wrap" title="${address}">잘린 주소</td>
    <td class="cell-wrap" title="">  붙박이장 </td>
    <td><input data-field="scheduled_date" value="${scheduled}"><input data-field="shipping_scheduled_date" value="${shipping}"></td>
  </tr>`;
}

function card(...lines: Line[]): HTMLElement {
  const box = document.createElement('div');
  box.innerHTML = `<table><tbody>${lines.map(line).join('')}</tbody></table>`;
  return box;
}

const namesOf = (...lines: Line[]): string[] => collectVisibleRows(card(...lines)).map((row) => row.customer);

function row(values: Partial<ShippingRow> = {}): ShippingRow {
  return {
    customer: '시험손님', phone: '010-0000-0000', address: '부산 어딘가 2', product: '붙박이장', shipping_date: '2030-01-05',
    scheduled_date: '2030-01-07', memo: '문 앞에', is_as_schedule: false, is_factory2: false, factory2_label: '', region: '부산', ...values,
  };
}

describe('화면에서 줄을 읽을 때', () => {
  it('배지를 뺀 이름과 잘리지 않은 주소를 읽는다', () => {
    const attributes = 'data-as-shipping-schedule="true"';
    const [found] = collectVisibleRows(card({ badges: AS_BADGE + FACTORY2_BADGE, address: '부산광역시 어딘가 2', shipping: '2030-01-05', attributes }));
    expect(found).toEqual(row({ address: '부산광역시 어딘가 2', scheduled_date: '', is_as_schedule: true, is_factory2: true }));
  });

  it('둘째 공장 이름은 카드에 적힌 것을 쓴다', () => {
    const screen = card({ badges: FACTORY2_BADGE });
    screen.dataset.factory2Label = '둘째 공장';
    expect(collectVisibleRows(screen)[0]?.factory2_label).toBe('둘째 공장');
  });

  it('저장하지 않은 날짜와 메모도 읽는다', () => {
    const screen = card({});
    need<HTMLInputElement>(screen, '[data-field="shipping_scheduled_date"]').value = '2030-02-01';
    need<HTMLTextAreaElement>(screen, '.regional-memo').value = '방금 적은 말';
    expect(collectVisibleRows(screen)).toMatchObject([{ shipping_date: '2030-02-01', memo: '방금 적은 말' }]);
  });

  it('걸러서 숨긴 줄은 빼고, 칸이 없는 줄은 빈 글자로 읽는다', () => {
    const screen = card({ attributes: 'style="display: none"' });
    const empty = document.createElement('tr');
    empty.className = 'construction-row';
    need(screen, 'tbody').append(empty);
    expect(collectVisibleRows(screen)).toEqual([row({
      customer: '', phone: '', address: '', product: '', shipping_date: '', scheduled_date: '', memo: '', region: '기타',
    })]);
  });
});

describe('줄의 차례', () => {
  it('상차일이 빠른 것부터이고 정하지 않은 것은 맨 뒤다', () => {
    expect(namesOf({ name: '미정' }, { name: '늦음', shipping: '2030-01-06' }, { name: '빠름', shipping: '2030-01-05' })).toEqual(['빠름', '늦음', '미정']);
  });

  it('상차일이 같으면 시/도 차례이고 모르는 곳은 맨 뒤다', () => {
    const lines = ['모르는곳 1', '제주특별자치도 1', '경상남도 1', '부산 1', '서울특별시 1'].map((address) => ({ name: address, address }));
    expect(namesOf(...lines)).toEqual(['서울특별시 1', '부산 1', '경상남도 1', '제주특별자치도 1', '모르는곳 1']);
  });

  it('시/도도 같으면 설치일, 그다음 주소 차례다', () => {
    expect(namesOf(
      { name: '설치일 없음' },
      { name: '나', address: '서울 나길', scheduled: '2030-01-08' },
      { name: '가', address: '서울 가길', scheduled: '2030-01-08' },
      { name: '먼저', address: '서울 하길', scheduled: '2030-01-07' },
    )).toEqual(['먼저', '가', '나', '설치일 없음']);
  });
});

describe('그림으로 찍을 표', () => {
  const tableOf = (...rows: ShippingRow[]): HTMLElement => buildExportTable(document, rows, '시험 제목');

  it('상차일이 바뀔 때만 날짜 줄을 끼우고 번호는 이어서 센다', () => {
    const table = tableOf(row(), row(), row({ shipping_date: '2030-12-10' }), row({ shipping_date: '' }));
    expect(textsOf(table, 'tbody td:first-child')).toEqual(['1월 5일 상차', '1', '2', '12월 10일 상차', '3', '상차일 미정', '4']);
  });

  it('제목 · 칸 이름 · 칸 글자를 차례대로 적는다', () => {
    const table = tableOf(row());
    expect(textsOf(table, 'th')).toEqual(['시험 제목', '번호', '고객', '주소', '제품', '상차일', '설치일', '비고']);
    expect(textsOf(table, 'tbody tr:last-child td')).toEqual([
      '1', '시험손님010-0000-0000', '부산 어딘가 2', '붙박이장', '2030-01-05', '2030-01-07', '문 앞에',
    ]);
  });

  it('주소 칸이 남는 폭을 쓴다', () => {
    const table = tableOf(row());
    expect(table.style.width).toBe('1520px');
    expect(Array.from(table.querySelectorAll('col'), (col) => col.style.width)).toEqual(['70px', '200px', '390px', '340px', '150px', '150px', '220px']);
  });

  it('AS 배지는 이름 앞에, 계약 배지는 이름 뒤에 붙는다', () => {
    const customer = need(tableOf(row({ is_as_schedule: true, is_factory2: true, factory2_label: '둘째 공장', phone: '' })), 'tbody tr:last-child td:nth-child(2)');
    expect(Array.from(customer.querySelectorAll('span'), (span) => span.style.backgroundColor)).toEqual(['#dc3545', '', '#ffc107']);
    expect(textsOf(customer, 'span')).toEqual(['AS', '시험손님', '둘째 공장']);
  });
});
