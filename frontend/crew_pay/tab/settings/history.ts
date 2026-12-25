/** 저장해 둔 단가표를 새것부터 훑어보는 목록. */

import { add, chip, make } from '../dom';
import type { PriceVersion } from '../types';
import { won } from '../words';
import { cell, settingTable } from './kit';

function versionRow(version: PriceVersion, newest: boolean): HTMLTableRowElement {
  const rates = Object.entries(version.rates ?? {}).map(([category, price]) => `${category} ${won(price)}원`);
  const counts = `추가 항목 ${(version.extras ?? []).length}개 · AS 항목 ${(version.as_items ?? []).length}개`;
  return add(
    make('tr'),
    cell('', make('b', '', version.effective_date), newest && chip('가장 새 표', 'ok')),
    cell('', rates.join(' · ') || '없음'),
    cell('', counts),
  );
}

function drawHistory(box: HTMLElement, versions: readonly PriceVersion[]): void {
  box.textContent = '';
  if (!versions.length) {
    add(box, make('p', 's-ip-set-muted', '아직 저장한 버전이 없습니다.'));
    return;
  }
  const { table, body } = settingTable(['적용 시작일', '1자 단가', '추가 · AS']);
  add(body, ...[...versions].reverse().map((version, index) => versionRow(version, index === 0)));
  add(box, table);
}

/** 목록을 펼치거나 접는다. 펼칠 때마다 새로 그린다. */
export function toggleHistory(form: ParentNode, button: Element, versions: readonly PriceVersion[]): void {
  const box = form.querySelector<HTMLElement>('[data-ip-history-box]');
  if (!box) return;
  box.hidden = !box.hidden;
  if (!box.hidden) drawHistory(box, versions);
  button.textContent = box.hidden ? '지난 버전 보기' : '지난 버전 닫기';
}
