/** 사람마다의 확인 · 읽음을 서버에 적는다. */

import { ask } from '../../shell/hub';

interface Writer {
  fetch(url: string, options: RequestInit): Promise<Response>;
}

interface Badge {
  refresh?: (options: { force: boolean; reason: string }) => void;
}

interface Answer {
  success?: boolean;
  message?: unknown;
  error?: unknown;
}

export function postState(notifId: string | undefined, path: 'ack' | 'read', reason: string): void {
  // 같은 곳에서 보냈다는 머리글을 붙여 주는 알림 저장 함수로 보낸다.
  const writer = ask<Writer>('FOMSNotificationWrite');
  if (!notifId || !writer) return;
  try {
    writer.fetch(`/erp/api/notifications/${encodeURIComponent(notifId)}/${path}`, {
      method: 'POST',
      headers: { 'Accept': 'application/json' },
    })
      .then((response) => response.json() as Promise<Answer | null>)
      .then((answer) => {
        if (!answer || answer.success !== true) {
          console.warn(`[drawing-alert] ${path} 실패:`, answer && (answer.message || answer.error));
        }
        const badge = path === 'read' ? ask<Badge>('FOMSNotificationBadge') : null;
        if (badge && typeof badge.refresh === 'function') badge.refresh({ force: true, reason });
      })
      .catch((error: unknown) => { console.warn(`[drawing-alert] ${path} 오류:`, error); });
  } catch (error) {
    console.warn('[drawing-alert] write helper 오류:', error);
  }
}
