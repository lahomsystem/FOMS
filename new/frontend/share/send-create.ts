/** 링크 만들기와 주소 복사. */
import { ask } from '../shell/hub';
import { refreshList } from './send-list';
import {
  type Created, buttonOf, currentOrderId, errorLabel, flash, modalElement, postJson, sending, setNotice, showIssued,
} from './send-parts';

type Say = (text: string) => void;

/**
 * 고치던 내용이 있으면 먼저 저장한다. 고객은 저장된 내용을 보므로 저장하지 않고 보내면 화면과 다른 것을 보게 된다.
 * 저장을 맡은 스크립트가 실리지 않았으면 그대로 진행한다.
 */
export async function ensureSaved(say: Say): Promise<boolean> {
  const save = ask<(say: Say) => Promise<boolean>>('fomsErpEnsureSavedForSend');
  if (typeof save !== 'function') return true;
  return save(say).catch(() => false);
}

/** 문서에는 같은 이름의 동그라미가 두 벌 있을 수 있어 보이는 창의 것을 읽는다. */
function chosenKind(): string {
  return (modalElement() ?? document).querySelector<HTMLInputElement>('input[name="erp-share-kind"]:checked')?.value ?? 'drawing';
}

async function requestLink(orderId: number, kind: string): Promise<void> {
  try {
    const reply = await postJson<Created>(`/api/share/create/${orderId}`, { kind });
    if (!reply?.success || !reply.data) {
      setNotice(`발급 실패 — ${errorLabel(reply?.error)}`);
      return;
    }
    const { share_id: shareId, url, kind: made, token } = reply.data;
    sending.issued = { shareId, url, kind: made, token };
    setNotice('');
    showIssued(url);
    await refreshList();
  } catch {
    setNotice(`발급 실패 — ${errorLabel('network')}`);
  }
}

export async function createLink(): Promise<void> {
  if (sending.busy) return;
  const kind = chosenKind();
  sending.busy = true;
  const button = buttonOf('erp-share-create-btn');
  try {
    if (!(await ensureSaved(setNotice))) return;
    // 새 주문은 위에서 저장된 뒤에야 번호가 생긴다.
    const orderId = currentOrderId();
    if (!orderId) {
      setNotice('저장 후 공유할 수 있습니다.');
      return;
    }
    if (button) button.disabled = true;
    await requestLink(orderId, kind);
  } finally {
    sending.busy = false;
    if (button) button.disabled = false;
  }
}

function copyBySelecting(input: HTMLInputElement): boolean {
  try {
    input.focus();
    input.select();
    return document.execCommand('copy');
  } catch {
    return false;
  }
}

async function copyText(input: HTMLInputElement): Promise<boolean> {
  // 보안 연결이 아니면 clipboard 가 없다.
  if (typeof navigator.clipboard?.writeText !== 'function') return copyBySelecting(input);
  return navigator.clipboard.writeText(input.value).then(() => true, () => copyBySelecting(input));
}

export async function copyLink(): Promise<void> {
  const input = document.getElementById('erp-share-url') as HTMLInputElement | null;
  if (!input?.value) return;
  const copied = await copyText(input);
  setNotice(copied ? '' : '복사에 실패했습니다 — 주소를 길게 눌러 복사하세요.');
  if (copied) flash(buttonOf('erp-share-copy-btn'), '복사됨');
}
