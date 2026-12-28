/** 고객명 · 날짜 같은 칸을 고치면 온라인 옵션 글의 같은 줄도 맞춰 고친다. */
import { field, fitTextHeight } from './field';

const DIRECT = '__direct__';

const valueOf = (id: string): string => field(id)?.value ?? '';

function koreanDate(date: string): string {
  const parts = date.split('-').map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return date;
  return `${parts[1]}월 ${parts[2]}일`;
}

/** 이름이 맞는 첫 줄만 바꾼다. 콜론 뒤는 한 칸만 띄운다. */
function replaceLine(name: RegExp, value: string): void {
  const text = document.querySelector<HTMLTextAreaElement>('#options_online');
  if (!text) return;
  const lines = text.value.split('\n');
  const at = lines.findIndex((line) => name.test(line));
  const line = lines[at];
  if (line !== undefined) lines[at] = `${line.slice(0, line.indexOf(':') + 1)} ${value}`;
  text.value = lines.join('\n');
  fitTextHeight(text);
}

const updateCustomerName = (): void => replaceLine(/^고객명\s*:/, valueOf('customer_name'));
const updatePhone = (): void => replaceLine(/^연락처\s*:/, valueOf('phone'));
const updateAddress = (): void => replaceLine(/^주\s*소\s*:/, (valueOf('address').split('\n')[0] ?? '').trim());
const updateMeasurementDate = (): void => replaceLine(/^실측일\s*:/, koreanDate(valueOf('measurement_date')));
const updateScheduledDate = (): void => replaceLine(/^시공일\s*:/, koreanDate(valueOf('scheduled_date')) || '상담');

export function updateMeasurementTime(): void {
  const choice = valueOf('measurement_time_select');
  replaceLine(/^시\s*간\s*:/, choice === DIRECT ? valueOf('measurement_time') : choice);
}

export function startOptionText(): void {
  field('customer_name')?.addEventListener('input', updateCustomerName);
  field('phone')?.addEventListener('input', updatePhone);
  field('address')?.addEventListener('input', updateAddress);
  field('measurement_date')?.addEventListener('input', updateMeasurementDate);
  field('scheduled_date')?.addEventListener('input', updateScheduledDate);
}
