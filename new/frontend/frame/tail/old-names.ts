/** 아직 옛 코드로 도는 화면이 이름으로 부르는 것들. */

import { ask, offer } from '../../shell/hub';
import { bell } from './bell-count';
import { role } from './signed-in';

interface Offcanvas { getOrCreateInstance(element: Element): { show(): void } }

const forOldScripts = { forOldScripts: true };

async function loadGlobalNotificationBadge(force?: boolean): Promise<number | undefined> {
  return bell()?.refresh({ force: Boolean(force) });
}

/** 알림 창 단추가 있으면 누르고, 없는 화면에서는 창을 바로 연다. */
async function loadGlobalNotifications(): Promise<void> {
  const opener = document.querySelector<HTMLElement>('[data-foms-notif-open]');
  if (opener) {
    opener.click();
    return;
  }
  const sheet = document.getElementById('erp-mobile-notification-sheet');
  const { Offcanvas } = (window.bootstrap ?? {}) as { Offcanvas?: Offcanvas };
  if (sheet) Offcanvas?.getOrCreateInstance(sheet).show();
}

/** 내 것만 보기는 ERP 화면에만 있다. 다른 화면에서는 아무 일도 하지 않는다. */
function toggleGlobalMineOnly(): void {
  ask<{ toggle(): void }>('FOMS_ERP_MINE_ONLY')?.toggle();
}

function escapeHtml(text?: string | null): string {
  if (!text) return '';
  return text.replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

offer('loadGlobalNotificationBadge', loadGlobalNotificationBadge, forOldScripts);
offer('loadGlobalNotifications', loadGlobalNotifications, forOldScripts);
offer('toggleGlobalMineOnly', toggleGlobalMineOnly, forOldScripts);
// 화면이 제 것을 먼저 걸어 두었으면 그것을 쓴다.
offer('escapeHtml', ask('escapeHtml') ?? escapeHtml, forOldScripts);
offer('MY_ROLE', ask<string>('MY_ROLE') || role(), forOldScripts);
