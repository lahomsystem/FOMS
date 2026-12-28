/** 작업실 상세의 재시공 카드. 도면을 그대로 공장으로 보낼지, 이 장을 고칠지 정한다. */
import { askServer, refusalOf } from './server';

const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';
const OFFLINE = '인터넷 연결을 확인해 주세요.';

let isBusy = false;

/** 같은 저장이 두 번 닿아도 서버가 한 번만 처리하게 붙이는 열쇠. */
function newKey(): string {
  if (typeof window.crypto?.randomUUID === 'function') return window.crypto.randomUUID();
  return `rmk-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

/** 저장한다. 되면 빈 글을, 안 되면 까닭을 준다. */
async function decide(card: Element, route: string): Promise<string> {
  // 공장으로 바로 보내면 제작 잘못이다. 고칠 때의 까닭은 카드에 실려 온다.
  const reason = route === 'factory' ? 'make' : card.getAttribute('data-fix-reason') || 'drawing';
  const answer = await askServer(`/api/orders/${encodeURIComponent(card.getAttribute('data-order-id') ?? '')}/remake/decide`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': newKey() },
    body: JSON.stringify({ route, decided_reason: reason }),
  });
  return refusalOf(answer, OFFLINE, FAIL);
}

function setBusy(card: Element, isOn: boolean): void {
  isBusy = isOn;
  card.querySelectorAll<HTMLButtonElement>('[data-rmk-route]').forEach((button) => { button.disabled = isOn; });
}

function showRefusal(card: Element, text: string): void {
  const line = card.querySelector('[data-rmk-msg]');
  if (!line) return;
  line.textContent = text;
  line.classList.add('is-error');
}

async function press(card: Element, route: string): Promise<void> {
  setBusy(card, true);
  const refused = await decide(card, route);
  if (refused) {
    setBusy(card, false);
    showRefusal(card, refused);
    return;
  }
  // 화면이 바뀔 때까지 단추는 잠가 둔다.
  isBusy = false;
  if (route === 'fix') window.location.assign(card.getAttribute('data-wizard-url') ?? '');
  else window.location.reload();
}

export function startRemake(): void {
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('#rmk-card [data-rmk-route]') : null;
    const card = document.getElementById('rmk-card');
    if (!button || !card) return;
    event.preventDefault();
    if (!isBusy) void press(card, button.getAttribute('data-rmk-route') ?? '');
  });
}
