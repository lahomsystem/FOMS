/** 실측시간을 종일 · 오전 · 오후로 고르거나 시각으로 적게 하고, 저장할 때 고른 쪽을 보낸다. */
const WORDS = ['종일', '오전', '오후'];
const SENT_ID = 'measurement_time_hidden_for_submit';

function showTimeFor(choice: string, time: HTMLInputElement): void {
  const word = WORDS.includes(choice);
  time.style.display = word ? 'none' : 'block';
  if (word) time.value = '';
}

/** 시각 칸에는 '오전' 같은 말을 담을 수 없어, 숨은 칸을 만들어 대신 보낸다. */
function prepareToSend(form: HTMLFormElement, choice: string, time: HTMLInputElement): void {
  const made = document.querySelector<HTMLInputElement>(`#${SENT_ID}`);
  if (!WORDS.includes(choice)) {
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

/** @param saved 주문에 저장된 실측시간. 시각 칸은 '오전' 같은 말을 담지 못해 따로 받는다. */
export function startMeasurementTime(saved: string): void {
  const select = document.querySelector<HTMLSelectElement>('#measurement_time_select');
  const time = document.querySelector<HTMLInputElement>('#measurement_time');
  if (!select || !time) return;
  select.value = WORDS.includes(saved) ? saved : 'time_input';
  showTimeFor(select.value, time);
  select.addEventListener('change', () => showTimeFor(select.value, time));

  const form = document.querySelector<HTMLFormElement>('form[action*="edit_order"]');
  form?.addEventListener('submit', () => prepareToSend(form, select.value, time));
}
