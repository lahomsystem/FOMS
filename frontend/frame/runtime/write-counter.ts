/** 아직 끝나지 않은 저장과 올리기를 센다. 그사이에 화면을 새로 읽으면 요청이 끊긴다. */

type MarkedRequest = XMLHttpRequest & { __fomsReleaseWatchWrite?: boolean };

let writing = 0;

export const isWriting = (): boolean => writing > 0;

function isWrite(method: unknown): boolean {
  return !['GET', 'HEAD', 'OPTIONS'].includes(String(method || 'GET').toUpperCase());
}

function countFetch(): void {
  const original = window.fetch;
  window.fetch = function countedFetch(this: unknown, ...args: Parameters<typeof fetch>) { // noqa: FOMS1 — 모든 화면의 요청을 세야 한다
    const [input, init] = args;
    const method = init?.method || (input && typeof input === 'object' && 'method' in input && input.method);
    const reply = original.apply((this || window) as Window & typeof globalThis, args);
    // 시험이나 다른 도구가 바꿔 둔 fetch 는 약속이 아닌 것을 돌려주기도 한다.
    if (isWrite(method) && typeof reply?.then === 'function') {
      writing += 1;
      const done = (): void => { writing -= 1; };
      reply.then(done, done);
    }
    return reply;
  };
}

function countXhr(): void {
  const proto = XMLHttpRequest.prototype;
  const { open, send } = proto;
  proto.open = function countedOpen(this: MarkedRequest, ...args: unknown[]) {
    this.__fomsReleaseWatchWrite = isWrite(args[0]);
    return open.apply(this, args as Parameters<typeof open>);
  };
  proto.send = function countedSend(this: MarkedRequest, ...args) {
    if (!this.__fomsReleaseWatchWrite) return send.apply(this, args);
    const done = (): void => {
      this.removeEventListener('loadend', done);
      writing -= 1;
    };
    writing += 1;
    this.addEventListener('loadend', done);
    try {
      return send.apply(this, args);
    } catch (error) {
      done();
      throw error;
    }
  };
}

/** 한 문서에서 한 번만 부른다. 위조 요청을 막는 표시를 붙이는 코드가 `fetch` 를 먼저 감싼 뒤여야 한다. */
export function countWrites(): void {
  countFetch();
  countXhr();
}
