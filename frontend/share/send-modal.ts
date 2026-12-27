/** 직원 보내기 창. 열기 · 종류 고르기 · 단추 잇기. */
import { ask, offer } from '../shell/hub';
import { showModal } from '../shell/shared-scripts';
import { copyLink, createLink } from './send-create';
import { shareByKakao } from './send-kakao';
import { openHistory, refreshList, revoke } from './send-list';
import { sendByOwnPhone, sendIssued, sendQuickAlimtalk } from './send-message';
import { currentOrderId, modalElement, sending, setNotice, showIssued } from './send-parts';

/** 옛 스크립트와 함께 보는 표지. 먼저 실린 쪽만 단추를 맡아야 한 번 눌러 두 번 보내지 않는다. */
const BOUND = '__FOMS_SHARE_BOUND';

/**
 * 종류가 하나도 골라져 있지 않으면 처음 값(도면)을 고른다.
 * 주문 화면은 PC 조각과 휴대폰 조각을 둘 다 실었다가 한쪽을 지운다. 이름이 같은 동그라미가 두 벌이라 남은 쪽이 비어 있을 수 있다.
 */
function ensureKindChosen(): void {
  const choices = Array.from(modalElement()?.querySelectorAll<HTMLInputElement>('input[name="erp-share-kind"]') ?? []);
  if (choices.some((choice) => choice.checked)) return;
  const first = choices.find((choice) => choice.defaultChecked) ?? choices.find((choice) => choice.value === 'drawing') ?? choices[0];
  if (first) first.checked = true;
}

async function openShareModal(): Promise<void> {
  if (!currentOrderId()) return;
  sending.issued = null;
  showIssued('');
  setNotice('');
  ensureKindChosen();
  await refreshList();
  const modal = modalElement();
  if (modal) showModal(modal);
}

type Press = readonly [selector: string, run: (button: HTMLElement) => void];

const valueOf = (button: HTMLElement, name: string): string => button.getAttribute(name) ?? '';

/** 태블릿 실측 화면의 단추(`data-tmf-share-open`)는 그 화면이 스스로 맡는다. */
const PRESSES: readonly Press[] = [
  ['.erp-share-open-btn:not([data-tmf-share-open])', () => void openShareModal()],
  ['.erp-share-sms-self-btn', (button) => void sendByOwnPhone(valueOf(button, 'data-share-kind') || 'drawing')],
  ['#erp-share-create-btn', () => void createLink()],
  ['#erp-share-copy-btn', () => void copyLink()],
  ['#erp-share-kakao-btn', () => void shareByKakao()],
  ['#erp-share-sms-btn', () => void sendIssued('sms')],
  ['#erp-share-alimtalk-btn', () => void sendIssued('alimtalk')],
  ['.erp-share-alimtalk-quick-btn', (button) => void sendQuickAlimtalk(button as HTMLButtonElement)],
  ['[data-share-history]', (button) => void openHistory(valueOf(button, 'data-share-history'))],
  ['[data-share-history-open]', (button) => {
    window.open(`/api/share/history/${valueOf(button, 'data-share-history-open')}/page`, '_blank');
  }],
  ['[data-share-revoke]', (button) => void revoke(valueOf(button, 'data-share-revoke'))],
];

function onClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;
  for (const [selector, run] of PRESSES) {
    const button = event.target.closest<HTMLElement>(selector);
    if (!button) continue;
    event.preventDefault();
    run(button);
    return;
  }
}

if (!ask(BOUND)) {
  offer(BOUND, true, { forOldScripts: true });
  document.addEventListener('click', onClick); // perf-ok: 위에서 이미 달았는지 보므로 스크립트가 다시 돌아도 한 번만 단다
}
