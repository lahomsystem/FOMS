/** 보류 창과 주문 화면이 함께 쓰는 글과 날짜. */
import { parseDay, shiftIso, weekdayOf } from '../../shell/dates';
import { html, NOTHING, type Html } from '../../shell/html';
import type { Hold } from './types';

/** 우리나라 날짜로 오늘. 다른 나라 시간으로 맞춘 기기에서도 서버와 같은 날이다. */
export function today(): string {
  return new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
}

export const daysFromToday = (days: number): string => shiftIso(today(), days);

/** 오늘부터 그날까지 며칠인지. 지난 날이면 음수다. */
export function daysUntil(iso: string): number {
  return Math.round((Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${today()}T00:00:00Z`)) / 864e5);
}

/** 날짜를 `1/5(화)` 처럼 짧게 적는다. */
export function shortDay(iso: string): string {
  const day = parseDay(iso);
  return day ? `${day.getMonth() + 1}/${day.getDate()}(${weekdayOf(day)})` : iso;
}

/** 이름 뒤에 '이'나 '가'를 붙인다. */
function withParticle(name: string): string {
  const code = name.charCodeAt(name.length - 1) - 0xac00;
  return `${name}${code >= 0 && code < 11172 && code % 28 ? '이' : '가'}`;
}

function checkText(hold: Hold): Html {
  const name = hold.owner?.name || '담당';
  const left = daysUntil(hold.check_date);
  if (left < 0) return html`<span class="hd-late">${name} 확인일이 ${-left}일 지났습니다</span>`;
  return left === 0 ? html`오늘 ${withParticle(name)} 다시 확인합니다` : html`${withParticle(name)} ${shortDay(hold.check_date)}에 다시 확인합니다`;
}

/** 까닭 · 며칠째인지 · 멈춘 제품 · 누가 언제 다시 확인하는지 · 메모. */
export function holdText(hold: Hold): Html {
  const since = hold.held_on ? html`<span>${hold.days > 0 ? `${hold.days}일째` : '오늘부터'}</span>` : NOTHING;
  return html`<div class="hd-why">${hold.reason || '까닭 없음'}${since}</div>
    ${hold.items.length ? html`<div class="hd-sub hd-only">${hold.items.join(', ')}만 멈춤</div>` : NOTHING}
    ${hold.check_date ? html`<div class="hd-sub">${checkText(hold)}</div>` : NOTHING}
    ${hold.memo ? html`<div class="hd-sub">${hold.memo}</div>` : NOTHING}`;
}

export function holdTag(hold: Hold): Html {
  return html`<span class="foms-hold-tag">${hold.scope === 'some' ? '일부 보류' : '보류'}</span>`;
}
