/** '도면 칸에 따로 올라온 파일' 카드(#dw-stray-drawing-card)에서 사본을 지운다. 지울 수 있는지는 서버가 정한다. */
import { reasonText } from '../../shell/api';
import { askServer } from './server';

const CONFIRM_TEXT = '이 파일을 도면 칸에서 지웁니다. 최종 도면은 그대로 남습니다.\n잘못 지웠으면 영업이나 관리자가 7일 안에 되살릴 수 있습니다.';

function setStatus(card: Element, text: string, isGood: boolean): void {
  const line = card.querySelector('[data-dw-stray-status]');
  if (!line) return;
  line.textContent = text;
  line.classList.toggle('d-none', !text);
  line.classList.toggle('text-success', isGood);
  line.classList.toggle('text-danger', !isGood);
}

/** 남은 개수를 맞춘다. 다 지워도 카드는 남긴다. 카드까지 감추면 지웠다는 안내도 사라져 됐는지 모른다. */
function refreshCount(card: Element): void {
  const left = card.querySelectorAll('[data-dw-stray-item]').length;
  const count = card.querySelector('[data-dw-stray-count]');
  if (count) count.textContent = String(left);
  if (!left) card.querySelector('.dw-stray-list')?.classList.add('d-none');
}

async function removeOne(card: Element, button: HTMLButtonElement): Promise<void> {
  const item = button.closest('[data-dw-stray-item]');
  const fileId = button.getAttribute('data-attachment-id') || '';
  const orderId = card.getAttribute('data-order-id') || '';
  if (!item || !fileId || !orderId || !window.confirm(CONFIRM_TEXT)) return;
  button.disabled = true;
  setStatus(card, '', true);
  const url = `/api/orders/${encodeURIComponent(orderId)}/attachments/${encodeURIComponent(fileId)}`;
  const { body, isCut } = await askServer(url, { method: 'DELETE', headers: { Accept: 'application/json' } });
  if (!body?.success) {
    button.disabled = false;
    const reason = isCut ? '인터넷 연결을 확인해 주세요.' : reasonText(body?.message);
    setStatus(card, reason || '지우지 못했습니다. 잠시 뒤 다시 해 주세요.', false);
    return;
  }
  item.remove();
  setStatus(card, '지웠습니다. 최종 도면은 그대로입니다.', true);
  refreshCount(card);
}

export function startStrayFiles(): void {
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>('[data-dw-stray-delete]') : null;
    const card = button?.closest('#dw-stray-drawing-card');
    if (!button || !card) return;
    event.preventDefault();
    void removeOne(card, button);
  });
}
