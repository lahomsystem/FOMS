/** 직원이 창을 그냥 닫았을 때 부른 쪽에 줄 답. 단추는 풀리고, 물음 글이 오류처럼 또 뜨지는 않는다. */
import { toast } from '../lib/toast';

export const NOT_MOVED = '넘기지 않고 그대로 두었습니다.';
const NOT_HELD = '보류하지 않았습니다.';

/** 읽어 둔 내용으로 답을 새로 만든다. 처음 답은 창을 보는 동안 시간 제한에 걸려 읽을 수 없게 됐을 수 있다. */
export function answerWith(first: Response, body: object, status = first.status): Response {
  const headers = new Headers(first.headers);
  headers.delete('Content-Length');
  headers.delete('Content-Encoding');
  return new Response(JSON.stringify(body), { status, statusText: first.statusText, headers });
}

/** `code` 는 남긴다. 빠지면 다른 탭에서 먼저 바꿨다고 알리는 화면이 있다. */
export function quietAnswer(first: Response, body: object, what: 'move' | 'hold'): Response {
  const text = what === 'move' ? NOT_MOVED : NOT_HELD;
  return answerWith(first, { ...body, error: text, message: text });
}

/**
 * 부른 쪽은 답의 글을 경고창으로 띄운다. 스스로 닫은 것은 잘못된 일이 아니므로 화면 아래에 잠깐만 알린다.
 * '저장은 됐지만 …' 처럼 다른 줄이 함께 있으면 그 줄은 경고창으로 띄운다.
 */
export function quietAlerts(): void {
  const original = window.alert;
  window.alert = function quietAlert(this: unknown, message?: unknown): void { // noqa: FOMS1 — 경고창은 화면마다 따로 띄운다
    const lines = String(message ?? '').split('\n');
    const mine = [NOT_MOVED, NOT_HELD].find((text) => lines.some((line) => line.includes(text)));
    if (!mine) {
      original.call(window, message as string);
      return;
    }
    const rest = lines.filter((line) => line.trim() && !line.includes(mine));
    if (rest.length) original.call(window, rest.join('\n'));
    else toast(mine);
  };
}
