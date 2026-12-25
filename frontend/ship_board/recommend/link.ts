/** 추천받은 AS 를 출고 일정에 넣고 뺀다. */
import { shell } from '../../shell/bridges/shell';
import { shared } from './shared';
import { post } from './targets';

interface Reply {
  ok: boolean;
  status: number;
  data: { success?: boolean; message?: string };
}

/** 로그인이 풀리면 서버가 200 으로 로그인 화면을 준다. JSON 이 아니면 실패로 본다. */
async function readReply(response: Response): Promise<Reply> {
  const { ok, status } = response;
  const text = await response.text();
  try {
    const data: unknown = JSON.parse(text);
    if (data && typeof data === 'object') return { ok, status, data };
  } catch (error) {
    console.warn('추천 답을 읽지 못했습니다.', error);
  }
  return { ok, status, data: { success: false, message: `서버 응답 오류 (${status})` } };
}

/** 단추에 적힌 시공 주문과 AS. */
function pairOn(button: Element): object {
  const number = (name: string): number => parseInt(button.getAttribute(name) ?? '', 10);
  return {
    shipment_order_id: number('data-shipment-order-id'),
    as_order_id: number('data-as-order-id'),
    as_info_id: button.getAttribute('data-as-info-id') ? number('data-as-info-id') : null,
  };
}

/** 바뀐 일정이 보이게 화면을 새로 받는다. 창은 화면이 온 뒤에 다시 받는다. */
function refreshScreen(): void {
  shared().needsReload = true;
  const erpShell = shell();
  if (typeof erpShell?.navigateByShell !== 'function') {
    window.location.reload();
    return;
  }
  const { pathname, search, hash } = window.location;
  void erpShell.navigateByShell(pathname + search + hash, { bypassCache: true });
}

export async function removeLink(button: HTMLButtonElement): Promise<void> {
  if (!window.confirm('이 AS 일정 연결을 삭제할까요?')) return;
  const { ok, data } = await readReply(await post('/cancel', pairOn(button)));
  if (ok && data.success) refreshScreen();
  else window.alert(data.message || '삭제 실패');
}

/** 넣는다. 서버가 덮어써도 되는지 물으면 직원에게 묻고 다시 보낸다. 직원이 그만두면 null 이다. */
async function askAndApply(button: HTMLButtonElement, force: boolean): Promise<Reply | null> {
  const send = async (forced: boolean): Promise<Reply> => readReply(await post('/apply', { ...pairOn(button), force: forced }));
  const reply = await send(force);
  const message = reply.data.message ?? '';
  const mayForce = !(reply.ok && reply.data.success) && reply.status === 409 && message.includes('force');
  if (!mayForce) return reply;
  return window.confirm(`${message}\n\n강제로 덮어쓸까요?`) ? send(true) : null;
}

export async function addLink(button: HTMLButtonElement): Promise<void> {
  const complaint = button.closest('.js-asrec-card')?.querySelector('.js-asrec-err');
  if (complaint) complaint.textContent = '';
  const scheduled = button.getAttribute('data-already-scheduled') === '1';
  if (scheduled && !window.confirm('이미 방문일이 있는 AS입니다. 출고 일정으로 덮어쓸까요?')) return;
  try {
    const reply = await askAndApply(button, scheduled);
    if (!reply) return;
    if (reply.ok && reply.data.success) {
      button.disabled = true;
      button.textContent = '추가 완료';
      refreshScreen();
    } else if (complaint) complaint.textContent = reply.data.message || '적용 실패';
  } catch (error) {
    const reason = error instanceof Error && error.message ? ` (${error.message})` : '';
    const text = `적용 중 오류가 발생했습니다${reason}`;
    if (complaint) complaint.textContent = text;
    else window.alert(text);
  }
}
