import { expect, it } from 'vitest';
import { freeInputRest, freeInputStored, freeInputTotal } from '../../../frontend/measure_form/amounts';

it('태블릿 실측 양식은 둘째 줄부터의 추가 항목을 버리지 않고 금액에도 넣는다', () => {
  const freeRest = freeInputRest('배송비 : 30,000\n운임비 : 50,000\n20,000원');
  const amounts = { freeText: '배송비', freeAmount: 40000, freeRest };
  expect(freeInputTotal(amounts)).toBe(110000);
  expect(freeInputStored(amounts)).toBe('배송비 : 40,000\n운임비 : 50,000\n20,000원');
  expect(freeInputRest('배송비 : 30,000')).toBe('');
});
