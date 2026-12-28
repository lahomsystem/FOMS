/** 협력사가 거래명세서를 보고 확인하고 묻는 화면. */
import { el, need } from '../dom';
import { foldGroups } from './fold';
import { post } from './post';
import { listenAsk } from './questions';

type Say = (text: string) => void;

function listenAck(root: HTMLElement, status: Say): void {
  const ack = root.querySelector<HTMLButtonElement>('[data-pp-statement-ack]');
  if (!ack) return; // 이미 확인했거나 취소된 명세서
  ack.addEventListener('click', async () => {
    ack.disabled = true;
    const res = await post(root.dataset.ackUrl!);
    if (!res.ok) { ack.disabled = false; status(res.message); return; }
    ack.replaceWith(el('span', 'pp-sv__acked', '✓ 확인했습니다'));
  });
}

/** 입금 계좌를 복사한다. 복사가 막힌 브라우저에서는 계좌를 글로 보여 준다. */
function listenCopy(root: HTMLElement, status: Say): void {
  root.addEventListener('click', (ev) => {
    const button = (ev.target as Element).closest('[data-pp-copy]');
    if (!button) return;
    const account = button.getAttribute('data-pp-copy')!;
    if (!navigator.clipboard?.writeText) { status(account); return; }
    navigator.clipboard.writeText(account).then(() => status('계좌를 복사했습니다.'), () => status(account));
  });
}

function start(root: HTMLElement): void {
  const status: Say = (text) => { need(root, '[data-pp-statement-status]').textContent = text; };
  listenAck(root, status);
  listenAsk(root, status);
  foldGroups(root);
  listenCopy(root, status);
}

const root = document.querySelector<HTMLElement>('[data-pp-statement]');
if (root) start(root);
