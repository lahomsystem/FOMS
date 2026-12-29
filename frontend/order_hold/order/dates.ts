/** 보류하거나 풀면서 바뀐 시공일을 주문 화면의 칸에 옮긴다. */
import { getWhole } from '../../shell/api';
import { ask } from '../../shell/hub';
import { changeFields, savedDoc, type OrderDoc } from './page';

interface Picker {
  selectedDates: Date[];
  setDate: (dates: string[]) => void;
  clear: (tellListeners: boolean) => void;
}

type DateInput = HTMLInputElement & { _flatpickr?: Picker };

const daysOf = (text: string): string[] => text.split(',').map((day) => day.trim()).filter(Boolean);

/** 달력이 기억하는 날짜도 함께 바꾼다. 안 바꾸면 빈 칸인데 달력에는 옛 날짜가 골라져 있다. */
function fill(input: DateInput, picker: Picker | null | undefined, text: string): void {
  const days = daysOf(text);
  if (picker && days.length) picker.setDate(days);
  else if (picker?.selectedDates.length) picker.clear(false);
  input.value = text;
}

/** 제품 칸은 저장된 날짜가 그대로 보이던 것만 바꾼다. 직원이 고치던 날짜는 덮지 않는다. */
function fillItems(before: OrderDoc | null, after: OrderDoc): void {
  const rows = [...document.querySelectorAll<HTMLElement>('#erp-items .erp-item-row')];
  after.items?.forEach((line, at) => {
    const row = rows.find((one) => line.uid && one.dataset.itemUid === String(line.uid)) ?? rows[at];
    const input = row?.querySelector<DateInput>('[data-erp="construction_date"]');
    const old = before?.items?.find((one) => line.uid && one.uid === line.uid) ?? before?.items?.[at];
    if (input && daysOf(input.value).join() === daysOf(old?.construction_date ?? '').join()) fill(input, input._flatpickr, line.construction_date ?? '');
    if (old) old.construction_date = line.construction_date;
  });
}

export async function showNewDates(orderId: number): Promise<void> {
  const { structured_data: after } = await getWhole<{ structured_data?: OrderDoc }>(
    `/api/orders/${orderId}/structured`, () => '시공일을 다시 읽지 못했습니다. 화면을 새로 고쳐 주세요.');
  if (!after) return;
  const date = after.schedule?.construction?.date ?? '';
  await changeFields(() => {
    const before = savedDoc();
    const input = document.querySelector<DateInput>('#erp-construction-date');
    if (input) fill(input, ask<Picker>('_erpConstructionDatePicker'), date);
    fillItems(before, after);
    if (before) before.schedule = { ...before.schedule, construction: { ...before.schedule?.construction, date } };
  });
}
