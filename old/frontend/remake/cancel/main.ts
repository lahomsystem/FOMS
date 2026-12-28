/** 재시공 접수를 취소하고 이어서 AS 접수 창을 연다. */

import { reasonText } from '../../shell/api';
import { post, remakeUrl, settle } from '../lib/server';

type SharedWindow = Window & {
  __FOMS_REMAKE_CANCEL_BOUND?: boolean;
  /** 시공 화면 스크립트의 AS 접수 창 열기. */
  openAsAcceptModal?: (orderId: string) => void;
};

const QUESTION = '재시공 접수를 취소하고 AS 접수로 바꿀까요?\n도면팀에도 잘못 접수해 취소했다고 알립니다.';
const REFUSED = '취소하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';

const shared = window as SharedWindow;
let busy = false;

function reload(): void {
  window.location.reload();
}

/** 재시공 때 적은 글을 AS 내용에 미리 넣는다. 취소는 이미 끝났으므로 AS 창을 그냥 닫아도 화면을 다시 읽는다. */
function openAs(orderId: string, note: string): void {
  if (typeof shared.openAsAcceptModal !== 'function') {
    reload();
    return;
  }
  shared.openAsAcceptModal(orderId);
  const content = document.querySelector<HTMLTextAreaElement>('#erp-cons-as-content');
  if (content && note) content.value = note;
  const modal = document.getElementById('erpConstructionAsAcceptModal');
  if (modal) modal.addEventListener('hidden.bs.modal', reload, { once: true });
  else reload();
}

async function cancel(button: HTMLButtonElement): Promise<void> {
  const orderId = button.getAttribute('data-remake-cancel');
  if (!orderId || busy || !window.confirm(QUESTION)) return;
  busy = true;
  button.disabled = true;
  const key = `remake-cancel-${orderId}-${Date.now()}`;
  const answer = await settle<{ remake?: { note?: string } }>(
    post(remakeUrl(orderId, '/cancel'), { Accept: 'application/json', 'Idempotency-Key': key }, { idempotency_key: key }),
    REFUSED,
  );
  busy = false;
  button.disabled = false;
  if (answer.success) openAs(orderId, String(answer.data?.remake?.note || '').trim());
  else window.alert(answer.message || reasonText(answer.error) || REFUSED);
}

if (!shared.__FOMS_REMAKE_CANCEL_BOUND) {
  // noqa: FOMS1 — 옛 스크립트와 새 스크립트가 함께 실려도 한쪽만 묶이게 하는 표시
  shared.__FOMS_REMAKE_CANCEL_BOUND = true;
  document.addEventListener('click', (event) => { // perf-ok: 위 표시로 탭마다 한 번만 묶는다
    const button = (event.target as Element).closest<HTMLButtonElement>('[data-remake-cancel]');
    if (!button) return;
    event.preventDefault();
    void cancel(button);
  });
}
