/** 거래명세서 한 장을 고치는 화면. 금액은 서버가 준 값만 보이고, 저장하면 서버가 다시 낸다. */
import { call } from '../lib/request';
import { startOnce } from '../lib/start';
import { drawActions } from './actions';
import { drawDrawings } from './drawings';
import { drawGroups } from './groups';
import { drawHead } from './head';
import { status, type Page } from './page';
import { drawQuestions } from './questions';
import type { Statement } from './types';

async function start(root: HTMLElement): Promise<void> {
  const page: Page = { root, api: root.dataset.api || '', id: root.dataset.id || '', stmt: {} as Statement, edits: {}, pick: 0, bigAt: 0,
    draw: function () {
      drawHead(page);
      drawDrawings(page);
      drawGroups(page);
      drawQuestions(page);
      drawActions(page);
    } };
  const res = await call<Statement>(page.api + '/' + page.id);
  if (!res.ok) {
    status(page, res.error);
    return;
  }
  page.stmt = res.data;
  page.draw();
}

startOnce('[data-pse-root]', start);
