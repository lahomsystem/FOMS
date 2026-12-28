/** 날짜로 볼 때의 일 마감. 그날 줄을 모두 체크했거나 강제로 하면 마감하고, 마감한 날은 기사님 폰에 보인다. */

import { openDialog } from '../dialog';
import { add, chip, make, need } from '../dom';
import { reload } from '../load';
import { request } from '../server';
import { sayClosing } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { DayClosed, DayCloseStatus } from '../day-close-types';
import { shortDay, won } from '../words';
import { ACT } from './buttons';

function drawProgress({ root }: Tab, status: DayCloseStatus | null): void {
  const { lines = 0, ticked = 0 } = status ?? {};
  const text = need(root, 'progtxt');
  const bar = need(root, 'progbar');
  text.hidden = !status;
  bar.hidden = !status;
  text.textContent = `체크 ${won(ticked)}/${won(lines)}줄`;
  bar.style.setProperty('--done', `${lines ? Math.round(100 * ticked / lines) : 0}%`);
  bar.setAttribute('aria-label', '체크 진행');
  bar.setAttribute('aria-valuemax', String(lines));
  bar.setAttribute('aria-valuenow', String(ticked));
}

function closedMark(label: string, { at, by, forced }: DayClosed): HTMLElement {
  const button = make('button', 's-ip-btn s-ip-btn--sm', '일 마감 풀기');
  button.type = 'button';
  button.setAttribute(ACT, 'reopen-day');
  return add(make('span', 's-ip-closebar'), chip([`${label} ${forced ? '강제' : '일'} 마감함`, by].filter(Boolean).join(' · '), 'ok', at || ''), button);
}

function footText(status: DayCloseStatus | null, isClosed: boolean): string {
  const changed = status?.changed ?? [];
  if (isClosed && changed.length) return `마감한 뒤 내용이 바뀐 기사님: ${changed.join(' · ')}. 일 마감을 풀고 다시 확인해 주세요.`;
  if (isClosed) return '일 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.';
  if (!status) return "시공자와 시공 끝 거르기를 '전체'로 두면 일 마감할 수 있습니다.";
  return (status.blocked ?? []).join(' ') || '체크가 모두 끝났습니다. 일 마감하면 기사님 폰에 이 날 금액이 보입니다.';
}

/** 날짜로 보고 달 마감 전이면 마감 띠를 그날 것으로 바꾼다. 아니면 일 마감 단추만 숨긴다. */
export function drawDayClose(tab: Tab): void {
  const { root, state: { data, day, mode } } = tab;
  const button = need<HTMLButtonElement>(root, 'dayclosebtn');
  const isDay = mode === 'day' && !!day && !data?.closed;
  const closed = isDay ? data?.day_closes?.[day] : undefined;
  button.hidden = !isDay || !!closed;
  if (!isDay) return;
  const status = data?.day_close ?? null;
  const label = shortDay(day);
  const badge = need(root, 'closebadge');
  need(root, 'closebtn').hidden = true;
  drawProgress(tab, status);
  badge.textContent = '';
  badge.append(closed ? closedMark(label, closed) : chip(`${label} 일 마감 전`, 'warn'));
  need(root, 'footmsg').textContent = footText(status, !!closed);
  button.textContent = `${label} ${status?.can_force ? '강제' : '일'} 마감`;
  button.disabled = !status?.can_close && !status?.can_force;
}

async function send(tab: Tab, button: HTMLButtonElement, path: string, body: object, done: string): Promise<void> {
  button.disabled = true;
  try {
    await request('POST', `${tab.urls.dayClosings}${path}`, body);
    sayClosing(tab, '');
    toast(tab.root, done);
  } catch (error) {
    sayClosing(tab, (error as Error).message, true);
  }
  await reload(tab);
}

/** 남은 것을 보여 주고 한 번 물은 뒤 그대로 마감한다. */
function askForce(tab: Tab, day: string, left: readonly string[]): void {
  const label = shortDay(day);
  openDialog(tab, {
    title: `${label} 강제 마감`,
    okText: '강제 마감',
    context: [left.join(' ')],
    build: (body) => {
      add(body, make('p', 's-ip-hint', '남은 것을 그대로 두고 마감합니다. 기사님 폰에는 지금 금액이 보입니다. 고칠 것이 있으면 [일 마감 풀기]로 풀어 주세요.'));
    },
    onOk: async () => {
      await request('POST', tab.urls.dayClosings, { day, force: true });
      sayClosing(tab, '');
      toast(tab.root, `${label} 강제 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.`);
    },
  });
}

/** 다 확인했으면 묻지 않고 바로 마감하고, 남은 것이 있으면 한 번 묻는다. */
export async function closeDay(tab: Tab, button: HTMLButtonElement): Promise<void> {
  const { day, data } = tab.state;
  const status = data?.day_close;
  if (day && status?.can_force) {
    askForce(tab, day, status.blocked ?? []);
    return;
  }
  if (day) await send(tab, button, '', { day }, `${shortDay(day)} 일 마감했습니다. 기사님 폰에 이 날 금액이 보입니다.`);
}

export async function reopenDay(tab: Tab, button: HTMLButtonElement): Promise<void> {
  const { day } = tab.state;
  if (!day) return;
  await send(tab, button, `/${encodeURIComponent(day)}/reopen`, {}, `${shortDay(day)} 일 마감을 풀었습니다. 고친 뒤 다시 마감해 주세요.`);
}
