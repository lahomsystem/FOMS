/** 줄과 휴대폰 카드를 눌러 상세 화면으로 들어가는 일. */
import { expect, it } from 'vitest';
import { need } from '../support/screen';
import { HOME, same } from './dashboard-screen';

const ROW = `.erp-workbench-row[data-href="${HOME}/2?tab=timeline"]`;
const CARD = '.erp-drawing-mobile-card[data-order-id="2"]';
const NAME = '.foms-drawing-queue-card__name';
const went = `옮김 ${HOME}/2`;

it('줄을 누르면 줄 안의 링크를 대신 누른다', async () => {
  const { log } = await same((tab) => { tab.click(`${ROW} .dw-cdate-cell`); });
  expect(log).toEqual([`링크 ${HOME}/2?tab=timeline`]);
});

it('줄에 링크가 없으면 줄에 적힌 주소로 옮기고, 주소도 없으면 가만히 있는다', async () => {
  const { log } = await same((tab) => {
    need(tab.main, `${ROW} .js-row-link`).remove();
    tab.click(`${ROW} .dw-cdate-cell`);
    const row = need(tab.main, ROW);
    row.removeAttribute('data-href');
    row.click();
  });
  expect(log).toEqual([`옮김 ${HOME}/2?tab=timeline`]);
});

it('줄 안의 링크 · 단추 · 칸을 누르면 줄은 움직이지 않는다', async () => {
  const { log } = await same((tab) => {
    tab.click(`${ROW} .js-row-link i`);
    need(tab.main, `${ROW} .dw-cdate-cell`).innerHTML = '<button type="button">가</button><input><select></select><label>나</label>';
    ['button', 'input', 'select', 'label'].forEach((name) => { tab.click(`${ROW} .dw-cdate-cell ${name}`); });
  });
  expect(log).toEqual([`링크 ${HOME}/2?tab=timeline`]);
});

it('고르는 칸이 든 자리와 담당 단추를 눌러도 상세로 가지 않는다', async () => {
  const { log } = await same(async (tab) => {
    tab.click(`${ROW} td`);
    tab.server.on('GET /api/orders/2/structured', () => () => new Response('{}'));
    await tab.press(`${ROW} [title="담당자 변경"]`);
  });
  expect(log[0]).toBe('창 열림 singleAssignModal');
  expect(log.join()).not.toMatch(/옮김|링크/);
});

it('고르는 자리 · 담당 단추 · 접힌 글을 누른 것은 문서에서 듣는 다른 것도 모른다', async () => {
  const { log } = await same((tab) => {
    const hear = (event: Event): void => { tab.log.push(`문서 ${(event.target as Element).tagName}`); };
    tab.server.on('GET /api/orders/2/structured', () => () => new Response('{}'));
    document.addEventListener('click', hear);
    tab.click(`${ROW} td`);
    tab.click(`${ROW} .order-checkbox`);
    tab.click(`${ROW} [title="담당자 변경"] i`);
    tab.click(`${ROW} .dw-event-more summary`);
    // 시험 환경은 누름이 위로 올라가야만 펼친다. 진짜 브라우저는 멈춰도 펼치므로 여기서는 펼침을 보지 않는다.
    need(tab.main, `${ROW} .dw-event-more`).removeAttribute('open');
    tab.click('#select-all');
    document.removeEventListener('click', hear);
  });
  expect(log.filter((line) => !line.startsWith('GET'))).toEqual(['창 열림 singleAssignModal', '문서 INPUT']);
});

it('Ctrl 을 누른 채 줄을 눌러도 그냥 누른 것과 같고, 가운데 단추는 아무 일도 없다', async () => {
  const { log } = await same((tab) => {
    const cell = need(tab.main, `${ROW} .dw-cdate-cell`);
    cell.dispatchEvent(new MouseEvent('click', { bubbles: true, ctrlKey: true }));
    cell.dispatchEvent(new MouseEvent('auxclick', { bubbles: true, button: 1 }));
    need(tab.main, `${CARD} ${NAME}`).dispatchEvent(new MouseEvent('auxclick', { bubbles: true, button: 1 }));
  });
  expect(log).toEqual([`링크 ${HOME}/2?tab=timeline`]);
});

