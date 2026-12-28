/** 출고 설정에 저장된 실측 담당자 이름과 줄 세우는 차례를 불러온다. */

import { getWhole } from '../../shell/api';
import type { ManagerOrder } from './manager-rows';

type SavedManager = string | { name?: string; sort_order?: number | null };
type SettingsAnswer = { success?: boolean; settings?: { measurement_manager?: SavedManager[] } };
/** 불러오기가 끝나면 채워진다. 실패해도 `loaded` 는 참이 된다. */
export type Managers = { names: string[]; order: ManagerOrder; loaded: boolean };

const LAST = 999;

export function noManagers(): Managers {
  return { names: [], order: {}, loaded: false };
}

function fill(managers: Managers, saved: SavedManager[]): void {
  saved.forEach((item) => {
    const { name, sort_order: order } = typeof item === 'string' ? { name: item, sort_order: LAST } : item;
    if (!name) return;
    managers.names.push(name);
    managers.order[name.toLowerCase()] = order ?? LAST;
  });
}

/** 목록을 받으면 채우고 `onReady` 를 부른다. */
export async function loadManagers(managers: Managers, onReady: () => void): Promise<void> {
  // 프리랜서는 설정을 볼 수 없다. 틀이 프리랜서에게만 그리는 표시가 있으면 부르지 않는다.
  if (document.querySelector('script[data-foms-prefetch-allow]')) {
    managers.loaded = true;
    return;
  }
  try {
    const answer = await getWhole<SettingsAnswer>('/api/erp/shipment-settings', (response) => `HTTP ${String(response.status)}`);
    const saved = answer.settings?.measurement_manager;
    if (Array.isArray(saved)) {
      fill(managers, saved);
      onReady();
    }
  } catch (error) {
    console.warn('실측 담당자 목록 로드 실패:', error);
  } finally {
    managers.loaded = true;
  }
}
