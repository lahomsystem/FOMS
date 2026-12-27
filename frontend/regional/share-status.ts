/** 고객에게 도면과 계약서를 보낼지 묻는 창. 보낼 수 있는지는 서버가 정한다. */

import { listen } from '../shell/listen';

let current: { orderId: string; btn: Element; retry: boolean } | null = null;
let busy = false;

function el(id: string): HTMLElement | null { return document.getElementById(id); }

/** 창 안에 늘 있는 자리. */
function part(id: string): HTMLElement { return el(id) as HTMLElement; }

function showError(text: string): void {
  const box = el('erpRshareError');
  if (!box) return;
  box.textContent = text || '';
  box.hidden = !text;
}

function closeModal(): void {
  const modal = el('erpRshareModal');
  if (modal) modal.hidden = true;
  current = null;
  busy = false;
}

/** 단추에 서버가 적어 둔 값. */
function readButton(btn: Element) {
  const read = (name: string): string => btn.getAttribute(name) || '';
  return {
    orderId: read('data-order-id'),
    customer: read('data-customer'),
    retry: read('data-mode') === 'retry',
    reason: read('data-reason-label'),
    tail: read('data-phone-tail'),
    haud: read('data-haud') === '1',
    first: read('data-first-sent'),
    round: parseInt(read('data-round') || '0', 10),
  };
}

type Ask = ReturnType<typeof readButton>;

function titleOf({ retry, reason, first }: Ask): string {
  if (retry) return '도면과 계약서를 다시 보낼까요?';
  if (reason.indexOf('직접') === 0) return '직접 올린 도면을 보낼까요?';
  return first ? '고객에게 고친 도면을 다시 보낼까요?' : '고객에게 도면을 보낼까요?';
}

function noteOf({ retry, reason, tail, haud }: Ask): string {
  const note = '보내면 고객 휴대폰' + (tail ? '(끝 ' + tail + ')' : '') +
    '으로 도면+계약서 알림톡이 갑니다.' +
    (haud ? ' 상담은 하우드 채널톡에 열립니다.' : '');
  return retry && reason ? '지난번에 못 보낸 이유: ' + reason + '. ' + note : note;
}

function openModal(btn: Element): void {
  const modal = el('erpRshareModal');
  if (!modal) return;
  const ask = readButton(btn);
  current = { orderId: ask.orderId, btn: btn, retry: ask.retry };
  part('erpRshareTitle').textContent = titleOf(ask);
  part('erpRshareCustomer').textContent = ask.customer;
  part('erpRshareOrderNo').textContent = ask.orderId;
  part('erpRshareHaud').hidden = !ask.haud;
  part('erpRshareFirstRow').hidden = !ask.first;
  part('erpRshareFirst').textContent = ask.first;
  part('erpRshareRoundRow').hidden = !(ask.round > 1);
  part('erpRshareRound').textContent = ask.round > 1 ? ((ask.round - 1) + '번째 수정') : '';
  part('erpRshareNote').textContent = noteOf(ask);
  part('erpRshareNo').hidden = ask.retry;
  showError('');
  modal.hidden = false;
}

/** 답을 읽는다. 읽지 못했거나 서버가 막았으면 까닭을 담아 던진다. */
async function readAnswer(res: Response): Promise<void> {
  let data: { success?: boolean; error?: string; message?: string } | null;
  try {
    data = await res.json();
  } catch {
    throw new Error(
      res.redirected || res.status === 401 || res.status === 403
        ? '로그인이 만료되었거나 권한이 없습니다. 새로고침 후 다시 해 주세요.'
        : '서버 응답을 읽을 수 없습니다 (HTTP ' + res.status + ')'
    );
  }
  if (!data?.success) throw new Error(data?.error || data?.message || '처리하지 못했습니다.');
}

async function post(action: 'send' | 'dismiss'): Promise<void> {
  if (!current || busy) return;
  busy = true;
  const yes = part('erpRshareYes') as HTMLButtonElement;
  const no = part('erpRshareNo') as HTMLButtonElement;
  yes.disabled = true;
  no.disabled = true;
  showError('');
  try {
    const res = await fetch('/api/regional-share/' + encodeURIComponent(current.orderId) + '/' + action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    });
    await readAnswer(res);
    window.location.reload();
  } catch (error) {
    busy = false;
    yes.disabled = false;
    no.disabled = false;
    showError(String((error as Error | null)?.message || error || '처리 중 오류가 났습니다.'));
  }
}

function onClick(event: MouseEvent): void {
  const target = event.target;
  if (!(target instanceof Element)) return;
  const open = target.closest('.js-regional-share-open');
  if (open) { event.preventDefault(); openModal(open); return; }
  if (target.closest('#erpRshareYes')) { post('send'); return; }
  if (target.closest('#erpRshareNo')) { post('dismiss'); return; }
  if (target.id === 'erpRshareModal' && !busy) closeModal();
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Escape' && current && !busy) closeModal();
}

/** 창 열기 · 보내기 · 닫기를 단다. `leaving` 으로 거두지 않으면 화면에 다시 왔을 때 알림톡이 두 번 나간다. */
export function startShareStatus(leaving: AbortSignal): void {
  listen(leaving, document, 'click', onClick);
  listen(leaving, document, 'keydown', onKeydown);
}
