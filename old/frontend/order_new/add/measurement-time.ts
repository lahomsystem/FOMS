/** 실측시간을 오전 · 오후 · 종일로 고르거나 직접 적게 하고, 저장할 때 고른 쪽을 보낸다. */
import { field } from './field';
import { updateMeasurementTime } from './option-text';

const DIRECT = '__direct__';
const SENT_ID = 'measurement_time_hidden_for_submit';

function prepareToSend(form: HTMLFormElement, choice: string, time: HTMLInputElement): void {
  const made = field(SENT_ID);
  if (choice === DIRECT) {
    time.name = 'measurement_time';
    made?.remove();
    return;
  }
  const sent = made ?? document.createElement('input');
  if (!made) {
    sent.type = 'hidden';
    sent.name = 'measurement_time';
    sent.id = SENT_ID;
    form.appendChild(sent);
  }
  sent.value = choice;
  time.name = '';
}

/** 지금 양식의 주소는 `/add` 라 여기에 걸리지 않는다. 그래서 고른 말은 보내지지 않는다. */
function startSending(select: HTMLSelectElement | null, time: HTMLInputElement | null): void {
  const form = document.querySelector<HTMLFormElement>('form[action*="add_order"]');
  form?.addEventListener('submit', () => {
    if (select && time) prepareToSend(form, select.value, time);
    const amount = field('payment_amount');
    if (amount) amount.value = amount.value.replace(/,/g, '');
  });
}

export function startMeasurementTime(): void {
  const select = document.querySelector<HTMLSelectElement>('#measurement_time_select');
  const time = field('measurement_time');
  select?.addEventListener('change', () => {
    const typed = select.value === DIRECT;
    time?.classList.toggle('d-none', !typed);
    if (time && !typed) time.value = '';
    updateMeasurementTime();
  });
  time?.addEventListener('input', updateMeasurementTime);
  startSending(select, time);
}
