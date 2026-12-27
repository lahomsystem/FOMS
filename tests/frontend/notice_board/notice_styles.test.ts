/** `!important` 없이도 숨긴 것이 보이지 않는지 본다. 관리자 화면의 스타일은 먼저 실릴 때도 있고 나중에 실릴 때도 있다. */
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

const NOTICE = 'frontend/notice_board/notice.css';
const ADMIN = 'static/css/contexts/admin/notices.css';

it.each([['foms-notice-popup', 'flex'], ['foms-notice-badge', 'inline-flex']])('숨긴 창과 안 읽음 수는 보이지 않는다 (%s)', (className, shown) => {
  for (const sheets of [[NOTICE, ADMIN], [ADMIN, NOTICE]]) {
    document.head.innerHTML = sheets.map((path) => `<style>${readFileSync(path, 'utf8')}</style>`).join('');
    document.body.innerHTML = `<div class="${className}"></div>`;
    const node = document.body.firstElementChild as HTMLElement;
    expect(getComputedStyle(node).display).toBe(shown);
    node.hidden = true;
    expect(getComputedStyle(node).display).toBe('none');
  }
});
