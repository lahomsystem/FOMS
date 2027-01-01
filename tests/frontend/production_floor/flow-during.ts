/** 화면을 받는 사이에 일어난 일을 시험에서 만든다. */
import { vi } from 'vitest';
import type { Scene } from './home-screen';

/** 화면을 `turn` 번째로 받기 시작한 바로 뒤, 답이 오기 전에 `act` 를 한다. 표시를 받는 요청은 세지 않는다. */
export const whileLoading = (act: () => unknown, turn = 1): NonNullable<Scene['before']> => () => {
  const send = window.fetch;
  let asked = 0;
  vi.stubGlobal('fetch', (url: string, init?: RequestInit) => {
    const answer = send(url, init);
    if (!String(url).startsWith('/api/')) {
      asked += 1;
      if (asked === turn) act();
    }
    return answer;
  });
};

/** 담기 · 끝내기나 펜 기록 저장을 마쳤다고 알린다. */
export const wrote = (): void => { document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: {} })); };
