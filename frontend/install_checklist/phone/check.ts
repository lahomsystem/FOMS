/** 한 줄을 확인하거나 취소한다. 누르는 즉시 바꿔 보이고, 저장하지 못하면 되돌린다. */
import { postData, reasonOf, reasonText } from '../../shell/api';
import { shell } from '../../shell/bridges/shell';
import { toast } from '../../shell/shared-scripts';
import { keepList, listOf, type Checklist, type Row } from './lists';

const FAILED = '확인을 저장하지 못했습니다. 다시 눌러 주세요.';

/** 답을 기다리는 줄. 같은 줄을 거듭 눌러도 한 번만 보낸다. */
const sending = new Set<string>();

const findRow = (list: Checklist | null, sheetId: string, rowId: string): Row | undefined =>
  list?.sheets.find((sheet) => sheet.id === sheetId)?.rows.find((row) => row.id === rowId);

/** 답을 기다리는 사이 화면이 새로 그려졌을 수 있어 그때마다 다시 찾아 고친다. */
function mark(orderId: number, sheetId: string, rowId: string, change: Partial<Row>): void {
  const list = listOf(orderId);
  const row = findRow(list, sheetId, rowId);
  if (!list || !row) return;
  Object.assign(row, change);
  keepList(list);
}

export async function toggle(orderId: number, sheetId: string, rowId: string, redraw: () => void): Promise<void> {
  const list = listOf(orderId);
  const row = findRow(list, sheetId, rowId);
  const key = `${orderId}:${sheetId}:${rowId}`;
  if (!list?.can || !row || sending.has(key)) return;
  const before = { done: row.done, changed: row.changed };
  sending.add(key);
  mark(orderId, sheetId, rowId, { done: !before.done, changed: false });
  redraw();
  try {
    await postData(`/api/orders/${orderId}/install-checklist/check`,
      { sheet_id: sheetId, item_id: rowId, checked: !before.done }, (_, body) => reasonText(body?.error) || FAILED);
    // 받아 둔 화면에는 누르기 전 값이 있다. 나갔다 다시 들어와도 확인한 것이 그대로 보이게 버린다.
    shell()?.invalidateFragmentCache(true);
  } catch (error) {
    mark(orderId, sheetId, rowId, before);
    redraw();
    toast(reasonOf(error, FAILED));
  } finally {
    sending.delete(key);
  }
}
