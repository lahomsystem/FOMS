/** 휴대폰 카드의 담당자 단추. 옛 카드는 태그에 적은 onclick 으로, 새 카드는 스크립트가 들어서 연다. */
import { expect, it } from 'vitest';
import { offer } from '../../../frontend/shell/hub';
import newCard from '../../../templates/drawing_workbench/workbench_mobile_queue_card.html?raw';
import oldCard from '../../../templates/drawing/partials/workbench_mobile_queue_card.html?raw';
import { need } from '../support/screen';
import { answered, fill, HOME, listHtml, runNew, runOld, same, Tab } from './dashboard-screen';

const CARD = '.erp-drawing-mobile-card[data-order-id="2"]';
const BUTTON = `${CARD} .foms-drawing-queue-card__assignee`;
const OPENED = ['창 열림 singleAssignModal', 'GET /api/orders/2/structured {}', 'GET /erp/api/users?team=DRAWING {}'];
const SIDES = [[runOld, oldCard], [runNew, newCard]] as const;
/** 누름을 적는 두 가지 방법. 이것 말고는 두 카드가 같아야 한다. */
const PRESS = / (onclick="[^"]*openSingleAssignModal\(\d+\)"|data-dw-assign-order="\d+")/g;

/** 같은 일을 옛 카드와 새 카드에 시켜 일어난 일과 남은 화면이 같은지 본다. */
async function sameCards(scenario: (tab: Tab) => unknown): Promise<string[]> {
  await same(() => undefined);
  const seen: { log: string[]; html: string }[] = [];
  for (const [run, card] of SIDES) {
    const tab = new Tab(run, { page: (ids) => listHtml([]) + ids.map((id) => fill(card, id)).join('') });
    tab.server.on('GET /api/orders/2/structured', () => () => new Response('{"success":true}'));
    document.addEventListener('click', () => { tab.log.push('문서까지 올라옴'); });
    tab.showList();
    await run();
    await scenario(tab);
    await answered();
    seen.push({ log: [...tab.log], html: document.body.innerHTML.replace(PRESS, '') });
  }
  expect(seen[1]).toEqual(seen[0]);
  return seen[1]!.log;
}

it('누르면 담당을 정하는 창만 열리고, 카드와 문서는 누른 줄 모른다', async () => {
  expect(await sameCards((tab) => tab.press(BUTTON))).toEqual(OPENED);
});

it('단추 안의 그림과 글을 눌러도 같다', async () => {
  const log = await sameCards(async (tab) => {
    await tab.press(`${BUTTON} i`);
    await tab.press(`${BUTTON} span`);
  });
  expect(log).toEqual([...OPENED, ...OPENED.slice(0, 2)]);
});

it('다른 화면에 갔다가 돌아와도 한 번만 열린다', async () => {
  const log = await sameCards(async (tab) => {
    tab.leaveList();
    await tab.enterList();
    tab.leaveList();
    await tab.enterList();
    await tab.press(BUTTON);
  });
  expect(log).toEqual(OPENED);
});

it('브라우저가 하던 일은 막고, 단추에서 글쇠를 쳐도 상세로 가지 않는다', async () => {
  const log = await sameCards((tab) => {
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(tab.main, BUTTON).dispatchEvent(click);
    tab.log.push(`막음 ${click.defaultPrevented}`);
    tab.key(BUTTON, 'Enter');
  });
  expect(log).toContain('막음 true');
  expect(log).toContain('글쇠 둠');
  expect(log.join()).not.toContain('옮김');
});

it('단추 말고 카드의 다른 자리를 누르면 상세로 가고, 브라우저가 하던 일은 막지 않는다', async () => {
  const log = await sameCards((tab) => {
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(tab.main, `${CARD} .foms-drawing-queue-card__name`).dispatchEvent(click);
    tab.log.push(`막음 ${click.defaultPrevented}`);
  });
  expect(new Set(log)).toEqual(new Set([`옮김 ${HOME}/2`, '문서까지 올라옴', '막음 false']));
});

it('창을 여는 함수에는 주문 번호를 숫자로 넘긴다', async () => {
  const log = await sameCards((tab) => {
    offer('openSingleAssignModal', (id: unknown) => { tab.log.push(`${typeof id} ${String(id)}`); }, { forOldScripts: true });
    tab.click(BUTTON);
  });
  expect(log).toEqual(['number 2']);
});
