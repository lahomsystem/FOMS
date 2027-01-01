/** 주문을 저장한 뒤 다른 화면으로 떠나기 전에, 그날 시공할 도면이 정해지지 않았으면 묻는다. */
import { ask as find } from '../../shell/hub';
import { readSplit } from './server';
import { askDrawings } from './sheet';
import { followVersion } from './slot';

interface SavedOrder {
  items?: { construction_date?: string | null }[];
}

/** 시공일이 모두 같은 주문은 나눌 것이 없어 서버에 묻지 않는다. */
function hasSeveralDays(): boolean {
  const items = find<SavedOrder>('__erpLastStructuredData')?.items ?? [];
  return new Set(items.map((item) => (item.construction_date ?? '').trim())).size > 1;
}

/** 고르거나 미룰 때까지 기다린다. 도면을 읽지 못하면 묻지 않고 지나간다. 주문은 이미 저장되어 있다. */
export async function askAfterSave(orderId: number): Promise<void> {
  if (!hasSeveralDays()) return;
  const answer = await readSplit(orderId);
  if (!answer.ok) {
    console.warn('분할시공 도면을 묻지 못했습니다.', answer.message);
    return;
  }
  const { split } = answer;
  if (!split?.ask || !split.can_pick) return;
  const saved = await askDrawings(split, split.ask);
  if (saved) followVersion(saved);
}
