/** 지운 직후 잠깐 동안 되돌릴 수 있게 한다. */
import { showToast } from './toast';

const UNDO_KEY = 'foms:mdel:undo';

export interface Undo {
  order_id?: string | number | null;
  customer_name?: string;
  undo_seconds?: number;
  until?: number;
}

export interface Reply {
  success?: boolean;
  code?: string;
  error?: string;
  message?: string;
  data?: Undo;
  __status?: number;
}

function readUndo(): Undo | null {
  try {
    const raw = window.sessionStorage.getItem(UNDO_KEY);
    if (!raw) { return null; }
    const obj = JSON.parse(raw);
    return (obj && typeof obj === 'object') ? obj : null;
  } catch (e) { return null; /* 저장소가 막혔거나 값이 깨졌으면 없는 것으로 본다. */ }
}

export function writeUndo(obj: Undo): void {
  try { window.sessionStorage.setItem(UNDO_KEY, JSON.stringify(obj)); } catch (e) { /* 사생활 보호 창은 저장을 막는다. 되돌리기 띠만 안 뜬다. */ }
}

function clearUndo(): void {
  try { window.sessionStorage.removeItem(UNDO_KEY); } catch (e) { /* 저장소가 막혔으면 지울 것도 없다. */ }
}

export async function postJson(url: string, body: object): Promise<Reply> {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify(body || {})
  });
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; /* 답이 JSON 이 아니면 아래에서 까닭을 채운다. */ }
  if (!data || typeof data !== 'object') {
    data = { success: false, code: 'BAD_RESPONSE', error: '서버 응답을 읽지 못했어요.' };
  }
  data.__status = res.status;
  return data;
}

export function renderUndoToastIfAny(): void {
  const undo = readUndo();
  if (!undo || !undo.order_id) { return; }
  clearUndo();
  const remaining = (undo.until || 0) - Date.now();
  if (remaining <= 300) { return; }
  const label = '휴지통으로 옮겼어요' + (undo.customer_name ? ' · ' + undo.customer_name : '');
  showToast(label, {
    actionLabel: '되돌리기',
    duration: Math.min(remaining, (undo.undo_seconds || 5) * 1000),
    onAction: async function (el, btn) {
      btn.disabled = true;
      if (el.__timer) { clearTimeout(el.__timer); }
      try {
        const data = await postJson('/api/orders/' + undo.order_id + '/mobile-restore', {});
        if (!data.success) {
          showToast(data.error || data.message || '되돌리지 못했어요. PC 휴지통에서 복원해 주세요.');
          return;
        }
        showToast('되돌렸어요', { duration: 1800 });
        setTimeout(function () { window.location.reload(); }, 900);
      } catch (e) {
        showToast('네트워크 오류로 되돌리지 못했어요. PC 휴지통에서 복원해 주세요.');
      }
    }
  });
}
