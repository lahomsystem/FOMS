/** 거리를 못 잰 날의 고치기 칸. 다시 재거나 km 를 직접 넣는다. */

import { openDialog } from '../dialog';
import { add, make } from '../dom';
import { field, numberInput, textInput } from '../fields';
import { request } from '../server';
import { readDecimal, shortDay } from '../words';
import { siteAddress, sitesToMeasure } from './find';
import type { OrderId } from './find';
import { cardButton, fixRow, saveOnce } from './fix-kit';
import type { Cell } from './types';

/** 다시 잰 결과. 현장 번호로 온다. */
interface Measured {
  measured?: {
    ok?: OrderId[];
    /** 길을 찾지 못한 곳. */
    route_fail?: OrderId[];
    /** 오늘 밤에 다시 잴 곳. */
    later?: OrderId[];
  };
}

async function measureAgain({ tab, done }: Cell, ids: readonly OrderId[]): Promise<void> {
  if (!ids.length) throw new Error('이 날의 현장 번호를 찾지 못했습니다. 위의 거르기를 풀고 다시 열어 주세요.');
  const { data } = await request<Measured>('POST', `${tab.urls.distances}/refresh`, { order_ids: ids });
  const { ok, route_fail: noRoute, later } = data?.measured ?? {};
  if (noRoute?.length) done('카카오가 길을 찾지 못했습니다 · [km 직접 넣기]로 넣어 주세요', { keep: true });
  else if (later?.length) done(`${ok?.length ? '일부만 바로 쟀습니다' : '지금은 잴 수 없습니다'} · 남은 곳은 오늘 밤에 다시 잽니다`, { keep: true });
  else done('거리를 바로 쟀습니다 · 시공비에 넣었습니다');
}

function typeDistance({ tab, issue, done }: Cell, ids: readonly OrderId[]): void {
  const boxes = ids.map((id) => ({ id, box: numberInput('') }));
  const reason = textInput('', '까닭(꼭 적어 주세요)');
  reason.classList.add('s-ip-in--wide');

  const save = async (): Promise<void> => {
    const why = reason.value.trim();
    if (!why) throw new Error('km 를 직접 넣는 까닭을 적어 주세요.');
    let sent = 0;
    for (const { id, box } of boxes) {
      const km = readDecimal(box.value);
      if (km === null) continue;
      if (Number.isNaN(km)) throw new Error(`주문 #${id} 의 km 를 숫자로 적어 주세요.`);
      await request('POST', `${tab.urls.distances}/manual`, { order_id: id, km, reason: why });
      sent += 1;
    }
    if (!sent) throw new Error('넣을 km 를 한 곳 이상 적어 주세요.');
    done('거리를 넣었습니다 · 운임이 계산에 들어갑니다', { reloads: true });
  };
  openDialog(tab, {
    title: 'km 직접 넣기',
    context: [shortDay(issue.day) + (issue.worker ? ` · ${issue.worker}` : '')],
    okText: '넣기',
    build: (body) => {
      if (!ids.length) add(body, make('p', 's-ip-hint', '이 날의 현장 번호를 찾지 못했습니다. 위의 날짜 · 시공자 거르기를 풀고 다시 열어 주세요.'));
      add(body, ...boxes.map(({ id, box }) => field(`주문 #${id}`, box, 'km')));
      add(body, field('까닭', reason), make('p', 's-ip-hint', '비워 둔 현장은 건너뜁니다.'));
    },
    onOk: save,
  });
}

export function fixDistance(cell: Cell): void {
  const ids = sitesToMeasure(cell.tab, cell.issue);
  const place = siteAddress(cell.tab, ids) || (ids.length ? `주문 #${ids.join(' · #')}` : '현장을 찾지 못했습니다');
  add(cell.side, fixRow(
    make('span', 's-ipi-addr', place),
    cardButton('다시 재기', 'main', () => void saveOnce(cell.side, () => measureAgain(cell, ids))),
    cardButton('km 직접 넣기', 'plain', () => typeDistance(cell, ids)),
  ));
}
