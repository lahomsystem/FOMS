/** 알림 쓰기 도움의 시작 파일. 다른 스크립트가 `window.FOMSNotificationWrite` 로 찾아 쓰므로 문서마다 한 번만 건다. */
import { writeFetch } from './write';

type WithWrite = Window & { FOMSNotificationWrite?: { fetch: typeof writeFetch } };

(window as WithWrite).FOMSNotificationWrite ||= { fetch: writeFetch };
