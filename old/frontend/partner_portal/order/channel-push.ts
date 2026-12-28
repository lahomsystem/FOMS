/**
 * 본사 영발방과 발주방에 주문을 보낸다. 보낼 글은 서버가 만든다.
 * 영발은 실측을 마친 주문만 나간다. 실측 예정인 주문은 "실측 끝 · 도면 요청"이 도면 단계로 넘기며 서버가 한 번 보낸다.
 */
import { jsonBody, post } from '../upload/send';
import { teller } from './forms';

type Kind = 'measurement' | 'drawing';
interface PushState { pushed?: boolean; sent_label?: string; open?: boolean; reason?: string }
type States = Partial<Record<Kind, PushState>>;
interface Missing { missing?: string[] }

/** 저장한 주문. `stage` 는 지금 단계, `missing` 은 도면을 요청하려면 더 넣어야 할 것이다. */
export interface Created extends Missing { order_id: number; stage?: string }

const LABELS: Record<Kind, string> = { measurement: '영발', drawing: '발주' };
const WAITING: Record<Kind, string> = { measurement: '도면 요청 뒤', drawing: '승인 뒤' };

const listed = (lines: readonly string[]): string => `\n- ${lines.join('\n- ')}`;

/** 몸통이 없으면 GET 이다. 더 넣어야 할 것이 있어 거절했으면 그 목록도 까닭에 잇는다. */
function request<T>(url: string, body?: object): Promise<T> {
  return post<T>(url, body ? jsonBody(body) : { method: 'GET' }, (reason, answer) => {
    const missing = (answer?.data as Missing | null | undefined)?.missing ?? [];
    return (reason || '보내지 못했습니다. 잠시 뒤 다시 시도해 주세요.') + (missing.length ? listed(missing) : '');
  });
}

/** 보낸 적이 있으면 바뀐 내용을 적게 한다. 서버도 그것이 없으면 거절한다. 그만두면 null. */
async function send(url: string, kind: Kind, isSent: boolean): Promise<{ state?: States } | null> {
  if (!isSent) return window.confirm(`본사 ${LABELS[kind]}방으로 보낼까요?`) ? request(url, { kind }) : null;
  const note = window.prompt(`${LABELS[kind]}방에 다시 보냅니다. 무엇이 바뀌었는지 적어 주세요.`);
  if (note === null) return null;
  if (!note.trim()) throw new Error('바뀐 내용을 적어야 다시 보낼 수 있습니다.');
  return request(url, { kind, change_note: note.trim() });
}

function noteText(states: States): string {
  return (['measurement', 'drawing'] as const).map((kind) => {
    const { pushed, sent_label: sentLabel, open } = states[kind] ?? {};
    if (pushed) return `${LABELS[kind]} 보냄 ${sentLabel}`;
    return `${LABELS[kind]} ${open ? '아직 안 보냄' : WAITING[kind]}`;
  }).join(' · ');
}

const kindOf = (button: Element): Kind => button.getAttribute('data-pp-push') as Kind;

function apply(panel: HTMLElement, states: States): void {
  const note = panel.querySelector('[data-pp-push-note]');
  if (note) note.textContent = noteText(states);
  panel.querySelectorAll<HTMLButtonElement>('[data-pp-push]').forEach((button) => {
    const { pushed, open, reason } = states[kindOf(button)] ?? {};
    button.setAttribute('data-pp-pushed', pushed ? '1' : '0');
    button.disabled = !open;
    if (!open && reason) button.title = reason;
  });
}

function bindPanel(panel: HTMLElement): void {
  const url = panel.getAttribute('data-pp-push-url')!;
  const say = teller(panel.querySelector('[data-pp-push-status]'));
  let isBusy = false; // 두 단추가 함께 쓴다

  panel.querySelector('[data-pp-push-preview]')?.addEventListener('click', async () => {
    say('글을 만드는 중…');
    try {
      const { text, state } = await request<{ text?: string; state?: States }>(url);
      const box = panel.querySelector<HTMLTextAreaElement>('[data-pp-push-text]');
      if (box) box.value = text || '';
      apply(panel, state ?? {});
      say('');
    } catch (error) {
      say((error as Error).message, true);
    }
  });

  async function onSend(button: HTMLButtonElement): Promise<void> {
    if (isBusy) return;
    const kind = kindOf(button);
    isBusy = true;
    button.disabled = true;
    let result: { state?: States } | null = null;
    try {
      say('보내는 중…');
      result = await send(url, kind, button.getAttribute('data-pp-pushed') === '1');
      say(result ? `${LABELS[kind]}방에 보냈습니다.` : '');
    } catch (error) {
      say((error as Error).message, true);
    }
    isBusy = false;
    if (result) apply(panel, result.state ?? {});
    else button.disabled = false; // 그만뒀거나 실패했으면 누르기 전처럼
  }
  panel.querySelectorAll<HTMLButtonElement>('[data-pp-push]').forEach((button) => {
    button.addEventListener('click', () => { void onSend(button); });
  });
}

/** 조건은 서버가 다시 본다. 넘어가면 영발방으로 한 번 나간다. */
function bindDrawingRequest(panel: HTMLElement): void {
  const button = panel.querySelector<HTMLButtonElement>('[data-pp-request-drawing]');
  button?.addEventListener('click', async () => {
    if (!window.confirm('실측을 마쳤나요? 도면 단계로 넘기고 본사 영발방으로 보냅니다.')) return;
    button.disabled = true;
    try {
      const done = await request<{ push_note?: string } | null>(panel.getAttribute('data-pp-request-url')!, {});
      window.alert(`도면을 요청했습니다.${done?.push_note ? `\n${done.push_note}` : ''}`);
      window.location.reload();
    } catch (error) {
      window.alert((error as Error).message);
      button.disabled = false;
    }
  });
}

export function bindChannelPush(): void {
  document.querySelectorAll<HTMLElement>('[data-pp-channel-push]').forEach((panel) => {
    bindPanel(panel);
    bindDrawingRequest(panel);
  });
}

/** 새 주문을 저장하고 사진까지 올린 뒤에 부른다. 도면 단계면 묻지 않고 영발방으로 한 번 보내고, 실측 예정이면 다음 할 일을 알린다. */
export async function afterCreate(url: string, created: Created, isMeasured = false): Promise<void> {
  if (created.stage !== 'DRAWING') {
    const missing = created.missing ?? [];
    window.alert(isMeasured && missing.length
      ? `실측 예정으로 저장했습니다. 도면을 요청하려면 더 넣어 주세요.${listed(missing)}\n\n다 넣은 뒤 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.`
      : '실측 예정으로 저장했습니다. 실측을 마치면 주문 화면에서 "실측 끝 · 도면 요청"을 눌러 주세요.');
    return;
  }
  if (!url) return;
  try {
    await request(url, { kind: 'measurement' });
  } catch (error) {
    window.alert(`영발방에 보내지 못했습니다: ${(error as Error).message}\n주문 화면의 "영발 PUSH"로 다시 보내 주세요.`);
  }
}
