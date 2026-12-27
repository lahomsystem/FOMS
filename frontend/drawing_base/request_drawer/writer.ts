/** 알림을 읽었다고 적거나 치우는 요청을 보낸다. 공용 머리의 알림 코드가 있으면 그것으로 보낸다. */

type Send = (url: string, options: RequestInit) => Promise<Response>;
type WithWriter = Window & { FOMSNotificationWrite?: { fetch?: Send } };

/** 서버는 이 머리글이 없는 알림 쓰기를 받지 않는다. */
export const WRITE_HEADER = { 'X-FOMS-Notification-Write': '1' };

export function sharedSend(): Send | null {
  const writer = (window as WithWriter).FOMSNotificationWrite;
  return typeof writer?.fetch === 'function' ? (url, options) => writer.fetch!(url, options) : null;
}
