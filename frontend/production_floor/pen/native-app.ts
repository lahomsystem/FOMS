/** 공장 태블릿 앱과 글을 주고받는 자리. 이름과 값의 꼴은 `android/foms-tablet/BRIDGE.md` 가 정한다. */

export const PROTO = 1;

/** 앱이 문서를 열 때 넣어 두는 것. 앱은 `recv` 를 불러 웹에 글을 보낸다. */
export interface TabletApp {
  proto?: number;
  recv?: (message: unknown) => void;
}

/** 앱이 보낸 글. 칸은 갈래(`t`)마다 다르므로 쓰는 쪽이 하나씩 가려서 읽는다. */
export type AppMessage = Record<string, unknown> & { t?: unknown };

export interface Place {
  x: number;
  y: number;
  w: number;
  h: number;
}

type TabletWindow = Window & {
  FomsTabletNative?: { postMessage: (text: string) => void };
  fomsCsrfToken?: () => string;
};

/** 앱에 글을 보낸다. 앱이 받지 못해도 웹은 하던 일을 그대로 한다. */
export function post(message: { t: string } & Record<string, unknown>): void {
  try {
    (window as TabletWindow).FomsTabletNative?.postMessage(JSON.stringify(message));
  } catch { /* 앱이 없거나 닫히는 중이다 */ }
}

/** 진단과 녹화를 서버로 보낼 때의 머리글. */
export function jsonHeaders(): Record<string, string> {
  const token = (window as TabletWindow).fomsCsrfToken;
  return { 'Content-Type': 'application/json', Accept: 'application/json', ...(typeof token === 'function' && { 'X-CSRFToken': token() }) };
}
