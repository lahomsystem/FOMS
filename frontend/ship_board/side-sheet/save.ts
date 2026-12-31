/** 세부 창에서 고친 시공시간을 저장한다. */
import { reasonText } from '../../shell/api';
import { reloadScreen } from '../lib/reload-screen';
import { saveInLine } from '../lib/save-line';
import { closeDrawer, drawerBody, make } from './drawer';

interface Answer {
  success?: boolean;
  message?: string;
  error?: string;
}

function makeErrorLine(): HTMLElement {
  const line = make('p', 'foms-pc-ship-drawer__err', '');
  line.setAttribute('role', 'alert');
  const foot = drawerBody().querySelector('.foms-ship-sheet__foot');
  if (foot) foot.before(line);
  else drawerBody().append(line);
  return line;
}

function showError(text: string): void {
  const line = drawerBody().querySelector('.foms-pc-ship-drawer__err') ?? makeErrorLine();
  line.textContent = text;
}

/** 시공시간만 보낸다. 현장 메모는 여기서 읽기만 하므로 보내면 표에 적은 것을 덮는다. */
function send(orderId: string, time: string): Promise<Response> {
  return fetch(`/api/erp/shipment/update/${encodeURIComponent(orderId)}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    body: JSON.stringify({ construction_time: time }),
  });
}

/** 저장하지 못한 까닭. 저장했으면 `null` 이다. */
async function refusal(response: Response): Promise<string | null> {
  if (response.status === 403) return '고칠 권한이 없어요';
  const answer = await response.json().catch(() => null) as Answer | null;
  if (response.ok && answer?.success) return null;
  return answer?.message || reasonText(answer?.error) || '저장하지 못했어요';
}

const writtenTime = (): string => drawerBody().querySelector<HTMLInputElement>('[data-tablet-assign-time]')?.value.trim() ?? '';

/** 앞 저장을 기다리는 사이 창을 닫거나 다른 줄을 열 수 있으니 값은 누를 때 읽는다. */
export async function save(button: HTMLButtonElement): Promise<void> {
  button.disabled = true;
  const time = writtenTime();
  try {
    const orderId = button.getAttribute('data-order-id') ?? '';
    const why = await refusal(await saveInLine(orderId, () => send(orderId, time)));
    if (why !== null) {
      showError(why);
      return;
    }
    closeDrawer();
    reloadScreen();
  } catch (error) {
    console.error('[pc-ship-sheet] 저장 실패:', error);
    showError('연결이 끊겨 저장하지 못했어요');
  } finally {
    button.disabled = false;
  }
}