it('줄에서 글쇠를 쳐도 상세로 가지 않는다', async () => {
  const { log } = await same((tab) => {
    tab.key(ROW, 'Enter');
    tab.key(ROW, ' ');
  });
  expect(log).toEqual(['글쇠 둠', '글쇠 둠']);
});

it('휴대폰 카드를 누르거나 엔터 · 빈칸 글쇠를 치면 상세로 간다', async () => {
  const { log } = await same((tab) => {
    tab.click(`${CARD} ${NAME}`);
    tab.key(CARD, 'Enter');
    tab.key(`${CARD} ${NAME}`, ' ');
    tab.key(CARD, 'Tab');
  });
  // 카드와 문서가 저마다 들어 같은 주소로 두 번 옮긴다.
  expect(log).toEqual([went, went, went, went, '글쇠 막음', went, went, '글쇠 막음', '글쇠 둠']);
});

it('화면을 켠 뒤에 들어온 카드도 눌린다', async () => {
  const { log } = await same((tab) => {
    const later = need(tab.main, CARD).cloneNode(true) as HTMLElement;
    later.id = 'later';
    tab.main.append(later);
    tab.click(`#later ${NAME}`);
    tab.key('#later', 'Enter');
    tab.key('#later', ' ');
    tab.key('#later', 'a');
    tab.click('#later footer');
    tab.click('#later footer a');
    tab.key('#later footer a', 'Enter');
    tab.key('#later footer', 'Enter');
  });
  // 단추 줄의 빈 곳은 누르면 가만히 있고, 엔터를 치면 상세로 간다.
  expect(log).toEqual([went, went, '글쇠 막음', went, '글쇠 막음', '글쇠 둠', '링크 ', '글쇠 둠', went, '글쇠 막음']);
});

it('카드의 단추 줄을 누르거나 단추에서 글쇠를 치면 카드는 움직이지 않는다', async () => {
  const { log } = await same((tab) => {
    tab.click(`${CARD} footer`);
    tab.click(`${CARD} .foms-drawing-queue-card__open-work`);
    tab.key(`${CARD} .foms-drawing-queue-card__open-work`, 'Enter');
    need(tab.main, `${CARD} ${NAME}`).innerHTML = '<button type="button">가</button><input><select></select><label>나</label>';
    ['button', 'input', 'select', 'label'].forEach((name) => {
      tab.click(`${CARD} ${NAME} ${name}`);
      tab.key(`${CARD} ${NAME} ${name}`, 'Enter');
    });
  });
  expect(log).toEqual([`링크 ${HOME}/2`, '글쇠 둠', '글쇠 둠', '글쇠 둠', '글쇠 둠', '글쇠 둠']);
});

it('도면 카드 표시가 없는 카드도 주소가 있으면 한 번 옮기고, 없으면 글쇠도 삼키지 않는다', async () => {
  const { log } = await same((tab) => {
    tab.click('#plain');
    tab.key('#plain', 'Enter');
    tab.click('#bare');
    tab.key('#bare', 'Enter');
  }, { before: (main) => { main.insertAdjacentHTML('beforeend', '<div id="plain" class="mobile-order-card" data-href="/a"></div><div id="bare" class="mobile-order-card"></div>'); } });
  expect(log).toEqual(['옮김 /a', '옮김 /a', '글쇠 막음', '글쇠 둠']);
});

it('주소가 없는 카드는 눌러도 가만히 있고, 엔터는 삼킨다', async () => {
  const { log } = await same((tab) => {
    tab.click(`${CARD} ${NAME}`);
    tab.key(CARD, 'Enter');
  }, { before: (main) => { need(main, CARD).removeAttribute('data-href'); } });
  expect(log).toEqual(['글쇠 막음']);
});
