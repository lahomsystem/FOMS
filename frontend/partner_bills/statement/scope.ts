/** 고른 도면에 묶인 제품이 무엇인지 찾고, 일부만 보는 중이면 알린다. */
import { part } from '../lib/dom';
import type { Page } from './page';
import type { Drawing, Group, Statement } from './types';

export function linked(stmt: Statement, d: Drawing): Group[] {
  return stmt.groups.filter(function (g) { return (d.uids || []).includes(g.item_uid as string); });
}

/** 보일 제품의 번호. 가릴 것이 없으면 null 이다. */
export function scopeUids(page: Page): string[] | null {
  const { stmt } = page;
  const d = (stmt.drawings || [])[page.pick];
  const box = part(page.root, '[data-pse-scope]');
  box.hidden = !d || stmt.groups.length < 2;
  if (!d) return null;
  const shown = linked(stmt, d);
  box.textContent = shown.length ? d.no + '번 도면의 제품 ' + shown.length + '개만 보는 중 · 전체 제품 ' + stmt.groups.length + '개 · 합계와 발행은 전체 기준'
    : d.no + '번 도면에 묶인 제품을 찾지 못해 전체 제품 ' + stmt.groups.length + '개를 보입니다.';
  return shown.length ? d.uids || null : null;
}
