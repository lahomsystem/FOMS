/** 주문이 바뀐 것을 확인하는 단추와, 바뀐 내역이 있는 자리로 옮겨 주는 단추. */
import { reasonText } from '../../shell/api';
import { ask } from '../../shell/hub';

const FAILED = '확인 처리 실패';

/** 확인한 사람과 때. 답의 바깥 칸에 적혀 온다. */
interface Acked {
  success?: boolean;
  message?: unknown;
  acked_by_name?: string;
  acked_at?: string;
}

/** 알림을 띄우는 스크립트가 없는 화면에서는 개발자 도구에만 남긴다. */
function toast(text: string): void {
  const show = ask<(text: string) => void>('showToast');
  if (show) show(text);
  else console.info(text);
}

/**
 * 화면에 보이는지 본다. 휴대폰에서는 PC 본문이 통째로 숨어 있어 그 안의 것으로는 옮겨 갈 수 없다.
 * 화면에 붙박인 요소는 보여도 `offsetParent` 가 null 이라 따로 가린다.
 */
function isVisible(element: HTMLElement): boolean {
  if (element.offsetParent !== null) return true;
  const { position, display } = getComputedStyle(element);
  return position === 'fixed' && display !== 'none';
}

/** 주소에 기록 탭을 적어 둔다. 브라우저가 주소 바꾸기를 막아도 하던 일은 이어 간다. */
function rememberTab(): void {
  try {
    const url = new URL(window.location.href);
    url.searchParams.set('tab', 'timeline');
    window.history.replaceState({}, '', url.toString());
  } catch { /* 주소는 못 바꿔도 화면은 이미 옮겼다. */ }
}

/** 옮겨 갈 자리. 앞에 있는 것부터 찾고 숨은 것은 건너뛴다. PC 의 변경 내역이 맨 앞이다. */
const PLACES = [
  '#dwOrderChangeFeed',
  '.dw-order-change-card.is-pending',
  '.foms-drawing-thread__msg--alert:not(.is-acked)',
  '.foms-drawing-thread__msg--alert',
  '.dw-order-change-badge',
];

function focusTimeline(): void {
  // 접힌 칸 안에 있는 것도 보이는 것으로 치도록 먼저 편다.
  const folded = document.querySelector<HTMLDetailsElement>('details.dw-secondary-collapse');
  if (folded) folded.open = true;
  const found = PLACES.map((selector) => document.querySelector<HTMLElement>(selector))
    .find((element) => element && isVisible(element));
  if (!found) {
    toast('변경 내역을 찾지 못했습니다. 화면을 새로고침해 주세요.');
    return;
  }
  found.scrollIntoView({ behavior: 'smooth', block: found.id === 'dwOrderChangeFeed' ? 'start' : 'center' });
  rememberTab();
}

/** 확인 단추를 걷고, 휴대폰의 한 줄 안내를 누가 언제 확인했는지로 바꾼다. */
function markAcked({ acked_by_name: who, acked_at: at }: Acked): void {
  document.querySelectorAll('.foms-drawing-thread__ack, .dw-order-change-ack-row').forEach((row) => row.remove());
  const line = document.getElementById('dwOrderChangeLine');
  if (!line) return;
  const count = line.getAttribute('data-order-change-lines');
  line.classList.add('foms-drawing-turn__change--done');
  const chip = line.querySelector('.foms-drawing-turn__change-chip');
  if (chip) chip.textContent = '확인함';
  line.querySelector('.foms-drawing-turn__change-act')?.remove();
  const text = line.querySelector('.foms-drawing-turn__change-text');
  if (text) text.textContent = `주문 변경${count ? ` ${count}줄` : ''}${who ? ` · ${who}` : ''}${at ? ` ${at}` : ''}`;
}

/** 확인하지 않았다는 표시를 모두 걷는다. 카드에 노란 표시가 남아 있으면 '확인됨'으로 바꾼다. */
function clearPending(): void {
  document.querySelectorAll('.dw-order-change-badge, .is-order-change').forEach((badge) => badge.remove());
  document.querySelectorAll('.dw-order-change-card.is-pending').forEach((card) => {
    card.classList.remove('is-pending');
    const badge = card.querySelector('.badge.bg-warning');
    if (!badge) return;
    badge.className = 'badge bg-light text-dark border ms-1';
    badge.textContent = '확인됨';
  });
  document.querySelector('.dw-order-change-feed__head .badge.bg-warning')?.remove();
}

async function sendAck(url: string): Promise<Acked> {
  const response = await fetch(url, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: '{}',
  });
  const answer = await response.json() as Acked | null;
  if (!response.ok || !answer?.success) throw new Error(reasonText(answer?.message) || FAILED);
  return answer;
}

async function acknowledge(button: HTMLButtonElement): Promise<void> {
  const url = button.closest('[data-ack-url]')?.getAttribute('data-ack-url');
  if (!url) return;
  button.disabled = true;
  try {
    markAcked(await sendAck(url));
    clearPending();
    toast('주문 변경을 확인했습니다.');
  } catch (error) {
    button.disabled = false;
    toast((error instanceof Error && error.message) || FAILED);
  }
}

export function startOrderChange(): void {
  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    const button = target?.closest<HTMLButtonElement>('[data-dw-order-change-ack]');
    if (target?.closest('[data-dw-order-change-focus]')) {
      event.preventDefault();
      focusTimeline();
    } else if (button) {
      event.preventDefault();
      void acknowledge(button);
    }
  });
}
