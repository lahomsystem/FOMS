/** 도면이 두 장 이상일 때 진행할 도면을 골라 "도면 확인했어요"를 보낸다. 고르지 않은 도면은 최종 도면에서 빠진다. */
import { setStatus } from '../upload/send';
import { postJson } from './as-receive-call';

interface Picks { keys: string[]; chosen: string[]; dropped: string[] }

function picks(): Picks {
  const boxes = Array.from(document.querySelectorAll<HTMLInputElement>('[data-pp-receive-pick] input[type="checkbox"]'));
  const numberOf = (box: HTMLInputElement): string => `${box.dataset.ppPickNo ?? ''}번`;
  const on = boxes.filter((box) => box.checked);
  return { keys: on.map((box) => box.value), chosen: on.map(numberOf), dropped: boxes.filter((box) => !box.checked).map(numberOf) };
}

function question({ chosen, dropped }: Picks): string {
  const tail = '도면을 확인했다고 저희에게 알릴까요? 고객 확인 단계로 넘어갑니다.';
  if (!dropped.length) return tail;
  return `${chosen.join(', ')} 도면만 진행합니다. ${dropped.join(', ')} 도면은 빠지고 만들지 않습니다.\n\n${tail}`;
}

async function send(button: HTMLButtonElement): Promise<void> {
  const picked = picks();
  if (!picked.keys.length) {
    setStatus('진행할 도면을 하나 이상 골라 주세요.', true);
    return;
  }
  if (!window.confirm(question(picked))) return;
  button.disabled = true;
  setStatus('보내는 중…');
  try {
    await postJson(button.dataset.ppReceiveUrl!, { final_drawing_keys: picked.keys }, '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
    window.location.reload();
  } catch (error) {
    setStatus((error as Error).message, true);
    button.disabled = false;
  }
}

function onClick({ target }: MouseEvent): void {
  const button = (target as Element).closest<HTMLButtonElement>('[data-pp-receive-url]');
  if (button && !button.disabled) void send(button);
}

/** 단추는 문서에서 듣는다. 고르는 칸이 없는 화면에는 이 단추도 없다. */
export function bindReceivePick(): void {
  document.addEventListener('click', onClick);
}
