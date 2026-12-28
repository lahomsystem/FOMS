/** 직원이 전에 적은 값을 이 브라우저에 기억해 두고 다시 꺼낸다. */

const STORAGE = {
  construction_time: 'erp_shipment_construction_time_list',
  drawing_manager: 'erp_shipment_drawing_manager_list',
  construction_workers: 'erp_shipment_construction_workers_list',
  site_extra: 'erp_shipment_site_extra_list',
};

export type SavedKind = keyof typeof STORAGE;

const MOST = 20;

export function isSavedKind(name: string): name is SavedKind {
  return name in STORAGE;
}

/** 기억해 둔 값. 최근에 쓴 것이 앞에 있다. 읽지 못하면 빈 목록이다. */
export function savedValues(kind: SavedKind): string[] {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORAGE[kind]) ?? '[]');
    return Array.isArray(saved) ? saved.map(String) : [];
  } catch (error) {
    console.warn('기억해 둔 값을 읽지 못했습니다.', error);
    return [];
  }
}

/** 맨 앞에 넣는다. 이미 있던 값이면 앞으로 옮긴다. */
export function remember(kind: SavedKind, text: string): void {
  const value = text.trim();
  if (!value) return;
  const values = [value, ...savedValues(kind).filter((other) => other !== value)].slice(0, MOST);
  try {
    localStorage.setItem(STORAGE[kind], JSON.stringify(values));
  } catch (error) {
    console.warn('값을 기억해 두지 못했습니다.', error);
  }
}
