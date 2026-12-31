/** 지사 내역 표 위의 알림. 거점 주소가 비었거나 거리를 못 잰 집이 있으면 바로 고칠 수 있게 단추를 둔다. */

import { add, make } from '../dom';
import { reload } from '../load';
import { textButton } from '../panel/small-table';
import { request } from '../server';
import { canWrite } from '../state';
import type { Tab } from '../state';
import { toast } from '../toast';
import type { Person } from '../types';
import { branchUrl } from './server';
import type { Branch, Measure } from './types';

const MEASURE_NOW = '거리 지금 재기';

/** 잰 주문과 재지 못한 주문의 번호. */
interface Measured {
  ok?: number[];
  later?: number[];
  route_fail?: number[];
}

async function measure(tab: Tab, { worker }: Person): Promise<void> {
  const { data } = await request<{ measured: Measured }>('POST', branchUrl('/distances'), { month: tab.state.month, worker_name: worker });
  const { ok = [], later = [], route_fail: failed = [] } = data?.measured ?? {};
  const left = later.length + failed.length;
  toast(tab.root, left
    ? `${ok.length}곳을 재고 ${left}곳은 재지 못했습니다. 남은 집은 금액을 눌러 거리나 금액을 직접 넣어 주세요.`
    : `${ok.length}곳의 거리를 쟀습니다.`);
  await reload(tab);
}

function measureButton(tab: Tab, person: Person): HTMLButtonElement {
  const button = textButton('s-ipb-btn', MEASURE_NOW, () => {
    button.disabled = true;
    button.textContent = '거리를 재는 중입니다…';
    measure(tab, person).catch((error: Error) => {
      button.disabled = false;
      button.textContent = MEASURE_NOW;
      toast(tab.root, error.message);
    });
  });
  return button;
}

function originNotice(tab: Tab, { worker }: Person, isEmpty: boolean): HTMLElement {
  const [state, action] = isEmpty ? ['거점 주소가 비어 있습니다.', '넣기'] : ['거점 주소의 위치를 찾지 못했습니다.', '고치기'];
  return add(make('div', 's-ipp-notice s-ipb-note'),
    add(make('span'), make('b', '', `${worker} ${state}`), ` 주소를 ${action} 전에는 실측비가 자동으로 계산되지 않고, 합계에도 들어가지 않습니다.`),
    canWrite(tab, null) && textButton('s-ipb-btn', `거점 주소 ${action}`, () => tab.parts.settings.open(worker)));
}

function distanceNotice(tab: Tab, person: Person): HTMLElement {
  return add(make('div', 's-ipp-notice s-ipb-note'),
    make('span', '', '거리를 못 잰 집은 합계에 넣지 않았습니다. 금액 칸을 눌러 거리나 금액을 넣어 주세요.'),
    canWrite(tab, null) && measureButton(tab, person));
}

function mainNotice(tab: Tab, person: Person, { rule, origin_state: origin }: Branch, shown: readonly Measure[]): HTMLElement | null {
  if (!tab.state.data?.closed && rule && origin !== 'ok') return originNotice(tab, person, origin === 'empty');
  return shown.some(({ status }) => status === 'no_distance') ? distanceNotice(tab, person) : null;
}

/** `shown` 은 지금 보는 기간의 실측 줄이다. */
export function branchNotices(tab: Tab, person: Person, branch: Branch, shown: readonly Measure[]): HTMLElement[] {
  const main = mainNotice(tab, person, branch, shown);
  return [...(main ? [main] : []), ...(branch.notes ?? []).map((note) => make('div', 's-ipp-notice', note))];
}
